#!/usr/bin/env python3
"""quick_watch.py — 桌面端:所有对话的状态、在对话间前后切换、把窗口叫到前台、例程、Feed 卡片的完成 / 撤销。由 quick_ctl.py 分发。

status-all / focus / open-chat --next|--prev 的想法来自 aws-samples PR #6(hydrant25,给 Stream Deck 一类的外部看板用);
那一版按 CSS 类名和网址里的标题片段认对话,这里改成读界面自己标的 id 与状态。
"""
from __future__ import annotations

import json
import re
import subprocess

import area_engine as ae
import quick_ctl as q
from chat_dom import JS_CHATS, chat_row, chats, switch_chat

JS_QUESTION = """() => { const m = [...document.querySelectorAll('.message')].pop(); if (!m) return false;
  const o = [...m.querySelectorAll('[data-automation-id=decision-option]')];
  return o.length > 0 && !o.some(x => x.disabled || x.getAttribute('aria-checked') === 'true') }"""
STATES = {"approval": "needs_input", "queued": "queued", "running": "thinking", "unread": "unread", "": "idle"}


def state_of(mark: str, active: bool, generating: bool, question: bool) -> str:
    """一个对话的状态(纯函数)。打开着的那个能看得更细:正在写 / 有没回答的选择题 / 已写完(done)。等人的事优先。"""
    if mark == "approval" or (active and question):
        return "needs_input"
    if active and generating:
        return "thinking"
    s = STATES[mark]
    return "done" if active and s in ("idle", "unread") else s


def neighbour(ids: list[str], active: str | None, step: int) -> str | None:
    """列表里前 / 后一个对话,到头绕回;当前不在列表里 ⇒ 从头 / 尾开始。纯函数。"""
    if not ids:
        return None
    if active not in ids:
        return ids[0 if step > 0 else -1]
    return ids[(ids.index(active) + step) % len(ids)]


def _with_state(pg, rows: list[dict]) -> list[dict]:
    gen, ask = q._generating(pg), pg.evaluate(JS_QUESTION)
    return [{"id": r["id"], "title": r["title"], "active": r["active"], "state": state_of(r["mark"], r["active"], gen, ask)} for r in rows]


def active_chat(pg) -> dict | None:
    """打开着的对话(标题 + 状态);不在任何对话里(新对话、别的页面)⇒ None。看板会反复问 status,所以先看页面里现成的行。"""
    rows = pg.evaluate(JS_CHATS)
    if not any(r["active"] for r in rows) and "/chat/" in q._href(pg):
        rows = chats(pg)                      # 当前这行滚出了可见范围
    return next((r for r in _with_state(pg, rows) if r["active"]), None)


def pick_states(rows: list[dict], wanted: list[str]) -> list[dict]:
    """--chats 点名的几个,按点名顺序;认整名或 id。没有的给 found: false,同名的每个都给(带 id,分得开)。纯函数。"""
    if not wanted:
        return rows
    out = []
    for w in wanted:
        hit = [r for r in rows if w in (r["id"], r["title"])]
        out += [{**r, "found": True} for r in hit] or [{"id": None, "title": w, "active": False, "state": None, "found": False}]
    return out


def status_all(pg, wanted: list[str]) -> None:
    q._clear_chat_search(pg)
    print(json.dumps({"connected": True, "chats": pick_states(_with_state(pg, chats(pg)), wanted)}, ensure_ascii=False))


def step_chat(pg, step: int) -> None:
    q._clear_chat_search(pg)
    rows = [r for r in chats(pg) if r["id"]]
    to = neighbour([r["id"] for r in rows], next((r["id"] for r in rows if r["active"]), None), step)
    if to is None:
        raise ae.AreaError("没有历史对话")
    title = next(r["title"] for r in rows if r["id"] == to)
    if len(rows) > 1 and not switch_chat(pg, to, lambda: q._click(chat_row(pg, to), title)):
        raise ae.AreaError(f"点了『{title}』,20 秒内没等到它的内容", 5)
    print(f"✓ 打开『{title}』")


