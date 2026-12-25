#!/usr/bin/env python3
"""README 里的对外数字一律由这里现算,不手写。

为什么:v2.1.0→2.1.1 手改测试数(124→130)时要同时改 4 处,漏一处就是自相矛盾的文档;
入口铁律「凡能从现状算出来的数字都不该手写」。

  uv run --with pytest --with playwright python tools/numbers.py           # 算并写回 README
  uv run --with pytest --with playwright python tools/numbers.py --check   # CI:与 README 不一致即 exit 1

每条规则必须在 README 里**恰好命中一次** —— 命中 0 次说明 README 改了措辞、规则失效,同样报错(不静默跳过)。
"""
from __future__ import annotations

import configparser
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 公开版有中英两份 README,各自一套措辞;每条规则在**各自的文件里**恰好命中一次。
BADGES = [
    (r"badge/version-[\d.]+-", "badge/version-{version}-"),
    (r"tests-\d+%20\(\d+%2B\d+%20real--machine\)", "tests-{total}%20({offline}%2B{real}%20real--machine)"),
    (r"mutations-\d+%20registered", "mutations-{mutations}%20registered"),
]
TARGETS = {
    ROOT / "README.md": BADGES + [
        (r"\*\*\d+ tests\*\* in total \(\d+ offline \+ \d+ real-machine", "**{total} tests** in total ({offline} offline + {real} real-machine"),
        (r"\*\*\d+ passed / 0 skipped\*\*", "**{offline} passed / 0 skipped**"),
        (r"\*\*\d+ skipped / exit 0\*\*", "**{real} skipped / exit 0**"),
        (r"`tests/mutations\.ini` registers \d+ mutations", "`tests/mutations.ini` registers {mutations} mutations"),
        (r"search all \d+ commands", "search all {all_cmds} commands"),
        (r"\*\*\d+ desktop commands\*\*", "**{desktop_cmds} desktop commands**"),
        (r"Command coverage: desktop \d+/\d+ · web \d+/\d+", "Command coverage: desktop {desktop_ok}/{desktop_cmds} · web {web_ok}/{web_cmds}"),
        (r"Desktop CDP control, \*\*\d+ commands\*\*", "Desktop CDP control, **{desktop_cmds} commands**"),
        (r"Web CDP control, \*\*\d+ commands\*\*", "Web CDP control, **{web_cmds} commands**"),
        (r"contract for all \d+ web commands", "contract for all {web_cmds} web commands"),
    ],
    ROOT / "README.zh-CN.md": BADGES + [
        (r"共 \*\*\d+ 项\*\*（\d+ 无真机 \+ \d+ 真机", "共 **{total} 项**（{offline} 无真机 + {real} 真机"),
        (r"\*\*\d+ passed / 0 skipped\*\*", "**{offline} passed / 0 skipped**"),
        (r"\*\*\d+ skipped / exit 0\*\*", "**{real} skipped / exit 0**"),
        (r"`tests/mutations\.ini` \d+ 条变异", "`tests/mutations.ini` {mutations} 条变异"),
        (r"\d+ 条命令可搜索", "{all_cmds} 条命令可搜索"),
        (r"桌面端 \d+ 个命令", "桌面端 {desktop_cmds} 个命令"),
        (r"命令覆盖度:桌面端 \d+/\d+ · 网页 \d+/\d+", "命令覆盖度:桌面端 {desktop_ok}/{desktop_cmds} · 网页 {web_ok}/{web_cmds}"),
        (r"桌面端 CDP 控制，\*\*\d+ 个命令\*\*", "桌面端 CDP 控制，**{desktop_cmds} 个命令**"),
        (r"网页版 CDP 控制，\*\*\d+ 个命令\*\*", "网页版 CDP 控制，**{web_cmds} 个命令**"),
        (r"\d+ 个网页命令逐个契约护栏", "{web_cmds} 个网页命令逐个契约护栏"),
    ],
}


def collected(marker: str | None = None) -> int:
    cmd = [sys.executable, "-m", "pytest", "tests", "--co", "-q", "-p", "no:cacheprovider"]
    if marker:
        cmd += ["-m", marker]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    # pyproject 的 addopts 已带 -q,再加 -q 即 -qq:输出为「文件: 数量」逐行汇总
    per_file = re.findall(r"^tests/\S+\.py: (\d+)$", out.stdout, re.M)
    if out.returncode not in (0, 5) or (not per_file and out.returncode != 5):
        raise SystemExit(f"numbers: 读不到 pytest 收集数(rc={out.returncode}):\n{out.stdout[-400:]}{out.stderr[-400:]}")
    return sum(int(x) for x in per_file)


def compute() -> dict[str, int | str]:
    total = collected()
    real = collected("realmachine")
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(ROOT / "tests" / "mutations.ini", encoding="utf-8")
    sys.path.insert(0, str(ROOT / "tools"))
    import cmd_coverage as cov   # 命令数与覆盖度同源:tools/cmd_coverage.py(AST 现算 + tests/coverage.json)
    sm = cov.summary(cov.load())
    ok = {c: sm[c]["pass"] + sm[c]["moved"] for c in sm}
    version = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
    return {"version": version, "total": total, "real": real, "offline": total - real, "mutations": len(cp.sections()),
            "desktop_cmds": sm["desktop"]["total"], "web_cmds": sm["web"]["total"],
            "all_cmds": sm["desktop"]["total"] + sm["web"]["total"] + len(cov.cli_commands("scripts/quick_api.py")),
            "desktop_ok": ok["desktop"], "web_ok": ok["web"]}


def render(text: str, n: dict[str, int | str], rules: list[tuple[str, str]], name: str = "README") -> str:
    for pat, tpl in rules:
        hits = len(re.findall(pat, text))
        if hits != 1:
            raise SystemExit(f"numbers: 规则 {pat!r} 在 {name} 命中 {hits} 次(应为 1)—— 措辞变了,更新 TARGETS")
        text = re.sub(pat, tpl.format(**n), text)
    return text


def main() -> int:
    n = compute()
    print(f"numbers: {n}")
    stale = []
    for path, rules in TARGETS.items():
        old = path.read_text(encoding="utf-8")
        new = render(old, n, rules, path.name)
        if new == old:
            continue
        if "--check" in sys.argv:
            stale.append(path.name)
        else:
            path.write_text(new, encoding="utf-8")
            print(f"✓ 已写回 {path.name}")
    if stale:
        print(f"🔴 {', '.join(stale)} 数字与现状不一致 —— 跑 tools/numbers.py 写回")
        return 1
    print("✓ README 数字与现状一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
