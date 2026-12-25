#!/usr/bin/env python3
"""web_chat.py — 网页版聊天(发 / 读 / 停 / 新开)与「用一句话创建」智能代理 / 技能 / 流程 / 例程 / 分析 / 研究。

由 chrome_as.py 分发。网页版聊天与桌面端是同一套组件(同名 data-automation-id),判完成也一样:看停止按钮。

创建为什么走对话:2026-12 起「创建」按钮一点就新开一个由对应 Builder 技能主持的对话,需求写在对话里。
所以 create = 点创建 → 等它问完 → 把描述发过去 → 打印回复。它再反问,就用 chat-send 接着答。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

import area_engine as ae
from chat_dom import CONV_ID, JS_CHATS, JS_MSGS, as_turns, chat_row, chats, export_markdown, reply_to, switch_chat
from cli_guard import EXIT_RETRY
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


def _squash(t: str) -> str:
    return re.sub(r"\s+", "", t)


def wait_messages(pg, tries: int = 50) -> None:
    """读 / 导出之前等消息画出来。冷加载时 chat-open 报了成功,页面还会短暂退回空白欢迎页,
    紧接着的 chat-read 读到 40 个字的欢迎页、照样退 0(真机 2026-12-25)。
    地址里没有对话 id 就是新对话,本来就没有消息,只等 2 秒。"""
    for i in range(tries):
        msgs = [m["text"] for m in pg.evaluate(JS_MSGS) if m["text"]]
        if msgs and _squash(msgs[-1])[:40] in _squash(_text(pg)):      # 消息已在页面里、而屏幕上还是欢迎页的瞬间也有(真机打点抓到)
            return
        if i >= 6 and "conversationId=" not in pg.url:
            return
        pg.wait_for_timeout(300)
    _die("对话已打开,15 秒内没有出现消息;稍后再试", 5)


def wait_idle(pg, timeout: float = 300) -> list[dict]:
    """等生成结束:先给 6 秒让它开始,再要求停止按钮连续 4 次不在、没有正在写的消息、内容不变。返回消息;超时退 5。"""
    t0, calm, last, seen = time.time(), 0, None, False
    while time.time() - t0 < timeout:
        pg.wait_for_timeout(1500)
        busy, now = pg.evaluate(JS_BUSY), pg.evaluate(JS_MSGS)
        busy = busy or any(m["live"] for m in now)
        seen = seen or busy
        calm = calm + 1 if not busy and now == last and (seen or time.time() - t0 > 6) else 0
        last = now
        if calm >= 4:
            return now
    _die(f"{timeout:.0f}s 内没有生成完(用 chat-read 再看)", EXIT_RETRY)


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


def send(pg, text: str, wait: bool = True, as_json: bool = False) -> None:
    box = pg.locator(INPUT).first
    had = (box.input_value() or "").strip()
    if had and had != text.strip():
        _die(f"输入框里有 {len(had)} 字没发出的草稿,没有动它;在网页上清掉再来", 2)
    box.fill(text)
    if (box.input_value() or "") != text:
        _die("输入框里的内容与要发的不一致,没有发送")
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
        print(json.dumps({"ok": True, "waited": False, "conversation": conversation(pg)}) if as_json
              else f"✓ 已发送(不等回复) conversation={conversation(pg)}")
        return
    out = reply_to(text, wait_idle(pg))
    if not out:
        _die("生成结束了,但没有出现新的回复")
    if as_json:
        print(json.dumps({"ok": True, "waited": True, "sent": text, "reply": out, "conversation": conversation(pg)}, ensure_ascii=False))
    else:
        print(f"{out}\nconversation={conversation(pg)}")


def attach(pg, path: str) -> None:
    """给下一条消息带上本地文件。输入框旁出现文件名才算成。"""
    path = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        _die(f"文件不存在:{path}", 2)
    name = os.path.basename(path)
    with pg.expect_file_chooser(timeout=10000) as fc:
        pg.locator("[data-automation-id=chat-attach]").first.click()
        pg.get_by_role("menuitem", name=re.compile(r"^(上传文件|Upload files)$")).first.click()
    fc.value.set_files(path)
    gone = pg.locator("button[aria-label='删除附件']:visible,button[aria-label^='Remove attachment']:visible")
    for _ in range(40):
        pg.wait_for_timeout(500)
        if gone.count() and name in _text(pg):
            print(f"✓ 已附上 {name}(随下一条 chat-send 发出)")
            return
    _die(f"选了文件,20 秒内输入框旁没出现 {name}")


def export(pg, path: str | None, tools: bool) -> None:
    path = os.path.expanduser(path or f"~/Downloads/quick-web-{time.strftime('%Y%m%d-%H%M%S')}.md")
    if os.path.exists(path):
        _die(f"{path} 已存在,不覆盖", 2)
    btn = pg.locator("button[aria-label='导出对话']:visible,button[aria-label='Export conversation']:visible")
    try:
        btn.first.wait_for(state="visible", timeout=15000)
    except Exception as e:
        _die(f"当前页没有导出按钮(先 chat-open 打开一个对话;{type(e).__name__})")
    n = export_markdown(pg, path, btn.first.click, tools)
    if not n:
        _die("选了 Markdown,9 秒内没有生成内容")
    print(f"✓ 已导出 {n} 字 → {path}")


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


def history(pg) -> list[dict]:
    """全部最近对话。列表比输入框晚到,冷加载超过 14 秒(真机 2026-12-24:曾把「没到」报成「没有」)。"""
    prev: list[dict] = []
    for _ in range(50):
        now = pg.evaluate(JS_CHATS)
        if now and now == prev:
            return chats(pg)
        prev = now
        pg.wait_for_timeout(700)
    return prev


def pick_chat(rows: list[dict], kw: str) -> dict:
    """按 id 或完整标题认一个对话;认不准就把同名的 id 列出来。Quick 自动起的名字常常重复,只有 id 分得开。"""
    hit = [r for r in rows if r["id"] and kw == (r["id"] if CONV_ID.fullmatch(kw) else r["title"])]
    if len(hit) != 1:
        same = "".join(f"\n  {r['id']}  {r['title']}" for r in hit)
        _die(f"『{kw}』对应的对话有 {len(hit)} 个(应为 1;读到 {len(rows)} 条)" + (f";改用 id 指定:{same}" if same else ";先跑 chat-list"), 2)
    return hit[0]


def delete_chat(pg, kw: str) -> None:
    r = pick_chat(history(pg), kw)
    title = r["title"]
    row = chat_row(pg, r["id"])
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
        if r["id"] not in [c["id"] for c in chats(pg)]:      # 按 id 回读:同名的另一个还在,不等于没删掉
            for p in pg.context.pages:       # 还停在这个对话上的其他标签已经没用了;不关会越攒越多(真机攒到 14 个)
                if p is not pg and f"conversationId={r['id']}" in p.url:
                    p.close()
            print(f"✓ 已删除『{title}』")
            return
    _die("点了确认,对话仍在列表里")


def _go_conversation(pg, cid: str):
    """换到指定对话:已有标签开着就用它,没有就在当前标签打开。开着多个标签时,「第一个标签」不一定是你要的对话。"""
    if not CONV_ID.fullmatch(cid):
        _die(f"对话 id 不对:{cid!r}(chat-send 会打印 conversation=…)", 2)
    for p in pg.context.pages:
        if conversation(p) == cid:
            return p
    pg.goto(WEB_BASE + "chat?conversationId=" + cid, wait_until="domcontentloaded")
    try:
        pg.locator(".message").first.wait_for(state="visible", timeout=30000)
    except Exception as e:
        _die(f"打开了对话 {cid},30 秒内没有出现消息({type(e).__name__})")
    return pg


def dispatch(pg, c: str, a: list[str]) -> None:
    if "--conversation" in a:
        i = a.index("--conversation")
        if i + 1 >= len(a):
            _die("--conversation 后面要跟对话 id", 2)
        pg = _go_conversation(pg, a[i + 1])
        a = a[:i] + a[i + 2:]
    if c == "chat-new":
        open_chat_page(pg, new=True)
        print("✓ 新对话")
    elif c == "chat-send":
        open_chat_page(pg)
        send(pg, a[0], wait="--no-wait" not in a, as_json="--json" in a)
    elif c == "chat-attach":
        open_chat_page(pg)
        attach(pg, a[0])
    elif c == "chat-export":
        open_chat_page(pg)
        wait_messages(pg)
        export(pg, next((x for x in a if not x.startswith("--")), None), "--with-tools" in a)
    elif c == "chat-read":
        open_chat_page(pg)
        wait_messages(pg)
        print(json.dumps(as_turns(pg.evaluate(JS_MSGS)), ensure_ascii=False) if "--json" in a else _text(pg))
    elif c == "chat-list":
        open_chat_page(pg)
        rows = history(pg)
        print(json.dumps([{"id": r["id"], "title": r["title"]} for r in rows], ensure_ascii=False) if "--json" in a
              else "\n".join(r["title"] for r in rows) or "(35 秒内没读到任何历史对话)")
    elif c == "chat-open":
        open_chat_page(pg)
        r = pick_chat(history(pg), a[0])
        row = chat_row(pg, r["id"])
        if not switch_chat(pg, r["id"], lambda: row.evaluate("e => e.click()")):
            _die(f"点了『{r['title']}』,20 秒内没等到它的内容", 5)
        print(f"✓ 打开『{r['title']}』 conversation={r['id']}")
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
