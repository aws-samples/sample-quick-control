#!/usr/bin/env python3
"""quick_more.py — 桌面端的零散动作:无痕对话、对话行菜单、待办、邮件回复草稿、批量登录连接器。由 quick_ctl.py 分发。

对外的一律不替人做最后一步:feed-reply 只填草稿,「Send」留给人点。
"""
from __future__ import annotations

import json
import re

import area_engine as ae
import quick_ctl as q
from chat_dom import chat_row

JS_INCOG = """() => { const b=[...document.querySelectorAll('button[aria-pressed]')].find(b=>/incognito/i.test(b.getAttribute('aria-label')||''));
  return b ? b.getAttribute('aria-pressed')==='true' : null }"""
JS_INCOG_CLICK = """() => [...document.querySelectorAll('button[aria-pressed]')].find(b=>/incognito/i.test(b.getAttribute('aria-label')||'')).click()"""


def incognito(pg, state: str) -> None:
    want = ae.on_off(state)
    q._nav(pg, "Chat")
    cur = None
    for _ in range(10):
        cur = pg.evaluate(JS_INCOG)
        if cur is not None:
            break
        pg.wait_for_timeout(500)
    if cur is None:
        raise ae.AreaError("没有无痕开关(它只在还没发消息的新对话里有)")
    if cur != want:
        pg.evaluate(JS_INCOG_CLICK)
        pg.wait_for_timeout(900)
    if pg.evaluate(JS_INCOG) != want:
        raise ae.AreaError(f"点了无痕开关,回读不是 {state}")
    print(f"✓ 无痕模式 {state}")


PIN_FLIP = {"Pin conversation": "Unpin conversation", "Unpin conversation": "Pin conversation"}


def _chat_menu(pg, title: str) -> list[str]:
    cid = q._pick_chat(pg, title, exact_only=True)["id"]
    for _ in range(4):   # 列表重排(新消息、改标题)会把刚弹出的菜单收走,读到空就重开(真机 2026-12-24)
        row = chat_row(pg, cid)
        row.hover()
        pg.wait_for_timeout(300)
        q._click(row.get_by_role("button", name="More", exact=True), "More")
        prev: list[str] = []
        for _ in range(8):
            pg.wait_for_timeout(350)
            items = [x for x in pg.evaluate(ae.JS_MENU_ITEMS) if x]
            if items and items == prev:
                return items
            prev = items
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(500)
    raise ae.AreaError(f"『{title}』的菜单打不开(试了 4 次)")


def chat_do(pg, title: str, item: str, yes: bool) -> None:
    """对话行菜单。Rename 走 rename-chat,Delete 走 delete-chat(各有自己的回读)。"""
    if ae.norm_item(item) in ("rename", "delete"):
        raise ae.AreaError("改名用 rename-chat,删除用 delete-chat", 2)
    if not ae.is_safe(item) and not yes:
        raise ae.AreaError(f"『{item}』会改动,需加 --yes", 2)
    items = _chat_menu(pg, title)
    hit = ae.pick_item(items, item)
    if hit is None:
        pg.keyboard.press("Escape")
        raise ae.AreaError(f"菜单里没有『{item}』;可选:{' | '.join(items)}", 2)
    ae._dom_click(pg.locator("[role^=menuitem]:visible").nth(items.index(hit)))
    pg.wait_for_timeout(1000)
    flip = PIN_FLIP.get(hit)
    if flip:   # 置顶要等后端,菜单晚几秒才翻面;不回读就报成功,下一条 Unpin 会找不到菜单项(真机 2026-12-24)
        for _ in range(8):
            now = _chat_menu(pg, title)
            pg.keyboard.press("Escape")
            if flip in now:
                break
            pg.wait_for_timeout(1500)
        else:
            raise ae.AreaError(f"点了『{hit}』,菜单一直没变成『{flip}』")
    print(f"✓ 『{title}』→ {item}")


