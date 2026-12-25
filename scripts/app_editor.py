"""Quick App 编辑器的共享原语 —— 灌内容类脚本(app_fill / app_feed_svgs / app_feed_parts)的唯一实现。

为什么抽出来(2026-12-15):`composer / app_version / wait_settled` 曾有 **4 份副本**,
且已经静默分叉 —— `app_feed_svgs` 的确认按钮扫描限定 dialog,其余全局;
`app_fill_split` 连自愈刷新都没有。判据只能有一处定义,否则修一处漏三处。

设计:**判据尽量是纯函数**(`parse_version` / `is_confirm_label`),JS 只负责取原始文字,
正则在 Python 里跑 —— 这样判据能进单测、能做变异验证。浏览器动作函数保持薄。

本模块不 import playwright(调用方在 main 里懒加载),所以单测无需浏览器。
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from typing import Iterable

PORT = os.environ.get("QUICK_WEB_CDP_PORT", "9445")
CDP = f"http://127.0.0.1:{PORT}"
from web_urls import APPS_BASE, APPS_LIST  # noqa: E402,F401  唯一来源;调用方沿用 ed.APPS_BASE

POLL_SEC = 20                # --polls 的计量单位:N 个 20s(沿用 v2.0 以来的 CLI 语义,不改)
DEFAULT_POLLS = 26           # 26×20s ≈ 8.7 分钟/条;>20K 字符的板块用 --polls 放宽
CHECK_SEC = 5                # 实际检查间隔。原先每 20s 查一次 ⇒ 每条落地平均白等 ~10s(70 条 ≈ 12 分钟)
TOOLBAR_LOST_S = 60          # 工具栏连续读不到这么久才刷新自愈(按时长判,与检查间隔解耦)
VIEW_TIMEOUT_S = 160         # 读已发布页的总时限(frame 实测 +50s 才挂载)
VIEW_CHECK_SEC = 2
VIEW_MIN_CHARS = 300         # 已发布页正文下限:外层壳实测 34–90 字;小 App 实测 1,141 字
BASE_WAIT_S = 60             # 发送前等「版本 N」可读的上限。上一条刚落地时会话面板在重绘,版本控件短暂消失

# 工具栏「版本 N」。App 每**接受一次改动** +1 —— 灌内容唯一可靠的完成判据。
# ⚠️ 只能匹配【单个按钮】的完整文字:编辑页 body 含整段对话历史,而灌进去的内容常自带
# 「版本 2026-08-18_01」,在 body 上跑正则会读出 2026(2026-08-18 踩过,全部超时)。
# 2026-12 新版:已发布后按钮文字是「版本 4 (已发布)」(真机 2026-12-15)—— 允许结尾一个括号状态,其余仍整串锚定。
VERSION_RE = re.compile(r"^版本\s*(\d{1,4})(?:\s*[(（][^()（）]{1,12}[)）])?$")

# 构建期授权/确认按钮:必须【锚定精确匹配】。曾用子串 /allow once|allow|deny/i 把 Deny 也点了,
# 直接拒掉了 agent 创建(2026-08-16)。**deny / 拒绝 / 全部拒绝 永远不能进这个集合。**
# 作用域取全局(不限 dialog):「确认资产使用」浮层不保证是 role=dialog,而全局精确匹配是
# app_fill 实测 97.5% 保真时用的版本,大小写不敏感(与历史一致)。点了什么一律打印,留痕可查。
CONFIRM_LABELS = ("确认", "继续", "Allow once", "Allow", "允许", "同意")
CONFIRM_RE = "^(" + "|".join(re.escape(x) for x in CONFIRM_LABELS) + ")$"

# 「这个元素能点吗」的唯一可靠判据:elementFromPoint(中心点) === 自己。
# 一次回答 存在/可见/在视口内/没被遮挡。自己拼 x/y 边界漏过 x+w<=innerWidth(2026-08-18,11 条全超时)。
# 输入框 placeholder 的识别词。2026-12 Quick 大改版:编辑 App 变成主聊天里的一个会话,
# placeholder 从「要求应用程序进行更改」变成「提问或键入 @ 以提醒代理...」(真机实测)。新旧都认。
COMPOSER_HINTS = ("更改", "提问或键入", "提问或输入")   # 2026-12-17 又改一次:「键入」→「输入」

_JS_COMPOSER_HITTABLE = """(hints) => {
  const ta = [...document.querySelectorAll('textarea')].find(e =>
    hints.some(h => ((e.placeholder || '') + (e.getAttribute('aria-label') || '')).includes(h)));
  if (!ta) return false;
  const r = ta.getBoundingClientRect();
  const el = document.elementFromPoint(Math.round(r.x + r.width / 2), Math.round(r.y + r.height / 2));
  return el === ta;
}"""
# 输入框不可点时按序尝试解除遮挡,每次只做一件事并返回做了什么(留痕)。全部是界面切换,不改 App 内容:
#   ① 升级公告弹窗(「Quick 迎来重大升级」)挡在最上层 → 点它的「开始使用」;「已发布」提示框 → 点「完成」
#   ② 新版 /edit 默认是预览模式,没有聊天面板 → 点工具栏「编辑」(只在编辑页 URL 上做,列表页每行都有同名按钮)
#   ③ 旧版聊天面板收起 → 点「打开聊天」
_JS_UNBLOCK_COMPOSER = """() => {
  const label = x => (((x.innerText || '').trim()) || x.getAttribute('aria-label') || '');
  for (const d of document.querySelectorAll('[role=dialog]')) {
    if ((d.innerText || '').includes('迎来重大升级')) {
      const b = [...d.querySelectorAll('button')].find(x => label(x) === '开始使用');
      if (b) { b.click(); return '关闭升级公告'; }
    }
    // 上次 publish-app 留下的「<App> 已发布」框(真机 2026-12-17:它盖住输入框,app-edit 因此失败)
    if ((d.innerText || '').includes('已发布')) {
      const b = [...d.querySelectorAll('button')].find(x => label(x) === '完成');
      if (b) { b.click(); return '关闭「已发布」提示框'; }
    }
  }
  const btns = [...document.querySelectorAll('button,[role=button]')];
  if (location.pathname.endsWith('/edit')) {
    const e = btns.find(x => label(x) === '编辑');
    if (e) { e.click(); return '点「编辑」进入编辑模式'; }
  }
  const o = btns.find(x => label(x) === '打开聊天');
  if (o) { o.click(); return '点「打开聊天」展开面板'; }
  return null;
}"""
_JS_BUTTON_TEXTS = "() => [...document.querySelectorAll('button,[role=button]')].map(e => (e.innerText || '').trim())"
_JS_CLICK_CONFIRM = """(re) => {
  const rx = new RegExp(re, 'i');
  const b = [...document.querySelectorAll('button,[role=button]')]
              .find(x => rx.test((x.innerText || '').trim()) && !x.disabled);
  if (!b) return null; b.click(); return (b.innerText || '').trim();
}"""
# 新版「版本 N」只在右侧**会话选项卡面板**里;面板关着就读不到版本(真机 2026-12-15)。
# 打开它的办法:点对话里最后一张「App preview,在会话标签页中打开」卡片。只切换界面,不改 App。
_JS_OPEN_SESSION_PANEL = """() => {
  // ① 对话里最后一张「<App>,在会话标签页中打开」卡片 —— 只会打开,不会关上(幂等),优先
  const c = [...document.querySelectorAll('button,[role=button],a,div')]
    .filter(e => ((e.getAttribute('aria-label') || '') + (e.innerText || '')).includes('在会话标签页中打开')
                 && e.getBoundingClientRect().width > 0)
    .filter((e, _, all) => !all.some(x => x !== e && e.contains(x)));      // 只留最内层
  // 每张卡对应它那一次改动的版本 ⇒ 必须点最后一张。曾按元素大小排序后取第一个,点到的是最早那张:
  // 实际版本 17,面板显示 14 / 10 —— 基准偏低会提前判「落地」,草稿也会读成旧版(真机 2026-12-25)
  if (c.length) { const e = c[c.length - 1]; (e.closest('button,[role=button],a') || e).click(); return '最后一张「在会话标签页中打开」卡片'; }
  // ② 新开的会话还没有卡片 ⇒ 顶栏「会话选项卡」。⚠️ 它是开关,data-state 是 tooltip 的状态不是面板的 ——
  //    调用方只在「读不到版本号」(面板确实关着)时调用一次,不重复点
  const t = [...document.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || '') === '会话选项卡');
  if (t) { t.click(); return '顶栏「会话选项卡」'; }
  return null;
}"""

# 发布之后,面板里那个标签变成「已发布」视图,没有版本号,点卡片也只是切回它 ⇒ 先关掉它再点(真机 2026-12-25)
_JS_CLOSE_PANEL_TABS = r"""() => { const b = [...document.querySelectorAll('button')].filter(e => e.getBoundingClientRect().width > 0
  && /^(关闭.*选项卡|Close .*tab)$/.test(e.getAttribute('aria-label') || '')); b.forEach(e => e.click()); return b.length }"""

# 新版会话里 Quick 会用「选择题」反问,而不是直接改(真机 2026-12-15 首次拿到 DOM):
#   fieldset > legend(题干)+ [role=radiogroup] 里若干 button[role=radio][data-automation-id=decision-option]
# 此时版本号不涨 —— 旧逻辑会一路等到超时、记为「待补」,下一条消息还会被当成这道题的回答。
_JS_DECISIONS = """() => [...document.querySelectorAll('fieldset')]
  .filter(f => f.querySelector('[data-automation-id=decision-option]'))
  .map(f => ({
    legend: ((f.querySelector('legend') || {}).innerText || '').trim(),
    options: [...f.querySelectorAll('[data-slot=field]')].map(x => (x.innerText || '').trim()).filter(Boolean),
    answered: [...f.querySelectorAll('[role=radio]')].some(r => r.getAttribute('aria-checked') === 'true' || r.disabled)}))"""
DECISION_STREAK = 2          # 连续 2 次检查(≈10s)都看到同一道未答题、且版本没涨,才判为「在等我回答」

# 已发布 /view/ 的结构探针。正文可能在 srcdoc/CloudFront frame,也可能直接在顶层文档
# (某客户实测 frames=1)—— 不预设位置,由 read_view 遍历全部 scope。
_JS_VIEW_PROBE = """() => {
  const secs = [...document.querySelectorAll('section')].map(s => ({
    id: s.id || '-', chars: (s.innerText || '').length,
    tables: s.querySelectorAll('table').length, svgs: s.querySelectorAll('svg').length}));
  return {chars: (document.body ? document.body.innerText : '').length, sections: secs};
}"""

_JS_VIEW_HTML = """() => [...document.querySelectorAll('section')].filter(s => !s.parentElement.closest('section')).map(s => s.outerHTML).join('\\n')"""


# ───────────────────────── 纯函数判据(有单测 + 变异验证) ─────────────────────────

def parse_version(button_texts: Iterable[str]) -> int | None:
    """从【逐个按钮的文字】里取工具栏版本号;取第一个整串匹配的,没有返回 None。"""
    for t in button_texts:
        m = VERSION_RE.match((t or "").strip())
        if m:
            return int(m.group(1))
    return None


def is_published_label(button_texts: Iterable[str]) -> bool:
    """工具栏写的是「版本 N (已发布)」= 草稿与线上是同一版;只写「版本 N」= 有没发布的改动。纯函数。"""
    return any(VERSION_RE.match((t or "").strip()) and "已发布" in t for t in button_texts)


def strip_comments(html: str) -> str:
    """去掉 HTML 注释。SVG 里的注释经 Quick 写回后会变成看得见的文字(真机 2026-12-25)。纯函数,有单测。"""
    return re.sub(r"<!--.*?-->", "", html, flags=re.S)


def is_confirm_label(text: str) -> bool:
    """按钮文字是否属于「可自动点」的确认类。与注入 JS 的 CONFIRM_RE 同源。"""
    return re.match(CONFIRM_RE, (text or "").strip(), re.IGNORECASE) is not None


def duplicate_ids(sections: list[dict]) -> list[str]:
    """重复的 section id。「有则整块替换」指令会退化成追加,产生重复板块(实测 App 35 个 vs 本地 31 个)。"""
    seen: set[str] = set()
    dup: list[str] = []
    for s in sections:
        sid = s.get("id") or "-"
        if sid != "-" and sid in seen and sid not in dup:
            dup.append(sid)
        seen.add(sid)
    return dup


def stub_ids(sections: list[dict], min_chars: int) -> list[str]:
    """正文字符数低于阈值的板块 = 被摘要成空壳的板块(批量喂时实测多数只剩 69–143 字符)。"""
    return [s["id"] for s in sections if s.get("chars", 0) < min_chars]


def pending_decision(decisions: list[dict], seen_before: int) -> dict | None:
    """本次发送之后**新出现**且**还没回答**的选择题;没有返回 None。纯函数,有单测。

    seen_before = 发送前页面上已有的选择题个数 —— 会话历史里的旧题(含 App 建好后给的「下一步做什么?」)不算。
    """
    for d in decisions[max(seen_before, 0):]:
        if not d.get("answered"):
            return d
    return None


# ───────────────────────── 浏览器动作(薄封装) ─────────────────────────

def app_version(page) -> int | None:
    """读工具栏版本号。页面重绘/导航中 evaluate 会抛错 —— 视为「暂时读不到」返回 None,
    由 wait_settled 的连续 None 计数决定是否刷新自愈(那里会打印,不是静默)。"""
    try:
        return parse_version(page.evaluate(_JS_BUTTON_TEXTS))
    except Exception:
        return None


def is_composer_hint(text: str) -> bool:
    """placeholder + aria-label 是否属于 App 修改输入框。纯函数,与 JS 端同源(COMPOSER_HINTS)。"""
    return any(h in (text or "") for h in COMPOSER_HINTS)


def composer(page):
    """取 App 修改输入框,并确保它**真的可点**;不可点时按序解除遮挡(见 _JS_UNBLOCK_COMPOSER)。

    ⚠️ 新版输入框里可能留着用户**未发送的草稿**(真机见过)。send_change 发送前 Meta+A 清空会冲掉它 ——
    只对专门用来灌内容的 App 会话跑写操作。
    """
    fronted = False
    for _ in range(4):
        if page.evaluate(_JS_COMPOSER_HITTABLE, list(COMPOSER_HINTS)):
            for t in page.locator("textarea").all():
                if is_composer_hint((t.get_attribute("placeholder") or "") + (t.get_attribute("aria-label") or "")):
                    return t
        did = page.evaluate(_JS_UNBLOCK_COMPOSER)
        if did is None and not fronted:
            # 后台标签里 elementFromPoint 命中不到(真机 2026-12-15:体检时编辑会话在后台)。最后一招才切前台:
            # 它会把 Chrome 抢到系统前台,此刻的键盘输入会落进输入框 —— 草稿保护会拦,但这里明说。
            fronted = True
            page.bring_to_front()
            did = "切到前台(⚠️ 此刻键入会落进 Chrome)"
        print(f"    (输入框不可点 — {did or '没有可解除的遮挡'})", flush=True)
        if did and "编辑" in did:
            # 点「编辑」后同一标签跳到 /start/chat?conversationId=…;跳转完成前再点会重复开会话(真机见过连点 3 次)
            try:
                page.wait_for_url("**/start/chat?conversationId=*", timeout=20000)
            except Exception:
                print("    (20s 内没跳到编辑会话 —— 继续按原流程重试)", flush=True)
        page.wait_for_timeout(6000)
    return None


def auto_confirm(page) -> str | None:
    """点一个构建期弹出的确认类按钮,返回点中的文字(无则 None)。"""
    try:
        return page.evaluate(_JS_CLICK_CONFIRM, CONFIRM_RE)
    except Exception as e:
        print(f"    (自动确认扫描失败:{type(e).__name__})", flush=True)
        return None


def decisions(page) -> list[dict]:
    """页面上全部选择题(按出现顺序)。读失败返回 [] 并留痕 —— 等价于「这一轮没看到题」,不会误判为在等回答。"""
    try:
        return page.evaluate(_JS_DECISIONS)
    except Exception as e:
        print(f"    (选择题扫描失败:{type(e).__name__})", flush=True)
        return []


def wait_settled(page, tag: str, base: int | None, polls: int = DEFAULT_POLLS,
                 decisions_before: int | None = None) -> bool | None:
    """等 App 真正提交本次改动:版本号 > base。总时限 polls×20s,每 CHECK_SEC 秒查一次。
    返回 True=落地 · False=超时未确认 · None=Quick 用选择题反问、在等人回答(调用方应中止,不要接着发)。

    ⚠️ 不能用「页面文本稳定」:输入框会立刻回显刚发的消息,文本随即稳定 → 假阳性
    (2026-08-18:连发 4 个板块,版本只从 1 涨到 2,只有第 1 个落地)。
    ⚠️ 版本号回答「有没有改动」≠「内容到位了没」—— App 回「已存在,无需插入」时版本不涨,
    会被记为待补。超时后先读已发布页的实际内容,再决定重试。
    ⚠️ 等待用 page.wait_for_timeout 而非 time.sleep:后者阻塞同步 API 的事件循环(open_tab 踩过)。
    """
    if base is None:
        print(f"    [{tag}] ⚠️ 发送前读不到版本号 —— 无法判定是否落地,记为待补", flush=True)
    timeout = polls * POLL_SEC
    t0 = time.monotonic()
    lost_since: float | None = None
    next_report = 120
    q_streak = 0
    while (el := time.monotonic() - t0) < timeout:
        page.wait_for_timeout(CHECK_SEC * 1000)
        clicked = auto_confirm(page)
        if clicked:
            print(f"    [{tag}] 自动点了「{clicked}」", flush=True)
        v = app_version(page)
        el = time.monotonic() - t0
        if v is None:
            lost_since = lost_since if lost_since is not None else el
            if el - lost_since >= TOOLBAR_LOST_S:
                # 工具栏偶发异常态(版本/发布/共享三按钮一起消失);reload 后即恢复,已落地内容不丢(2026-08-18)
                print(f"    [{tag}] ⚠️ {TOOLBAR_LOST_S}s 读不到版本号 —— 刷新页面自愈", flush=True)
                try:
                    page.reload(wait_until="domcontentloaded")
                    page.wait_for_timeout(26000)
                    v = app_version(page)
                    print(f"    [{tag}] 刷新后版本 = {v}", flush=True)
                except Exception as e:
                    print(f"    [{tag}] 刷新失败 {type(e).__name__}: {str(e)[:60]}", flush=True)
                lost_since = None
        else:
            lost_since = None
        if base is not None and v is not None and v > base:
            print(f"    [{tag}] ✓ 版本 {base}→{v},用时 {el:.0f}s", flush=True)
            page.wait_for_timeout(6000)     # 让 UI 收尾,避免下一条点到还在重绘的输入框
            return True
        if decisions_before is not None:
            q = pending_decision(decisions(page), decisions_before)
            q_streak = q_streak + 1 if q else 0
            if q and q_streak >= DECISION_STREAK:
                print(f"    [{tag}] ✋ Quick 在反问,版本没涨(仍 {v}):「{q['legend']}」选项 {q['options']}"
                      f" —— 不替人选,中止。到会话里回答后用 --start 续跑", flush=True)
                return None
        if el >= next_report:
            print(f"    [{tag}] 仍在构建 {el:.0f}s(版本仍 {v})…", flush=True)
            next_report += 120
    print(f"    [{tag}] ⚠️ {timeout}s 版本未递增 —— 可能未落地,记为待补", flush=True)
    return False


def foreign_draft(existing: str, ours: str) -> bool:
    """输入框里是否有【不是我们要发的】残留文字(用户未发送的草稿)。纯函数,有单测。

    真机见过:新版编辑会话的输入框里留着用户写了一半的长段落。发送前 Meta+A 清空会把它永久冲掉。
    空白、或与本次要发的内容相同(重试)不算草稿。
    """
    e = (existing or "").strip()
    return bool(e) and e != (ours or "").strip()


def read_base_version(page, tag: str, timeout_s: int = BASE_WAIT_S) -> int | None:
    """发送前读基准版本号;读不到就每 2s 再读,最多 timeout_s。

    真机 2026-12-15(沙盒 App):上一条刚落地时会话面板在重绘、「版本 N」控件短暂消失 → 基准读成 None →
    wait_settled 永远无法判定落地:两条都落地了(版本 1→2→3),脚本却各等满 520s、报「落地 0 个」(共白等 17.5 分钟)。
    """
    t0 = time.monotonic()
    opened = opened_panel = closed = False
    if not getattr(page, "_qc_latest", False):       # 面板可能还停在某个旧版本上;每个页面先对准最新一次,之后它自己跟着走
        try:
            if page.evaluate(_JS_OPEN_SESSION_PANEL):
                opened = opened_panel = True
                page._qc_latest = True
                page.wait_for_timeout(3000)
        except Exception as e:
            print(f"    [{tag}] (对准最新版本失败:{type(e).__name__})", flush=True)
    while True:
        v = app_version(page)
        if v is None and not opened:
            opened = True
            try:
                how = page.evaluate(_JS_OPEN_SESSION_PANEL)
                if how:
                    opened_panel = True
                    print(f"    [{tag}] (读不到版本号 —— 点{how}展开会话面板)", flush=True)
                    page.wait_for_timeout(3000)
                    continue
            except Exception as e:
                print(f"    [{tag}] (展开会话面板失败:{type(e).__name__})", flush=True)
        if v is None and opened and not closed and time.monotonic() - t0 > 8:
            closed = True
            n = page.evaluate(_JS_CLOSE_PANEL_TABS)
            page.wait_for_timeout(1000)
            page.evaluate(_JS_OPEN_SESSION_PANEL)
            print(f"    [{tag}] (面板停在已发布的视图 —— 关掉 {n} 个标签重新打开)", flush=True)
            page.wait_for_timeout(3000)
            continue
        if v is not None:
            if time.monotonic() - t0 > 1 and not opened_panel:
                print(f"    [{tag}] (等了 {time.monotonic() - t0:.0f}s 才读到版本 {v} —— 上一条还在收尾)", flush=True)
            return v
        if time.monotonic() - t0 >= timeout_s:
            return None
        page.wait_for_timeout(2000)


def send_change(page, text: str, tag: str, polls: int = DEFAULT_POLLS) -> bool | None:
    """发一条修改指令并等它落地。True=落地 · False=未确认(记待补) ·
    None=不能继续(输入框不可用 / 有用户草稿 / Quick 用选择题反问;原因已打印,调用方应中止)。"""
    text = strip_comments(text)
    ta = composer(page)
    if ta is None:
        print(f"    [{tag}] ✗ 找不到可点的输入框", flush=True)
        return None
    for _ in range(3):
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    try:
        ta.click(timeout=20000)
    except Exception as e:
        print(f"    [{tag}] 点击输入框失败 {type(e).__name__}: {str(e)[:60]}", flush=True)
        return False
    existing = ta.input_value()
    if foreign_draft(existing, text) and os.environ.get("QUICK_CLEAR_DRAFT") != "1":
        print(f"    [{tag}] ✗ 输入框里有 {len(existing.strip()):,} 字符的未发送草稿(开头:{existing.strip()[:30]!r})"
              f" —— 拒绝清空。确认可丢弃后设 QUICK_CLEAR_DRAFT=1 重跑", flush=True)
        return None
    base = read_base_version(page, tag)
    if base is None:
        # 没有基准就无法判定落地 —— 发出去只会白等满时限再记「待补」,且可能重复灌入。宁可不发。
        print(f"    [{tag}] ✗ {BASE_WAIT_S}s 内读不到「版本 N」—— 不发送(无法判定是否落地)", flush=True)
        return None
    ta.click(timeout=20000)
    page.keyboard.press("Meta+a")
    page.keyboard.press("Backspace")
    q_before = len(decisions(page))
    ta.fill(text)
    page.wait_for_timeout(1000)
    ta.press("Enter")
    print(f"    [{tag}] 已发送 {len(text):,} 字符(版本 {base})", flush=True)
    return wait_settled(page, tag, base, polls, decisions_before=q_before)


def is_editor_url(url: str, app_id: str) -> bool:
    """旧版编辑器标签:URL 同时含 app_id 与 /edit。纯函数,有单测。"""
    return bool(app_id) and app_id in (url or "") and "/edit" in (url or "")


def is_chat_session_url(url: str) -> bool:
    """新版编辑会话标签:点「编辑」后同一标签跳到 /start/chat?conversationId=…(URL 里不再有 app_id)。"""
    return "/start/chat" in (url or "") and "conversationId=" in (url or "")


def find_editor(browser, app_id: str):
    """按 app_id 精确找编辑器标签。多个 /apps/ 标签共存时取 [-1] 会拿到别的客户(对错页轮询过 18 分钟)。

    2026-12 改版(真机 2026-12-15):`/edit` 上点「编辑」后,**同一标签**跳到 `/start/chat?conversationId=…`,
    URL 里不再有 app_id ⇒ 只按 URL 找,灌第二条时就「找不到编辑器」。会话标签按 DOM 里是否出现该 app_id 认领
    (会话选项卡链接到 /apps/<id>);仍是精确匹配,不会认领别的 App 的会话。
    """
    pages = browser.contexts[0].pages
    eds = [p for p in pages if is_editor_url(p.url, app_id)]
    if not eds:
        for p in pages:
            if is_chat_session_url(p.url):
                try:
                    if p.evaluate("(id) => document.documentElement.innerHTML.includes(id)", app_id):
                        eds.append(p)
                except Exception as e:  # 标签在导航中:跳过它,但留痕
                    print(f"    (find_editor: 跳过一个会话标签 {type(e).__name__})", flush=True)
    if not eds:
        return None
    # ⚠️ 不 bring_to_front:它会把 Chrome 窗口抢到系统前台,用户此刻的键入 / 听写就落进 Quick 输入框
    # (真机 2026-12-15 两次:草稿保护拦住了,没发出去)。编辑器原语全走 CDP 事件,不需要系统焦点。
    return eds[-1]


def editor_page(browser, app_id: str):
    """找编辑器标签;没有就开 `/apps/<id>/edit`(composer() 会负责点「编辑」进会话)。"""
    pg = find_editor(browser, app_id)
    if pg is not None:
        return pg
    print(f"    (没有现成的编辑器标签 —— 打开 /apps/{app_id[:8]}…/edit)", flush=True)
    pg = open_tab(browser, f"{APPS_BASE}/{app_id}/edit")
    pg.wait_for_timeout(6000)
    return pg


def _claim_tab(ctx, fresh: list, target_id: str, timeout_s: float = 20):
    """在新出现的标签里找 target id 相同的那个。别的命令同时开的标签不碰。"""
    seen: dict = {}
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        for p in list(fresh):
            if id(p) not in seen:
                try:
                    s = ctx.new_cdp_session(p)
                    seen[id(p)] = s.send("Target.getTargetInfo")["targetInfo"]["targetId"]
                    s.detach()
                except Exception:      # 别人的标签可能刚开就关了;认不出就跳过,认不到自己的会超时报错
                    seen[id(p)] = None
            if seen[id(p)] == target_id:
                return p
        (ctx.pages or fresh)[0].wait_for_timeout(100)
    raise TimeoutError(f"{timeout_s:.0f}s 内没等到标签 {target_id[:8]}")


def open_tab(browser, url: str):
    """开新标签。CDP 连接下 `browser.new_page()` 不可用(Browser context management is not supported),
    走 CDP HTTP `PUT /json/new?<url>`。

    ⚠️ 不能按 URL 找回(2026-12-15 真机踩过两次):① 编辑页一开就重定向,URL 对不上 → 找不到;
    ② 按前缀匹配会命中**已有的同 URL 旧标签** → 看似成功,实际拿的不是新开的那个(调用方随后 close 掉了别人的标签)。
    ⚠️ 也不能 `time.sleep` 轮询 `pages`:同步 API 下 sleep 阻塞事件循环,新 page 事件进不来,列表永远不变。
    ⚠️ 也不能「等到的第一个新标签就是我的」(2026-12-24 真机):两个命令同时开标签,各自拿到对方那个,一方关掉就断了另一方。
    ⇒ 收下所有新标签事件,按 target id 认领。
    """
    ctx = browser.contexts[0]
    fresh: list = []

    def on_page(p) -> None:          # playwright 要往回调上挂属性,不能直接传 fresh.append
        fresh.append(p)

    ctx.on("page", on_page)
    try:
        req = urllib.request.Request(f"{CDP}/json/new?{urllib.parse.quote(url, safe=':/?=&')}", method="PUT")
        with urllib.request.urlopen(req, timeout=10) as r:
            target = json.loads(r.read().decode())
        page = _claim_tab(ctx, fresh, target["id"])
    except Exception as e:
        raise RuntimeError(f"open_tab: 没拿到新标签({type(e).__name__}: {str(e)[:80]})") from e
    finally:
        ctx.remove_listener("page", on_page)
    print(f"    (open_tab: 新标签 target {target.get('id', '?')[:8]})", flush=True)
    return page


def in_app_frame(frame, app_id: str) -> bool:
    """这个 frame 是不是该 App 的预览。正文可能在内层、自己没有网址的 frame 里,app_id 写在上层的网址上(真机 2026-12-25)⇒ 沿父链找;
    最顶层是聊天页本身,不算。"""
    while frame is not None and frame.parent_frame is not None:
        if app_id in (frame.url or ""):
            return True
        frame = frame.parent_frame
    return False


def read_draft(page, app_id: str, timeout_s: int = 60) -> dict | None:
    """读编辑器里的**草稿**(含还没发布的改动):{chars, sections, html, published}。读不到返回 None。

    对话历史在顶层文档里,只看预览的 frame 就不会混进来。空 App 的 sections 是 []。
    """
    if composer(page) is None or read_base_version(page, "读草稿") is None:
        return None
    prev: dict | None = None
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        page.wait_for_timeout(VIEW_CHECK_SEC * 1000)
        best = None
        for f in page.frames:
            if not in_app_frame(f, app_id):
                continue
            try:
                r = {**f.evaluate(_JS_VIEW_PROBE), "html": f.evaluate(_JS_VIEW_HTML)}
            except Exception as e:      # frame 正在换页;下一轮再读,全程读不到会返回 None
                print(f"    (读草稿:{type(e).__name__},再读)", flush=True)
                continue
            best = r if best is None or r["chars"] > best["chars"] else best
        if best and best["chars"] and prev and prev["html"] == best["html"]:
            return {**best, "published": is_published_label(page.evaluate(_JS_BUTTON_TEXTS))}
        prev = best
    print(f"    ⚠️ {timeout_s}s 内没读到稳定的草稿", flush=True)
    return None


def view_settled(prev: dict | None, cur: dict | None) -> bool:
    """已发布页是否渲染完:至少一个 <section>、正文 >VIEW_MIN_CHARS,且与上一次探针的板块数、总字符数都相同。纯函数,有单测。

    阈值原为 1500(按客户 App 的体量定的):真机 2026-12-15 的沙盒 App(4 板块 · 1,141 字)因此永远读不出来。
    外层壳实测是 34 字 / 3 个 section、90 字 / 0 个 —— 300 字 + 至少一个 section 足以把它们排除。

    为什么要「连续两次一致」:轮询从 20s 一轮提速到 2s 后,会在正文**渐进渲染到一半**时读到 ——
    topup 会把还没渲染出来的板块当空壳重发。这里的「稳定」测的是已发布页自身,不是自己发出的内容,
    所以不落入「输入框回显」那个陷阱。
    """
    if not prev or not cur or cur.get("chars", 0) <= VIEW_MIN_CHARS or not cur.get("sections"):
        return False
    return len(prev.get("sections", [])) == len(cur.get("sections", [])) and prev.get("chars") == cur.get("chars")


def read_view(page, app_id: str, timeout_s: int = VIEW_TIMEOUT_S, with_html: bool = False) -> dict | None:
    """读【已发布】/view/ 的板块结构:{chars, sections:[{id,chars,tables,svgs}]}。读不到返回 None 并打印原因。
    with_html=True 时再带 html(最外层 section 的 outerHTML 拼起来,给 app_diff 逐条核对)。

    固化的四个坑(2026-09-06~08 真机,第 5 次才全对):
    1. **标签必须在前台** —— iframe 惰性加载,后台标签里不挂载。
    2. **先回应用列表页,再进 /apps/<id>/view** —— 标签若已停在 /view/<slug>,直接 goto 原地不动、
       不触发重定向,iframe 永不挂载;about:blank 中转也不够。
    3. **正文不一定在 frame 里** —— 遍历「顶层文档 + 所有 frame」,不预设位置。
    4. **frame 可能 +50s 才挂载** —— 每 2s 探一次直到 timeout_s,且要求连续两次一致(view_settled)。
    ⚠️ 只读已发布页,不读编辑器:编辑器 body 含对话历史(= 自己灌的内容),且未发布的改动不算交付。
    ⚠️ 这里必须 bring_to_front(iframe 惰性挂载),代价是抢系统前台 —— 只读页面、不碰输入框,用户键入不会被收走。
    """
    page.bring_to_front()
    page.goto(APPS_LIST, wait_until="domcontentloaded")
    try:   # 原先固定等 12s;列表标题出现即可离开(上限仍是 12s)
        page.wait_for_function("() => /应用程序|Apps/.test((document.querySelector('h1')||{}).innerText||'')", timeout=12000)
    except Exception:
        print("    (应用列表 12s 未出标题,继续进 /view)", flush=True)
    page.goto(f"{APPS_BASE}/{app_id}/view", wait_until="domcontentloaded")
    t0 = time.monotonic()
    last_err = None
    prev: dict[int, dict] = {}            # 按 scope 记上一次探针结果
    while time.monotonic() - t0 < timeout_s:
        page.wait_for_timeout(VIEW_CHECK_SEC * 1000)
        for i, scope in enumerate([page] + [f for f in page.frames if f is not page.main_frame]):
            try:
                r = scope.evaluate(_JS_VIEW_PROBE)
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)[:110]}"
                continue
            if view_settled(prev.get(i), r):
                return {**r, "html": scope.evaluate(_JS_VIEW_HTML)} if with_html else r
            prev[i] = r
    print(f"    ⚠️ {timeout_s}s 内顶层文档与所有 frame 都没有稳定的正文(>VIEW_MIN_CHARS 字符、有 section 且连续两次一致)"
          + (f";最后一次探针报错 {last_err}" if last_err else ""), flush=True)
    return None
