#!/usr/bin/env python3
"""area_engine.py — 「区域」通用引擎:列出 / 打开 / 行菜单 / 开关 / 收藏,桌面端与网页版共用一份。

为什么是一份:Quick 桌面端和网页版用同一套组件(表格行 / 卡片 / 行尾「操作」按钮 / 开关),差别只有文案语言。
每个区各写一套命令就会各自腐化(2026-12 改版时 35 条命令一起失效),所以动作只在这里实现一次。

两条铁律:
  1. 行只按**整名相等**认;同名多行 ⇒ 拒绝,不挑第一个。
  2. 菜单项默认拒绝:只有 SAFE_ITEMS 里的可以直接点,其余(删除 / 共享 / 发布 / 复制 / 归档 …以及以后新增的)要 --yes。
"""
from __future__ import annotations

import json
import re
import sys
import time

# 菜单项的中英对照:界面语言换了,命令写法不用换。左边一律小写、去掉省略号
ZH_EN = {"打开": "open", "查看": "view", "查看研究": "view", "聊天": "chat", "复制链接": "copy link", "复制名称": "copy name",
         "试用": "try it", "下载": "download", "导出": "export", "编辑": "edit", "添加到收藏夹": "add to favorites",
         "从收藏夹中移除": "remove from favorites", "从收藏夹移除": "remove from favorites", "删除": "delete", "删除空间": "delete",
         "delete space": "delete", "共享": "share", "共享空间": "share", "share space": "share", "发布": "publish", "复制": "duplicate",
         "重命名": "rename", "重命名空间": "rename", "rename space": "rename", "卸载": "uninstall", "管理例程": "manage routines",
         "归档": "archive", "在聊天中打开": "open in chat", "查看最近的快照": "view recent snapshots", "添加到空间": "add to space", "运行": "run", "丢弃草稿": "discard draft", "添加到文件夹": "add to folder"}
# 不改数据、或只影响自己视图的菜单项。不在表里 = 要 --yes
SAFE_ITEMS = frozenset(("open", "view", "chat", "copy link", "copy name", "try it", "open in new window", "open in web", "open in chat", "view recent snapshots",
                        "download", "export", "edit", "pin conversation", "unpin conversation", "mark as unread",
                        "mark as read", "add to favorites", "remove from favorites"))

_ACTION_RE = re.compile(r"^(?:Actions for (?P<a>.+)|(?P<b>.+?) 的操作|(?P<c>.+?) actions)$")
_GENERIC = frozenset(("space", "agent", "apps", "app", "markdown artifact", "more", "document", "html artifact"))


def norm_item(item: str) -> str:
    """菜单项的比较形式:第一行、逗号前、去掉末尾省略号、小写、中文换成对应英文(网页版写「删除…」)。"""
    t = item.strip().split("\n")[0].split(",")[0].strip().rstrip("….").strip().lower()
    return ZH_EN.get(t, t)


def is_safe(item: str) -> bool:
    """菜单项能否不带 --yes。取第一段文字(「Share, Publish a version before sharing」这类带说明的按说明前判)。"""
    return norm_item(item) in SAFE_ITEMS


def action_name(label: str) -> str | None:
    """「Actions for X」/「X 的操作」→ X;泛称(「Space actions」)⇒ None,名字得从行里另取(纯函数)。"""
    m = _ACTION_RE.match((label or "").strip())
    if not m:
        return None
    n = m["a"] or m["b"] or m["c"]
    return None if n.lower() in _GENERIC else n.strip()


def pick_row(rows: list[dict], name: str) -> tuple[int | None, str]:
    """整名相等的唯一一行 → (下标, "");否则 (None, 原因 + 相近的名字)。纯函数,有单测。"""
    hits = [i for i, r in enumerate(rows) if r["name"] == name]
    if len(hits) == 1:
        return hits[0], ""
    if hits:
        return None, f"同名的有 {len(hits)} 行,不猜哪一个"
    near = [r["name"] for r in rows if name.lower() in r["name"].lower()][:6]
    return None, f"没有名为『{name}』的行(只认完整名字)" + (f";相近的:{' | '.join(near)}" if near else "")


