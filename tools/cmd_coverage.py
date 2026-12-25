#!/usr/bin/env python3
"""命令覆盖度登记表:每条命令最近一次在真机上验证的日期、Quick 版本、结果。

  uv run python tools/cmd_coverage.py --check            # CI:命令清单 / 帮助文字 / 登记表三者一致(不碰真机)
  uv run python tools/cmd_coverage.py --strict           # 本机发版前:每条命令都在当前 Quick 版本上验过(pass 或 moved)
  uv run python tools/cmd_coverage.py run [--tier read,moved,roundtrip,chat,asset] [--only desktop:status]   # 真机跑并记账
      roundtrip 改设置后回读并复原(结束时 settings-show 必须与开始时相同);chat 建一个探针对话、跑完删掉;
      asset 建删一个探针空间、一个探针 App,设了 QC_SANDBOX_APP 时再对沙盒 App 小改 + 发布
  uv run python tools/cmd_coverage.py record desktop:feed-done pass --note "…"           # 人工验证记账(不可自动的命令)
  uv run python tools/cmd_coverage.py report             # 重写 docs/coverage.md(--check 核对它与登记表一致)

为什么(2026-12-17):被问「62 个命令是否都验过」时给不出逐条证据 —— 真机测试只有 9 项,其余散在 CHANGELOG。
随后的逐条复核查出 20 多条在新版界面上失效或「失败也退 0」。⇒ 覆盖度必须是可核对的数据,不是印象。

判据:
- 命令清单从两个 CLI 的 main() 用 AST 现算;登记表(SPEC)多一条、少一条都报错 —— 加命令不登记就红。
- 每条命令必须出现在它那个 CLI 的帮助文字里(旧帮助漏了 11 条)。
- 登记表 tests/coverage.json 只存日期 / 版本 / 结果 / 方式 / 备注,**绝不存命令输出**(输出里有客户名与同事名)。
- 「版本」= 桌面端 Amazon Quick.app 的版本号;网页版没有版本号,记 "web"。Quick 自动更新后 --strict 会把旧版本上的记录算作过期。
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import os
import plistlib
import re
import subprocess
import sys
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "tests", "coverage.json")
REPORT = os.path.join(ROOT, "docs", "coverage.md")
APP_PLIST = "/Applications/Amazon Quick.app/Contents/Info.plist"
CLIS = {"desktop": "scripts/quick_ctl.py", "web": "scripts/chrome_as.py"}
ALIASES = {"desktop": {"ask": "send"}}           # 同一实现的别名不单独登记
RESULTS = ("pass", "moved", "fail")              # moved = 新版已无此入口,命令按约定退 4
TIERS = {
    "read": "只读,自动探针随时可跑",
    "moved": "新版已无入口,自动探针验证它退 4",
    "roundtrip": "会改设置,探针改完回读再复原(run --tier roundtrip)",
    "chat": "在一个探针对话里跑,最后删掉该对话",
    "asset": "在沙盒资产上跑(探针空间 / 沙盒 App),跑完复原或删除",
    "manual": "不可自动:要人工(系统选择器、选人)或会改真实数据,只能人工记账",
}


@dataclass(frozen=True)
class Step:
    argv: tuple
    rc: int = 0
    expect: str | None = None      # stdout+stderr 必须匹配的正则(只用于判定,不记账)


@dataclass(frozen=True)
class Spec:
    tier: str
    steps: tuple = field(default_factory=tuple)   # 只有 read / moved 档在 run 里自动跑
    why: str = ""                                 # manual 档必须写为什么不能自动


def S(*argv, rc=0, expect=None):
    return Step(tuple(argv), rc, expect)


R, M = "read", "moved"
SPEC: dict[str, dict[str, Spec]] = {
    "desktop": {
        "ensure": Spec(R, (S("ensure", expect=r"✓"),)),
        "status": Spec(R, (S("status", expect=r'"connected": true'),)),
        "status-all": Spec(R, (S("status-all", expect=r'"state": '), S("status-all", "--chats", "QCNOSUCHCHAT", expect=r'"found": false'))),
        "focus": Spec("manual", why="把窗口抢到前台,会打断正在用电脑的人"),
        "screenshot": Spec(R, (S("screenshot", "/tmp/qc-cov.png", expect=r"✓ 截图"),)),
        "map": Spec(R, (S("map", "/tmp/qc-cov-map.json", expect=r"→ /tmp/qc-cov-map.json"),)),
        "read": Spec(R, (S("read"),)),
        "list-chats": Spec(R, (S("list-chats"),)),
        "search-chats": Spec(R, (S("search-chats", "a"),)),
        "nav": Spec(R, tuple(S("nav", a, expect=r"✓ 导航") for a in
                             ("Chat", "Feed", "Library", "Customize", "Routines", "Apps", "Spaces", "Mission control"))),
        "settings": Spec(R, tuple(S("settings", a, expect=r"✓ Settings") for a in
                                  ("Settings", "My context", "Capabilities", "My computer"))),
        "feed": Spec(R, (S("feed", expect=r"^Feed"),)),
        "agents": Spec(R, (S("agents", expect=r"^Customize"), S("agents", "--search", "Quick"))),
        "mission": Spec(R, (S("mission"), S("mission", "--filter", "Needs input"))),
        "routines": Spec(R, (S("routines"),)),
        "connectors": Spec(R, (S("connectors", expect=r"connected|需 Sign in"),)),
        "artifacts": Spec(R, (S("artifacts", expect=r"^Library"),)),
        "list-folders": Spec(R, (S("list-folders"),)),
        "context-graph": Spec(R, (S("context-graph", expect=r"Knowledge graph"),)),
        "context-memory": Spec(R, (S("context-memory", expect=r"Memories"),)),
        "feed-sources": Spec(R, (S("feed-sources", expect=r"(?m)^(on|off) "),)),
        "settings-show": Spec(R, (S("settings-show", expect=r'"effort"'),)),
        "eval": Spec(R, (S("eval", "1+1", expect=r"^2$"),)),
        "wait-idle": Spec(R, (S("wait-idle", "15"),)),
        "wait-done": Spec(R, (S("wait-done", "3", rc=5, expect=r"TIMEOUT"),)),   # 空闲时等不到「开始」⇒ 超时必须退 5
        "click-role": Spec(R, (S("click-role", "Chat"),)),
        "click": Spec(R, (S("click", "Chat"),)),
        "refresh-connections": Spec(R, (S("refresh-connections", expect=r"✓"),)),
        "area": Spec(R, (S("area", "apps", expect=r"(?m)^(★ )?QC Sandbox$"), S("area", "apps", "--search", "QC Sandbox", expect=r"QC Sandbox"),
                         S("area", "skills", expect=r"\[(开|关)\]"), S("area", "nosuch", rc=2))),
        "area-menu": Spec(R, (S("area-menu", "apps", "QC Sandbox", expect=r"(?m)^Delete"),)),
        "area-do": Spec(R, (S("area-do", "apps", "QC Sandbox", "Copy link", expect="✓"), S("area-do", "apps", "QC Sandbox", "Delete", rc=2))),
        "calendar": Spec(R, (S("calendar"),)),
        "approvals": Spec(R, (S("approvals"),)),
        "slash": Spec(R, (S("new-chat"), S("slash", expect=r"(?m)^/export"), S("eval", "()=>document.querySelector('textarea').value", expect=r'^""$'))),
        "task-list": Spec(M, (S("task-list", rc=4),)),
        "msg-more": Spec(M, (S("msg-more", rc=4),)),
        "remove-folder": Spec(M, (S("remove-folder", rc=4),)),
        "set-feed-interval": Spec(M, (S("set-feed-interval", "1h", rc=4),)),
        "clear-all-data": Spec(M, (S("clear-all-data", "--yes", rc=4),)),
        # ↓ 改设置:往返 + 回读 + 复原
        **{c: Spec("roundtrip") for c in ("set-model", "set-effort", "set-theme", "set-send-key", "set-browser",
                                          "set-response-pref", "toggle-feed-source", "web-search-toggle", "set-mode",
                                          "type", "clear-input", "refresh-graph",
                                          "area-toggle", "favorite", "setting", "incognito", "todos",
                                          "create-space", "rename")},
        # ↓ 探针对话里跑,结束删对话
        **{c: Spec("chat") for c in ("new-chat", "send", "stop", "regenerate", "open-chat", "delete-chat", "export",
                                     "attach", "add-space", "add-folder", "run-agent", "msg-copy", "msg-react",
                                     "msg-reply", "msg-edit", "rename-chat", "chat-do",
                                     "context-usage", "recap", "sources", "session-tabs", "compact")},
        "feed-done": Spec("manual", why="改的是真实的 feed 卡(可以用 --undo 撤销),要人挑一张"),
        "feed-reply": Spec("manual", why="草稿写在真实邮件的回复框里(不发送),要挑一张邮件卡、看完再丢弃"),
        "connect-all": Spec("manual", why="会给所有未登录的连接器做真实授权;不加 --yes 只列清单"),
        "create-routine": Spec("asset"), "run-routine": Spec("asset"),          # 建一个探针例程,跑一次,删掉
        "connect": Spec("manual", why="会真的给一个连接器授权(OAuth 同意),不能每次发版都挑一个来授"),
        "add-folder-dialog": Spec("manual", why="弹出 macOS 系统文件夹选择器,要有人选或取消"),
    },
    "web": {
        **{c: Spec(R, steps) for c, steps in {
            "tabs": (S("tabs", expect=r"quicksight"),),
            "find": (S("find", "quicksight", expect=r"quicksight"),),
            "state": (S("state", expect=r'"signedIn":true'),),
            "buttons": (S("buttons", expect=r"共\d+个"),),
            "screenshot": (S("screenshot", "/tmp/qcw-cov.png", expect=r"✓ 截图"),),
            "goto": (S("goto", "spaces", expect=r"→ goto spaces"),),
            "wait-text": (S("wait-text", "空间", "10", expect=r"^OK"), S("wait-text", "QCNOSUCHTEXT", "2", rc=1)),
            "dump": (S("dump"),),
            "list": (S("list", expect=r"共\d+行"),),
            "filter": (S("goto", "spaces"), S("filter", "mine", expect=r"CLICKED"), S("filter", "all", expect=r"CLICKED")),
            "search": (S("search", "QC", expect=r"SEARCH\["), S("search", "")),
            "sort": (S("sort", expect=r"CLICKED"),),
            "view": (S("goto", "apps"), S("view", "list", expect=r"CLICKED"), S("view", "grid", expect=r"CLICKED")),
            "page": (S("goto", "apps"), S("page", "next", expect=r"CLICKED"), S("page", "first", expect=r"CLICKED")),
            "tab": (S("tab", "QCNOSUCHTAB", rc=1),),
            "open-menu": (S("goto", "apps"), S("open-menu", "QC Sandbox", expect=r"CLICKED:QC Sandbox 的操作"),
                          S("goto", "apps")),
            "open": (S("goto", "apps"), S("open", "QC Sandbox", expect=r"CLICKED")),
            "dismiss-banner": (S("dismiss-banner"),),
            "toggle-nav": (S("goto", "apps"), S("toggle-nav", expect=r"CLICKED")),
            "open-chat": (S("goto", "apps"), S("open-chat", expect=r"CLICKED:新对话")),
            "chat-search": (S("goto", "apps"), S("chat-search", expect=r"CLICKED")),
            "more-menu": (S("goto", "apps"), S("more-menu", expect=r"CLICKED")),
            "user-menu": (S("goto", "apps"), S("user-menu", expect=r"CLICKED:User menu"), S("goto", "apps")),
            "eval": (S("eval", "quicksight", "1+1", expect=r"^2$"),),
            "evalf": (S("evalf", "quicksight", "/tmp/qcw-cov.js", expect=r"^3$"),),
            "click": (S("goto", "apps"), S("click", "quicksight", "列表视图", expect=r"CLICKED")),
            "fill": (S("goto", "spaces"), S("fill", "quicksight", "搜索空间", "QC"), S("fill", "quicksight", "搜索空间", "")),
        }.items()},
        "help": Spec(M, (S("help", rc=4),)),
        "area": Spec(R, (S("area", "apps", expect=r"(?m)^(★ )?QC Sandbox$"), S("area", "skills", expect=r"\[(开|关)\]"), S("area", "nosuch", rc=2),
                         S("area", "data", "--json", expect=r'"name": "'))),          # 冷加载 20 秒的区:没到不能报成没有
        "area-menu": Spec(R, (S("area-menu", "apps", "QC Sandbox", expect=r"删除|Delete"),)),
        "chat-list": Spec(R, (S("chat-list"), S("chat-list", "--json", expect=r"^\["))),
        **{c: Spec("asset") for c in ("area-do", "area-toggle", "favorite", "rename", "chat-new", "chat-send", "chat-read",
                                      "chat-stop", "chat-open", "chat-delete", "create", "chat-attach", "chat-export",
                                      "dashboard", "dashboard-pdf", "dataset")},
        "create-space": Spec("asset"), "delete-space": Spec("asset"),
        "app-edit": Spec("asset"), "publish-app": Spec("asset"), "approve-prompts": Spec("asset"),
        "create-app": Spec("asset"), "delete-app": Spec("asset"),   # 建一个探针 App 随即删掉(2026-12-17 有了 delete-app)
        "share-app": Spec("manual", why="选中候选就立刻共享给真人 / 真群组,不能每次发版都共享一回"),
        "unshare-app": Spec("manual", why="要先有一个共享出去的对象"),
    },
}


# ───────── 现算的命令清单与帮助文字 ─────────
def cli_commands(path: str) -> list[str]:
    tree = ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
    out = []
    for f in tree.body:
        if isinstance(f, ast.FunctionDef) and f.name == "main":
            for n in ast.walk(f):
                if isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and n.left.id == "c":
                    r = n.comparators[0]
                    if isinstance(r, ast.Constant):
                        out.append(r.value)
                    elif isinstance(r, ast.Tuple):
                        out += [e.value for e in r.elts]
    return out


def cli_help(path: str) -> str:
    return ast.get_docstring(ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())) or ""


def load() -> dict:
    if not os.path.exists(LEDGER):
        return {}
    with open(LEDGER, encoding="utf-8") as fh:
        return json.load(fh)


_TOUCHED: set = set()   # 本进程记过账的键


def save(data: dict) -> None:
    """只把本进程记过的键合并进磁盘上的最新版本 —— 桌面与网页两条通道可以同时跑(2026-12-17 曾互相覆盖)。"""
    disk = load()
    disk.update({k: data[k] for k in _TOUCHED if k in data})
    tmp = LEDGER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(dict(sorted(disk.items())), fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, LEDGER)


def problems(data: dict) -> list[str]:
    """--check 的全部判据(纯函数,供测试):清单 / 帮助 / 登记表三方一致。"""
    bad = []
    for cli, path in CLIS.items():
        alias = ALIASES.get(cli, {})
        cmds = {c for c in cli_commands(path) if c not in alias}
        spec = set(SPEC[cli])
        bad += [f"{cli}:{c} 在 CLI 里但未登记(SPEC)" for c in sorted(cmds - spec)]
        bad += [f"{cli}:{c} 已登记但 CLI 里没有" for c in sorted(spec - cmds)]
        helptext = cli_help(path)
        bad += [f"{cli}:{c} 不在 {path} 的帮助文字里" for c in sorted(cmds)
                if not re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", helptext)]
        for c, sp in SPEC[cli].items():
            if sp.tier not in TIERS:
                bad.append(f"{cli}:{c} 档位 {sp.tier!r} 不合法")
            if sp.tier in (R, M) and not sp.steps:
                bad.append(f"{cli}:{c} 是 {sp.tier} 档却没有探针步骤")
            if sp.tier == "manual" and not sp.why:
                bad.append(f"{cli}:{c} 是 manual 档却没写为什么不能自动")
    for key, rec in data.items():
        cli, _, c = key.partition(":")
        if c not in SPEC.get(cli, {}):
            bad.append(f"登记表里有未知命令 {key}")
        if rec.get("result") not in RESULTS:
            bad.append(f"{key} 结果 {rec.get('result')!r} 不合法")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", rec.get("date", "")):
            bad.append(f"{key} 日期不合法")
    return bad


def app_version() -> str | None:
    try:
        with open(APP_PLIST, "rb") as fh:
            return plistlib.load(fh).get("CFBundleShortVersionString")
    except OSError:
        return None


def stale(data: dict, version: str | None) -> list[str]:
    """--strict:没验过、验了不过、或桌面端的记录不是当前 Quick 版本。"""
    out = []
    for cli in CLIS:
        for c in SPEC[cli]:
            rec = data.get(f"{cli}:{c}")
            if rec is None and SPEC[cli][c].tier == "manual":
                continue   # 人工档没记账不算过期(否则 --strict 永远红、被人跳过);report 里照样显示「未验」与原因
            if rec is None:
                out.append(f"{cli}:{c} 从未验证")
            elif rec["result"] == "fail":
                out.append(f"{cli}:{c} 上次验证失败({rec['date']})")
            elif cli == "desktop" and version and rec.get("app") != version:
                out.append(f"{cli}:{c} 在 {rec.get('app')} 上验的,当前是 {version}")
    return out


def summary(data: dict) -> dict:
    out = {}
    for cli in CLIS:
        recs = [data.get(f"{cli}:{c}") for c in SPEC[cli]]
        out[cli] = {"total": len(recs), **{r: sum(1 for x in recs if x and x["result"] == r) for r in RESULTS},
                    "never": sum(1 for x in recs if x is None)}
    return out


def render_report(data: dict) -> str:
    sm = summary(data)
    lines = ["# 命令覆盖度", "",
             "> 由 `tools/cmd_coverage.py report` 从 `tests/coverage.json` 生成,不要手改;`--check` 核对两者一致。", "",
             "| 通道 | 命令 | pass | moved(新版无入口,退 4) | fail | 未验 |", "|---|---|---|---|---|---|"]
    for cli, s in sm.items():
        lines.append(f"| {cli} | {s['total']} | {s['pass']} | {s['moved']} | {s['fail']} | {s['never']} |")
    lines += ["", "档位:" + ";".join(f"`{k}` {v}" for k, v in TIERS.items()), ""]
    for cli in CLIS:
        lines += [f"## {cli}", "", "| 命令 | 档位 | 结果 | 日期 | 版本 | 方式 | 备注 |", "|---|---|---|---|---|---|---|"]
        for c in sorted(SPEC[cli]):
            sp, rec = SPEC[cli][c], data.get(f"{cli}:{c}")
            note = (rec or {}).get("note", "") or sp.why
            if rec:
                lines.append(f"| `{c}` | {sp.tier} | {rec['result']} | {rec['date']} | {rec.get('app', '')} | {rec.get('how', '')} | {note} |")
            else:
                lines.append(f"| `{c}` | {sp.tier} | — | — | — | — | {note} |")
        lines.append("")
    return "\n".join(lines)


# ───────── 真机 ─────────
def _run_cli(cli: str, argv: tuple, timeout: int = 240, want: int = 0) -> tuple[int, str]:
    env = {**os.environ, **({"QUICK_NO_TRACE": "1"} if want else {})}      # 预期就要失败的步骤,不留现场截图
    cmd = ["uv", "run", "--with", "playwright", "python", os.path.join(ROOT, CLIS[cli]), *argv]
    try:
        p = subprocess.run(cmd, cwd=os.path.join(ROOT, "scripts"), capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return 124, ""
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def record(data: dict, key: str, result: str, how: str, note: str = "") -> None:
    cli = key.partition(":")[0]
    _TOUCHED.add(key)
    data[key] = {"date": dt.date.today().isoformat(), "app": app_version() if cli == "desktop" else "web",
                 "result": result, "how": how, **({"note": note} if note else {})}


def run(data: dict, tiers: set, only: set | None, clis: tuple = tuple(CLIS)) -> int:
    with open("/tmp/qcw-cov.js", "w") as fh:
        fh.write("1+2")
    failed = 0
    for cli in clis:
        for c, sp in SPEC[cli].items():
            key = f"{cli}:{c}"
            if sp.tier not in tiers or (only and key not in only):
                continue
            ok, why = True, ""
            for st in sp.steps:
                rc, out = _run_cli(cli, st.argv, want=st.rc)
                if rc != st.rc or (st.expect and not re.search(st.expect, out.strip(), re.M)):
                    ok, why = False, f"{st.argv[0]}: rc={rc}(应为 {st.rc})"   # 不记参数(见 Seq.step)
                    break
            result = ("moved" if sp.tier == M else "pass") if ok else "fail"
            record(data, key, result, f"auto:{sp.tier}", "" if ok else why)
            failed += not ok
            print(f"  {'✓' if ok else '✗'} {key:32} {result}{'  ' + why if why else ''}", flush=True)
            save(data)
    return 1 if failed else 0


# ───────── 会改东西的档:按顺序跑,基线现读,结束复原 / 清理 ─────────
class Seq:
    """一串步骤;每步记到某条命令名下。某条命令的任一步失败 ⇒ 该命令记 fail。"""

    def __init__(self, cli: str, data: dict):
        self.cli, self.data, self.bad, self.ran, self.n = cli, data, {}, [], {}

    def step(self, cmd: str, *argv, rc: int = 0, expect: str | None = None, timeout: int = 300) -> str:
        code, out = _run_cli(self.cli, argv, timeout, rc)
        self.n[cmd] = self.n.get(cmd, 0) + 1
        ok = code == rc and (expect is None or re.search(expect, out.strip(), re.M))
        if cmd not in self.ran:
            self.ran.append(cmd)
        if not ok and cmd not in self.bad:
            # 只记子命令名与退出码:参数里可能是 agent 名 / 对话标题(可能含客户名),登记表是共享文件
            self.bad[cmd] = f"第 {self.n[cmd]} 步({argv[0]}): rc={code}(应为 {rc})"
        print(f"    {'·' if ok else '✗'} {cmd:20} {' '.join(argv)[:70]}", flush=True)
        if not ok:   # 只打到终端,登记表仍然只记命令名与退出码
            print("\n".join("        | " + x for x in out.strip().split("\n")[-8:]), flush=True)
        return out

    def finish(self, tier: str) -> int:
        for c in self.ran:
            record(self.data, f"{self.cli}:{c}", "fail" if c in self.bad else "pass", f"auto:{tier}", self.bad.get(c, ""))
        save(self.data)
        for c in self.ran:
            print(f"  {'✗' if c in self.bad else '✓'} {self.cli}:{c}  {self.bad.get(c, '')}")
        return 1 if self.bad else 0


def _json_tail(out: str) -> dict:
    m = re.findall(r"^\{.*\}$", out, re.M)
    return json.loads(m[-1]) if m else {}


def run_roundtrip(data: dict) -> int:
    q = Seq("desktop", data)
    base = _json_tail(q.step("settings-show", "settings-show", expect=r'"theme"'))
    if not base:
        return q.finish("roundtrip")
    def flip(cmd, key, a, b):
        alt = a if base.get(key) != a else b
        q.step(cmd, cmd, alt, expect="✓")
        q.step(cmd, "settings-show", expect=rf'"{key}": "{re.escape(alt)}"')
        q.step(cmd, cmd, base[key], expect="✓")
    flip("set-theme", "theme", "Dark", "System")   # 不切到 Light:系统深色时整窗闪白,很刺眼
    flip("set-browser", "browser", "Google Chrome", "System default")
    flip("set-send-key", "send_key", "Cmd+Enter", "Enter")
    flip("set-model", "model", "Balanced", "Smart")
    if base.get("effort"):
        flip("set-effort", "effort", "Medium", "High")
    if base.get("response_pref_chars") == 0:          # 只有原来为空才能确定地复原
        q.step("set-response-pref", "set-response-pref", "QCPROBE: reply concisely", expect="✓")
        q.step("set-response-pref", "settings-show", expect=r'"response_pref_chars": [1-9]')
        q.step("set-response-pref", "set-response-pref", "", expect="✓")
    src = re.findall(r"^(on|off)\s+(.+)$", q.step("toggle-feed-source", "feed-sources"), re.M)
    if src:
        st, name = src[0]
        q.step("toggle-feed-source", "toggle-feed-source", name, "off" if st == "on" else "on", expect="✓")
        q.step("toggle-feed-source", "toggle-feed-source", name, st, expect="✓")
        q.step("toggle-feed-source", "feed-sources", expect=rf"(?m)^{st}\s+{re.escape(name)}$")
    q.step("web-search-toggle", "web-search-toggle", expect="✓")
    q.step("web-search-toggle", "web-search-toggle", expect="✓")
    opts = q.step("set-mode", "set-mode", "QCNOSUCHAGENT", rc=2)
    others = [x.strip() for x in opts.split("可选:")[-1].split("|") if x.strip() and x.strip() != "Quick"]
    if others:
        q.step("set-mode", "set-mode", others[0], expect="✓ agent")
        q.step("set-mode", "set-mode", "Quick", expect="✓ agent")
    q.step("type", "type", "QCPROBE typing", expect="✓")
    q.step("type", "eval", "()=>document.querySelector('textarea').value", expect="QCPROBE typing")
    q.step("clear-input", "clear-input", expect="✓")
    q.step("clear-input", "eval", "()=>document.querySelector('textarea').value", expect=r'^""$')
    q.step("refresh-graph", "refresh-graph", expect="✓")
    for word in ("on", "off"):
        q.step("incognito", "incognito", word, expect=f"✓ 无痕模式 {word}")
        q.step("favorite", "favorite", "apps", "QC Sandbox", word, expect="✓")
    s0 = q.step("setting", "setting", "Keep computer awake").strip()
    for word in (("on", "off") if s0 == "off" else ("off", "on")):
        q.step("setting", "setting", "Keep computer awake", word, expect=rf"→ {word}")
    st = re.search(r"^\[(开|关)\] (?:★ )?(.+)$", q.step("area-toggle", "area", "skills"), re.M)
    if st:
        for word in (("off", "on") if st[1] == "开" else ("on", "off")):
            q.step("area-toggle", "area-toggle", "skills", st[2], word, expect="✓")
    todo = "QCPROBE-todo-" + dt.datetime.now().strftime("%m%d%H%M")
    q.step("todos", "todos", "add", todo, expect="✓")
    q.step("todos", "todos", "delete", todo, expect="✓")
    space = "QCPROBE-space-" + dt.datetime.now().strftime("%m%d%H%M") + "-d"
    q.step("create-space", "create-space", space, "probe", expect="✓ 已建空间")
    q.step("rename", "rename", "spaces", space, space + "-r", expect="✓")
    q.step("rename", "area-do", "spaces", space + ("-r" if "rename" not in q.bad else ""), "Delete space", "--yes", expect="✓ 已删除")
    q.step("todos", "area", "feed", expect=r"(?m)^(?!\(没有条目\)).+")          # 信息流不许停在 To-dos 上
    after = _json_tail(q.step("settings-show", "settings-show"))
    if after != base:
        q.bad["settings-show"] = f"结束时设置与开始时不同:{sorted(k for k in base if base[k] != after.get(k))}"
    return q.finish("roundtrip")


ESC = "()=>{document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));return 1}"


def _chat_id(url: str) -> str:
    """file:///chat/<id>/<slug> → id。slug 会随标题变,只比 id。"""
    m = re.search(r"/chat/([^/]+)", url)
    return m.group(1) if m else url


