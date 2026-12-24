#!/usr/bin/env python3
"""web_chat.py — 网页版聊天(发 / 读 / 停 / 新开)与「用一句话创建」智能代理 / 技能 / 流程 / 例程 / 分析 / 研究。

由 chrome_as.py 分发。网页版聊天与桌面端是同一套组件(同名 data-automation-id),判完成也一样:看停止按钮。

创建为什么走对话:2026-12 起「创建」按钮一点就新开一个由对应 Builder 技能主持的对话,需求写在对话里。
所以 create = 点创建 → 等它问完 → 把描述发过去 → 打印回复。它再反问,就用 chat-send 接着答。
"""
from __future__ import annotations

import re
import sys
import time

import area_engine as ae
from web_urls import WEB_BASE

INPUT = "[data-automation-id=chat-message-input]"
CONV_RE = re.compile(r"conversationId=([0-9a-f-]{36})")
# 种类 → (区, 依次点的按钮;每一步给中英文候选)
CREATE = {
    "agent": ("customize?tab=agents", (("创建", "Create"), ("使用 AI 进行创作", "Create with AI", "From chat"))),
    "skill": ("customize?tab=skills", (("创建", "Create"), ("使用 AI 进行创作", "Create with AI", "From chat"))),
    "flow": ("customize?tab=flows", (("创建", "Create"),)),
    "routine": ("routines", (("创建", "Create"), ("通过对话", "From chat"))),
    "analysis": ("dashboards", (("生成分析", "Generate analysis"),)),
    "research": ("research", (("新研究", "New research"),)),
}
JS_BUSY = """() => [...document.querySelectorAll('button')].some(b => b.getBoundingClientRect().width > 0
  && /^(停止生成|Stop generating|Stop)$/.test((b.getAttribute('aria-label') || b.innerText || '').trim()))"""
# 聊天列 = 从输入框往上走到「再往上就包进左栏」为止
JS_CHAT = """() => { let p = document.querySelector('[data-automation-id=chat-message-input-container]'); if (!p) return null;
  while (p.parentElement && !p.parentElement.querySelector('[data-automation-id=left-nav]')) p = p.parentElement;
  return p.innerText }"""


def _die(msg: str, code: int = 1):
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(code)


def _text(pg) -> str:
    return "\n".join(x for x in (pg.evaluate(JS_CHAT) or "").split("\n") if x.strip())


def wait_idle(pg, timeout: float = 300) -> None:
    """等生成结束:先给 6 秒让它开始,再要求停止按钮连续 4 次不在且文字不变。超时退 1。"""
    t0, calm, last, seen = time.time(), 0, "", False
    while time.time() - t0 < timeout:
        pg.wait_for_timeout(1500)
        busy, now = pg.evaluate(JS_BUSY), pg.evaluate(JS_CHAT)
        seen = seen or busy
        calm = calm + 1 if not busy and now == last and (seen or time.time() - t0 > 6) else 0
        last = now
        if calm >= 4:
            return
    _die(f"{timeout:.0f}s 内没有生成完(用 chat-read 再看)")


def open_chat_page(pg, new: bool = False) -> None:
    if new or "/start/chat" not in pg.url:
        pg.goto(WEB_BASE + "chat", wait_until="domcontentloaded")
    try:
        pg.locator(INPUT).first.wait_for(state="visible", timeout=30000)
    except Exception as e:   # 只为把超时换成人话;类型写出来
        _die(f"聊天输入框没出现({type(e).__name__})")


def conversation(pg) -> str:
    m = CONV_RE.search(pg.url)
    return m[1] if m else ""


def send(pg, text: str, wait: bool = True) -> None:
    box = pg.locator(INPUT).first
    box.fill(text)
    if (box.input_value() or "") != text:
        _die("输入框里的内容与要发的不一致,没有发送")
    before = len(_text(pg))
    pressed = -9
    for k in range(120):
        # 没人接 Enter 的两种情形:页面刚打开;Quick 还在生成(创建技能的开场白分几段出,段间停止按钮会消失几秒)。
        # 输入框没清空 = 没发出去,再按不会发两遍。
        if k - pressed >= 6 and not pg.evaluate(JS_BUSY):
            box.press("Enter")
            pressed = k
        pg.wait_for_timeout(500)
        if not box.input_value():
            break
    else:
        box.fill("")   # 草稿会被 Quick 记住,别留给下一次
        _die("按了 Enter,输入框没有清空 —— 可能没发出去")
    if not wait:
        print(f"✓ 已发送(不等回复) conversation={conversation(pg)}")
        return
    wait_idle(pg)
    print(_text(pg)[max(0, before - 200):][-3000:])
    print(f"conversation={conversation(pg)}")


def _entry(pg, names):
    pat = re.compile(r"^\s*(" + "|".join(map(re.escape, names)) + r")")
    return pg.locator("button:visible:not(nav *),[role=menuitem]:visible").filter(has_text=pat)


def _click_any(pg, names) -> None:
    """真实点击:这几个入口不认 DOM click(真机 2026-12-24)。只点一次 —— 有的入口一点就新建,重试会建两份。"""
    loc = _entry(pg, names)
    for _ in range(30):
        if loc.count():
            loc.last.click(timeout=8000)
            pg.wait_for_timeout(1000)
            return
        pg.wait_for_timeout(700)
    _die(f"没找到按钮:{' / '.join(names)}")