def pick_item(items: list[str], want: str) -> str | None:
    """菜单项:第一行文字整个相等(忽略大小写)。"""
    hits = [x for x in items if norm_item(x) == norm_item(want)]
    return hits[0] if len(hits) == 1 else None


# 给每一行打上 data-qc-row,返回原始信息;名字在 Python 里定(可单测)
JS_ROWS = r"""() => {
  document.querySelectorAll('[data-qc-row]').forEach(e => e.removeAttribute('data-qc-row'));
  document.querySelectorAll('[data-qc-menu]').forEach(e => e.removeAttribute('data-qc-menu'));
  const SEL = 'tbody tr,[role=row],[data-slot=card],[data-qw-card],[data-feed-item-key],.bk-card';
  const vis = e => e.getBoundingClientRect().width > 0, out = [];
  const root = document.querySelector('main') || document.body;
  // 首个「像名字」的文字:跳过头像缩写、徽标、装饰和按钮上的字(但标题本身可以是按钮:App 卡片)
  const lead = e => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let n;
    while (n = w.nextNode()) { const t = n.textContent.trim(), p = n.parentElement;
      if (t && vis(p) && !p.closest('[aria-hidden=true],[data-slot=badge],[data-slot^=avatar],style,time')) return t; } return ''; };
  const els = [...root.querySelectorAll(SEL)].filter(e => vis(e) && !e.querySelector('th,[role=columnheader]') && !e.parentElement.closest(SEL));
  for (const e of els) {
    const bs = [...e.querySelectorAll('button,[role=button],[role=switch]')];
    const lab = b => (b.getAttribute('aria-label') || '').trim();
    const byId = b => { const i = b.getAttribute('aria-labelledby'); const t = i && document.getElementById(i.split(' ')[0]); return t ? (t.textContent || '').trim() : '' };
    const sw = e.querySelector('[role=switch]'), menu = bs.filter(b => b.getAttribute('aria-haspopup') === 'menu' || /context_menu/.test(b.getAttribute('data-automation-id')||'') || /^(Actions for |More (actions|options)|更多(操作|选项)|切换.*菜单)| 的操作$/.test(lab(b))).pop();
    if (menu) menu.setAttribute('data-qc-menu', '');
    if (e.querySelector('td[colspan]') && !menu) continue;   // 「No results found」占位行
    if (bs.some(b => /^(Dismiss|关闭)/.test(lab(b)))) continue;   // 公告卡片,不是条目
    const fav = bs.find(b => b.hasAttribute('data-qw-favorite') || /favorites|收藏/.test(lab(b)));
    e.setAttribute('data-qc-row', out.length);
    out.push({ aria: lab(e), menu: menu ? lab(menu) : '', hasMenu: !!menu, title: lead(e),
      sw: sw ? (sw.getAttribute('aria-checked') === 'true') : null, swLabel: sw ? (lab(sw) || byId(sw)) : '',
      fav: fav ? (fav.getAttribute('aria-pressed') === 'true' || /Remove|移除/.test(lab(fav))) : null });
  }
  return out;
}"""
JS_MENU_ITEMS = """() => [...document.querySelectorAll('[role=menu] [role^=menuitem]')]
  .filter(e => e.getBoundingClientRect().width > 0).map(e => e.innerText.trim())"""
JS_DIALOG = """() => { const d=[...document.querySelectorAll('[role=dialog],[role=alertdialog]')].filter(e=>e.getBoundingClientRect().width>0).pop();
  return d ? {text: d.innerText, buttons: [...d.querySelectorAll('button')].filter(b=>b.getBoundingClientRect().width>0)
    .map(b=>(b.innerText.trim()||b.getAttribute('aria-label')||'')).filter(Boolean)} : null }"""
