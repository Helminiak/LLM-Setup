#!/usr/bin/env python3
"""Read-only audit using the pinned upstream converter; never creates a pack."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--checkpoint', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--output', required=True)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(a.source)/'terminal/tools'))
    import iq_pack
    model = iq_pack.Model(Path(a.checkpoint))
    layout = iq_pack.expert_layout(model, Path(a.checkpoint))
    rejected, converted = [], []
    for name, (g, t, mm, shard) in model.where.items():
        form = iq_pack.form_of(name)
        if not form or form == t.type_name:
            continue
        if name == 'blk.1.ple_key.weight' and t.type_name in iq_pack.NATIVE_PLE_KEY:
            continue
        raw = iq_pack.tensor_bytes(mm, g, t)
        rec = dict(name=name, source_type=t.type_name, required_type=form,
                   source_sha256=hashlib.sha256(raw).hexdigest(), shard=shard.name)
        try:
            result = iq_pack.convert(name,t.type_name,raw,False)
            if isinstance(result,str):
                rejected.append(dict(rec,error=result))
            elif result[3] is not None:
                converted.append(dict(rec,**result[3]))
        except Exception as e:
            rejected.append(dict(rec,error=str(e)))
    meta = model.files[0].metadata
    if callable(meta):
        meta = meta()
    unsafe = [x for x in converted if not x.get('exact') or x.get('max_abs_err') != 0]
    report = dict(schema_version=1, checkpoint=a.checkpoint,
        converter_sha256=hashlib.sha256(Path(iq_pack.__file__).read_bytes()).hexdigest(),
        pack_created=False, tensors_checked=len(model.where), strict_rejections=rejected,
        conversions=converted, lossy_conversions=unsafe,
        expert_layout_error=layout if isinstance(layout,str) else None,
        geometry={k:v for k,v in meta.items() if any(x in k for x in ['architecture','block_count','nextn','expert','indexer.top_k'])},
        conversion_gate='FAIL' if rejected or unsafe or isinstance(layout,str) else 'PASS',
        inference_qualification='NOT_TESTED')
    Path(a.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['conversion_gate','geometry','expert_layout_error']}))


if __name__ == '__main__':
    main()
