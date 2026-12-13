"""Run the supplied validator unchanged when this packet lacks shared support files."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    task = Path(__file__).resolve().parent
    packet = task.parents[1]
    support = Path('/home/joe/LLM-Setup/tools/campaign/ofeb100')
    shared = ('protocol.py', 'ofeb_harness.py', 'ofeb_child.py')
    with tempfile.TemporaryDirectory(prefix='q05-validation-') as temporary:
        root = Path(temporary)
        shutil.copyfile(packet / 'validate_assignment.py', root / 'validate_assignment.py')
        for name in shared:
            shutil.copyfile(support / name, root / name)
            assert (support / name).read_bytes() == (root / name).read_bytes()
        (root / 'tasks').mkdir()
        (root / 'tasks/q05').symlink_to(task, target_is_directory=True)
        assert (packet / 'validate_assignment.py').read_bytes() == (root / 'validate_assignment.py').read_bytes()
        print('Unchanged validator SHA256:', hashlib.sha256((root / 'validate_assignment.py').read_bytes()).hexdigest(), flush=True)
        print('Command: python3 validate_assignment.py q05; temporary support tree:', root, flush=True)
        return subprocess.run([sys.executable, '-B', 'validate_assignment.py', 'q05'], cwd=root).returncode


if __name__ == '__main__':
    raise SystemExit(main())
