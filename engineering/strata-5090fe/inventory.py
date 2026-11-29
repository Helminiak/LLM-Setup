#!/usr/bin/env python3
"""Read-only host/checkpoint reconciliation. Does not load models or change services."""
import argparse
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time


def command(argv):
    start = time.monotonic()
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=60)
        return dict(argv=argv, rc=p.returncode, stdout=p.stdout, stderr=p.stderr,
                    elapsed_seconds=time.monotonic()-start)
    except (OSError, subprocess.TimeoutExpired) as e:
        return dict(argv=argv, error=str(e), elapsed_seconds=time.monotonic()-start)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', required=True)
    ap.add_argument('--hash-checkpoint', action='store_true')
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    import yaml
    config = Path.home()/'.config/llama-swap/config.yaml'
    cfg = yaml.safe_load(config.read_text())
    model = cfg['models']['ready-gsq-coder']
    import shlex
    argv = shlex.split(model['cmd'])
    path = Path(argv[argv.index('-m')+1])
    shards = sorted(path.parent.glob(path.name.replace('00001-of-00002', '*-of-00002')))
    sys.path.insert(0, '/home/joe/src/llama-gyro/gguf-py')
    from gguf import GGUFReader
    tensors, metadata, files = [], {}, []
    for shard in shards:
        reader = GGUFReader(str(shard), 'r')
        if not metadata:
            for k, field in reader.fields.items():
                if k.startswith('tokenizer.') and len(field.types) > 1:
                    values = field.contents()
                    metadata[k] = {'count': len(field.data), 'type': [str(t) for t in field.types],
                                   'sha256': hashlib.sha256(json.dumps(values,ensure_ascii=False).encode()).hexdigest()}
                else:
                    value = field.contents()
                    metadata[k] = value.tolist() if hasattr(value, 'tolist') else value
        for t in reader.tensors:
            tensors.append(dict(name=t.name, shape=[int(x) for x in t.shape],
                                elements=math.prod(int(x) for x in t.shape),
                                type=t.tensor_type.name, bytes=int(t.n_bytes), shard=shard.name))
        rec = dict(name=shard.name, bytes=shard.stat().st_size, tensor_count=len(reader.tensors))
        if args.hash_checkpoint:
            start = time.monotonic()
            h = hashlib.sha256()
            with shard.open('rb') as f:
                for block in iter(lambda: f.read(16*1024*1024), b''):
                    h.update(block)
            rec.update(sha256=h.hexdigest(), hash_seconds=time.monotonic()-start)
        files.append(rec)
        del reader
    commands = [
        ['uname','-a'], ['lscpu'], ['free','-b'], ['df','-B1',str(path.parent),'/home/joe'],
        ['lsblk','-J','-b','-o','NAME,SIZE,MODEL,TRAN,TYPE,MOUNTPOINTS'],
        ['lspci','-Dnn'], ['nvidia-smi','topo','-m'], ['nvidia-smi','-q'],
        ['/usr/local/cuda/bin/nvcc','--version'], ['gcc','--version'], ['cmake','--version'],
        ['systemctl','show','dr100-model.service','-p','ActiveState','-p','MainPID'],
        ['systemctl','--user','show','llama-swap.service','-p','ExecStart'],
        ['curl','-fsS','--max-time','5','http://127.0.0.1:8080/v1/models'],
    ]
    report = dict(schema_version=1, timestamp_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        files=files, total_bytes=sum(f['bytes'] for f in files), metadata=metadata,
        tensor_count=len(tensors), stored_parameter_elements=sum(t['elements'] for t in tensors),
        quantization_counts=dict(collections.Counter(t['type'] for t in tensors)),
        expert_tensors=[t['name'] for t in tensors if 'exps' in t['name']],
        model_profile=model, config_sha256=hashlib.sha256(config.read_bytes()).hexdigest(),
        measurements=[command(c) for c in commands])
    (out/'inventory.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
    (out/'tensors.json').write_text(json.dumps(tensors,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['total_bytes','tensor_count','stored_parameter_elements','quantization_counts']}))


if __name__ == '__main__':
    main()
