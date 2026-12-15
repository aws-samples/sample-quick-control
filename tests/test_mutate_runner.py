"""tools/mutate.py 自身的判据 —— 变异执行器若会假绿,19 条变异的「全部变红」就毫无意义。"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import mutate  # noqa: E402

CMD = f"{sys.executable} -m pytest -q -p no:cacheprovider"


def _project(tmp_path: Path, find: str, replace: str, expect: str = "test_m.py::test_add") -> Path:
    (tmp_path / "m.py").write_text("def add(a, b):\n    return a + b\n")
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_m.py").write_text(textwrap.dedent("""
        import sys, os
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import m
        def test_add():
            assert m.add(2, 3) == 5
    """))
    ini = t / "mutations.ini"
    ini.write_text(f"[M1 x]\nfile = ../m.py\nfind = {find}\nreplace = {replace}\nexpect = {expect}\n")
    return ini


def _run(ini: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "tools" / "mutate.py"), str(ini), "--cmd", CMD],
                          cwd=ini.parent.parent, capture_output=True, text=True, timeout=120)


def test_real_mutation_is_killed_and_source_restored(tmp_path):
    ini = _project(tmp_path, "return a + b", "return a - b")
    before = (tmp_path / "m.py").read_bytes()
    r = _run(ini)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "1/1 mutations killed" in r.stdout
    assert (tmp_path / "m.py").read_bytes() == before


def test_noop_mutation_survives(tmp_path):
    """替换后行为不变 ⇒ 测试仍绿 ⇒ 必须报 SURVIVED、退 1(否则执行器自己就是假绿)。"""
    r = _run(_project(tmp_path, "return a + b", "return b + a"))
    assert r.returncode == 1 and "SURVIVED" in r.stdout


def test_mutation_that_does_not_land_fails(tmp_path):
    r = _run(_project(tmp_path, "return a * b", "return 0"))
    assert r.returncode == 1 and "did not land" in r.stdout


def test_expect_that_does_not_collect_is_refused(tmp_path):
    """expect 写错名 ⇒ pytest 非零 ⇒ 若不先 collect 会被当成「变红」。"""
    r = _run(_project(tmp_path, "return a + b", "return a - b", expect="test_m.py::test_nope"))
    assert r.returncode == 2 and "does not collect" in r.stderr


def test_shard_partitions_without_overlap():
    items = list(range(7))
    parts = [mutate.shard(items, {"CI_NODE_INDEX": str(i), "CI_NODE_TOTAL": "3"}) for i in (1, 2, 3)]
    assert sorted(x for p in parts for x in p) == items
    assert mutate.shard(items, {}) == items  # 非分片 job 照跑全部


def test_registry_loads():
    names = [n for n, _ in mutate.load(ROOT / "tests" / "mutations.ini")]
    assert len(names) == len(set(n.split()[0] for n in names)) >= 19
    assert os.path.isfile(ROOT / "tests" / "mutations.ini")


def test_timeout_is_not_counted_as_red(tmp_path):
    """变异让测试卡死 ⇒ 超时 ⇒ 只能算「没证明」(退 1),不能当成变红。"""
    ini = _project(tmp_path, "return a + b", "import time; time.sleep(30)")
    env = {**os.environ, "MUTATE_TIMEOUT_S": "4"}
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "mutate.py"), str(ini), "--cmd", CMD],
                       cwd=tmp_path, capture_output=True, text=True, timeout=120, env=env)
    assert r.returncode == 1 and "timed out" in r.stdout, r.stdout + r.stderr