# 点确认与读确认框同一套判据,一步完成。按角色找按钮会在弹窗动画期间查不到,30s 超时后框还留着,后面的命令全被挡住(真机 2026-12-24)
JS_CONFIRM = """([name, label]) => { const d=[...document.querySelectorAll('[role=dialog],[role=alertdialog]')].filter(e=>e.getBoundingClientRect().width>0).pop();
  if (!d || !d.innerText.includes(name)) return false;
  const b=[...d.querySelectorAll('button')].filter(b=>b.getBoundingClientRect().width>0 && !b.disabled && (b.innerText.trim()||b.getAttribute('aria-label')||'')===label);
  if (b.length !== 1) return false; b[0].click(); return true }"""
CONFIRM_RE = re.compile(r"^(Delete.*|删除.*|永久删除|Archive|归档)$")
SEARCH_RE = re.compile(r"search|搜索", re.I)


class AreaError(Exception):
    """给人看的失败;code 是命令退出码(1 失败,2 参数 / 名字不对)。"""

    def __init__(self, msg: str, code: int = 1):
        super().__init__(msg)
        self.code = code


def row_name(raw: dict) -> str:
    """一行的名字:行菜单标签里的名字 > 首个标题文字 > 行自己的 aria-label。"""
    return (action_name(raw["menu"]) or raw["title"] or raw["aria"]).strip()


def rows(pg) -> list[dict]:
    return [{**r, "name": row_name(r)} for r in pg.evaluate(JS_ROWS)]


JS_LOADING = """() => [...(document.querySelector('main')||document.body)
  .querySelectorAll('[aria-busy=true],[role=progressbar],[class*=skeleton],[class*=VegaLoading-root]')]
  .some(e => e.getBoundingClientRect().width > 0 && !e.closest('nav,[data-qc-row] td,.chat-section-content'))"""


# 页面自己说「没有」的话。没有这种话、也没有加载指示 = 多半还没渲染,不能快判为空
JS_SAYS_EMPTY = r"""() => /No results|No .{0,30}(found|yet)|Nothing |don.t have any|未找到|没有找到|暂无|尚无|还没有|无(个人|共享)文件夹|没有(任何|匹配|可)|创建您的第一个|在此处找到/i
  .test((document.querySelector('main')||document.body).innerText)"""


# 没有行、却有「重试」按钮 = 这一区加载失败,不是没有内容
JS_FAILED = r"""() => { const b=[...(document.querySelector('main')||document.body).querySelectorAll('button')]
  .find(e => e.getBoundingClientRect().width>0 && /^(重试|Retry|Try again)$/.test(e.innerText.trim())); return b ? (b.parentElement.innerText||'').slice(0,120) : null }"""


JS_RETRY = r"""() => { const b=[...(document.querySelector('main')||document.body).querySelectorAll('button')]
  .find(e => e.getBoundingClientRect().width>0 && /^(重试|Retry|Try again)$/.test(e.innerText.trim())); if (b) b.click(); return !!b }"""

EMPTY_FAST_S = 7.0


def empty_enough(seconds: float, says_empty: bool) -> bool:
    """能不能下结论「没有条目」:页面明说了 ⇒ 约 7 秒;没明说 ⇒ 约 28 秒。
    网页版的数据 / 故事区冷加载 20-22 秒,期间既没有行也没有加载指示(真机 2026-12-24:7 秒就判空,50 个数据集报成没有)。"""
    return seconds >= (EMPTY_FAST_S if says_empty else 28)


