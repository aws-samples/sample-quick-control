"""Minimal mutation-test runner for tests/mutations.ini — proves the judges are alive.

Each section applies one source mutation (the code reverting to a bug that was
actually seen on a real machine), runs only the `expect` test(s), and requires
them to FAIL. Then the file is restored byte-for-byte.

Usage (repo root):
  uv run python tools/mutate.py tests/mutations.ini --cmd "uv run --with pytest --with playwright python -m pytest -q -p no:cacheprovider"
  ... --only M12            # one mutation
  CI_NODE_INDEX=1 CI_NODE_TOTAL=2 ...   # shard (1-based), e.g. a CI matrix

Exit codes: 0 every mutation turned the expected test red · 1 at least one
survived / did not land / had an invalid expect · 2 usage or baseline error.

Four ways a mutation run goes falsely green, each guarded below:
  1. `find` no longer matches (source renamed) → the mutation never landed.
  2. `expect` names a test that does not exist → pytest exits non-zero, which
     would look like "red". So we first require `--collect-only` to succeed.
  3. The baseline is already red → every mutation "fails". Baseline must pass.
  4. The source is not restored after a crash → restore in `finally` and on
     SIGINT/SIGTERM, then verify the restored hash.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import os
import shlex
import signal
import subprocess
import sys
from pathlib import Path

TIMEOUT_S = float(os.environ.get("MUTATE_TIMEOUT_S", "300"))  # per run; a hang = "not proven", never red


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load(ini: Path) -> list[tuple[str, dict[str, str]]]:
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str  # keys are case-sensitive
    cp.read(ini, encoding="utf-8")
    out = []
    for name in cp.sections():
        sec = dict(cp[name])
        missing = [k for k in ("file", "find", "replace", "expect") if not sec.get(k)]
        if missing:
            raise SystemExit(f"mutate: [{name}] missing {missing}")
        out.append((name, sec))
    return out


def shard(items: list, env=os.environ) -> list:
    idx, tot = env.get("CI_NODE_INDEX"), env.get("CI_NODE_TOTAL", "1")
    if idx is None:
        return items
    i, t = int(idx), int(tot)
    if not 1 <= i <= t:
        raise SystemExit(f"mutate: CI_NODE_INDEX={idx} / CI_NODE_TOTAL={tot} out of range")
    return items[i - 1 :: t]


def run(cmd: str, extra: list[str], cwd: Path) -> int:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        return subprocess.run(shlex.split(cmd) + extra, cwd=cwd, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        return -1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ini", type=Path)
    ap.add_argument("--cmd", required=True, help="test command; expect node ids are appended")
    ap.add_argument("--only", help="run only sections whose name starts with this id, e.g. M12")
    a = ap.parse_args(argv)

    base = a.ini.resolve().parent          # file paths are relative to the ini's directory
    root = Path.cwd()
    items = load(a.ini)
    if a.only:
        items = [x for x in items if x[0].split()[0] == a.only]
        if not items:
            print(f"mutate: no section {a.only!r}", file=sys.stderr)
            return 2
    items = shard(items)

    expects = sorted({e for _, s in items for e in shlex.split(s["expect"])})
    tests = [str(Path(os.path.relpath(base, root)) / e) for e in expects]
    if run(a.cmd, ["--collect-only", *tests], root) != 0:
        print("mutate: an expect does not collect (typo or renamed test) — refusing to run", file=sys.stderr)
        return 2
    if run(a.cmd, tests, root) != 0:
        print("mutate: baseline is red — every mutation would look 'killed'; fix the tests first", file=sys.stderr)
        return 2

    inflight: dict[Path, bytes] = {}

    def restore() -> None:
        for p, b in inflight.items():
            p.write_bytes(b)
        inflight.clear()

    def on_signal(signum, _frame):
        restore()
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)

    bad = 0
    for name, s in items:
        path = (base / s["file"]).resolve()
        orig = path.read_bytes()
        text = orig.decode("utf-8")
        if s["find"] not in text:
            print(f"✗ {name}: find does not match — mutation did not land")
            bad += 1
            continue
        node = [str(Path(os.path.relpath(base, root)) / e) for e in shlex.split(s["expect"])]
        inflight[path] = orig
        try:
            path.write_text(text.replace(s["find"], s["replace"], 1), encoding="utf-8")
            rc = run(a.cmd, node, root)
        finally:
            restore()
        if _sha(path.read_bytes()) != _sha(orig):
            print(f"✗ {name}: source not restored — stop", file=sys.stderr)
            return 2
        if rc > 0:
            print(f"✓ {name}: red")
        else:
            print(f"✗ {name}: {'timed out' if rc < 0 else 'SURVIVED (test stayed green)'}")
            bad += 1
    print(f"{len(items) - bad}/{len(items)} mutations killed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
