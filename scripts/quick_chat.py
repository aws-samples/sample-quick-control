#!/usr/bin/env python3
"""quick_chat.py — 桌面端「当前对话」里的细活:来源、上下文用量、回顾、线程、改写重跑、斜杠命令、待批准。由 quick_ctl.py 分发。

铁律:待批准只列不点(允许 / 拒绝永远由人决定);压缩上下文会丢细节 ⇒ 要 --yes。
"""
from __future__ import annotations

import re
import time

import area_engine as ae
import quick_ctl as q

THREAD_BOX = "textarea[placeholder='Reply in thread...']"
JS_THREAD = r"""() => { const t = document.querySelector("textarea[placeholder='Reply in thread...']");
  const d = t && t.closest('[class*=_dockContent]'); if (!d) return null;
  return [...d.querySelectorAll('.message')].map(e => ({mine: e.classList.contains('user'), live: e.classList.contains('streaming'),
    text: [...e.querySelectorAll('.message-content')].map(x => x.innerText).join('\n').trim() || e.innerText.trim()})) }"""
JS_CLOSE = r"""names => { const b=[...document.querySelectorAll('button')].filter(e=>names.includes(e.getAttribute('aria-label'))&&e.getBoundingClientRect().width).pop();
  if (b) b.click(); return !!b }"""
JS_RECAP = """() => { const p=document.querySelector('[data-recap-state]'); return p ? [p.getAttribute('data-recap-state'), p.innerText] : null }"""
JS_SOURCES = r"""() => { const h=[...document.querySelectorAll('*')].filter(e=>e.children.length===0&&e.textContent.trim()==='Sources'&&!e.closest('.message')&&e.getBoundingClientRect().width).pop();
  let p=h; while (p && !p.querySelector('[aria-label="Close panel"]')) p=p.parentElement; return p ? p.innerText : null }"""
JS_APPROVALS = r"""() => { const d=[...document.querySelectorAll('[role=dialog],[data-slot^=popover]')].filter(e=>/^Mission control/.test(e.innerText||'')).pop(); if (!d) return null;
  return [...d.querySelectorAll('button[aria-label^="Open in chat: "]')].map(b => { let c=b;
    while (c.parentElement && c.parentElement !== d && c.parentElement.querySelectorAll('button[aria-label^="Open in chat: "]').length === 1) c=c.parentElement;
    return {chat: b.getAttribute('aria-label').slice(14), text: c.innerText, ask: [...c.querySelectorAll('button')].some(x => /^Deny$/.test(x.innerText.trim()))} }) }"""


def usage_line(label: str, popover: str) -> str:
    """「Context usage 8.6 percent」+ 浮层「76.4% remaining until auto-summarize.」→ 一行(纯函数)。"""
    used = re.search(r"([\d.]+) percent", label or "")
    left = re.search(r"([\d.]+)% remaining", popover or "")
    if not used:
        raise ae.AreaError(f"读不出上下文用量:{label!r}")
    return f"已用 {used[1]}%" + (f",距自动压缩还剩 {left[1]}%" if left else "")


def approval_lines(items: list[dict]) -> list[str]:
    """每条待批准一行「对话 ⇥ 要批准的事」;没有 Deny 按钮的不是待批准(纯函数)。"""
    out = []
    for x in items:
        if x["ask"]:
            what = next((t.strip() for t in x["text"].split("\n") if t.strip()), "")
            out.append(f"{x['chat']}\t{what}")
    return out


def _usage_popover(pg):
    b = pg.locator("button[aria-label^='Context usage']:visible")
    if not b.count():
        raise ae.AreaError("没有上下文用量按钮(空对话没有;先 open-chat)")
    label = b.first.get_attribute("aria-label")
    b.first.click()
    pop = pg.locator("[role=dialog]:visible,[data-slot^=popover]:visible").filter(has_text="remaining until")
    pop.last.wait_for(state="visible", timeout=5000)
    return label, pop.last


