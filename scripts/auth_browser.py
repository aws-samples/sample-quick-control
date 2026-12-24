#!/usr/bin/env python3
"""auth_browser.py — 把授权链接准确地开到「有登录态的那个 Chrome」里。

用法:
  uv run python auth_browser.py show          # 会用哪个 Chrome 配置
  uv run python auth_browser.py open <https 链接>

为什么要它:Quick 登录连接器时只调用系统的默认打开方式。本机同时开着多个 Chrome 实例(自动化用的临时窗口)时,
系统按 app 而不是按配置分发,链接会落到没有登录态的窗口,授权走不下去(真机 2026-12-24:同时有 9 个实例)。
直接运行 Chrome 主程序则由 user-data-dir 决定归属:该目录已有实例在跑,就在那个实例里开一个标签;没在跑就启动它。

默认 = 你日常用的 Chrome(默认目录 + 最近使用的配置)。改用别的:
  QUICK_AUTH_USER_DATA_DIR  Chrome 数据目录(例如自动化专用的 ~/.chrome-cdp-profile)
  QUICK_AUTH_PROFILE        配置目录名(Default / Profile 1 …)
只读 Local State 里的配置清单;不读 cookie、不读密码。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEFAULT_DIR = Path.home() / "Library/Application Support/Google/Chrome"


def pick_profile(local_state: dict, wanted: str | None) -> str:
    """选配置目录名(纯函数,有单测)。指定了却不存在 ⇒ 报错列出可选项,不悄悄换一个(换错 = 用错账号授权)。"""
    prof = local_state.get("profile") or {}
    known = list(prof.get("info_cache") or {})
    if wanted:
        if wanted not in known:
            raise ValueError(f"没有名为 {wanted!r} 的 Chrome 配置;可选:{' | '.join(known) or '(无)'}")
        return wanted
    last = prof.get("last_used")
    if last in known:
        return last
    if len(known) == 1:
        return known[0]
    raise ValueError(f"认不出该用哪个 Chrome 配置,请设 QUICK_AUTH_PROFILE;可选:{' | '.join(known) or '(无)'}")


def safe_url(url: str) -> str:
    """只放行 https 且有主机名的链接:链接来自应用返回值,会作为参数交给 Chrome(以 - 开头会变成启动参数)。"""
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname:
        raise ValueError(f"授权链接不是 https:{url[:40]!r}")
    return url


def target() -> tuple[Path, str]:
    d = Path(os.environ.get("QUICK_AUTH_USER_DATA_DIR") or DEFAULT_DIR).expanduser()
    state = d / "Local State"
    if not state.is_file():
        raise ValueError(f"{d} 不是 Chrome 数据目录(没有 Local State)")
    return d, pick_profile(json.loads(state.read_text(encoding="utf-8")), os.environ.get("QUICK_AUTH_PROFILE") or None)


def open_url(url: str) -> str:
    """打开并返回人看的目标说明。不打印完整链接:查询串里有一次性的 state。"""
    url = safe_url(url)
    d, prof = target()
    cmd = [CHROME, f"--profile-directory={prof}"]
    if d != DEFAULT_DIR:
        cmd.insert(1, f"--user-data-dir={d}")
    # start_new_session:该目录没有实例在跑时,这个进程就是浏览器本身,不能随本脚本退出
    subprocess.Popen([*cmd, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return f"{'日常 Chrome' if d == DEFAULT_DIR else d} / {prof}"


def main() -> int:
    a = sys.argv[1:]
    try:
        if a == ["show"]:
            d, prof = target()
            print(f"{d} / {prof}")
            return 0
        if len(a) == 2 and a[0] == "open":
            print(f"✓ 已在 {open_url(a[1])} 打开 {urlsplit(a[1]).hostname}")
            return 0
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
