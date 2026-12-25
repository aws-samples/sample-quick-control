#!/usr/bin/env python3
"""chat_dom.py — 聊天页的读法,桌面端与网页版共用一份(两边是同一套组件,2026-12-24 真机逐项对过)。"""
from __future__ import annotations

import os
import re

# 每条消息自带角色、id 和「还在写」的标记,不必猜文字稳没稳定。
# 打开着的线程面板里也有 .message:不排除,主对话的「最后一条」会取到线程里的。
JS_MSGS = r"""() => [...document.querySelectorAll('.message')].filter(e => { const d = e.closest('[class*=_dockContent]');
  return !(d && d.querySelector('textarea[placeholder="Reply in thread..."],textarea[placeholder^="在线程中"]')) }).map(e => ({
  id: e.getAttribute('data-message-id') || '', mine: e.classList.contains('user'), live: e.classList.contains('streaming'),
  text: [...e.querySelectorAll('.message-content')].filter(x => !x.parentElement.closest('.message-content')).map(x => x.innerText).join('\n').trim() || (e.classList.contains('user') ? e.innerText.trim() : '')}))"""

# 导出:页面先生成 Blob、拿它换一个地址、再触发下载。接住 Blob,并把地址换成什么也不做的 ⇒ 下载根本不发生。
# (换成 about:blank 不行:网页版会把整个标签页导航走。)
# 只拦 a.click() 不够(真机 2026-12-24):桌面端照样弹系统保存窗,没人点就一直挡着窗口,还在 Downloads 留临时文件。
# 换地址也不够(真机 2026-12-25):桌面端不走 <a>,而是把地址交给主进程 quickwork.downloadFile({saveAs: true}),
# 主进程收到什么都先弹「Save file」,而且比命令晚几秒,命令已经报了成功。桥对象是冻结的,改不了 ⇒ 在它前一步抛出取消。
JS_CATCH = r"""() => { const o = URL.createObjectURL; window.__qcx = null;
  URL.createObjectURL = function (x) { if (x instanceof Blob && /^$|markdown|text\/plain/.test(x.type)) { window.__qcx = x;
    if (typeof window.quickwork?.downloadFile === 'function') throw new DOMException('taken by quick-control', 'AbortError');
    return 'javascript:void 0'; } return o.call(URL, x); };
  document.querySelectorAll('[role=alert]').forEach(e => e.setAttribute('data-qc-old', ''));
  window.__qcr = () => { URL.createObjectURL = o; delete window.__qcx; delete window.__qcr; }; }"""


# 内容已经拿到,而 Quick 以为保存没成,会弹一条「could not be downloaded」:只关导出之后新冒出来的提示,原有的不动
JS_CLOSE_NEW_ALERT = r"""() => { const b = [...document.querySelectorAll('[role=alert]:not([data-qc-old]) button')]
  .filter(e => /^(close|关闭)$/i.test((e.getAttribute('aria-label') || e.innerText || '').trim())); b.forEach(e => e.click()); return b.length }"""


CHAT_ROW = "[data-automation-id=chat-history-item],[data-automation-id=chat-history-folder-item]"
# 侧栏每行自己标着状态,取值查自界面代码(1.2.5120):等批准 / 正在跑 / 排队没发出 / 未读 / 什么都没有。
# ⚠️ 选择题不在其中:Quick 用选择题反问时侧栏没有标记,只有打开那个对话才看得到。
JS_CHATS = f"""() => [...document.querySelectorAll('{CHAT_ROW}')].map(e => {{ const has = s => !!e.querySelector(s);
  return {{ id: e.getAttribute('data-conv-id') || '', title: (e.querySelector('.history-item-title') || e).innerText.trim(),
    active: e.getAttribute('aria-selected') === 'true', size: +(e.getAttribute('aria-setsize') || 0),
    mark: has('.approval-dot') ? 'approval' : has('[data-automation-id=early-queue-row-label]') ? 'queued'
      : has('.unread-dot,.unread-badge') ? 'unread' : has('[role=status]') ? 'running' : '' }} }})"""
# 滚动侧栏列表:给数字就滚到那里,给 null 只读。返回 [位置, 可见高, 总高];列表不能滚 ⇒ null
JS_SCROLL = f"""(to) => {{ let p = document.querySelector('{CHAT_ROW}');
  while (p && !(p.scrollHeight > p.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
  if (!p) return null; if (to !== null) p.scrollTop = to; return [p.scrollTop, p.clientHeight, p.scrollHeight] }}"""


def _sweep(pg, stop) -> list[dict]:
    """从头滚到尾,把经过的行合起来;stop(rows) 为真就停在当前位置。"""
    rows: dict[str, dict] = {}
    at = 0
    for _ in range(200):
        pos = pg.evaluate(JS_SCROLL, at)
        pg.wait_for_timeout(120)
        for r in pg.evaluate(JS_CHATS):
            rows.setdefault(r["id"] or f"?{r['title']}", r)
        if pos is None or stop(rows):
            break
        now = pg.evaluate(JS_SCROLL, None) or pos      # 滚到底时可能又加载出一段,按最新的总高判断
        if now[0] + now[1] >= now[2] - 2:
            break
        at = now[0] + now[1] * 0.7
    return list(rows.values())