def context_usage(pg) -> None:
    label, pop = _usage_popover(pg)
    print(usage_line(label, pop.inner_text()))
    pg.keyboard.press("Escape")


def compact(pg, yes: bool) -> None:
    if not yes:
        raise ae.AreaError("压缩后前文只剩摘要,细节找不回来;确认后加 --yes", 2)
    label, pop = _usage_popover(pg)
    pop.get_by_role("button", name="Summarize now").click()
    pg.keyboard.press("Escape")
    q._wait_idle(pg, 180)
    now = pg.locator("button[aria-label^='Context usage']:visible").first.get_attribute("aria-label")
    print(f"✓ 已压缩:{usage_line(label, '')} → {usage_line(now, '')}")


def _run_slash(pg, cmd: str) -> None:
    box = q._inp(pg).first
    if (box.input_value() or "").strip():
        raise ae.AreaError("输入框里有没发出的草稿,没有动它;确认不要了就先 clear-input", 2)
    box.click()
    box.press_sequentially(cmd, delay=30)
    pg.wait_for_timeout(800)


def _slash_options(pg) -> list[str]:
    return [x for x in pg.evaluate("() => [...document.querySelectorAll('[role=option]')].filter(e=>!e.closest('nav')).map(e=>e.innerText.trim().replace(/\\s*\\n\\s*/g,'  '))")
            if x.startswith("/")]


def slash(pg) -> None:
    """列出这台机器上能用的斜杠命令(装了什么技能就多什么)。"""
    _run_slash(pg, "/")
    try:
        got = _slash_options(pg)
    finally:
        q._inp(pg).first.fill("")
    if not got:
        raise ae.AreaError("打了 / 之后没有出现命令列表")
    print("\n".join(got))


def recap(pg) -> None:
    if not pg.locator(".message").count():
        raise ae.AreaError("当前没有打开的对话;先 open-chat", 2)
    _run_slash(pg, "/recap")
    if not any(re.match(r"/recap\b", x) for x in _slash_options(pg)):
        q._inp(pg).first.fill("")
        raise ae.AreaError("这个版本没有 /recap", q.EXIT_MOVED)
    pg.evaluate("() => document.querySelectorAll('[data-recap-state]').forEach(e => e.removeAttribute('data-recap-state'))")
    q._inp(pg).first.press("Enter")
    for _ in range(60):
        pg.wait_for_timeout(500)
        r = pg.evaluate(JS_RECAP)
        if r and r[0] == "ready":
            print(re.sub(r"^Recap\s*", "", r[1]).strip())
            return
    raise ae.AreaError("30 秒内没有生成回顾", q.EXIT_RETRY)


def sources(pg) -> None:
    pill = pg.locator(".message.assistant .sources-pill button:visible")
    if not pill.count():
        print("(这个对话的回复没有标来源)")
        return
    pill.last.evaluate("b => b.click()")
    for _ in range(12):
        pg.wait_for_timeout(400)
        t = pg.evaluate(JS_SOURCES)
        if t and len(t.strip().split("\n")) > 1:
            print("\n".join(x for x in t.split("\n") if x.strip()))
            pg.evaluate(JS_CLOSE, ["Close panel"])
            return
    raise ae.AreaError("点了来源,右侧面板没有内容")


def session_tabs(pg) -> None:
    b = pg.get_by_role("button", name="Session tabs", exact=True)
    if not b.count():
        raise ae.AreaError("没有 Session tabs 按钮(先打开一个对话)")
    was_open = pg.locator("button[aria-label='Close sidebar']:visible").count() > 0
    if not was_open:
        b.first.evaluate("b => b.click()")
        pg.wait_for_timeout(1200)
    tabs = pg.evaluate("""() => { const c=[...document.querySelectorAll('button[aria-label="Close sidebar"]')].pop(); let p=c;
      while (p && !p.querySelector('[role=tab],[aria-label="Close tab"]') && !/No tabs open/.test(p.innerText||'')) p=p.parentElement;
      if (!p) return null; return [...p.querySelectorAll('[role=tab]')].map(e=>e.innerText.trim().split('\\n')[0]).filter(Boolean) }""")
    if not was_open:
        pg.evaluate(JS_CLOSE, ["Close sidebar"])
    if tabs is None:
        raise ae.AreaError("打开了 Session tabs,但认不出里面的结构")
    print("\n".join(tabs) or "(没有打开的文件)")


