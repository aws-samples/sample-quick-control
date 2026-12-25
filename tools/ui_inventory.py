#!/usr/bin/env python3
"""界面功能清单:桌面端与网页版每个按钮 / 开关 / 菜单项,要么有对应命令,要么写明为什么不做。

  uv run --with playwright python tools/ui_inventory.py scan [web]   # 真机扫一遍,列出没登记的控件(有就退 1)
  uv run python tools/ui_inventory.py --check                    # CI:登记表合法、指向的命令都存在(不碰真机)
  uv run python tools/ui_inventory.py report                     # 重写 docs/ui-inventory.md

为什么(2026-12-24):被问「Quick 的功能是不是都覆盖了」时答不上来 —— 命令覆盖度只证明「写了的命令能用」,
证明不了「界面上有的都写了」。这张表补另一个方向;Quick 自动更新后多出来的按钮,scan 会直接点名。

隐私:条目(行 / 卡片 / 对话)里的名字一律换成 <名字>,正文按钮不收。登记表里不会出现客户名、同事名。
只读:扫描只导航、打开菜单再关掉;不点菜单项,不碰 PANE_NEVER_CLICK。
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("scripts", "tools"):
    sys.path.insert(0, os.path.join(ROOT, d))

import cmd_coverage as cov  # noqa: E402

# 哪一端 → (登记表, 命令行名)。报告合成一份
SIDES = {"desktop": os.path.join(ROOT, "tests", "ui_inventory.json"), "web": os.path.join(ROOT, "tests", "ui_inventory_web.json")}
TITLES = {"desktop": "桌面端", "web": "网页版"}
REPORT = os.path.join(ROOT, "docs", "ui-inventory.md")
KINDS = ("cmd", "skip", "todo")

# 行外的控件取 aria-label / 文字;行内只取 aria-label,并把行名换成 <名字>
JS_SCAN = r"""() => {
  const ROW = '[data-qc-row],[data-automation-id=chat-history-item],[data-automation-id=chat-history-folder-item],[data-automation-id=todo-card]';
  const out = new Set(), vis = e => e.getBoundingClientRect().width > 0;
  for (const e of document.querySelectorAll('button,[role=button],[role=switch],[role=combobox],[role=tab],[role=radio],input,textarea,nav a')) {
    if (!vis(e) || e.closest('[data-qc-content]')) continue;
    const row = e.closest(ROW);
    let t = (e.getAttribute('aria-label') || '').trim();
    if (!t && !row) t = (e.placeholder || e.innerText || '').trim().split('\n')[0];
    if (!t) { const i = e.getAttribute('aria-labelledby'); const l = i && document.getElementById(i.split(' ')[0]); t = l ? l.textContent.trim() : ''; }
    if (t) out.add((row ? 'row|' : 'page|') + t);
  }
  return [...out];
}"""


JS_TOOLBAR = r"""() => [...document.querySelectorAll('[data-automation-id^=analysis_navbar_],[data-automation-id^=dashboard_navbar_],[data-automation-id^=dashboard_button_],[data-automation-id=bookmarks_button],[data-automation-id=layout_view_dropdown],[data-automation-id=threshold-alerts-button],[data-automation-id=q-build-button]')]
  .filter(e => e.getBoundingClientRect().width).map(e => (e.getAttribute('aria-label') || e.innerText || '').trim()).filter(Boolean)"""


def normalize(label: str, names) -> str:
    """去掉条目名字、计数、当前值,让同一个控件永远是同一个键(纯函数,有单测)。"""
    t = label.strip()
    if re.search(r"\d{1,2}:\d{2} [AP]M", t):      # 日历:空档按钮留类型,日程本身是内容
        m = re.match(r"^(Focus|Meeting|Task|Other…) — ", t)
        return f"{m[1]} — <时段>" if m else "<日程>"
    t = re.sub(r"^(User menu): .+$", r"\1", t)
    for n in sorted((x for x in names if x), key=len, reverse=True):
        t = t.replace(n, "<名字>")
    t = re.sub(r"^(Sort by|Sorted by) .+$", r"\1 …", t)
    t = re.sub(r"^(Actions for|Edit|Toggle|Run|Install|Toggle status for|Open|View) (?!<名字>)(.+?)( now)?$",
               lambda m: f"{m[1]} <名字>{m[3] or ''}" if m[1] in ("Actions for", "Toggle", "Install", "Toggle status for") or m[3] else m[0], t)
    t = re.sub(r"^Show \d+ more$", "Show N more", t)
    t = re.sub(r"^(Go to page|page|第) ?\d+( 页)?$", r"\1 N", t)
    t = re.sub(r"^(上下文使用|任务控制：需要输入) [\d.]+%?$", r"\1 N", t)
    t = re.sub(r"^按照? ?.{1,20} ?排序$", "按 … 排序", t)
    t = re.sub(r"\s*\(?\b\d+\b\)?\s*(unread|new)?$", "", t)
    return t.strip()


def load(side: str = "desktop") -> dict:
    if not os.path.exists(SIDES[side]):
        return {}
    with open(SIDES[side], encoding="utf-8") as fh:
        return json.load(fh)


def problems(reg: dict, side: str = "desktop") -> list[str]:
    cmds = set(cov.cli_commands(cov.CLIS[side]))
    bad = []
    for key, v in reg.items():
        kind, _, rest = v.partition(":")
        if kind not in KINDS or not rest.strip():
            bad.append(f"{key!r}: 值要写成 cmd:<命令> / skip:<原因> / todo:<打算>,现在是 {v!r}")
        elif kind == "cmd" and rest.split()[0] not in cmds:
            bad.append(f"{key!r}: 指向不存在的命令 {rest.split()[0]!r}")
    return bad


def render(regs: dict[str, dict]) -> str:
    out = ["# 界面功能清单", "", "> 由 `tools/ui_inventory.py report` 从 `tests/ui_inventory*.json` 生成,不要手改。", ""]
    for side, reg in regs.items():
        n = {k: sum(v.startswith(k + ":") for v in reg.values()) for k in KINDS}
        out += [f"## {TITLES[side]}", "", f"共 {len(reg)} 个控件:有命令 {n['cmd']},不做 {n['skip']},待做 {n['todo']}。", ""]
        for kind, title in (("cmd", "有对应命令"), ("todo", "待做"), ("skip", "不做,以及为什么")):
            rows = [(k, v.partition(":")[2]) for k, v in sorted(reg.items()) if v.startswith(kind + ":")]
            if rows:
                out += [f"### {TITLES[side]}:{title}", "", "| 界面上的控件 | " + ("命令" if kind == "cmd" else "说明") + " |", "|---|---|"]
                out += [f"| {k.replace('|', '/')} | {'`' + v + '`' if kind == 'cmd' else v} |" for k, v in rows] + [""]
    return "\n".join(out)


def scan_web() -> dict[str, str]:
    """网页版:每区开一个自己的标签(冷加载 20 秒以上,逐个等太慢),扫完关掉,不碰用户的标签。"""
    import area_engine as ae
    import chrome_as as c
    import cli_guard
    cli_guard.deadline("scan web", 600)
    found: dict[str, str] = {}
    pw, b, pg0 = c._page("quicksight")
    ctx = pg0.context
    areas = list(dict.fromkeys(c.AREA_ALIAS[a] for a in (*c.AREAS, "skills", "plugins", "knowledge", "brand", "connections", "datasources")))

    def take(pg, where: str, names=()) -> None:
        got = pg.evaluate(JS_SCAN)
        # 右侧会话面板的标签页写着打开的 App / 文件名,不在行里:从「X 的操作」取出 X 一并抹掉
        opened = {m[1] for x in got if (m := re.match(r"^\w+\|(.+?) +的操作$", x))}
        for x in got:
            side, _, label = x.partition("|")
            t = normalize(label, [*(names if side == "row" else []), *opened])
            if t and t != "<名字>" and len(t) < 60:
                found.setdefault(t, where)

    try:
        for i in range(0, len(areas), 5):
            tabs = []
            for slug in areas[i:i + 5]:
                p = ctx.new_page()
                p.goto(c.WEB_BASE + slug, wait_until="commit")
                tabs.append((slug, p))
            for slug, p in tabs:
                print(f"  · {slug}", file=sys.stderr, flush=True)
                try:
                    p.wait_for_load_state("domcontentloaded")
                    rs = ae.settled_rows(p)
                    take(p, slug, [r["name"] for r in rs])
                    k = next((n for n, r in enumerate(rs) if r["hasMenu"]), None)
                    if k is not None:
                        for x in ae.open_row_menu(p, k):
                            found.setdefault("菜单:" + normalize(x.split("\n")[0].split(",")[0], []), slug)
                except ae.AreaError as e:
                    print(f"  ! {slug}:{e}(这一区没扫全)", file=sys.stderr)
                finally:
                    p.close()
        # 控制面板详情页:只收工具栏(图表里的按钮和工作表名字是内容)
        p = ctx.new_page()
        p.goto(c.WEB_BASE + "dashboards", wait_until="domcontentloaded")
        ae.settled_rows(p)
        href = p.evaluate("() => (document.querySelector('[data-qc-row] a[href]') || {}).href || null")
        if href:
            p.goto(href, wait_until="commit")
            p.locator("[data-automation-id=analysis_navbar_export]").wait_for(state="visible", timeout=60000)
            for t in p.evaluate(JS_TOOLBAR):
                found.setdefault("控制面板:" + t, "dashboard")
        p.close()
        p = ctx.new_page()
        p.goto(c.WEB_BASE + "chat", wait_until="domcontentloaded")
        p.locator("[data-automation-id=chat-message-input]").first.wait_for(state="visible", timeout=40000)
        p.wait_for_timeout(3000)
        take(p, "chat")
        p.close()
    finally:
        c._close(pw, b)
    return found


def scan() -> dict[str, str]:
    """真机逐区扫。返回 {控件: 首次出现的区}。"""
    import area_engine as ae
    import quick_ctl as q
    from chat_dom import CHAT_ROW
    found: dict[str, str] = {}
    pw, b, pg = q._page()

    def take(where: str) -> None:
        names = [r["name"] for r in ae.rows(pg)] + [h["title"] for h in q._history(pg)]
        for x in pg.evaluate(JS_SCAN):
            side, _, label = x.partition("|")
            t = normalize(label, names if side == "row" else [])
            if where == "brand" and not t.startswith("Search"):
                continue             # 这一区的标签页是各素材库的名字,是内容不是控件
            if t and t != "<名字>" and len(t) < 70:
                found.setdefault(t, where)

    def menu(where: str, items) -> None:
        for x in items:
            found.setdefault("菜单:" + normalize(x.split("\n")[0].split(",")[0], []), where)

    try:
        q._nav(pg, "Chat")
        pg.wait_for_timeout(1500)
        take("chat")
        hist = q._history(pg)
        if hist:
            row = pg.locator(CHAT_ROW).first
            row.hover()
            row.get_by_role("button", name="More", exact=True).click()
            pg.wait_for_timeout(700)
            menu("chat", pg.evaluate(ae.JS_MENU_ITEMS))
            pg.keyboard.press("Escape")
        for area in q.AREA_ROUTES:
            q._goto_area(pg, area)
            rs = ae.settled_rows(pg)
            take(area)
            k = next((i for i, r in enumerate(rs) if r["hasMenu"]), None)
            if k is not None:
                menu(area, ae.open_row_menu(pg, k))
                pg.keyboard.press("Escape")
        for t in ("calendar", "todos"):
            q._goto_area(pg, "feed")
            pg.evaluate("t => document.querySelector(`[data-automation-id=feed-tab-${t}]`).click()", t)
            pg.wait_for_timeout(2000)
            take(t)
        for sub in q.SETTINGS_TABS:
            q._open_settings_tab(pg, sub)
            pg.wait_for_timeout(700)
            take("settings/" + sub)
        for tab in ("Knowledge graph", "Memories"):
            q._context_tab(pg, tab)
            take("context/" + tab)
        q._open_pane(pg)
        take("data pane")
        q._close_pane(pg)
        q._nav(pg, "Chat")
    finally:
        b.close()
        pw.stop()
    return found


def main() -> int:
    a = sys.argv[1:]
    if a and a[0] == "scan" and a[1:] in ([], ["web"]):
        side = "web" if a[1:] else "desktop"
        reg, found = load(side), scan_web() if side == "web" else scan()
        new = {k: v for k, v in found.items() if k not in reg}
        gone = [k for k in reg if k not in found]
        print(f"扫到 {len(found)} 个控件;登记 {len(reg)};没登记 {len(new)};登记了但这次没看到 {len(gone)}(随内容出现,不算错)")
        for k, w in sorted(new.items()):
            print(f"  + {k}   ← {w}")
        return 1 if new else 0
    regs = {side: load(side) for side in SIDES}
    if a == ["report"]:
        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write(render(regs))
        print(f"→ {REPORT}")
        return 0
    if a == ["--check"]:
        bad = [f"[{side}] {x}" for side, reg in regs.items() for x in (problems(reg, side) or ([] if reg else ["登记表是空的"]))]
        if not os.path.exists(REPORT) or open(REPORT, encoding="utf-8").read() != render(regs):
            bad.append("docs/ui-inventory.md 与登记表不一致,先跑 report")
        print("\n".join(bad) or f"✓ 界面清单 {sum(map(len, regs.values()))} 条一致")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