def focus() -> None:
    """把 Quick 窗口叫到前台。唯一会抢前台的命令,别的命令都在后台做事。"""
    r = subprocess.run(["open", "-a", q.APP_NAME], capture_output=True, text=True)
    if r.returncode:
        q._fail(f"没能把 {q.APP_NAME} 叫到前台:{r.stderr.strip()[:120]}")
    print(f"✓ {q.APP_NAME} 已在前台")


# ───────── 例程 ─────────
def _routine_row(pg, name: str) -> tuple[int, str]:
    i = ae.locate(pg, name)
    return i, ae._row(pg, i).inner_text()


def run_result(card: str) -> str:
    """例程卡片最后一行 = 最近一次运行的结果(「Completed just now」「No runs yet」)。纯函数。"""
    return next((x.strip() for x in reversed(card.split("\n")) if x.strip()), "")


def _toast(pg, name: str) -> str:
    """点 Run 之后 Quick 弹的那句话(「Running X now.」或「Couldn't run X. …」);10 秒没有 ⇒ 空。"""
    for _ in range(25):
        pg.wait_for_timeout(400)
        for t in pg.locator("[role=status],[role=alert],[data-sonner-toast]").all_inner_texts():
            if name in t and re.match(r"Running|Couldn.t run", t.strip()):
                return " ".join(t.split())
    return ""