def chats(pg) -> list[dict]:
    """**全部**历史对话:[{id, title, active, mark}],按侧栏顺序。

    侧栏只渲染看得见的那几行(真机 2026-12-25:56 个对话只有 19-33 行在页面里)。以前直接读页面,
    更早的对话就成了「没有匹配的对话」,「标题唯一」的检查也只查了看得见的 ⇒ 没画全就从头滚到尾收齐,再滚回原处。
    """
    seen = pg.evaluate(JS_CHATS)
    if len(seen) >= max((r["size"] for r in seen), default=0):
        return seen
    was = pg.evaluate(JS_SCROLL, None)
    rows = _sweep(pg, lambda _: False)
    if was:
        pg.evaluate(JS_SCROLL, was[0])
        pg.wait_for_timeout(120)
    return rows


def chat_row(pg, conv_id: str):
    """这个对话在侧栏里的那一行(不在可见范围就滚过去)。"""
    row = pg.locator(f"[data-conv-id='{conv_id}']")
    if not row.count():
        _sweep(pg, lambda rows: conv_id in rows)
    return row.first


# 例程跑出来的对话 id 是 scheduled-<例程 id>--<32 位>(真机 2026-12-25)
CONV_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}|scheduled-[0-9a-f-]{36}--[0-9a-f]{32}")


def arrived(want: str, active: str, before: list, now: list, prev: list, was_active: bool) -> bool:
    """切到 want 这个对话、且正文已换成它的了吗:选中行是它 · 有消息 · 不是切换前那批 · 连续两次相同。纯函数,有单测。"""
    return active == want and bool(now) and now == prev and (was_active or now != before)


def switch_chat(pg, conv_id: str, click, tries: int = 50) -> bool:
    """点开一条历史对话并等正文换完。只看「地址里有对话 id」不行:切换前本来就有旧 id,紧接着的 read 会读到上一个对话(真机 2026-12-24)。"""
    js = """() => { const a = document.querySelector('[data-conv-id][aria-selected=true]'); return a ? a.getAttribute('data-conv-id') : '' }"""

    def seen() -> list:
        return [[m["id"], m["mine"], m["text"][:80]] for m in pg.evaluate(JS_MSGS)]
    was_active, before, prev = pg.evaluate(js) == conv_id, seen(), None
    click()
    for _ in range(tries):
        pg.wait_for_timeout(400)
        now = seen()
        if arrived(conv_id, pg.evaluate(js), before, now, prev, was_active):
            return True
        prev = now
    return False


def reply_to(sent: str, msgs: list[dict]) -> str:
    """最后一条我发的消息之后的回复正文;那条不是刚发的 ⇒ 空。纯函数,有单测。
    注意:上一条被停止时,Quick 可能在这次回复里把上一条也补写完(真机 2026-12-24)—— 那是它真的这么答的。"""
    mine = [i for i, m in enumerate(msgs) if m["mine"]]

    def squash(t: str) -> str:
        return re.sub(r"\s+", "", t)

    if not mine or squash(sent)[:60] not in squash(msgs[mine[-1]]["text"]):
        return ""
    return "\n\n".join(m["text"] for m in msgs[mine[-1] + 1:] if not m["mine"] and m["text"])


def as_turns(msgs: list[dict]) -> list[dict]:
    """给程序读的形状(--json)。"""
    return [{"role": "user" if m["mine"] else "assistant", "text": m["text"], "live": m["live"]} for m in msgs]


def export_markdown(pg, path: str, open_menu, tools: bool) -> int:
    """把当前对话写成 Markdown 文件,返回字数;没拿到内容返回 0。open_menu 负责点开导出菜单。"""
    pg.evaluate(JS_CATCH)
    try:
        open_menu()
        for pat in (r"^Markdown$", r"^(Yes, include tools|是，包括工具)$" if tools else r"^(No, just conversation|不，仅对话)$"):
            it = pg.get_by_role("menuitem", name=re.compile(pat))
            it.first.wait_for(state="visible", timeout=6000)
            it.first.evaluate("e => e.click()")   # 不用真实点击:窗口被挡住时页面停止刷新,「等元素静止」要等满 30 秒再失败
        text = None
        for _ in range(30):
            pg.wait_for_timeout(300)
            text = pg.evaluate("async () => window.__qcx ? await window.__qcx.text() : null")
            if text:
                break
        pg.wait_for_timeout(500)     # 让页面把触发下载那一步走完,再还原
        for _ in range(4):           # 窗口被挡住时提示的消失动画不走,点了也还在:试几次就算,不拖慢命令
            if not text or not pg.evaluate(JS_CLOSE_NEW_ALERT):
                break
            pg.wait_for_timeout(200)
    finally:
        pg.evaluate("() => window.__qcr && window.__qcr()")
    if not text:
        return 0
    with open(os.path.expanduser(path), "w", encoding="utf-8") as fh:
        fh.write(text)
    return len(text)