def run_chat(data: dict) -> int:
    """在一个新对话里跑全部对话类命令,最后删掉这个对话并回读它不在了。
    探针对话靠 status 的 chat_title 认(Quick 自动起名,标题里不一定有探针标记);删之前先 read 确认内容里有探针标记。"""
    q = Seq("desktop", data)
    tag = "QCPROBE-" + dt.datetime.now().strftime("%m%d%H%M")
    with open("/tmp/qcprobe.txt", "w") as fh:
        fh.write("qc probe file\n")
    title = None
    try:
        q.step("new-chat", "new-chat", expect="✓")
        q.step("send", "send", f"{tag}: reply with only the result of 17*23", "--json", expect=r'"reply": "391"')   # 答案不在提问里,才证明读到的是回复
        first = _json_tail(q.step("send", "status"))
        title = first.get("chat_title")
        q.step("read", "read", expect=tag)
        q.step("msg-copy", "msg-copy", expect="✓")
        q.step("msg-react", "msg-react", expect="✓"); q.step("msg-react", "eval", ESC)
        q.step("msg-reply", "msg-reply", f"{tag}: reply with only the result of 9*8", expect=r"^72$")
        q.step("msg-edit", "msg-edit", f"{tag}: reply with only the result of 18*21", expect=r"^378$")
        q.step("regenerate", "regenerate", expect="✓")
        md = f"/tmp/{tag}.md"
        q.step("export", "export", md, expect="✓ 已导出")
        q.step("export", "export", md, rc=2)                                       # 不覆盖已有文件
        if not (os.path.exists(md) and "378" in open(md, encoding="utf-8").read()):
            q.bad["export"] = "导出的文件里没有这次的回答"
        q.step("context-usage", "context-usage", expect=r"已用 [\d.]+%")
        q.step("recap", "recap", expect=r"\S")
        q.step("sources", "sources")
        q.step("session-tabs", "session-tabs")
        q.step("compact", "compact", rc=2)                                         # 没 --yes ⇒ 拒绝
        q.step("attach", "attach", "/tmp/qcprobe.txt", expect="✓")
        q.step("add-space", "add-space", expect="✓")
        q.step("add-folder", "add-folder", expect="✓")
        q.step("run-agent", "run-agent", "Quick", expect="✓"); q.step("run-agent", "clear-input")
        # 数数而不是写文章:文章会被 Quick 存成资料库里的文件,每轮留下一个
        q.step("send", "type", "QCPROBE draft", expect="✓")
        q.step("send", "send", f"{tag}: x", rc=2)                                  # 有草稿 ⇒ 拒绝,不覆盖
        q.step("send", "clear-input", expect="✓")
        q.step("stop", "send", f"{tag}: count from 1 to 500 in words, one per line, no file", "--no-wait", expect="✓")
        q.step("stop", "stop", expect="✓ 已停止")
        q.step("stop", "wait-idle", "30")
        # run-agent 之后的 send 会另起一个对话(真机 2026-12-24):就地删掉它,否则每轮留下一个。
        # 用 --current 而不是标题:Quick 给它起的名字每轮都一样,重名时按标题删会被拒
        now = _json_tail(q.step("stop", "status"))
        if first.get("url") and now.get("url") and _chat_id(now["url"]) != _chat_id(first["url"]):
            if tag in q.step("read", "read", "--full"):
                q.step("delete-chat", "delete-chat", "--current", "--yes", expect="✓ 已删除")
            else:
                q.bad["delete-chat"] = "第二个对话里没有探针标记,不删(需人工清理)"
        if title:
            q.step("rename-chat", "rename-chat", title, tag + " renamed", expect="✓")
            if "rename-chat" not in q.bad:      # 没改成就沿用旧标题,否则后面清理找不到它
                title = tag + " renamed"
            q.step("chat-do", "chat-do", title, "Pin conversation", expect="✓")
            q.step("chat-do", "chat-do", title, "Unpin conversation", expect="✓")
            q.step("chat-do", "chat-do", title, "Archive", rc=2)                       # 没 --yes ⇒ 拒绝
            q.step("open-chat", "new-chat")
            q.step("open-chat", "open-chat", title, expect="✓ 打开")
            q.step("open-chat", "open-chat", "--next", expect="✓ 打开"); q.step("open-chat", "open-chat", "--prev", expect="✓ 打开")
        else:
            q.bad["open-chat"] = "status 读不到探针对话的标题"
    finally:
        # 清理:只删内容里确有探针标记的那个对话
        if title:
            q.step("open-chat", "open-chat", title, expect="✓ 打开")
            if tag in q.step("read", "read", "--full"):
                q.step("delete-chat", "delete-chat", title, rc=1)                       # 没 --yes ⇒ 拒绝
                q.step("delete-chat", "delete-chat", title, "--yes", expect="✓ 已删除")
                if title in q.step("delete-chat", "list-chats").split("\n"):
                    q.bad["delete-chat"] = "删除后 Recents 里还在"
            else:
                q.bad["delete-chat"] = "打开的对话里没有探针标记,不删(需人工清理)"
    return q.finish("chat")