def create_space(pg, name: str, desc: str = "") -> None:
    """Spaces 页的 Create → 对话框填名字 → 等跳进新空间的页面(地址变成 /spaces/<id>)。"""
    q._goto_area(pg, "spaces")
    btn = pg.locator("main").get_by_role("button", name="Create", exact=True)
    try:
        btn.first.wait_for(state="attached", timeout=15000)
    except Exception as e:
        raise ae.AreaError("Spaces 页没有 Create 按钮", q.EXIT_MOVED) from e
    ae._dom_click(btn)
    box = pg.get_by_placeholder("Name your space")
    try:
        box.wait_for(state="visible", timeout=6000)
    except Exception as e:
        raise ae.AreaError("点了 Create,没弹出命名框,没有建") from e
    box.fill(name)
    if desc:
        pg.get_by_placeholder("What's this space for?").fill(desc)
    start = pg.evaluate("() => location.href")
    if not pg.evaluate(ae.JS_CONFIRM, ["Create space", "Create"]):
        pg.keyboard.press("Escape")
        raise ae.AreaError("命名框里的 Create 点不下去,已取消")
    for _ in range(30):
        pg.wait_for_timeout(700)
        here = pg.evaluate("() => location.href")
        if here != start and name in pg.evaluate("() => document.body.innerText"):
            print(f"✓ 已建空间『{name}』→ {here}")
            return
    raise ae.AreaError("点了 Create,没有等到新空间的页面;先用 area spaces --search 看有没有建成,别直接重来")


def rename_chat(pg, title: str, new: str) -> None:
    old = q._pick_chat(pg, title, exact_only=True)["title"]        # 可以用 id 指定,而输入框里装的是标题
    items = _chat_menu(pg, title)
    if "Rename" not in items:
        raise ae.AreaError(f"菜单里没有 Rename:{' | '.join(items)}")
    ae._dom_click(pg.locator("[role^=menuitem]:visible").nth(items.index("Rename")))
    box = None
    for _ in range(20):   # 固定等 0.9s 时框还没出来(真机 2026-12-24)⇒ 轮询到 6s
        pg.wait_for_timeout(300)
        dlg = pg.locator("[role=dialog]:visible input:visible")
        cand = dlg.first if dlg.count() else pg.locator("nav input:focus").first
        if cand.count() and cand.input_value() == old:
            box = cand
            break
    if box is None:
        pg.keyboard.press("Escape")
        raise ae.AreaError("没找到装着旧标题的输入框,没有改")
    box.fill(new)
    box.press("Enter")
    for _ in range(12):
        pg.wait_for_timeout(500)
        if new in [h["title"] for h in q._history(pg)]:
            print(f"✓ 『{title}』→『{new}』")
            return
    raise ae.AreaError("改了名,Recents 里没看到新标题")


def _feed_tab(pg, tab: str) -> None:
    q._goto_area(pg, "feed")
    pg.evaluate("t => document.querySelector(`[data-automation-id=feed-tab-${t}]`).click()", tab)
    pg.wait_for_timeout(2500)


def _main(pg) -> str:
    return "\n".join(x for x in q._main_text(pg).split("\n") if x.strip())


def todos(pg, a: list[str]) -> None:
    """不带参数:列待办;add "<标题>" [备注]:加一条;done / delete "<完整标题>":按标题认唯一一条。都回读。"""
    _feed_tab(pg, "todos")
    if not a:
        print(_main(pg))
        return
    if a[0] not in ("add", "done", "delete") or len(a) < 2:
        raise ae.AreaError('用法: todos | todos add "<标题>" ["<备注>"] | todos done|delete "<完整标题>"', 2)
    if a[0] != "add":
        card = pg.locator("[data-automation-id=todo-card]").filter(has=pg.locator(f"span[title={json.dumps(a[1])}]"))
        n = card.count()
        if n != 1:
            raise ae.AreaError(f"标题恰好是『{a[1]}』的待办有 {n} 条(应为 1),没有动", 2)
        ae._dom_click(card.locator(f"[data-automation-id=todo-card-{'mark-done' if a[0] == 'done' else 'delete'}]"))
        d = ae._wait_dialog(pg, 1500)
        if d and a[0] == "delete" and "Delete" in d["buttons"]:
            pg.locator("[role=dialog]:visible,[role=alertdialog]:visible").last.get_by_role("button", name="Delete", exact=True).click()
        for _ in range(12):
            pg.wait_for_timeout(500)
            if not card.count():
                print(f"✓ 待办『{a[1]}』{'已完成' if a[0] == 'done' else '已删除'}")
                return
        raise ae.AreaError("点了之后这条待办还在")
    pg.evaluate("() => [...document.querySelectorAll('main button')].find(b => /Add to-do/.test((b.getAttribute('aria-label')||'')+b.innerText)).click()")
    box = pg.locator("[data-automation-id=add-todo-title]")
    box.wait_for(state="visible", timeout=8000)
    box.fill(a[1])
    if len(a) > 2:
        pg.locator("[data-automation-id=add-todo-notes]").fill(a[2])
    pg.locator("[role=dialog]:visible").last.get_by_role("button", name="Add to-do", exact=True).click()
    for _ in range(12):
        pg.wait_for_timeout(600)
        if not pg.evaluate(ae.JS_DIALOG) and a[1] in q._main_text(pg):
            print(f"✓ 已加待办『{a[1]}』")
            return
    raise ae.AreaError("提交后待办列表里没看到它")


