"""公开仓卫生:CI 的两份词表在本地 `make check` 里也跑一遍(工作树),不等推上去才红。

词表本身(.github/internal-terms*.txt、.gitleaks.toml)按约定把每个词遮掉一个字符,
所以这三个文件不在扫描范围内;其余任何文件都不该出现词表命中,也不该出现那种遮字写法 ——
遮了一个字符的词,人照样读得出来。
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERM_FILES = (".github/internal-terms.txt", ".github/internal-terms-head-only.txt")
EXEMPT = TERM_FILES + (".gitleaks.toml", "uv.lock")
# 字母 + 方括号里单个字符 + 字母:词表里的遮字写法。代码里的下标(a[0]、rows[i])后面不会紧跟字母
MASKED = re.compile(r"[A-Za-z]\[[A-Za-z0-9]\][A-Za-z]")


def _patterns() -> list[re.Pattern]:
    out = []
    for rel in TERM_FILES:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if line:
                    out.append(re.compile(line, re.I))
    return out


SKIP_DIRS = {".git", ".venv", "__pycache__", ".ruff_cache", ".pytest_cache", ".omc", "node_modules", "build", "dist"}


def _tracked_text():
    """仓库里的文本文件。直接遍历目录,不调 git:下载 zip 的人没有 .git,有些 CI 镜像里也没有 git。"""
    for d, dirs, fs in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
            if rel in EXEMPT:
                continue
            try:
                with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                    yield rel, fh.read()
            except UnicodeDecodeError:
                continue   # 二进制文件不扫


def test_scan_covers_the_repo():
    # 列不出文件 = 下面两条扫描空转假绿
    seen = {rel for rel, _ in _tracked_text()}
    assert {"SKILL.md", "README.md", "scripts/quick_ctl.py", "tests/test_public_hygiene.py"} <= seen
    assert not (set(EXEMPT) & seen)


def test_denylists_load():
    assert len(_patterns()) >= 10, "词表被清空会让扫描假绿"


def test_working_tree_has_no_denylisted_terms():
    pats = _patterns()
    hits = [f"{rel}:{i}" for rel, text in _tracked_text() for i, line in enumerate(text.split("\n"), 1)
            if any(p.search(line) for p in pats)]
    assert not hits, f"工作树命中词表:{hits[:10]}"


def test_no_masked_terms_outside_denylist_files():
    hits = [f"{rel}:{i}" for rel, text in _tracked_text() for i, line in enumerate(text.split("\n"), 1) if MASKED.search(line)]
    assert not hits, f"词表文件之外出现遮字写法:{hits[:10]}"