def run_web_chat(q: "Seq") -> None:
    """网页聊天 + 一句话创建(建一个探针技能)。结束时把本次新增的、内容里有探针标记的对话都删掉。"""
    tag = "QCPROBEW-" + dt.datetime.now().strftime("%m%d%H%M")
    before = {r["id"] for r in web_chats(q)}
    q.step("chat-new", "chat-new", expect="✓")
    out = q.step("chat-send", "chat-send", f"{tag} 只回复 17*23 的结果", "--json", expect=r'"reply": "391')
    cid = _json_tail(out).get("conversation", "")
    with open("/tmp/qcprobe-web.txt", "w") as fh:
        fh.write(f"{tag} secret word: banana\n")
    q.step("chat-attach", "chat-attach", "/tmp/qcprobe-web.txt", expect="✓ 已附上")
    q.step("chat-attach", "chat-send", f"{tag} 附件里的 secret word 是什么?只回复那个词", "--conversation", cid, expect="banana")
    md = f"/tmp/{tag}.md"
    q.step("chat-export", "chat-export", md, "--conversation", cid, expect="✓ 已导出")
    if not (os.path.exists(md) and "391" in open(md, encoding="utf-8").read()):
        q.bad["chat-export"] = "导出的文件里没有这次的回答"
    q.step("chat-read", "chat-read", expect=tag)
    q.step("chat-stop", "chat-send", f"{tag} 用中文从一数到五百,每行一个,不要生成文件", "--no-wait", expect="✓")
    q.step("chat-stop", "chat-stop", expect="✓ 已停止")
    skill = tag.lower()
    q.step("create", "create", "skill", f"{tag}:建一个名为 {skill} 的技能,收到 qcprobe 就回复 hello。信息已足够,直接创建,不要再问。",
           expect=r"conversation=", timeout=420)
    m = re.search(rf"^\[(开|关)\] (?:★ )?(.*{tag[-8:]}.*)$", q.step("create", "area", "skills", "--search", tag[-8:]), re.M)
    if m:
        for word in ("off", "on"):
            q.step("area-toggle", "area-toggle", "skills", m[2], word, expect="✓")
        q.step("area-do", "area-do", "skills", m[2], "Delete", "--yes", expect="✓ 已删除")
    else:
        q.bad["create"] = "建完在技能列表里没找到"
    clean_web_chats(q, before, (tag,))