def settled_rows(pg, timeout_s: float = 60) -> list[dict]:
    """列表分批挂载:没有加载指示、名字都已出现、连续两次相同才算稳定。
    到时还在转圈 ⇒ 报错,不返回空表 —— 「没加载出来」不能长得像「没有条目」(网页版数据区冷加载要 10 秒以上)。"""
    retried = False
    prev, empty_at, t0 = None, None, time.time()     # empty_at = 从什么时候起一直是空的
    while time.time() - t0 < timeout_s:
        busy = pg.evaluate(JS_LOADING)
        now = rows(pg)
        names = [r["name"] for r in now]
        if names and all(names) and names == prev:
            return now
        empty_at = (empty_at or time.time()) if not names and not busy else None
        if empty_at and time.time() - empty_at >= EMPTY_FAST_S and empty_enough(time.time() - empty_at, pg.evaluate(JS_SAYS_EMPTY)):
            why = pg.evaluate(JS_FAILED)
            if why is not None and not retried and pg.evaluate(JS_RETRY):   # 读列表是只读动作,替用户点一次「重试」;再失败才报
                retried, empty_at, prev, t0 = True, None, None, time.time()
                pg.wait_for_timeout(1500)
                continue
            if why is not None:
                raise AreaError("这一区加载失败(界面给了「重试」):" + " ".join(why.split()), 5)
            return []
        prev = names
        pg.wait_for_timeout(600)
    raise AreaError(f"{timeout_s:.0f}s 内列表没有加载稳定,不能当成「没有条目」")


def _search_box(pg):
    root = pg.locator("main") if pg.locator("main").count() else pg.locator("body")
    boxes = root.locator("input:visible")
    for i in range(boxes.count()):
        e = boxes.nth(i)
        if SEARCH_RE.search((e.get_attribute("placeholder") or "") + (e.get_attribute("aria-label") or "")):
            return e
    return None


def clear_search(pg) -> None:
    """清掉搜索框里残留的词。上一条命令(或人)留下的词会把列表过滤空,看起来像「没有条目」(真机 2026-12-25:例程区)。"""
    box = _search_box(pg)
    if box is not None and box.input_value():
        box.fill("")
        pg.wait_for_timeout(1200)


def search(pg, q: str) -> None:
    for _ in range(25):   # 搜索框随页面晚到
        box = _search_box(pg)
        if box is not None:
            break
        pg.wait_for_timeout(600)
    else:
        raise AreaError("这个区没有搜索框", 2)
    box.fill(q)
    pg.wait_for_timeout(1200)


def locate(pg, name: str) -> int:
    """整名找一行。当前页没有 ⇒ 用区内搜索框找(列表是分页的,一页 10–25 行)。"""
    clear_search(pg)
    rs = settled_rows(pg)
    i, why = pick_row(rs, name)
    if i is None and "同名" not in why and _search_box(pg) is not None:
        search(pg, name)
        for _ in range(8):   # 数据区的搜索结果晚到好几秒,头几眼看到的还是搜索前那一页(真机 2026-12-24)
            i, why = pick_row(settled_rows(pg), name)
            if i is not None or "同名" in why:
                break
            pg.wait_for_timeout(1200)
    if i is None:
        raise AreaError(why, 2)
    return i


def _row(pg, i: int):
    return pg.locator(f'[data-qc-row="{i}"]')


def _dom_click(loc) -> None:
    loc.first.evaluate("e => e.click()")


def _retag(pg, i: int, name: str) -> int:
    """重新打标记并认回同一行。框架重绘会冲掉 data-qc-*(真机 2026-12-24:刚建完空间,列表自己又刷了一次)。"""
    rs = rows(pg)
    if i < len(rs) and rs[i]["name"] == name:
        return i
    k, why = pick_row(rs, name)
    if k is None:
        raise AreaError(f"列表刷新后认不回这一行:{why}")
    return k


