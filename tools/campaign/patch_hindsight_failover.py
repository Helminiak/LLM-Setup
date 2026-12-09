#!/usr/bin/env python3
"""Apply the Hindsight failover-policy correction to the installed package, reversibly.

The defect (identified by Claude against hindsight-api-slim 1.1.0): `MultiLLMProvider._dispatch` fails over
on any `Exception`. If a cancellation has ALREADY been requested on the task, but the member surfaces an
ordinary exception first - a closed-client APIConnectionError, or a provider timeout racing the cancel -
`_dispatch` starts the next member's call (up to 900 s for retain) under a task nobody is waiting for, and
cools the still-healthy primary on the way out. Cancellation cannot be observed as `CancelledError` in
that race, so `_should_failover` is not at fault and is left alone.

Two edits, nothing else:
  1. capture `task.cancelling()` before the member loop and re-raise if it has increased;
  2. log the exception's class, because "failed on call: ;" with an empty message is not a diagnosis.

Idempotent: running twice changes nothing. Writes a backup plus a JSON receipt with before/after SHA-256 so
a package upgrade is detectable and the change is reversible with `--revert`.

Usage: patch_hindsight_failover.py [--dry-run] [--revert]
"""
import argparse
import hashlib
import json
import pathlib
import sys

TARGET = pathlib.Path(
    "/home/joe/.local/share/hindsight/venv/lib/python3.12/site-packages/hindsight_api/engine/multi_llm.py")
RECEIPT = pathlib.Path("/home/joe/.local/state/hindsight/multi_llm-patch.json")

IMPORT_OLD = "import logging\nimport threading\nimport time\n"
IMPORT_NEW = "import asyncio\nimport logging\nimport threading\nimport time\n"

DISPATCH_OLD = '''    async def _dispatch(self, method_name: str, **kwargs: Any) -> Any:
        last_exc: BaseException | None = None
        order = self._member_order()
        for position, idx in enumerate(order):
            member = self._members[idx]
            try:
                result = await getattr(member, method_name)(**kwargs)
            except BaseException as e:  # noqa: BLE001 - re-raised unless it should fail over
                if not _should_failover(e):
                    raise
'''

DISPATCH_NEW = '''    async def _dispatch(self, method_name: str, **kwargs: Any) -> Any:
        last_exc: BaseException | None = None
        order = self._member_order()
        _task = asyncio.current_task()
        _cancelling_before = _task.cancelling() if _task is not None else 0
        for position, idx in enumerate(order):
            member = self._members[idx]
            try:
                result = await getattr(member, method_name)(**kwargs)
            except BaseException as e:  # noqa: BLE001 - re-raised unless it should fail over
                if _task is not None and _task.cancelling() > _cancelling_before:
                    # A cancellation was already requested and the member surfaced an ordinary
                    # exception first (closed client, or a deadline racing the cancel). Failing over
                    # here would run up to a full fallback call for a caller that is gone, and cool a
                    # primary that never failed. Raise CancelledError, not the incidental exception:
                    # the task the caller cancelled must settle as cancelled, not as a provider error
                    # it will never read.
                    raise asyncio.CancelledError() from e
                if not _should_failover(e):
                    raise
'''

LOG_OLD = '''                    method_name,
                    e,
'''
LOG_NEW = '''                    method_name,
                    f"{type(e).__name__}: {e}",
'''


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()

    if not TARGET.exists():
        print(f"target missing: {TARGET}", file=sys.stderr)
        return 2
    text = TARGET.read_text()
    before = sha(TARGET)

    if a.revert:
        if not RECEIPT.exists():
            print("no receipt: nothing to revert", file=sys.stderr)
            return 2
        rec = json.loads(RECEIPT.read_text())
        if sha(TARGET) != rec["after_sha256"]:
            print("refusing to revert: file changed since the patch was applied", file=sys.stderr)
            return 3
        TARGET.write_text(text.replace(IMPORT_NEW, IMPORT_OLD).replace(DISPATCH_NEW, DISPATCH_OLD)
                          .replace(LOG_NEW, LOG_OLD))
        print(f"reverted; sha {sha(TARGET)}")
        return 0

    if DISPATCH_NEW in text:
        print(f"already patched (sha {before[:16]}); nothing to do")
        return 0
    for name, frag in (("import", IMPORT_OLD), ("_dispatch", DISPATCH_OLD), ("log line", LOG_OLD)):
        if frag not in text:
            print(f"anchor not found for {name}; package version differs - refusing to guess",
                  file=sys.stderr)
            return 3

    patched = text.replace(IMPORT_OLD, IMPORT_NEW).replace(DISPATCH_OLD, DISPATCH_NEW).replace(
        LOG_OLD, LOG_NEW)
    if a.dry_run:
        print("dry run: all three anchors found, patch would apply cleanly")
        return 0

    TARGET.with_suffix(".py.orig").write_text(text)
    TARGET.write_text(patched)
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps({
        "target": str(TARGET), "package": "hindsight-api-slim 1.1.0",
        "before_sha256": before, "after_sha256": sha(TARGET),
        "applied_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(timespec="seconds"),
        "reason": "cancel-races-exception started a fallback call under a cancelled task",
        "revert": "patch_hindsight_failover.py --revert",
    }, indent=1))
    print(f"patched {before[:12]} -> {sha(TARGET)[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
