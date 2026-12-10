#!/usr/bin/env python3
"""Fail-closed receipt comparison; never launches engines or promotes a build.

Commands: discover; compare REFERENCE.json CANDIDATE.json [--output FILE].
Receipts are evidence inputs, not proof that their author ran an experiment.
PASS means every supplied gate passes; missing evidence is NOT_TESTED.
The frozen P7 suite is at results/p7-2026-11-11/suite_v1/{tasks.json,validate.py}.
Its validator (and other existing engineering/Hermes oracles) must produce task
receipts independently; model output alone must never set oracle_accepted.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import re
from pathlib import Path
import urllib.request

HEX64 = re.compile(r'^[0-9a-f]{64}$')
HEX40 = re.compile(r'^[0-9a-f]{40}$')
WORKLOAD = ('task_id', 'attempt_index', 'seed', 'context_tokens', 'cache_mode',
            'prompt_sha256', 'sampler_sha256')
LIFECYCLE = ('startup', 'both_gpus', 'health', 'api', 'unload', 'termination',
             'memory_reclaimed', 'timeout', 'rollback')


def finite(value, minimum=0):
    return type(value) in (int, float) and math.isfinite(value) and value >= minimum


def gate(passed, missing=False, detail=''):
    return {'status': 'NOT_TESTED' if missing else 'PASS' if passed else 'FAIL', 'detail': detail}


def checkpoint(receipt):
    files = receipt.get('checkpoint', [])
    if not files:
        return None
    pairs = [(f['name'], f['sha256']) for f in files]
    if len(set(n for n, _ in pairs)) != len(pairs) or any(not HEX64.fullmatch(s) for _, s in pairs):
        raise ValueError('checkpoint requires unique names and full SHA256 hashes')
    return sorted(pairs)


def build_gate(receipt):
    b = receipt.get('build')
    if not b:
        return gate(False, missing=True)
    return gate(bool(HEX40.fullmatch(b.get('source_sha', ''))) and
                bool(HEX64.fullmatch(b.get('binary_sha256', ''))) and
                isinstance(b.get('cuda_architectures'), list) and
                '120' in b['cuda_architectures'] and bool(b.get('build_commands')),
                detail='Pinned source, binary digest, build commands, sm_120 required')


def conversion_gate(receipt):
    c = receipt.get('conversion')
    if not c:
        return gate(False, missing=True)
    if c.get('mode') == 'direct':
        return gate(c.get('loaded_checkpoint') == receipt.get('checkpoint') and checkpoint(receipt) is not None)
    tensors = c.get('tensors', [])
    count = receipt.get('tensor_count')
    if type(count) is not int or count <= 0 or not tensors:
        return gate(False, missing=True, detail='Full original tensor inventory/equivalence missing')
    return gate(c.get('mode') == 'lossless_pack' and len(tensors) == count and
                len({t.get('name') for t in tensors}) == count and
                all(t.get('name') and HEX64.fullmatch(t.get('source_values_sha256', '')) and
                    t.get('source_values_sha256') == t.get('packed_values_sha256') and
                    t.get('source_dtype') and t.get('source_dtype') == t.get('packed_dtype')
                    for t in tensors),
                detail='Every original tensor, decoded values and precision must match')


def experts_gate(receipt):
    e = receipt.get('experts')
    if not e or not e.get('events'):
        return gate(False, missing=True, detail='Selected/executed expert instrumentation unavailable')
    events = e['events']
    keys = [(x.get('request_id'), x.get('token'), x.get('layer')) for x in events]
    valid = (e.get('complete_trace') is True and type(e.get('expected_events')) is int and
             e['expected_events'] == len(events) and len(set(keys)) == len(keys) and
             all(all(k is not None for k in key) for key in keys))
    for event in events:
        chosen, executed = event.get('selected'), event.get('executed')
        valid = valid and isinstance(chosen, list) and isinstance(executed, list) and bool(chosen)
        if not valid:
            break
        valid = (all(type(x) is int and x >= 0 for x in chosen + executed) and
                 len(set(chosen)) == len(chosen) and
                 Counter(chosen) == Counter(executed))
    return gate(valid, detail='Every native selection executed once, including cache misses')


def task_map(receipt):
    tasks = receipt.get('tasks', [])
    result = {}
    for t in tasks:
        key = tuple(t.get(k) for k in WORKLOAD)
        if (None in key or key in result or not HEX64.fullmatch(t.get('prompt_sha256', '')) or
                not HEX64.fullmatch(t.get('sampler_sha256', '')) or
                not HEX64.fullmatch(t.get('output_sha256', '')) or not t.get('oracle_id') or
                type(t.get('oracle_accepted')) is not bool or type(t.get('critical_failure')) is not bool or
                not finite(t.get('wall_seconds'), 0.000001)):
            raise ValueError('Invalid, duplicate or incomplete independently validated task receipt')
        result[key] = t
    return result


def energy(samples, scope):
    """Trapezoidal measured energy. GPU-only must not be labeled wall power."""
    if not samples:
        return None
    if scope not in ('gpu_only', 'wall_measured', 'system_estimated'):
        raise ValueError('Explicit power scope required')
    if len(samples) < 2:
        raise ValueError('At least two power samples required')
    for s in samples:
        if not finite(s.get('seconds')) or not finite(s.get('watts')):
            raise ValueError('Power/time samples must be finite and nonnegative')
    if any(b['seconds'] <= a['seconds'] for a, b in zip(samples, samples[1:])):
        raise ValueError('Power times must increase strictly')
    joules = sum((b['seconds']-a['seconds'])*(a['watts']+b['watts'])/2
                 for a, b in zip(samples, samples[1:]))
    return {'scope': scope, 'kwh': joules/3_600_000,
            'sample_seconds': samples[-1]['seconds']-samples[0]['seconds']}


def metrics(receipt, tasks):
    successful = sum(t['oracle_accepted'] and not t['critical_failure'] for t in tasks.values())
    wall = sum(t['wall_seconds'] for t in tasks.values())
    campaign = receipt.get('campaign_wall_seconds')
    elapsed = campaign if finite(campaign, wall) and campaign > 0 else wall
    result = {'task_runs': len(tasks), 'successful_task_runs': successful,
              'failed_task_runs': len(tasks)-successful,
              'critical_failures': sum(t['critical_failure'] for t in tasks.values()),
              'total_wall_seconds_including_failures': wall,
              'successful_task_runs_per_hour': successful*3600/elapsed if elapsed else None,
              'hourly_metric_seconds': elapsed}
    power = receipt.get('power', {})
    e = energy(power.get('samples'), power.get('scope'))
    result['energy'] = e
    if e:
        # Samples must cover the complete measured workload interval, including failures.
        duration = receipt.get('campaign_wall_seconds')
        covered = (finite(duration, 0.000001) and duration >= wall and
                   power['samples'][0]['seconds'] == 0 and
                   abs(e['sample_seconds']-duration) <= 0.001)
        result['energy_coverage_complete'] = covered
        result['successful_task_runs_per_kwh'] = successful/e['kwh'] if covered and e['kwh'] else None
        rate = receipt.get('electricity_usd_per_kwh')
        result['electricity_usd_per_successful_task_run'] = (
            e['kwh']*rate/successful if covered and finite(rate) and successful else None)
        result['cost_scope'] = e['scope']
    else:
        result['successful_task_runs_per_kwh'] = None
        result['electricity_usd_per_successful_task_run'] = None
    result['cloud_cost_avoided_usd'] = receipt.get('cloud_cost_avoided_usd')
    result['cloud_cost_basis'] = receipt.get('cloud_cost_basis', 'UNAVAILABLE')
    result['ssd_host_bytes_written'] = receipt.get('ssd_host_bytes_written')
    result['ssd_nand_bytes_written'] = receipt.get('ssd_nand_bytes_written')
    host, nand = result['ssd_host_bytes_written'], result['ssd_nand_bytes_written']
    result['ssd_write_amplification'] = nand/host if finite(host, 1) and finite(nand) else None
    # No throughput is derived from visible tokens when reasoning tokens are unavailable.
    for field in ('reasoning_tokens_per_second', 'visible_tokens_per_second', 'prefill_tokens_per_second'):
        result[field] = receipt.get(field)
    return result


def compare(reference, candidate):
    gates = {'build': build_gate(candidate), 'tensor_equivalence': conversion_gate(candidate),
             'expert_execution': experts_gate(candidate)}
    a, b = checkpoint(reference), checkpoint(candidate)
    gates['checkpoint_identity'] = gate(a == b, missing=a is None or b is None)
    rt, ct = task_map(reference), task_map(candidate)
    matched = (set(rt) == set(ct) and bool(rt) and
               HEX64.fullmatch(reference.get('suite_sha256', '')) is not None and
               reference.get('suite_sha256') == candidate.get('suite_sha256'))
    gates['matched_workloads'] = gate(matched, missing=not rt or not ct)
    rm, cm = metrics(reference, rt), metrics(candidate, ct)
    gates['functional_accuracy'] = gate(matched and cm['successful_task_runs'] >= rm['successful_task_runs'],
                                       missing=not rt or not ct)
    gates['critical_failures'] = gate(cm['critical_failures'] == 0, missing=not ct)
    life = candidate.get('lifecycle', {})
    gates['lifecycle_and_rollback'] = gate(all(life.get(k) is True for k in LIFECYCLE),
                                         missing=any(k not in life for k in LIFECYCLE))
    fidelity = candidate.get('fidelity')
    if fidelity:
        kld, agreement = fidelity.get('kld'), fidelity.get('token_agreement')
        # A candidate cannot relax its own acceptance thresholds.
        limits = reference.get('limits', {'max_kld': 0, 'min_token_agreement': 1})
        gates['distribution_fidelity'] = gate(
            finite(kld) and finite(agreement) and agreement <= 1 and
            finite(limits.get('max_kld')) and finite(limits.get('min_token_agreement')) and
            limits['min_token_agreement'] <= 1 and
            kld <= limits['max_kld'] and agreement >= limits['min_token_agreement'])
    else:
        gates['distribution_fidelity'] = gate(False, missing=True)
    status = 'FAIL' if any(g['status'] == 'FAIL' for g in gates.values()) else (
        'NOT_TESTED' if any(g['status'] == 'NOT_TESTED' for g in gates.values()) else 'PASS')
    return {'schema_version': 1, 'status': status, 'gates': gates,
            'reference_metrics': rm, 'candidate_metrics': cm,
            'production_promotion': 'OWNER_APPROVAL_REQUIRED',
            'scope': 'Receipt comparison; does not establish full P00-P11 qualification'}


def discover():
    root = 'https://api.github.com/repos/Niko1221/Strata/'
    def get(path):
        req = urllib.request.Request(root+path, headers={'User-Agent': 'strata-5090fe-qualification',
                                                       'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
        return {'sha256': hashlib.sha256(raw).hexdigest(), 'response': json.loads(raw)}
    return {'repository': 'Niko1221/Strata', 'latest_release': get('releases/latest'),
            'main': get('commits/main'), 'auto_promote': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('discover')
    c = sub.add_parser('compare')
    c.add_argument('reference')
    c.add_argument('candidate')
    c.add_argument('--output')
    args = p.parse_args()
    try:
        result = discover() if args.command == 'discover' else compare(
            json.loads(Path(args.reference).read_text()), json.loads(Path(args.candidate).read_text()))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        result = {'schema_version': 1, 'status': 'FAIL', 'error': str(exc)}
    payload = json.dumps(result, indent=2, allow_nan=False)+'\n'
    if getattr(args, 'output', None):
        Path(args.output).write_text(payload)
    print(payload, end='')
    if result.get('status') in ('FAIL', 'NOT_TESTED'):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