def clean_web_chats(q: "Seq", before: set, tags: tuple) -> None:
    """删掉 before 之后新出现、且内容里读到探针标记的对话;读不到标记的不碰。"""
    for r in web_chats(q):
        if r["id"] in before:
            continue
        q.step("chat-open", "chat-open", r["id"], expect="✓")
        text = q.step("chat-read", "chat-read").lower()       # 技能名是小写的标记,按原样比会漏删(真机 2026-12-24 留下两个对话)
        if any(t.lower() in text for t in tags):
            q.step("chat-delete", "chat-delete", r["id"], rc=2)                    # 没 --confirm ⇒ 拒绝
            q.step("chat-delete", "chat-delete", r["id"], "--confirm", expect="✓ 已删除")


def web_chats(q: "Seq") -> list[dict]:
    return json.loads((re.findall(r"^\[.*\]$", q.step("chat-list", "chat-list", "--json"), re.M) or ["[]"])[-1])


def run_web_bi(q: "Seq") -> None:
    """控制面板与数据集:各取列表里第一个,只读。名字只在本机终端出现,不进登记表。"""
    names = json.loads((re.findall(r"^\[.*\]$", q.step("dashboard", "area", "dashboards", "--json"), re.M) or ["[]"])[-1])
    if names:
        q.step("dashboard", "dashboard", names[0]["name"], "--json", expect=r'"sheets"')
        pdf = f"/tmp/qcprobe-{dt.datetime.now():%m%d%H%M%S}.pdf"
        q.step("dashboard-pdf", "dashboard-pdf", names[0]["name"], pdf, expect="✓", timeout=420)
        if os.path.exists(pdf):
            os.remove(pdf)                                                       # 别人的报表内容,验完就删
    else:
        q.bad["dashboard"] = "控制面板区没有条目"
    sets = json.loads((re.findall(r"^\[.*\]$", q.step("dataset", "area", "data", "--json"), re.M) or ["[]"])[-1])
    if sets:
        q.step("dataset", "dataset", sets[0]["name"], "--json", expect=r'"columns": \[\{')


