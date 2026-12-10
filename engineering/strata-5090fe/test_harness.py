import copy
import unittest
import harness as H


def receipt():
    d = {'checkpoint': [{'name': 'model.gguf', 'sha256': 'a'*64}],
         'build': {'source_sha': 'b'*40, 'binary_sha256': 'c'*64,
                   'cuda_architectures': ['120'], 'build_commands': ['cmake --build pinned']},
         'tensor_count': 1, 'suite_sha256': 'd'*64,
         'tasks': [{'task_id': '01', 'attempt_index': 1, 'seed': 42, 'context_tokens': 8192,
                    'cache_mode': 'cold', 'prompt_sha256': 'e'*64, 'sampler_sha256': 'f'*64,
                    'output_sha256': '1'*64, 'oracle_id': 'p7-v1', 'oracle_accepted': True,
                    'critical_failure': False, 'wall_seconds': 3600}],
         'experts': {'complete_trace': True, 'expected_events': 1,
                     'events': [{'request_id': 'r1', 'token': 0, 'layer': 0,
                                 'selected': [4, 7], 'executed': [7, 4]}]},
         'lifecycle': dict.fromkeys(H.LIFECYCLE, True),
         'fidelity': {'kld': 0, 'token_agreement': 1},
         'power': {'scope': 'gpu_only', 'samples': [{'seconds': 0, 'watts': 100},
                                                  {'seconds': 3600, 'watts': 100}]},
         'campaign_wall_seconds': 3600, 'electricity_usd_per_kwh': 0.2}
    d['conversion'] = {'mode': 'direct', 'loaded_checkpoint': copy.deepcopy(d['checkpoint'])}
    return d


class Gates(unittest.TestCase):
    def test_complete_receipts(self):
        self.assertEqual(H.compare(receipt(), receipt())['status'], 'PASS')

    def test_empty_is_not_qualified(self):
        self.assertEqual(H.compare({}, {})['status'], 'NOT_TESTED')

    def test_checkpoint_substitution(self):
        a, b = receipt(), receipt()
        b['checkpoint'][0]['sha256'] = '0'*64
        self.assertEqual(H.compare(a, b)['gates']['checkpoint_identity']['status'], 'FAIL')

    def test_missing_and_replaced_experts(self):
        for executed in ([4], [4, 6], [4, 7, 7]):
            b = receipt(); b['experts']['events'][0]['executed'] = executed
            self.assertEqual(H.compare(receipt(), b)['gates']['expert_execution']['status'], 'FAIL')

    def test_partial_trace(self):
        b = receipt(); b['experts']['expected_events'] = 2
        self.assertEqual(H.compare(receipt(), b)['gates']['expert_execution']['status'], 'FAIL')

    def test_missing_expert_instrumentation(self):
        b = receipt(); del b['experts']
        self.assertEqual(H.compare(receipt(), b)['status'], 'NOT_TESTED')

    def test_lossless_and_lossy_pack(self):
        b = receipt()
        b['conversion'] = {'mode': 'lossless_pack', 'tensors': [{'name': 'router',
            'source_values_sha256': '9'*64, 'packed_values_sha256': '9'*64,
            'source_dtype': 'F32', 'packed_dtype': 'F32'}]}
        self.assertEqual(H.conversion_gate(b)['status'], 'PASS')
        b['conversion']['tensors'][0]['packed_dtype'] = 'BF16'
        self.assertEqual(H.conversion_gate(b)['status'], 'FAIL')
        b['conversion']['tensors'][0]['packed_dtype'] = 'F32'
        b['conversion']['tensors'][0]['packed_values_sha256'] = '8'*64
        self.assertEqual(H.conversion_gate(b)['status'], 'FAIL')

    def test_workload_mismatch(self):
        for key, value in [('seed', 43), ('context_tokens', 32768), ('cache_mode', 'warm'),
                           ('prompt_sha256', '0'*64), ('sampler_sha256', '0'*64)]:
            b = receipt(); b['tasks'][0][key] = value
            self.assertEqual(H.compare(receipt(), b)['gates']['matched_workloads']['status'], 'FAIL')

    def test_duplicate_tasks_and_nan(self):
        b = receipt(); b['tasks'].append(copy.deepcopy(b['tasks'][0]))
        with self.assertRaises(ValueError): H.compare(receipt(), b)
        b = receipt(); b['tasks'][0]['wall_seconds'] = float('nan')
        with self.assertRaises(ValueError): H.compare(receipt(), b)

    def test_failures_count_in_roi(self):
        b = receipt(); t = copy.deepcopy(b['tasks'][0]); t.update(task_id='02', oracle_accepted=False)
        b['tasks'].append(t); b['power']['samples'][-1]['seconds'] = 7200
        b['campaign_wall_seconds'] = 7200
        m = H.metrics(b, H.task_map(b))
        self.assertEqual(m['successful_task_runs_per_hour'], 0.5)
        self.assertAlmostEqual(m['energy']['kwh'], 0.2)
        self.assertAlmostEqual(m['electricity_usd_per_successful_task_run'], 0.04)
        self.assertEqual(m['cost_scope'], 'gpu_only')

    def test_incomplete_power_coverage(self):
        b = receipt(); b['power']['samples'][-1]['seconds'] = 10
        m = H.metrics(b, H.task_map(b))
        self.assertFalse(m['energy_coverage_complete'])
        self.assertIsNone(m['electricity_usd_per_successful_task_run'])

    def test_power_scope_and_monotonicity(self):
        with self.assertRaises(ValueError): H.energy([{'seconds': 0, 'watts': 1}]*2, 'gpu_only')
        with self.assertRaises(ValueError): H.energy(receipt()['power']['samples'], 'wall')

    def test_critical_failure_and_rollback(self):
        b = receipt(); b['tasks'][0]['critical_failure'] = True
        self.assertEqual(H.compare(receipt(), b)['status'], 'FAIL')
        b = receipt(); b['lifecycle']['rollback'] = False
        self.assertEqual(H.compare(receipt(), b)['status'], 'FAIL')
        del b['lifecycle']['rollback']
        self.assertEqual(H.compare(receipt(), b)['status'], 'NOT_TESTED')

    def test_fidelity_regression(self):
        b = receipt(); b['fidelity']['kld'] = 0.001
        self.assertEqual(H.compare(receipt(), b)['gates']['distribution_fidelity']['status'], 'FAIL')

    def test_candidate_cannot_relax_fidelity_threshold(self):
        b = receipt(); b['fidelity']['kld'] = 1
        b['limits'] = {'max_kld': 2, 'min_token_agreement': 0}
        self.assertEqual(H.compare(receipt(), b)['gates']['distribution_fidelity']['status'], 'FAIL')

    def test_published_multiarch_with_sm120_is_supported(self):
        b = receipt(); b['build']['cuda_architectures'] = ['75', '86', '89', '120']
        self.assertEqual(H.compare(receipt(), b)['gates']['build']['status'], 'PASS')

    def test_hourly_roi_includes_campaign_overhead(self):
        b = receipt(); b['campaign_wall_seconds'] = 7200
        m = H.compare(receipt(), b)['candidate_metrics']
        self.assertEqual(m['successful_task_runs_per_hour'], 0.5)


if __name__ == '__main__':
    unittest.main()