def calendar(pg) -> None:
    _feed_tab(pg, "calendar")
    print("\n".join(x for x in pg.evaluate(
        "() => [...document.querySelectorAll('main button')].filter(b=>b.getBoundingClientRect().width>0)"
        ".map(b=>(b.getAttribute('aria-label')||b.innerText).trim())")
        if re.search(r"\d{1,2}:\d{2} [AP]M to \d{1,2}:\d{2} [AP]M", x)) or "(没有日程)")


def feed_reply(pg, card: str, text: str) -> None:
    """只填草稿:打开这张卡的 Reply 编辑器写进去,不点 Send。"""
    q._goto_area(pg, "feed")
    row = ae._row(pg, ae.locate(pg, card))
    btn = row.get_by_role("button", name="Reply", exact=True)
    if not btn.count():
        raise ae.AreaError("这张卡没有 Reply(不是邮件 / 消息)", 2)
    ae._dom_click(btn)
    fr = row.locator("iframe[data-draft-part=email-frame]")
    fr.wait_for(state="visible", timeout=10000)
    body = fr.content_frame.locator("[contenteditable=true],body").first
    # 空编辑区高度是 0,真实点击会等到超时(真机 2026-12-24)⇒ 直接聚焦,走编辑器自己的输入事件
    body.evaluate("(e, t) => { e.focus(); e.ownerDocument.execCommand('insertText', false, t) }", text)
    pg.wait_for_timeout(600)
    if text.split("\n")[0] not in body.inner_text():
        raise ae.AreaError("编辑器里没读到写进去的字")
    print("✓ 草稿已填,没有发送。看过之后在 Quick 里点 Send,或点 Discard 丢弃")


def connect_all(yes: bool) -> None:
    """依次给所有「需 Sign in」的连接器登录。一个失败不影响下一个,最后汇总;有失败退 1。"""
    pw, b, pg = q._page()
    try:
        need = [r.partition("  ")[2] for r in q._connectors_now(pg) if not r.startswith("connected")]
        q._close_pane(pg)
    finally:
        b.close()
        pw.stop()
    if not need:
        print("✓ 没有需要登录的连接器")
        return
    print(f"需登录 {len(need)} 个:{' | '.join(need)}")
    if not yes:
        raise ae.AreaError("会逐个完成真实授权(允许 Quick 以你的身份访问这些系统),确认后加 --yes", 2)
    bad = []
    for n in need:
        try:
            q.connect(n)
        except SystemExit as e:   # connect 失败时用退出码报告,原因它已经打印
            if e.code:
                bad.append(n)
    print(f"完成 {len(need) - len(bad)}/{len(need)}" + (f";未完成:{' | '.join(bad)}" if bad else ""))
    if bad:
        raise ae.AreaError("有连接器没登录成功", 1)


# 界面上的名字 → (设置子页, 类型)。界面语言不收:改了它,全部英文标签都会对不上
SETTINGS = {
    "Timezone": ("appearance", "combo"), "Default chat agent": ("chat", "combo"), "Dictation": ("chat", "switch"),
    "Voice mode": ("chat", "switch"), "Microphone": ("chat", "combo"), "Voice mode language": ("chat", "combo"),
    "Voice mode voice": ("chat", "combo"), "Personality": ("chat", "combo"), "Voice mode sensitivity": ("chat", "combo"),
    "Desktop notifications": ("general", "switch"), "Connect to my browser": ("general", "switch"),
    "Parallel tasks count": ("general", "number"), "Keep computer awake": ("general", "switch"),
    "Install updates automatically": ("general", "switch"),
}
NEEDS_YES = {("Connect to my browser", "on")}   # 打开后 Quick 能用你浏览器里的登录态