def open_row_menu(pg, i: int) -> list[str]:
    rs = rows(pg)
    if i >= len(rs):
        raise AreaError("列表刚刚变了,这一行不在了")
    if not rs[i]["hasMenu"]:
        raise AreaError("这一行没有操作菜单")
    name = rs[i]["name"]
    for _ in range(5):   # 行先画出来、点击处理后挂上:第一下可能没反应(网页版真机 2026-12-24)
        i = _retag(pg, i, name)
        try:
            row = _row(pg, i)
            row.hover(timeout=3000)
            btn = row.locator("[data-qc-menu]")
            if btn.get_attribute("aria-expanded", timeout=3000) != "true":
                btn.click(timeout=3000)
        except Exception as e:   # 只为重绘 / 遮挡重试;五次都不行由最后的 AreaError 报
            print(f"(行菜单这次没点成:{type(e).__name__},重试)", file=sys.stderr)
            pg.wait_for_timeout(500)
            continue
        prev, same, empty = [], 0, 0
        t0 = time.time()
        while same < 3 and empty < 5:   # 菜单先出通用项,权限查到后再补「编辑 / 删除」等:连续 3 次不变才算齐
            pg.wait_for_timeout(300)
            items = [x for x in pg.evaluate(JS_MENU_ITEMS) if x]
            loading = any(re.match(r"正在加载|Loading", x) for x in items)   # 数据区的菜单先显示「正在加载...」
            if loading and time.time() - t0 > 15:
                raise AreaError("菜单 15 秒内没有加载完", 5)
            same = same + 1 if items and items == prev and not loading else 0
            empty = empty + 1 if not items else 0
            prev = items
        if prev:
            return prev
    raise AreaError("点了操作按钮,菜单没有出现")


SORT_RE = re.compile(r"^(?:Sort by (?P<a>.+)|按照 (?P<b>.+) 排序)$")


def _click_item(pg, k: int) -> None:
    """真实点击菜单项。DOM click 会让菜单与刚弹出的确认框抢焦点,确认框 1 秒多后自己关掉(网页版真机 2026-12-24)。"""
    pg.locator("[role=menu] [role^=menuitem]:visible").nth(k).click()