def run_web_space(q: "Seq") -> None:
    """探针空间:建 → 改名 → 收藏往返 → 打开共享框(不提交)→ 删。"""
    space = "QCPROBE-space-" + dt.datetime.now().strftime("%m%d%H%M")
    q.step("create-space", "create-space", space, expect=re.escape(space))
    q.step("rename", "rename", "spaces", space, space + "-r", expect="✓")
    space += "-r"
    for word in ("on", "off"):
        q.step("favorite", "favorite", "spaces", space, word, expect="✓")
    q.step("area-do", "area-do", "spaces", space, "Share", rc=2)             # 没 --yes ⇒ 拒绝
    q.step("area-do", "area-do", "spaces", space, "Share", "--yes", expect="未替你确认")
    q.step("delete-space", "delete-space", space, rc=2)                      # 没 --confirm ⇒ 拒绝
    q.step("delete-space", "delete-space", space, "--confirm", expect="已删除")


def run_routine_probe(data: dict) -> int:
    """桌面:建一个探针例程、跑一次、删掉。绝不碰真实例程。"""
    q = Seq("desktop", data)
    name = "QCPROBE-routine-" + dt.datetime.now().strftime("%m%d%H%M")
    q.step("create-routine", "create-routine", name, "x", rc=2)                       # 没 --yes ⇒ 拒绝
    q.step("create-routine", "create-routine", name, "Reply with exactly: QC PROBE OK. Do not use any tools.", "--at", "23:55", "--yes", expect="✓ 已建例程")
    if "create-routine" not in q.bad:
        q.step("run-routine", "run-routine", name, rc=2)
        q.step("run-routine", "run-routine", name, "--yes", "--wait", expect="✓ Completed", timeout=400)
        q.step("create-routine", "area-do", "routines", name, "Delete", "--yes", expect="✓ 已删除")
        for r in json.loads(q.step("run-routine", "list-chats", "--json") or "[]"):   # 例程对话没有 Delete,只能从列表里拿掉
            if r["title"] == name:
                q.step("run-routine", "chat-do", r["id"], "Remove from Recents", "--yes", expect="✓")
    return q.finish("asset")


