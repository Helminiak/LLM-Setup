#!/usr/bin/env python3
"""Pinned, isolated upstream installation. Never starts a model server."""
import hashlib
import fcntl
import json
from pathlib import Path
import subprocess
import tarfile
import time
import urllib.request

ROOT = Path('/home/joe/engines/strata-5090fe')
SOURCE = Path('/home/joe/strata-source-review-20261129/source')
SHA = '8db8753d55850a1e36cf61db19faf8f08fa90f30'
URL = 'https://github.com/Niko1221/Strata/releases/download/v0.2.22/strata-engine-0.1.69-linux-x86_64-cuda-cuda13.tar.gz'
DIGEST = '85e2cb1f1624269eeb42c21b2693400ee898625bccb5be994ff101d3474f083f'


def run(argv, log):
    start = time.monotonic()
    with log.open('w') as f:
        p = subprocess.run(argv, stdout=f, stderr=subprocess.STDOUT)
    rec = dict(argv=argv, rc=p.returncode, elapsed_seconds=time.monotonic()-start,
               log=str(log), log_sha256=hashlib.sha256(log.read_bytes()).hexdigest())
    with (ROOT/'events.jsonl').open('a') as f:
        f.write(json.dumps(rec)+'\n')
    if p.returncode:
        raise RuntimeError(f'command failed rc={p.returncode}: {log}')


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    lock = (ROOT/'install.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit('Another isolated installation is active; do not start a competing build')
    archive = ROOT/'strata-engine-0.1.69-linux-x86_64-cuda-cuda13.tar.gz'
    if not archive.exists():
        part = archive.with_suffix('.part')
        with urllib.request.urlopen(URL, timeout=120) as src, part.open('wb') as dst:
            while block := src.read(8*1024*1024):
                dst.write(block)
        part.rename(archive)
    h = hashlib.sha256()
    with archive.open('rb') as f:
        for b in iter(lambda: f.read(8*1024*1024), b''):
            h.update(b)
    assert h.hexdigest() == DIGEST, 'published checksum mismatch'
    release = ROOT/'published-0.1.69-a5bfe0369bfb'
    release.mkdir(exist_ok=True)
    with tarfile.open(archive) as tf:
        # Reject path escapes, symlinks and other non-file payloads.
        for m in tf.getmembers():
            assert not Path(m.name).is_absolute() and '..' not in Path(m.name).parts
            assert m.isfile() or m.isdir(), f'unsupported member {m.name}'
        tf.extractall(release, filter='data')
    actual = subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()
    assert actual == SHA
    assert not subprocess.check_output(['git','-C',str(SOURCE),'status','--porcelain',
                                       '--untracked-files=no'],text=True).strip(), 'tracked source is dirty'
    build = ROOT/f'development-{SHA[:12]}'
    run(['cmake','-S',str(SOURCE/'engine'),'-B',str(build),'-DCMAKE_BUILD_TYPE=Release',
         '-DSTRATA_ENABLE_CUDA=ON','-DCMAKE_CUDA_ARCHITECTURES=120',
         '-DCMAKE_CUDA_COMPILER=/usr/local/cuda/bin/nvcc'], ROOT/'configure.log')
    run(['cmake','--build',str(build),'--target','strata','-j4'], ROOT/'build.log')
    binaries = []
    for folder in [release,build]:
        for binary in folder.rglob('strata'):
            if binary.is_file():
                run([str(binary),'--version'],ROOT/(folder.name+'-version.log'))
                run([str(binary),'--help'],ROOT/(folder.name+'-help.log'))
                binaries.append(dict(path=str(binary),sha256=hashlib.sha256(binary.read_bytes()).hexdigest()))
    (ROOT/'manifest.json').write_text(json.dumps(dict(source_sha=SHA, source_clean=True,
        release_source_sha='a5bfe0369bfb9471fc72a7124910db93e40fd960',
        cuda_architectures=['120'], release_url=URL,
        release_archive_sha256=DIGEST, binaries=binaries, production_changed=False),indent=2)+'\n')
    print(json.dumps(dict(installed=binaries, production_changed=False)))


if __name__ == '__main__':
    main()