def approvals(pg) -> None:
    """列出在等人批准的对话和内容。只列:允许 / 拒绝要人自己点。"""
    pg.locator("[data-automation-id=nav-mission-control-popover]").evaluate("b => b.click()")
    items = None
    for _ in range(12):
        pg.wait_for_timeout(500)
        now = pg.evaluate(JS_APPROVALS)
        if now is not None and now == items:
            break
        items = now
    pg.keyboard.press("Escape")
    if items is None:
        raise ae.AreaError("Mission Control 浮层没有打开")
    print("\n".join(approval_lines(items)) or "(没有待批准的)")


def msg_reply(pg, text: str) -> None:
    """在线程里回复最后一条回复,等回答并打印,关掉线程面板。"""
    if not pg.locator(THREAD_BOX).count():
        if not q._act_in(pg, ".message.assistant", "Reply in thread"):
            raise ae.AreaError("最后一条回复上没有 Reply in thread")
        pg.locator(THREAD_BOX).wait_for(state="visible", timeout=5000)
    box = pg.locator(THREAD_BOX)
    if (box.input_value() or "").strip():
        raise ae.AreaError("线程输入框里有没发出的草稿,没有动它", 2)
    box.fill(text)
    box.press("Enter")
    prev, calm, t0 = None, 0, time.time()
    while time.time() - t0 < 240:
        pg.wait_for_timeout(1500)
        now = pg.evaluate(JS_THREAD) or []
        calm = calm + 1 if now == prev and not q._generating(pg) and not any(m["live"] for m in now) else 0
        prev = now
        out = q.reply_to(text, now)
        if calm >= 3 and out:
            print(out)
            pg.evaluate(JS_CLOSE, ["Close panel"])
            return
    raise ae.AreaError("240 秒内线程里没有等到完整回答", q.EXIT_RETRY)


def msg_edit(pg, text: str) -> None:
    """把最后一条我发的消息改成 text 并重跑,打印新回答。"""
    if not q._act_in(pg, ".message.user", "Edit message"):
        raise ae.AreaError("最后一条用户消息上没有 Edit message")
    box = pg.locator("textarea.message-edit-textarea").last
    box.wait_for(state="visible", timeout=5000)
    box.fill(text)
    # 文字没变时按钮叫 Rerun,改了就叫 Save & Submit(真机 2026-12-24)
    pg.locator(".message.user").last.get_by_role("button", name=re.compile(r"^(Rerun|Save & Submit)$")).click(timeout=5000)
    pg.wait_for_timeout(1500)
    out = q.reply_to(text, q._wait_idle(pg))
    if not out:
        raise ae.AreaError("重跑结束了,但没有出现新的回复")
    print(out)


COMMANDS = ("context-usage", "compact", "slash", "recap", "sources", "session-tabs", "approvals")


def dispatch(c: str, a: list[str]) -> None:
    pw, b, pg = q._page()
    try:
        if c == "compact":
            compact(pg, "--yes" in a)
        elif c in ("msg-reply", "msg-edit"):
            {"msg-reply": msg_reply, "msg-edit": msg_edit}[c](pg, a[0])
        else:
            {"context-usage": context_usage, "slash": slash, "recap": recap, "sources": sources,
             "session-tabs": session_tabs, "approvals": approvals}[c](pg)
    except ae.AreaError as e:
        q._fail(str(e), e.code)
    finally:
        b.close()
        pw.stop()