def run_asset(data: dict) -> int:
    """网页:探针空间 / 对话 / 技能 / App 建了就删;沙盒 App(QC_SANDBOX_APP)上做一次小改 + 发布。"""
    q = Seq("web", data)
    run_web_bi(q)
    run_web_space(q)
    run_web_chat(q)
    chats = {r["id"] for r in web_chats(q)}
    # 探针 App:名字带时间戳,建完立刻按完整名字删(确认框点名回读)。删失败 ⇒ 记 fail,登记表里看得见,要人工清
    probe_app = "QCPROBE-app-" + dt.datetime.now().strftime("%m%d%H%M")
    q.step("create-app", "create-app",
           f"创建一个名为「{probe_app}」的测试应用:单页,标题 {probe_app},只有一句话「probe」。"
           "不要其他设计、不要导航、不要数据源、不要提问,直接生成。", expect=r"app_id=", timeout=420)
    q.step("delete-app", "delete-app", probe_app, rc=2)                      # 没 --confirm ⇒ 拒绝
    q.step("delete-app", "delete-app", probe_app, "--confirm", expect="已删除", timeout=120)
    app = os.environ.get("QC_SANDBOX_APP")
    edit = f"probe {dt.datetime.now():%Y-%m-%d %H:%M}"
    if app:
        # 带时分:同一天跑第二遍时字没变,Quick 会反问「接下来要做什么」而不出新版本
        q.step("app-edit", "app-edit", f"把页面底部那行 probe 小字改成:{edit}", "--app", app,
               expect="✓ 版本", timeout=600)
        q.step("approve-prompts", "approve-prompts", "--app", app)
        q.step("publish-app", "publish-app", "--app", app, expect="CONFIRM")
    else:
        print("  (没设 QC_SANDBOX_APP —— 跳过 app-edit / approve-prompts / publish-app)")
    clean_web_chats(q, chats, (probe_app, edit))      # 建 App / 改 App 各开一个对话
    return q.finish("asset")