def _wait_dialog(pg, ms: int):
    for _ in range(ms // 300):
        pg.wait_for_timeout(300)
        d = pg.evaluate(JS_DIALOG)
        if d and d["buttons"]:
            return d
    return None


def _sort(pg, want: str) -> str:
    """换排序,返回原来的值(当前值只写在下拉的 aria-label 里)。选项名整个相等才点。"""
    def current():
        box = pg.locator("[role=combobox]:visible")
        for k in range(box.count()):
            m = SORT_RE.match(box.nth(k).get_attribute("aria-label") or "")
            if m:
                return box.nth(k), (m["a"] or m["b"])
        raise AreaError("这个区没有排序下拉", 2)
    settled_rows(pg)
    box, old = current()
    if old == want:
        return old
    box.click()
    pg.wait_for_timeout(600)
    # 左栏 Recents 自己也是 listbox/option,排除掉
    opts = pg.locator("[role=option]:visible:not(nav *):not([data-automation-id=chat-history-item])")
    names = opts.evaluate_all("es => es.map(e => e.innerText.trim())")
    if want not in names:
        pg.keyboard.press("Escape")
        raise AreaError(f"没有排序方式『{want}』;可选:{' | '.join(names)}", 2)
    opts.nth(names.index(want)).click()   # Base UI 下拉不认 DOM click,要真实指针事件
    pg.wait_for_timeout(1000)
    if current()[1] != want:
        raise AreaError(f"选了『{want}』,下拉仍显示『{current()[1]}』")
    return old


def _flag(r: dict) -> str:
    return "".join((("[开] " if r["sw"] else "[关] ") if r["sw"] is not None else "", "★ " if r["fav"] else ""))


def cmd_list(pg, q=None, sort=None, as_json: bool = False) -> None:
    clear_search(pg)
    old = _sort(pg, sort) if sort else None
    try:
        if q:
            search(pg, q)
        rs = settled_rows(pg)
        if as_json:
            print(json.dumps([{"name": r["name"], "on": r["sw"], "favorite": r["fav"], "menu": r["hasMenu"]} for r in rs], ensure_ascii=False))
        else:
            print("\n".join(_flag(r) + r["name"] for r in rs) if rs else "(没有条目)")
    finally:
        if q:
            search(pg, "")
        if old and old != sort:
            _sort(pg, old)


def cmd_do(pg, name: str, item: str, yes: bool) -> None:
    """点一行的菜单项。删除:确认框里必须出现这个名字才点确认,点完回读该行消失。其它弹窗只打印、留给调用方。"""
    if not is_safe(item) and not yes:
        raise AreaError(f"『{item}』会改动或对外,需加 --yes 确认(对象:{name})", 2)
    i = locate(pg, name)
    items = open_row_menu(pg, i)
    hit = pick_item(items, item)
    if hit is None:
        pg.keyboard.press("Escape")
        raise AreaError(f"菜单里没有『{item}』;可选:{' | '.join(x.splitlines()[0] for x in items)}", 2)
    start = pg.evaluate("() => location.href")
    _click_item(pg, items.index(hit))
    dlg = _wait_dialog(pg, 5000 if norm_item(item) == "delete" else 1800)
    if norm_item(item) == "delete":
        if not dlg or name not in dlg["text"]:
            pg.keyboard.press("Escape")
            raise AreaError("没有等到写着这个名字的确认框,没有删")
        ok = [b for b in dlg["buttons"] if CONFIRM_RE.match(b)]
        if len(ok) != 1:
            pg.keyboard.press("Escape")
            raise AreaError(f"确认框里能当确认的按钮有 {len(ok)} 个(应为 1),没有删")
        for _ in range(10):
            if pg.evaluate(JS_CONFIRM, [name, ok[0]]):
                break
            pg.wait_for_timeout(300)
        else:
            pg.keyboard.press("Escape")
            raise AreaError(f"确认框里的『{ok[0]}』点不下去,已取消,没有删")
        for _ in range(12):
            pg.wait_for_timeout(1000)
            if name not in [r["name"] for r in rows(pg)]:
                print(f"✓ 已删除『{name}』")
                return
        raise AreaError(f"点了确认,『{name}』仍在列表里")
    here = pg.evaluate("() => location.href")
    print(f"✓ 『{name}』→ {item}" + (f"  → {here}" if here != start else ""))
    if dlg:
        print(f"→ 弹出对话框,未替你确认。按钮:{' | '.join(dlg['buttons'])}")


def _set_state(pg, name: str, key: str, want: bool, sel: str, what: str) -> None:
    i = locate(pg, name)
    cur = rows(pg)[i][key]
    if cur is None:
        raise AreaError(f"『{name}』这一行没有{what}", 2)
    word = "开" if want else "关"
    if cur == want:
        print(f"✓ 『{name}』{what}已是{word}")
        return
    _dom_click(_row(pg, i).locator(sel))
    for _ in range(36):   # 服务端慢时 8s 还没翻过来,但点击其实已生效(真机 2026-12-24)⇒ 等到 25s,不补点(补点会翻回去)
        pg.wait_for_timeout(700)
        k, _why = pick_row(rows(pg), name)
        if k is not None and rows(pg)[k][key] == want:
            print(f"✓ 『{name}』{what} → {word}")
            return
    raise AreaError(f"点了『{name}』的{what},回读不是{word}")


def on_off(v: str) -> bool:
    if v.lower() not in ("on", "off"):
        raise AreaError(f"要 on 或 off,收到 {v!r}", 2)
    return v.lower() == "on"


SAVE_RE = re.compile(r"^(Rename|Save|重命名.*|保存|确认|更新)$")


def cmd_rename(pg, name: str, new: str) -> None:
    """菜单里的「重命名…」→ 对话框里装着旧名字的那个输入框 → 保存 → 回读新名字。"""
    items = open_row_menu(pg, locate(pg, name))
    hit = [k for k, x in enumerate(items) if norm_item(x) == "rename"]
    if len(hit) != 1:
        pg.keyboard.press("Escape")
        raise AreaError(f"菜单里没有重命名;可选:{' | '.join(x.splitlines()[0] for x in items)}", 2)
    _click_item(pg, hit[0])
    box = None
    for k_try in range(32):   # 两种:弹对话框(空间),或行内直接变成输入框(研究)
        pg.wait_for_timeout(300)
        if k_try == 16:   # 刚建完空间时列表会自己重画,把刚弹出的框一起冲掉(真机 2026-12-24)。重开一次菜单,只开框不提交
            pg.keyboard.press("Escape")
            again = open_row_menu(pg, locate(pg, name))
            hit = [k for k, x in enumerate(again) if norm_item(x) == "rename"]
            if len(hit) != 1:
                break
            _click_item(pg, hit[0])
            continue
        boxes = pg.locator("input:visible")
        box = next((boxes.nth(k) for k in range(boxes.count()) if boxes.nth(k).input_value() == name
                    and not SEARCH_RE.search((boxes.nth(k).get_attribute("placeholder") or "")
                                             + (boxes.nth(k).get_attribute("aria-label") or ""))), None)
        if box is not None:
            break
    if box is None:
        pg.keyboard.press("Escape")
        raise AreaError("没找到装着旧名字的输入框,没有改")
    box.fill(new)
    pg.wait_for_timeout(400)
    dlg = pg.evaluate(JS_DIALOG)
    if dlg is None:
        box.press("Enter")
    else:
        ok = [b for b in dlg["buttons"] if SAVE_RE.match(b)]
        if len(ok) != 1:
            pg.keyboard.press("Escape")
            raise AreaError(f"对话框里能当保存的按钮有 {len(ok)} 个(应为 1),没有改")
        pg.locator("[role=dialog]:visible,[role=alertdialog]:visible").last.get_by_role(
            "button", name=ok[0], exact=True).click()
    for _ in range(15):
        pg.wait_for_timeout(1000)
        if new in [r["name"] for r in rows(pg)]:
            print(f"✓ 『{name}』→『{new}』")
            return
    raise AreaError("保存后列表里没看到新名字")


COMMANDS = ("area", "area-menu", "area-do", "area-toggle", "favorite", "rename")


def dispatch(pg, c: str, a: list[str]) -> None:
    """pg 已经在目标区。a = 去掉区名后的参数。结束时清掉自己填的搜索词。"""
    def val(flag):
        return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else None
    pos = [x for x in a if x != "--yes"]
    if c == "area":
        cmd_list(pg, val("--search"), val("--sort"), "--json" in a)
        return
    need = {"area-menu": 1, "area-do": 2, "area-toggle": 2, "favorite": 2, "rename": 2}[c]
    if len(pos) != need:
        raise AreaError(f"{c} 要 {need + 1} 个参数(区名 + {need} 个),收到 {len(pos) + 1} 个", 2)
    try:
        if c == "area-menu":
            print("\n".join(x.splitlines()[0] for x in open_row_menu(pg, locate(pg, pos[0]))))
            pg.keyboard.press("Escape")
        elif c == "area-do":
            cmd_do(pg, pos[0], pos[1], "--yes" in a)
        elif c == "area-toggle":
            _set_state(pg, pos[0], "sw", on_off(pos[1]), "[role=switch]", "开关")
        elif c == "rename":
            cmd_rename(pg, pos[0], pos[1])
        elif c == "favorite":
            _set_state(pg, pos[0], "fav", on_off(pos[1]),
                       "[data-qw-favorite],button[aria-label*=favorites],button[aria-label*=收藏]", "收藏")
    finally:
        box = _search_box(pg)
        if box is not None and box.input_value() == pos[0]:   # 只清 locate 自己填的词
            box.fill("")