def create(pg, kind: str, desc: str) -> None:
    if kind not in CREATE:
        _die(f"不会创建『{kind}』;可选:{' | '.join(CREATE)}", 2)
    if not desc.strip():
        _die("要写一句描述:它做什么、用哪些数据、输出什么", 2)
    slug, steps = CREATE[kind]
    pg.goto(WEB_BASE + slug, wait_until="domcontentloaded")
    ae.settled_rows(pg)          # 列表画完 = 页面的点击处理已挂上
    _click_any(pg, steps[0])
    if len(steps) == 2:          # 第一步只是展开菜单,没展开可以放心再点
        for _ in range(4):
            if _entry(pg, steps[1]).count():
                break
            pg.wait_for_timeout(1000)
            if not _entry(pg, steps[1]).count():
                _click_any(pg, steps[0])
        _click_any(pg, steps[1])
    if kind == "research":
        return _research(pg, desc)
    for _ in range(60):
        if conversation(pg):
            break
        pg.wait_for_timeout(500)
    else:
        _die("点了创建,30s 内没有进入新对话")
    wait_idle(pg)
    send(pg, desc)


def _research(pg, goal: str) -> None:
    box = pg.locator("textarea:visible").first
    box.wait_for(state="visible", timeout=40000)
    for _ in range(8):   # 新手引导浮层会盖住「开始研究」;它晚几秒才出来
        tour = pg.locator("button:visible").filter(has_text=re.compile(r"^\s*(全部关闭|Dismiss all|Close all)\s*$"))
        if tour.count():
            tour.first.click()
            pg.wait_for_timeout(600)
            break
        pg.wait_for_timeout(700)
    box.fill(goal)
    btn = pg.locator("button:visible").filter(has_text=re.compile(r"^\s*(开始研究|Start research)\s*$")).last
    for _ in range(20):
        if btn.count() and btn.is_enabled():
            break
        pg.wait_for_timeout(500)
    else:
        _die("填了研究目标,「开始研究」仍不可点")
    btn.click()
    for _ in range(60):
        pg.wait_for_timeout(1000)
        if not pg.url.rstrip("/").endswith("/prompt"):
            print(f"✓ 研究已开始(要跑几分钟到几十分钟): {pg.url}")
            return
    _die("点了「开始研究」,60s 内没有离开填写页")


HISTORY = "[data-automation-id=chat-history-item],[data-automation-id=chat-history-folder-item]"
JS_TITLES = f"""() => [...document.querySelectorAll('{HISTORY}')]
  .map(e => (e.querySelector('.history-item-title') || e).innerText.trim())"""


def titles(pg) -> list[str]:
    """最近对话的标题。列表比输入框晚到,冷加载超过 14 秒(真机 2026-12-24:曾把「没到」报成「没有」)。"""
    prev: list[str] = []
    for _ in range(50):
        now = pg.evaluate(JS_TITLES)
        if now and now == prev:
            return now
        prev = now
        pg.wait_for_timeout(700)
    return prev


def _history_row(pg, title: str):
    ts = titles(pg)
    if ts.count(title) != 1:
        _die(f"标题恰好是『{title}』的对话有 {ts.count(title)} 个(应为 1;先跑 chat-list)", 2)
    return pg.locator(HISTORY).nth(ts.index(title))


def delete_chat(pg, title: str) -> None:
    row = _history_row(pg, title)
    row.hover()
    row.locator("[data-automation-id=chat-history-more]").click()
    pg.wait_for_timeout(900)
    items = pg.evaluate(ae.JS_MENU_ITEMS)
    hit = ae.pick_item(items, "delete")
    if hit is None:
        _die(f"菜单里没有删除:{' | '.join(items)}")
    ae._click_item(pg, items.index(hit))
    d = ae._wait_dialog(pg, 5000)
    if not d or title not in d["text"]:
        _die("没有等到写着这个标题的确认框,没有删")
    ok = [x for x in d["buttons"] if ae.CONFIRM_RE.match(x)]
    if len(ok) != 1:
        _die(f"确认框里能当确认的按钮有 {len(ok)} 个(应为 1),没有删")
    pg.locator("[role=dialog]:visible,[role=alertdialog]:visible").last.get_by_role("button", name=ok[0], exact=True).click()
    for _ in range(15):
        pg.wait_for_timeout(600)
        if title not in pg.evaluate(JS_TITLES):
            print(f"✓ 已删除『{title}』")
            return
    _die("点了确认,对话仍在列表里")


def dispatch(pg, c: str, a: list[str]) -> None:
    if c == "chat-new":
        open_chat_page(pg, new=True)
        print("✓ 新对话")
    elif c == "chat-send":
        open_chat_page(pg)
        send(pg, a[0], wait="--no-wait" not in a)
    elif c == "chat-read":
        open_chat_page(pg)
        print(_text(pg))
    elif c == "chat-list":
        open_chat_page(pg)
        print("\n".join(titles(pg)) or "(35 秒内没读到任何历史对话)")
    elif c == "chat-open":
        open_chat_page(pg)
        _history_row(pg, a[0]).click()
        for _ in range(20):
            pg.wait_for_timeout(500)
            if conversation(pg):
                break
        print(f"✓ 打开『{a[0]}』 conversation={conversation(pg)}")
    elif c == "chat-delete":
        if "--confirm" not in a:
            _die("删除对话不可恢复,需加 --confirm", 2)
        open_chat_page(pg)
        delete_chat(pg, a[0])
    elif c == "chat-stop":
        if not pg.evaluate(JS_BUSY):
            _die("现在没有在生成")
        pg.locator("button[aria-label='停止生成']:visible,button[aria-label='Stop generating']:visible").first.click()
        for _ in range(20):
            pg.wait_for_timeout(500)
            if not pg.evaluate(JS_BUSY):
                print("✓ 已停止")
                return
        _die("点了停止,仍在生成")
    elif c == "create":
        create(pg, a[0], a[1] if len(a) > 1 else "")