def main(argv: list[str]) -> int:
    data = load()
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 2
    if argv[0] == "--check":
        bad = problems(data)
        if os.path.exists(REPORT) and open(REPORT, encoding="utf-8").read() != render_report(data):
            bad.append("docs/coverage.md 与登记表不一致 —— 跑 tools/cmd_coverage.py report")
        sm = summary(data)
        print("coverage:", json.dumps(sm, ensure_ascii=False))
        for b in bad:
            print("  🔴", b)
        return 1 if bad else 0
    if argv[0] == "--strict":
        st = stale(data, app_version())
        for s in st:
            print("  ⏳", s)
        print(f"{'🔴' if st else '✓'} {len(st)} 条未在当前版本验过")
        return 1 if st else 0
    if argv[0] == "report":
        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write(render_report(data))
        print(f"✓ 已写 {os.path.relpath(REPORT, ROOT)}"); return 0
    if argv[0] == "record":
        key, result = argv[1], argv[2]
        note = argv[argv.index("--note") + 1] if "--note" in argv else ""
        how = argv[argv.index("--how") + 1] if "--how" in argv else "manual"
        cli, _, c = key.partition(":")
        if c not in SPEC.get(cli, {}) or result not in RESULTS:
            print(f"✗ 未知命令或结果:{key} {result}", file=sys.stderr); return 2
        record(data, key, result, how, note); save(data); print(f"✓ {key} → {result}"); return 0
    if argv[0] == "run":
        tiers = set(argv[argv.index("--tier") + 1].split(",")) if "--tier" in argv else {R, M}
        only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
        # 网页端没登录时只跑 --cli desktop,否则网页那 30 多条好记录会被「没登录」写成 fail
        clis = (argv[argv.index("--cli") + 1],) if "--cli" in argv else tuple(CLIS)
        if not set(clis) <= set(CLIS):
            print(f"✗ --cli 只能是 {' | '.join(CLIS)}", file=sys.stderr); return 2
        rc = run(data, tiers & {R, M}, only, clis) if tiers & {R, M} else 0
        for t, fn in (("roundtrip", run_roundtrip), ("chat", run_chat), ("asset", lambda d: run_routine_probe(d) | run_asset(d))):
            if t in tiers:
                print(f"── {t}"); rc |= fn(data)
        return rc
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