def run_routine(pg, name: str, yes: bool, wait: bool, timeout_s: int = 600) -> None:
    """立刻跑一次例程。它会真的做事(发邮件、写数据),所以要 --yes。--wait 等到跑完并报结果。"""
    if not yes:
        raise ae.AreaError("run-routine 会真的执行这个例程,确认后加 --yes", 2)
    q._goto_area(pg, "routines")
    _routine_row(pg, name)                                                 # 名字不对就在这里报(整名、唯一)
    btn = pg.get_by_role("button", name=f"Run {name} now", exact=True)
    if btn.count() != 1:
        raise ae.AreaError(f"『{name}』没有可点的 Run 按钮(可能正在跑)", 5)
    for k in range(3):
        ae._dom_click(btn)
        said = _toast(pg, name)
        if said.startswith("Running"):
            break
        if not said:
            raise ae.AreaError(f"点了 Run,10 秒内没看到「Running {name} now.」")
        if k < 2:                       # 刚建好的例程后台还没同步,会说「Couldn't run …」(真机 2026-12-25)。它明说没跑起来,再点不会跑两遍
            pg.wait_for_timeout(6000)
    else:
        raise ae.AreaError(f"Quick 说没跑起来(试了 3 次):{said}", 5)
    print(f"✓ 『{name}』开始跑了")
    if not wait:
        return
    for _ in range(timeout_s // 2):                                        # 跑的时候 Run 按钮不在,跑完回来
        pg.wait_for_timeout(2000)
        if btn.count():
            res = run_result(_routine_row(pg, name)[1])
            if not res.startswith("Completed"):
                raise ae.AreaError(f"『{name}』跑完了,结果是:{res}")
            print(f"✓ {res}")
            return
    raise ae.AreaError(f"{timeout_s}s 还没跑完,它仍在后台跑", 5)


def create_routine(pg, name: str, text: str, at: str, yes: bool) -> None:
    """建一个每天定时跑的例程。建好就生效、到点自己跑,所以要 --yes。"""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        raise ae.AreaError(f"时间要写成 HH:MM(24 小时制),收到 {at!r}", 2)
    if not yes:
        raise ae.AreaError(f"建好后每天 {at} 会自动跑,确认后加 --yes", 2)
    q._goto_area(pg, "routines")
    if name in [r["name"] for r in ae.settled_rows(pg)]:
        raise ae.AreaError(f"已经有叫『{name}』的例程", 2)
    pg.locator("main").get_by_role("button", name="Create", exact=True).first.click()
    pg.get_by_role("menuitem", name=re.compile("^Manually")).first.click()
    dlg = pg.get_by_role("dialog").filter(has=pg.get_by_role("textbox", name="Instructions"))
    try:
        dlg.get_by_text("New schedule routine", exact=True).last.click()
        dlg.get_by_role("textbox", name="Name", exact=True).fill(name)
        pg.keyboard.press("Tab")
        dlg.get_by_label("Time of day").fill(at)
        dlg.get_by_role("textbox", name="Instructions").click()
        pg.keyboard.insert_text(text)
        pg.wait_for_timeout(500)
        ae._dom_click(dlg.get_by_role("button", name="Create", exact=True))
        dlg.wait_for(state="hidden", timeout=15000)
    except Exception as e:
        if dlg.count():
            ae._dom_click(dlg.get_by_role("button", name="Cancel", exact=True))      # 不留一个挡路的对话框
        raise ae.AreaError(f"表单没提交成功,已取消({type(e).__name__}: {str(e).splitlines()[0][:100]})") from e
    card = _routine_row(pg, name)[1]
    print("✓ 已建例程:" + " · ".join(x.strip() for x in card.split("\n") if x.strip()))


# ───────── Feed 卡片:完成 / 撤销 ─────────
DONE, UNDO = "Mark as done", "Mark as unresolved"


def _cards(pg, kw: str, button: str) -> list[tuple[int, str]]:
    """含 kw、且带这个按钮的卡片:[(行号, 名字)]。"""
    out = []
    for i, r in enumerate(ae.settled_rows(pg)):
        row = ae._row(pg, i)
        if kw.lower() in row.inner_text().lower() and row.get_by_role("button", name=button, exact=True).count():
            out.append((i, r["name"]))
    return out


def _resolved_filter(pg, on: bool) -> bool:
    """Feed 的「Resolved」筛选开 / 关,返回原来的状态。Quick 会记住它,所以用完要还原。"""
    btn = pg.locator("main").get_by_role("button", name=re.compile(r"^Filters")).first
    ae._dom_click(btn)
    sw = pg.locator("[data-slot=field]").filter(has_text=re.compile(r"^\s*Resolved\s*$")).get_by_role("switch").first
    sw.wait_for(state="visible", timeout=6000)
    was = sw.get_attribute("aria-checked") == "true"
    if was != on:
        ae._dom_click(sw)
        pg.wait_for_timeout(800)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(800)
    return was


def feed_done(pg, kw: str, undo: bool) -> None:
    """把含 kw 的那一张卡标记完成;--undo 撤销。没有 / 多于一张 ⇒ 不点。"""
    q._goto_area(pg, "feed")
    button = UNDO if undo else DONE
    was = _resolved_filter(pg, True) if undo else None
    try:
        hits = _cards(pg, kw, button)
        if len(hits) != 1:
            raise ae.AreaError(f"含『{kw}』的卡有 {len(hits)} 张(应为 1)" + "".join(f"\n  {n}" for _, n in hits[:6]), 2 if hits else 1)
        i, name = hits[0]
        ae._dom_click(ae._row(pg, i).get_by_role("button", name=button, exact=True))
        for _ in range(12):
            pg.wait_for_timeout(500)
            if not _cards(pg, name, button):
                print(f"✓ {'已撤销完成' if undo else '已标记完成'}:{name[:60]}" + ("" if undo else "(撤销:同一条命令加 --undo)"))
                return
        raise ae.AreaError(f"点了 {button},卡片没有变化")
    finally:
        if was is False:
            _resolved_filter(pg, False)


def dispatch(c: str, a: list[str]) -> None:
    pos = [x for x in a if not x.startswith("--")]
    need = {"run-routine": 1, "create-routine": 2, "feed-done": 1}.get(c, 0)
    try:
        if len(pos) < need:
            raise ae.AreaError(f"{c} 要 {need} 个参数,收到 {len(pos)} 个", 2)
        if c == "focus":
            focus()
            return
        pw, b, pg = q._page()
        try:
            if c == "status-all":
                status_all(pg, pos if "--chats" in a else [])
            elif c == "open-chat":
                step_chat(pg, 1 if "--next" in a else -1)
            elif c == "run-routine":
                run_routine(pg, pos[0], "--yes" in a, "--wait" in a)
            elif c == "create-routine":
                create_routine(pg, pos[0], pos[1], a[a.index("--at") + 1] if "--at" in a[:-1] else "09:00", "--yes" in a)
            elif c == "feed-done":
                feed_done(pg, pos[0], "--undo" in a)
        finally:
            if c in ("run-routine", "create-routine"):
                ae.clear_search(pg)
            b.close()
            pw.stop()
    except ae.AreaError as e:
        q._fail(str(e), e.code)