def _setting_el(pg, label: str):
    e = pg.locator(f'main [aria-label="{label}"]:visible').first
    e.wait_for(state="visible", timeout=8000)
    return e


def _setting_value(e, kind: str) -> str:
    if kind == "switch":
        return "on" if e.get_attribute("aria-checked") == "true" else "off"
    return e.evaluate("e => (e.value || e.innerText || '').trim()")


def setting(pg, pos: list[str], yes: bool) -> None:
    """不带参数:列全部;一个参数:读;两个参数:改(已是目标值不点),改完回读。"""
    if not pos:
        for label, (tab, kind) in SETTINGS.items():
            q._open_settings_tab(pg, tab)
            print(f"{label}\t{_setting_value(_setting_el(pg, label), kind)}")
        return
    label = ae.pick_item(list(SETTINGS), pos[0])
    if label is None:
        raise ae.AreaError(f"没有设置『{pos[0]}』;可选:{' | '.join(SETTINGS)}", 2)
    tab, kind = SETTINGS[label]
    q._open_settings_tab(pg, tab)
    e = _setting_el(pg, label)
    cur = _setting_value(e, kind)
    if len(pos) == 1:
        print(cur)
        return
    want = pos[1]
    if kind == "switch":
        want = "on" if ae.on_off(want) else "off"
    if (label, want) in NEEDS_YES and not yes:
        raise ae.AreaError(f"打开『{label}』会让 Quick 使用你浏览器里的登录态,需加 --yes", 2)
    if cur == want:
        print(f"✓ {label} 已是 {want}")
        return
    if kind == "switch":
        ae._dom_click(e)
    elif kind == "number":
        e.fill(want)
        e.press("Enter")
        e.press("Tab")
    else:
        e.click()
        if e.evaluate("e => e.tagName") == "INPUT":
            e.fill(want.split(" ")[0])
        pg.wait_for_timeout(900)
        opts = pg.locator("[role=option]:visible:not(nav *)")
        names = opts.evaluate_all("es => es.map(e => e.innerText.trim().split('\\n')[0])")   # 一次读完:列表会重绘,逐项读可能各等 30s
        if want not in names:
            pg.keyboard.press("Escape")
            raise ae.AreaError(f"没有『{want}』这一项;可选:{' | '.join(names[:20])}", 2)
        opts.nth(names.index(want)).click()
    pg.wait_for_timeout(1000)
    now = _setting_value(_setting_el(pg, label), kind)
    if now != want:
        raise ae.AreaError(f"改了『{label}』,回读是 {now!r}")
    print(f"✓ {label}: {cur} → {now}")


def dispatch(c: str, a: list[str]) -> None:
    pos = [x for x in a if x != "--yes"]
    yes = "--yes" in a
    need = {"incognito": 1, "chat-do": 2, "rename-chat": 2, "feed-reply": 2, "create-space": 1}.get(c, 0)
    try:
        if len(pos) < need:
            raise ae.AreaError(f"{c} 要 {need} 个参数,收到 {len(pos)} 个", 2)
        if c == "connect-all":
            connect_all(yes)
            return
        pw, b, pg = q._page()
        try:
            if c == "setting":
                setting(pg, pos, yes)
            elif c == "incognito":
                incognito(pg, pos[0])
            elif c == "chat-do":
                chat_do(pg, pos[0], pos[1], yes)
            elif c == "create-space":
                create_space(pg, pos[0], pos[1] if len(pos) > 1 else "")
            elif c == "rename-chat":
                rename_chat(pg, pos[0], pos[1])
            elif c == "todos":
                todos(pg, pos)
            elif c == "calendar":
                calendar(pg)
            elif c == "feed-reply":
                feed_reply(pg, pos[0], pos[1])
        finally:
            b.close()
            pw.stop()
    except ae.AreaError as e:
        q._fail(str(e), e.code)
