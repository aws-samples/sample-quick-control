#!/usr/bin/env python3
"""chrome_as.py — 控制 Amazon Quick 网页版（quicksight.aws.amazon.com）。

自 v2.0 起底层是 **CDP/playwright**（连持久 profile Chrome 的 :9445），不再走
AppleScript。命令名与 stdout 格式与 v1.x 完全兼容——调用方（PPT repo 的 demo.py）
用 subprocess 调用并可能解析输出，故契约不变。

一律用: uv run --with playwright python chrome_as.py <命令> [参数]
前置: uv run python web_ensure.py ensure   （起带 CDP 的持久 profile Chrome，幂等）
      uv run python web_ensure.py login    （在该窗口里人工完成一次登录）

━━━ 通用原语 ━━━
  tabs                        列出所有标签(编号+标题+URL)
  find <urlsub>               找含该 URL 子串的标签
  state <urlsub>              读 url/title/signedIn/h1
  buttons <urlsub>            列出全页可点元素(索引+文字)
  click <urlsub> <文字>       按文字点击
  fill <urlsub> <label> <值>  按 label/placeholder/aria 填输入框
  eval <urlsub> <js>          注入任意 JS(也可从 stdin)
  evalf <urlsub> <jsfile>     从文件读 JS 执行
  screenshot [路径]           截图

━━━ 读命令层(零副作用) ━━━
  goto <区>                   打开左栏任一区(支持中文别名)
  wait-text <文字> [超时]     轮询等文字出现
  dump [urlsub] [selector]    读主内容区文本
  list [urlsub]               粗读当前区列表
  view <grid|list|table|card>  切换视图
  filter <recent|mine|favorites|shared|all>  筛选列表
  search <词>                 区内搜索框
  sort [列名]                 列排序
  page <first|prev|next|last|页码>  翻页
  tab <名>                    区内标签切换
  open <资产名>               打开列表项
  open-menu <资产名>          打开行级菜单(只展开)
  help / user-menu / toggle-nav / open-chat / chat-search / more-menu / dismiss-banner  帮助(新版已无) / 用户菜单 / 收起或展开左栏 / 打开聊天面板 / 打开对话搜索 / 打开「更多」菜单 / 关掉顶部横幅

━━━ 任意区的列表(与桌面端同一份实现 area_engine.py) ━━━
  area <区> [--search 词] [--sort "<排序名>"]    列出条目(带开关 / 收藏状态)
  area-menu <区> "<完整名字>"                    列出这一行菜单里有什么
  area-do <区> "<完整名字>" "<菜单项>" [--yes]    点菜单项;会改动或对外的必须 --yes,弹窗不替你确认(删除除外)
  area-toggle <区> "<完整名字>" on|off           行内开关,回读
  favorite <区> "<完整名字>" on|off              收藏 / 取消收藏,回读
  rename <区> "<完整名字>" "<新名字>"            菜单里有「重命名…」的才行(空间),回读

━━━ 网页版聊天与创建(web_chat.py) ━━━
  chat-new / chat-read / chat-stop             新对话 / 读当前对话 / 停止生成
  chat-list / chat-open "<完整标题>"|<id> / chat-delete "<完整标题>"|<id> --confirm  列出对话和 id / 打开对话 / 删除对话(不可逆,删后回读)
  chat-send "<文本>" [--no-wait]               在当前网页对话里发送,等回复并打印
  chat-attach <文件>                           给下一条消息带上本地文件
  chat-export [路径] [--with-tools]            把当前对话写成 Markdown 文件
  (上面几条都可加 --conversation <id>:认准这一个对话,开着多个标签时不会发错地方)
  create <agent|skill|flow|routine|analysis|research> "<描述>"   用一句话创建(反问时用 chat-send 接着答)

━━━ 控制面板与数据集(只读;web_bi.py) ━━━
  dashboard "<完整名字>" [--sheet "<工作表>"] [--json]          有哪些工作表、上面写了什么
  dashboard-pdf "<完整名字>" [路径] [--sheet "<工作表>"]        存成 PDF
  dataset "<完整名字>" [--json]                               有哪些列、什么类型

━━━ 写命令层 ━━━
  create-space <名>                建空间
  delete-space <名> --confirm      删空间(高危,需 --confirm)
  create-app <描述>                建 App(新开标签走「创建」会话,打印 app_id=…)
  delete-app <完整名字> --confirm  删 App(高危,需 --confirm;只认完整名字,确认框点名回读)
  approve-prompts --app <id>       在该 App 的编辑会话里点构建期授权框
  app-edit "<修改指令>" --app <id>  对话式改 App(草稿保护 / 版本号判据 / 反问检测;退 0·3·1)
  publish-app --app <id>           发布 App 到库
  share-app [<用户名|邮箱|群组>] --app <id> [--yes]   共享 App(查看者);不给名字 = 列出现在共享给了谁
                                   ⚠️ 选中候选就立刻生效,所以不加 --yes 只列候选
  unshare-app <名单里的名字> --app <id> --yes         撤掉某人 / 某群组的访问
  ⚠️ App 写命令一律 --app:多个 App 标签共存时按 id 精确定位,不再作用于「第一个标签」

--json:chat-send / chat-read / chat-list / area 可加
退出码:0 成 · 1 失败 · 2 参数不对或拒绝执行 · 3 等人处理 · 5 稍后再试(没生成完 / 另一条命令正占着网页)

环境变量: QUICK_WEB_CDP_PORT（默认 9445）
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

PORT = os.environ.get("QUICK_WEB_CDP_PORT", "9445")
CDP = f"http://127.0.0.1:{PORT}"

from web_urls import WEB_BASE  # noqa: E402  URL 约定的唯一来源(区域 / 账户可由环境变量覆盖)

GOTO_RENDER_MS = 30000          # 文件夹区冷加载实测 23s、热加载 ~4s
# ⚠️ 页面可能有多个 h1 且第一个是空的(文件夹区真机),querySelector('h1') 会读到空 ⇒ 取第一个非空的。
_JS_FIRST_H1 = "([...document.querySelectorAll('h1')].map(e=>(e.innerText||'').trim()).find(t=>t)||'')"
_JS_AREA_RENDERED = (f"() => {_JS_FIRST_H1}.length > 0"
                     " || document.querySelector('[role=columnheader], th') !== null")

# slug 取 2026-12 改版后的落点(真机):「我的内容」→ 资料库 start/library;
# 聊天代理与流程合进「自定义」start/customize?tab=…。旧 slug 仍会被重定向,但多一跳且 URL 判据会对不上。
AREA_ALIAS = {
    "mystuff": "library", "我的内容": "library", "library": "library", "资料库": "library",
    "customize": "customize", "自定义": "customize",
    "spaces": "spaces", "空间": "spaces",
    "research": "research", "研究": "research",
    "agents": "customize?tab=agents", "聊天代理": "customize?tab=agents", "座席": "customize?tab=agents",
    "apps": "apps", "应用程序": "apps",
    "flows": "customize?tab=flows", "流程": "customize?tab=flows", "流": "customize?tab=flows",
    "analyses": "analyses", "分析": "analyses",
    "dashboards": "dashboards", "控制面板": "dashboards", "仪表盘": "dashboards",
    "data": "data", "数据": "data",
    "personal": "folders/personal", "我的文件夹": "folders/personal",
    "shared": "folders/shared", "共享文件夹": "folders/shared",
    # 2026-12 改版新增的左栏区(真机 2026-12-15:点左栏按钮落到 start/feed、start/routines)
    "feed": "feed", "信息流": "feed", "activity": "feed",
    "routines": "routines", "例程": "routines",
    "skills": "customize?tab=skills", "技能": "customize?tab=skills",
    "plugins": "customize?tab=plugins", "插件": "customize?tab=plugins",
    "knowledge": "customize?tab=knowledge", "brand": "customize?tab=brand-kits", "品牌资产": "customize?tab=brand-kits",
    "connections": "customize?tab=connections", "连接器": "customize?tab=connections",
    # 左栏「更多」里的区(真机 2026-12-24 逐个点出来的)
    "topics": "topics", "主题": "topics", "stories": "stories", "故事": "stories", "scenarios": "scenarios", "场景": "scenarios",
    "automations": "automations", "自动化": "automations", "datasources": "data?tab=datasource", "数据源": "data?tab=datasource",
}

# 左栏全部区的规范名(唯一来源:pipeline_doctor 逐区体检、测试覆盖都从这里取)
AREAS = ("feed", "mystuff", "spaces", "research", "agents", "apps", "flows",
         "analyses", "dashboards", "data", "personal", "shared", "routines",
         "topics", "stories", "scenarios", "automations")

# 各区文字/aria 不统一,故一个模式对多个候选。均为 v1.x 真机验证过的文案。
_VIEW_MAP = {
    "grid": ["网格视图", "流列表网格视图", "Grid view"],
    "list": ["列表视图", "List view"],
    "table": ["表格视图", "流列表表视图"],
    "card": ["卡片视图"],
}
_FILTER_MAP = {   # 新版(2026-12)空间 / 资料库的标签是英文,旧版中文保留作后备
    "recent": ["最近使用", "Recent"], "mine": ["Owned by you", "由我创建"], "favorites": ["收藏夹", "Favorites"],
    "shared": ["Shared with you", "与您共享", "与您共享的", "与我共享"], "all": ["全部", "All"],
}
_PAGE_MAP = {   # 新版分页按钮是中文 aria-label「转到…页」
    "first": ["转到第一页", "Go to first page", "First"],
    "prev": ["转到上一页", "Go to previous page", "Previous page", "Previous"],
    "next": ["转到下一页", "Go to next page", "Next page", "Next"],
    "last": ["转到最后一页", "Go to last page", "Last"],
}

CLICK_SEL = "button,[role=button],a[href],[role=tab],[role=menuitem],[role=menuitemcheckbox]"


def _as_string(py: str) -> str:
    """把 Python 字符串变成 AppleScript 字面量（转义反斜杠与双引号）。

    AppleScript 时代(v1.x)遗留：CDP 实现不再使用它，保留以兼容既有单元测试。
    """
    return '"' + py.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ───────────────────────── CDP 连接底座 ─────────────────────────

def _connect():
    """连上持久 profile Chrome。返回 (pw, browser)。"""
    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        b = pw.chromium.connect_over_cdp(CDP)
    except Exception as e:
        pw.stop()
        print(
            f"✗ 连不上 CDP {CDP}: {str(e)[:120]}\n"
            f"  先跑: uv run python web_ensure.py ensure",
            file=sys.stderr,
        )
        sys.exit(1)
    return pw, b


def _page(urlsub: str = "quicksight"):
    """取 url 含 urlsub 的标签。返回 (pw, browser, page)。

    不用 browser.new_page()——该实例不支持 Browser context management。
    """
    pw, b = _connect()
    for c in b.contexts:
        for p in c.pages:
            try:
                if urlsub in (p.url or ""):
                    return pw, b, p
            except Exception:
                pass
    b.close()
    pw.stop()
    print(f"未找到匹配标签: {urlsub}")
    sys.exit(0)  # 软失败 exit 0(契约)


def _close(pw, b) -> None:
    try:
        b.close()
    finally:
        pw.stop()


# ───────────────────────── 通用原语 ─────────────────────────

def tabs() -> None:
    pw, b = _connect()
    try:
        out = []
        for wi, c in enumerate(b.contexts, 1):
            for ti, p in enumerate(c.pages, 1):
                try:
                    out.append(f"{wi}-{ti} | {p.title()} :: {p.url}")
                except Exception:
                    pass
        print("\n".join(out))
    finally:
        _close(pw, b)


def find(urlsub: str) -> None:
    pw, b = _connect()
    try:
        for wi, c in enumerate(b.contexts, 1):
            for ti, p in enumerate(c.pages, 1):
                if urlsub in (p.url or ""):
                    print(f"窗口{wi} 标签{ti} :: {p.url}")
                    return
        print(f"未找到匹配标签: {urlsub}")
    finally:
        _close(pw, b)


def state(urlsub: str = "quicksight") -> None:
    pw, b, pg = _page(urlsub)
    try:
        # signedIn 字段语义沿用 v1.x(契约的一部分)。正则只看 host+path、不看查询串:
        # 已登录的落地页 URL 带 `?sso_login=true`,对整个 href 跑会误报 false(2026-12-15 真机)。
        print(
            pg.evaluate(
                "()=>JSON.stringify({url:location.href,title:document.title,"
                "signedIn:!/signin|auth|login/i.test(location.host+location.pathname),"
                "h1:"+_JS_FIRST_H1+"})"
            )
        )
    finally:
        _close(pw, b)


def buttons(urlsub: str = "quicksight") -> None:
    pw, b, pg = _page(urlsub)
    try:
        print(
            pg.evaluate(
                """() => {
  const ns = document.querySelectorAll('button,[role=button],a[href],[role=tab],[role=menuitem]');
  const out = [];
  ns.forEach((e, i) => {
    const r = e.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) {
      const t = (e.getAttribute('aria-label') || e.innerText || '').replace(/\\s+/g, ' ').trim();
      if (t) out.push(i + ':' + t.slice(0, 28));
    }
  });
  return 'URL=' + location.href + '\\n共' + out.length + '个:\\n' + out.join('\\n');
}"""
            )
        )
    finally:
        _close(pw, b)


def _click_on(pg, text: str) -> str:
    """点可见的、文字(innerText 或 aria-label)等于该文字的元素;没有完全相等的才退到「包含」。返回契约格式字符串。
    只看可见元素:改版后折叠的导航里有同名隐藏按钮,旧实现会点到它们。"""
    return pg.evaluate(
        """(kw) => {
  const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const ns = [...document.querySelectorAll('%s')].filter(vis);
  const lab = e => (e.getAttribute('aria-label') || e.innerText || '').replace(/\\s+/g, ' ').trim();
  const hit = ns.find(e => lab(e) === kw) || ns.find(e => lab(e).includes(kw)
    && !e.closest('[data-automation-id^=chat-history]'));   // 历史对话的标题什么字都可能有,只接受完全相等
  if (!hit) return 'NOTFOUND:' + kw;
  hit.click();
  return 'CLICKED:' + lab(hit).slice(0, 40);
}""" % CLICK_SEL,
        text,
    )


def click(urlsub: str, text: str) -> None:
    pw, b, pg = _page(urlsub)
    try:
        print(_click_on(pg, text))
    finally:
        _close(pw, b)


def fill(urlsub: str, label: str, value: str) -> None:
    pw, b, pg = _page(urlsub)
    try:
        print(
            pg.evaluate(
                """([kw, v]) => {
  const ns = document.querySelectorAll('input,textarea,[contenteditable=true]');
  for (const e of ns) {
    const m = e.getAttribute('aria-label') || e.getAttribute('placeholder') || e.name || '';
    if (m.includes(kw)) {
      e.focus();
      if (e.isContentEditable) { e.innerText = v; }
      else {
        const d = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')
               || Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value');
        if (d && d.set) d.set.call(e, v); else e.value = v;
      }
      e.dispatchEvent(new Event('input', {bubbles: true}));
      e.dispatchEvent(new Event('change', {bubbles: true}));
      return 'FILLED[' + m.slice(0, 20) + ']=' + v;
    }
  }
  return 'NOFIELD:' + kw;
}""",
                [label, value],
            )
        )
    finally:
        _close(pw, b)


def eval_js(urlsub: str, js: str) -> None:
    pw, b, pg = _page(urlsub)
    try:
        r = pg.evaluate(js)
        print(r if isinstance(r, str) else json.dumps(r, ensure_ascii=False, default=str))
    finally:
        _close(pw, b)


def screenshot(path: str = "/tmp/quickweb.png") -> None:
    """CDP 带来的新能力：AppleScript 时代因终端无屏幕录制权限做不到。"""
    pw, b, pg = _page("quicksight")
    try:
        pg.screenshot(path=path)
        print(f"✓ 截图 → {path}")
    finally:
        _close(pw, b)


# ───────────────────────── 读命令层 ─────────────────────────

def goto(area: str) -> None:
    slug = AREA_ALIAS.get(area, area)
    pw, b, pg = _page("quicksight")
    try:
        pg.goto(WEB_BASE + slug, wait_until="domcontentloaded")
        # 等 SPA 渲染出区标题或列表再返回(2026-12-15 真机:不等的话紧跟的 state/dump 读到空 h1)。
        # 文件夹区没有 h1,只有表头 ⇒ 两者任一出现即可。超时不算失败(stdout 契约不变),在 stderr 留痕。
        try:
            pg.wait_for_function(_JS_AREA_RENDERED, timeout=GOTO_RENDER_MS)
        except Exception:
            print(f"(goto: {GOTO_RENDER_MS // 1000}s 内未见区标题或列表,可能仍在渲染)", file=sys.stderr)
        print(f"→ goto {slug}")
    finally:
        _close(pw, b)


def wait_text(text: str, timeout: float = 20) -> None:
    pw, b, pg = _page("quicksight")
    try:
        deadline = time.time() + float(timeout)
        while time.time() < deadline:
            if text in pg.evaluate("()=>document.body.innerText"):
                print(f"OK: 出现 {text}")
                return
            time.sleep(1)
        print(f"TIMEOUT: 未等到 {text}")
        sys.exit(1)
    finally:
        _close(pw, b)


def dump(urlsub: str = "quicksight", sel: str | None = None) -> None:
    pw, b, pg = _page(urlsub)
    try:
        if sel:
            r = pg.evaluate(
                "(s)=>{const e=document.querySelector(s);return e?e.innerText.slice(0,2000):'NOEL';}",
                sel,
            )
        else:
            r = pg.evaluate(
                "()=>{const m=document.querySelector('main')||document.body;"
                "return m.innerText.replace(/\\n{2,}/g,'\\n').slice(0,2000);}"
            )
        print(r)
    finally:
        _close(pw, b)


def list_area(urlsub: str = "quicksight") -> None:
    """quicksight 列表非标准 table,故读 main.innerText 逐行过滤。"""
    pw, b, pg = _page(urlsub)
    try:
        print(
            pg.evaluate(
                r"""() => {
  const m = document.querySelector('main') || document.body;
  const skip = /^(名称|描述|创建者|上次修改时间|上次更新时间|操作|全部|由我创建|收藏夹|与我共享|最近使用|表格视图|卡片视图|Items per page|\d+|First|Previous|Next|Last|Page \d+|\s*)$/;
  const seen = new Set(), out = [];
  for (const line of m.innerText.split('\n')) {
    const t = line.replace(/\s+/g, ' ').trim();
    if (t && t.length > 1 && t.length < 100 && !skip.test(t) && !seen.has(t)) {
      seen.add(t); out.push(t.slice(0, 80));
    }
  }
  return '共' + out.length + '行:\n' + out.slice(0, 50).join('\n');
}"""
            )
        )
    finally:
        _close(pw, b)


def _click_retry(pg, text: str, tries: int = 8) -> str:
    """薄重试兜底 SPA 懒加载(playwright 的自动等待只覆盖 locator API,不覆盖注入式点击)。"""
    r = "NOTFOUND"
    for _ in range(tries):
        r = _click_on(pg, text)
        if r.startswith("CLICKED"):
            return r
        time.sleep(1)
    return r


def view(mode: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        _say(f"view {mode}", _first_click(pg, _VIEW_MAP.get(mode, [mode])))
    finally:
        _close(pw, b)


def filter_area(scope: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        _say(f"filter {scope}", _first_click(pg, _FILTER_MAP.get(scope, [scope])))
    finally:
        _close(pw, b)


def tab(name: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        _say(f"tab {name}", _click_on(pg, name))
    finally:
        _close(pw, b)


def sort_area(col: str | None = None) -> None:
    pw, b, pg = _page("quicksight")
    try:
        if col:
            _say(f"sort {col}", _click_on(pg, col)); return
        _say("sort", _first_click(pg, ["排序", "Column actions", "Not sorted", "Clear sort"]))
    finally:
        _close(pw, b)


def page(direction: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        if direction.isdigit():
            _say(f"page {direction}", _first_click(pg, [f"Page {direction}", f"Go to page {direction}"])); return
        _say(f"page {direction}", _first_click(pg, _PAGE_MAP.get(direction, [direction])))
    finally:
        _close(pw, b)


def search_area(kw: str) -> None:
    """区内搜索框(避开左栏全局搜索)。CDP 下 fill 直接生效,不需剪贴板 hack。"""
    pw, b, pg = _page("quicksight")
    try:
        print(
            pg.evaluate(
                """(kw) => {
  const ns = document.querySelectorAll('input[type=text],input[type=search],input:not([type]),textarea');
  for (const e of ns) {
    const r = e.getBoundingClientRect();
    const ph = e.getAttribute('placeholder') || e.getAttribute('aria-label') || '';
    if (r.width > 0 && r.height > 0 && /搜索|search/i.test(ph)) {
      e.focus();
      const d = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value');
      if (d && d.set) d.set.call(e, kw); else e.value = kw;
      e.dispatchEvent(new Event('input', {bubbles: true}));
      return 'SEARCH[' + ph.slice(0, 20) + ']=' + kw;
    }
  }
  return 'NOSEARCHBOX';
}""",
                kw,
            )
        )
    finally:
        _close(pw, b)


def open_item(name: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        _say(f"open {name}", _first_click_retry(pg, [name]))
    finally:
        _close(pw, b)


def open_menu(name: str) -> None:
    """行级菜单:新版每行的触发器 aria-label 是「<名字> 的操作」。旧实现忽略名字,点的是页面上第一个「…操作」。"""
    pw, b, pg = _page("quicksight")
    try:
        _say(f"open-menu {name}", _first_click_retry(pg, [f"{name} 的操作", f"{name} actions", f"Actions for {name}"]))
    finally:
        _close(pw, b)


_SHELL_MAP = {   # 2026-12 新版壳层(导航浮层里);help 新版已无 ⇒ shell_cmd 退 4
    "help": ["帮助"], "user-menu": ["User menu"], "toggle-nav": ["Open navigation"],
    "open-chat": ["新对话", "New chat"], "chat-search": ["搜索聊天", "搜索"], "more-menu": ["更多", "More"],
}


def shell_cmd(which: str) -> None:
    """壳层按钮。新版(2026-12)导航默认折叠:新对话 / 搜索 / 更多 / 用户菜单都在「Open navigation」展开后的浮层里。"""
    pw, b, pg = _page("quicksight")
    try:
        cands = _SHELL_MAP.get(which, [which])
        if which == "help":
            print("help:新版壳层没有「帮助」入口(不猜)", file=sys.stderr); sys.exit(4)
        if which != "toggle-nav" and _first_click(pg, cands).startswith("NOTFOUND"):
            _click_on(pg, "Open navigation"); time.sleep(1.0)
            _say(which, _first_click(pg, cands)); return
        _say(which, _first_click(pg, cands) if which != "toggle-nav" else _click_on(pg, "Open navigation"))
    finally:
        _close(pw, b)


def dismiss_banner() -> None:
    pw, b, pg = _page("quicksight")
    try:
        r = _first_click(pg, ["关闭", "Dismiss", "Close banner"])
        print(f"dismiss-banner: {r}" if r.startswith("CLICKED") else "dismiss-banner: (没有可关的横幅)")
    finally:
        _close(pw, b)


# ───────────────────────── 写命令层 ─────────────────────────
# v1.x 的剪贴板 hack(pbcopy + 提标签前台 + Cmd+V)已删除:CDP 下 locator.fill()
# 直接写入 MUI 输入框(2026-07-27 实测)。写操作因此变为静默后台执行。

def _fill_by(pg, pred_js: str, value: str, tries: int = 6) -> bool:
    """按 JS 谓词找输入框并 fill。pred_js 收一个 element 返回 bool。"""
    for _ in range(tries):
        ok = pg.evaluate(
            """([pred, v]) => {
  const f = new Function('e', 'return (' + pred + ')(e)');
  for (const e of document.querySelectorAll('input,textarea')) {
    if (f(e)) {
      e.focus();
      const proto = e.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement : window.HTMLInputElement;
      const d = Object.getOwnPropertyDescriptor(proto.prototype, 'value');
      if (d && d.set) d.set.call(e, v); else e.value = v;
      if (e._valueTracker) e._valueTracker.setValue('');
      e.dispatchEvent(new Event('input', {bubbles: true}));
      e.dispatchEvent(new Event('change', {bubbles: true}));
      return true;
    }
  }
  return false;
}""",
            [pred_js, value],
        )
        if ok:
            return True
        time.sleep(1)
    return False


def _wait_text_on(pg, text: str, timeout: float = 20) -> bool:
    deadline = time.time() + float(timeout)
    while time.time() < deadline:
        if text in pg.evaluate("()=>document.body.innerText"):
            return True
        time.sleep(1)
    return False


def _click_exact(pg, label: str, tries: int = 6) -> bool:
    """点文字精确等于 label 且未禁用的按钮/菜单项(去空白后比较)。"""
    for _ in range(tries):
        ok = pg.evaluate(
            """(lab) => {
  // 打开的对话框里的按钮优先:页面上常有同名按钮(空间页的「创建」入口 vs 对话框里的「创建」提交,真机 2026-12-17)
  const hits = [...document.querySelectorAll('button,[role=menuitem]')].filter(e => {
    const r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && !e.disabled && (e.innerText || '').replace(/\\s+/g, '') === lab; });
  const hit = hits.find(e => e.closest('[role=dialog],[role=alertdialog]')) || hits[0];
  if (hit) { hit.click(); return true; }
  return false;
}""",
            label,
        )
        if ok:
            return True
        time.sleep(1)
    return False


def create_space(name: str) -> None:
    pw, b, pg = _page("quicksight")
    try:
        pg.goto(WEB_BASE + "spaces", wait_until="domcontentloaded")
        print("→ goto spaces")
        _wait_text_on(pg, "创建空间", 15)
        r = "NOTFOUND"
        for _ in range(5):   # 按钮先画出来、点击处理后挂上:点了没弹框就再点(只是开对话框,重复点无害)
            # 整个相等,不用包含匹配:左栏历史里有「创建 Quick 应用程序」这种标题时会点到那条对话(真机 2026-12-24)
            hit = next((x for x in ("创建空间", "创建") if _click_exact(pg, x, tries=1)), None)
            r = f"CLICKED:{hit}" if hit else "NOTFOUND:创建空间 | 创建"
            if hit:
                try:   # 「为空间命名」是输入框的 aria-label,不在页面文字里 ⇒ 等输入框本身
                    pg.locator("[role=dialog] input[aria-label*=命名],[role=dialog] input[placeholder*=命名]").first.wait_for(
                        state="visible", timeout=4000)
                    break
                except Exception as e:  # 没弹出来就再点;最终仍没有,下面的 NONAME 会报
                    print(f"(创建框没弹出:{type(e).__name__},重试)", file=sys.stderr)
            time.sleep(1)
        print(f"open: {r}")
        ok = _fill_by(pg, "e => (e.getAttribute('aria-label')||e.placeholder||'').includes('命名')", name)
        print(f"fill: {'FILLED' if ok else 'NONAME'}")
        if not ok:
            print("中止:未找到命名框")
            sys.exit(1)
        time.sleep(1)
        submitted = _click_exact(pg, '创建')
        print(f"submit: {'SUBMIT' if submitted else 'NOCREATE'}")
        if not submitted:
            sys.exit(1)
        time.sleep(4)
        if not _wait_text_on(pg, name, 10):   # 回读:新空间页 / 列表里出现这个名字
            print(f"中止:提交后没看到空间 {name}"); sys.exit(1)
        print(
            "state: "
            + pg.evaluate("()=>(document.querySelector('h1')||{}).innerText||location.href")
        )
    finally:
        _close(pw, b)


def delete_space(name: str) -> None:
    """高危:只删传入名字的空间。--confirm 由 dispatcher 把关。

    v1.x 的 i18n 坑仍在:确认框提示"键入 Delete"但实际校验中文"删除"。
    但 CDP 下不再需要剪贴板粘贴——fill 直接生效。
    """
    pw, b, pg = _page("quicksight")
    try:
        pg.goto(WEB_BASE + "spaces", wait_until="domcontentloaded")
        print("→ goto spaces")
        if not _wait_text_on(pg, name, 15):
            print(f"中止:列表里没等到空间 {name}(不存在或未渲染)")
            sys.exit(1)
        # 行与菜单都用通用引擎认(整名相等、等菜单项补全);下面的输出行是对外契约,不改
        import area_engine as ae
        try:
            items = ae.open_row_menu(pg, ae.locate(pg, name))
        except ae.AreaError as e:
            print(f"menu: NOROW\n中止:{e}")
            sys.exit(1)
        print("menu: MENU")
        hit = ae.pick_item(items, "delete")
        if hit is None:
            print("delete-menu: NODEL")
            print("中止:菜单里没找到删除项")
            sys.exit(1)
        ae._click_item(pg, items.index(hit))
        print("delete-menu: DLGCLICK")
        # 确认框两代:旧版要输入确认词(提示写 Delete,实际校验中文「删除」);新版(2026-12)只有「取消 / 删除」两个按钮
        kind = None
        for _ in range(8):
            kind = pg.evaluate(
                "(n)=>{const d=[...document.querySelectorAll('[role=dialog],[role=alertdialog]')].find(x=>x.getBoundingClientRect().width>0&&x.innerText.includes(n));"
                "return d ? (d.querySelector('input') ? 'typed' : 'plain') : null;}", name)
            if kind:
                break
            time.sleep(1)
        if not kind:
            print("中止:删除确认弹窗未出现(或弹窗里没有这个空间名)")
            sys.exit(1)
        if kind == "typed":
            _fill_by(pg, "e => e.closest('[role=dialog],[role=alertdialog]') !== null", "删除")
            print("type-confirm: pasted")
            enabled = False
            for _ in range(6):
                if pg.evaluate(
                    "()=>{const d=document.querySelector('[role=dialog],[role=alertdialog]');"
                    "if(!d)return false;const b=d.querySelector('[data-testid=delete-space-dialog-delete-button]');"
                    "return !!(b&&!b.disabled);}"
                ):
                    enabled = True
                    break
                time.sleep(1)
            if not enabled:
                print("中止:确认后删除按钮仍禁用(确认词/粘贴失败)")
                sys.exit(1)
            pg.evaluate(
                "()=>{const d=document.querySelector('[role=dialog],[role=alertdialog]');"
                "d.querySelector('[data-testid=delete-space-dialog-delete-button]').click();}"
            )
        elif not _click_exact(pg, "删除", tries=3):   # 对话框里的按钮优先(见 _click_exact)
            print("中止:确认框里没有可点的「删除」")
            sys.exit(1)
        print("final: DELETED")
        time.sleep(4)
        pg.goto(WEB_BASE + "spaces", wait_until="domcontentloaded")
        print("→ goto spaces")
        time.sleep(4)
        gone = name not in pg.evaluate("()=>document.body.innerText")
        print(f"verify: {'已删除' if gone else '仍在'}")
        if not gone:
            sys.exit(1)
    finally:
        _close(pw, b)


_DEL_APP_RE = re.compile(r"永久删除[“\"](.+?)[”\"]")


def app_delete_target(dialog_text: str) -> str | None:
    """删除确认框点名的是哪个 App(纯函数,有单测)。

    确认框原文(真机 2026-12-17):「将对所有人永久删除“QC Sandbox 2”且无法撤消。」——
    名字在引号里,所以「QC Sandbox」不会误认「QC Sandbox 2」。子串判断会认错,必须整名相等。
    """
    m = _DEL_APP_RE.search(dialog_text or "")
    return m.group(1) if m else None


_JS_APP_ROW_TRIGGERS = "(n)=>[...document.querySelectorAll('button,[role=button]')].filter(b=>b.getBoundingClientRect().width>0&&(b.getAttribute('aria-label')||'')===n+' 的操作').length"


def delete_app(name: str) -> None:
    """高危:只删**完整名字**等于 name 的 App。--confirm 由 dispatcher 把关。

    路径(真机 2026-12-17):应用程序区 → 行触发器「<名> 的操作」→「删除…」→ 确认框「取消 / 删除」(无输入框)。
    三处回读:触发器恰好一个;确认框点名 == name;删后列表里该触发器消失。
    """
    pw, b, pg = _page("quicksight")
    try:
        pg.goto(WEB_BASE + "apps", wait_until="domcontentloaded")
        print("→ goto apps")
        n = 0
        for _ in range(15):   # SPA 懒加载:列表文字先到,行按钮后挂
            n = pg.evaluate(_JS_APP_ROW_TRIGGERS, name)
            if n:
                break
            time.sleep(1)
        if n != 1:
            print(f"中止:名为「{name}」的 App 行触发器有 {n} 个(应为 1)"); sys.exit(1)
        pg.evaluate("(n)=>[...document.querySelectorAll('button,[role=button]')].find(b=>b.getBoundingClientRect().width>0&&(b.getAttribute('aria-label')||'')===n+' 的操作').click()", name)
        time.sleep(1)
        if not _click_exact(pg, "删除…", tries=4):
            print("中止:行菜单里没有「删除…」"); sys.exit(1)
        target = None
        for _ in range(8):
            txt = pg.evaluate("()=>document.body.innerText")
            target = app_delete_target(txt)
            if target:
                break
            time.sleep(1)
        print(f"confirm-dialog: {target!r}")
        if target != name:
            pg.keyboard.press("Escape")
            print(f"中止:确认框点名的是 {target!r},不是 {name!r} —— 没点删除"); sys.exit(1)
        clicked = pg.evaluate(
            """(n) => {
  const want = '永久删除“' + n + '”';
  const bs = [...document.querySelectorAll('button')].filter(b => b.getBoundingClientRect().width > 0 && b.innerText.trim() === '删除');
  const hit = bs.filter(b => { for (let p = b, i = 0; p && i < 8; p = p.parentElement, i++) if ((p.innerText || '').includes(want)) return true; return false; });
  if (hit.length !== 1) return false;
  hit[0].click(); return true;
}""", name)
        if not clicked:
            print("中止:确认框里的「删除」不唯一或不存在"); sys.exit(1)
        print("final: DELETED")
        time.sleep(3)
        pg.goto(WEB_BASE + "apps", wait_until="domcontentloaded")
        pg.wait_for_function(_JS_AREA_RENDERED, timeout=GOTO_RENDER_MS)
        time.sleep(3)
        left = pg.evaluate(_JS_APP_ROW_TRIGGERS, name)
        print(f"verify: {'已删除' if left == 0 else '仍在'}")
        if left:
            sys.exit(1)
    finally:
        _close(pw, b)


APP_ID_RE = re.compile(r"apps/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
_UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
CREATE_WAIT_S = 300


def app_ids_in(html: str) -> list[str]:
    """页面里出现的 App id(按首次出现顺序去重)。纯函数,有单测。"""
    return list(dict.fromkeys(APP_ID_RE.findall(html or "")))


def need_app(args: list[str]) -> str:
    """App 写命令必须 `--app <id>`。没给或格式不对 ⇒ 用法错误(退 2)。

    为什么强制(2026-12-15):这几条命令原先作用于「第一个 quicksight 标签」—— 同时开着几个 App
    (含客户 App)时会发布 / 改错 App。铁律 9:多标签共存时按 id 精确匹配。
    """
    if "--app" in args and args.index("--app") + 1 < len(args):
        aid = args[args.index("--app") + 1].strip().lower()
        if _UUID_RE.fullmatch(aid):      # fullmatch:re.match + $ 会放过结尾换行
            return aid
    print("✗ 需要 --app <app_id>(UUID)—— App 写命令只作用于按 id 精确找到的那个编辑会话", file=sys.stderr)
    sys.exit(2)


def _app_page(app_id: str):
    """(pw, browser, page):该 App 的编辑会话标签;没有就新开 /apps/<id>/edit。"""
    import app_editor as ed
    pw, b = _connect()
    return pw, b, ed.editor_page(b, app_id)


# 2026-12 改版:发布 / 共享不再是工具栏按钮,而在会话面板「<App 名> 的操作」菜单里(复制 / 发布 / 共享 / 删除应用)。
# 当前版本已发布时控件写作「版本 9 (已发布)」(真机 2026-12-24:只认「版本 9」⇒ 找不到菜单,重复发布必失败)。
# 只认与「版本 N」控件同一工具栏里的那个「…的操作」—— 列表页每行都有同名按钮,不能全局找。
_JS_OPEN_APP_ACTIONS = """() => {
  const v = [...document.querySelectorAll('button')].find(b => /^版本\\s*\\d+(\\s*[(\\uFF08].+)?$/.test((b.innerText || '').trim()));
  let c = v;
  for (let i = 0; i < 6 && c; i++) {
    c = c.parentElement;
    const m = c && [...c.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || '').endsWith('的操作'));
    if (m) { m.click(); return m.getAttribute('aria-label'); }
  }
  return null;
}"""


_JS_PUBLISHED = r"""() => { const b = [...document.querySelectorAll('button')]
  .find(b => /^版本\s*\d+\s*[(\uFF08]已发布/.test((b.innerText || '').trim())); return b ? b.innerText.trim() : null }"""


def _app_menu(pg, item: str) -> str:
    """点会话面板「…的操作」→ 菜单项 item。返回留痕文字;找不到返回以 NOTFOUND 开头的串。"""
    import app_editor as ed
    if ed.read_base_version(pg, item) is None:          # 顺带展开会话面板
        return "NOTFOUND:会话面板(读不到版本号)"
    menu = pg.evaluate(_JS_OPEN_APP_ACTIONS)
    if not menu:
        return "NOTFOUND:「…的操作」菜单"
    pg.wait_for_timeout(800)
    mi = pg.get_by_role("menuitem", name=item, exact=True)
    if mi.count() == 0:
        pg.keyboard.press("Escape")
        return f"NOTFOUND:菜单项「{item}」"
    mi.first.click(timeout=8000)
    return f"CLICKED:{menu} → {item}"


def create_app(prompt: str) -> None:
    """新开标签 → 应用程序区点「创建」→ 在「创建 Quick 应用程序」会话里发描述 → 等页面里出现新 App 的 id。

    2026-12 改版:应用程序区没有描述框了,「创建」打开一个聊天会话(真机 2026-12-15,沙盒 App ~60s 建好)。
    描述要强约束,否则 Quick 易自作主张做成"文档浏览器/markdown 阅读器"。
    """
    import app_editor as ed
    pw, b = _connect()
    try:
        pg = ed.open_tab(b, WEB_BASE + "apps")
        pg.wait_for_function(_JS_AREA_RENDERED, timeout=GOTO_RENDER_MS)
        known = set(app_ids_in(pg.content()))            # 列表页上已有的 App,不能当成新建的
        pg.get_by_role("button", name="创建", exact=True).first.click(timeout=15000)
        pg.wait_for_url("**/start/chat?conversationId=*", timeout=30000)
        ta = ed.composer(pg)
        if ta is None:
            print("✗ 创建会话里找不到可点的输入框"); sys.exit(1)
        if ed.foreign_draft(ta.input_value(), prompt):
            print("✗ 输入框里有未发送的草稿 —— 不清空,中止"); sys.exit(1)
        ta.fill(prompt); pg.wait_for_timeout(800); ta.press("Enter")
        print(f"→ 已发送描述({len(prompt)} 字),会话 {pg.url.split('conversationId=')[-1][:8]}…", flush=True)
        t0 = time.monotonic()
        while time.monotonic() - t0 < CREATE_WAIT_S:
            pg.wait_for_timeout(5000)
            clicked = ed.auto_confirm(pg)
            if clicked:
                print(f"  自动点了「{clicked}」", flush=True)
            new = [i for i in app_ids_in(pg.content()) if i not in known]
            if new:
                print(f"app_id={new[0]}")
                print(f"  ✓ {time.monotonic() - t0:.0f}s 建好(草稿)。下一步:publish-app --app {new[0]};"
                      f"灌内容:app_fill.py {new[0]} <dir> seed")
                return
            q = ed.pending_decision(ed.decisions(pg), 0)
            if q:
                print(f"  ✋ Quick 在反问:「{q['legend']}」{q['options']} —— 到会话里回答,或把描述写得更具体后重建")
                sys.exit(3)
        print(f"✗ {CREATE_WAIT_S}s 内没看到新 App 的 id —— 到会话里看进度", file=sys.stderr)
        sys.exit(3)
    finally:
        _close(pw, b)


def approve_prompts(app_id: str) -> None:
    """轮询式:建 App 的几分钟里反复跑几次。只在该 App 的编辑会话里点(不再扫第一个标签)。"""
    pw, b, pg = _app_page(app_id)
    try:
        print(
            pg.evaluate(
                """() => {
  const re = /^(允许|授权|继续|同意|确认|Allow|Allow once|Approve|Continue|Grant|预览|Preview)$/i;
  for (const e of document.querySelectorAll('button,[role=button]')) {
    const t = (e.innerText || e.getAttribute('aria-label') || '').trim();
    if (re.test(t) && !e.disabled) { e.click(); return 'CLICKED:' + t; }
  }
  return 'no-prompt';
}"""
            )
        )
    finally:
        _close(pw, b)


def app_edit(app_id: str, instruction: str) -> int:
    """对话式改 App:走 app_editor.send_change(草稿保护 + 版本号判据 + 反问检测),不再盲贴第一个标签。
    退出码:0 落地 · 3 未确认 · 1 不能继续(原因已打印)。"""
    import app_editor as ed
    pw, b, pg = _app_page(app_id)
    try:
        r = ed.send_change(pg, instruction, "app-edit")
        return 0 if r else (1 if r is None else 3)
    finally:
        _close(pw, b)


def publish_app(app_id: str) -> None:
    pw, b, pg = _app_page(app_id)
    try:
        import app_editor as ed
        ed.read_base_version(pg, "发布")                  # 展开会话面板,等版本控件画出来
        live = pg.evaluate(_JS_PUBLISHED)
        if live:                                         # 已发布时菜单里没有「发布」项,不是故障
            print(f"✓ {live},没有要发布的改动")
            return
        r1 = _click_on(pg, "发布")                       # 旧版:工具栏上的「发布」按钮
        if not r1.startswith("CLICKED"):
            r1 = _app_menu(pg, "发布")                   # 新版:会话面板「…的操作」菜单
        print(f"publish-1: {r1}")
        time.sleep(3)
        r = "NODLG"
        for _ in range(6):
            r = pg.evaluate(
                """() => {
  const d = document.querySelector('[role=dialog],[role=alertdialog]');
  if (!d) return 'NODLG';
  for (const b of d.querySelectorAll('button')) {
    if ((b.innerText || '').replace(/\\s+/g, '') === '发布' && !b.disabled) { b.click(); return 'CONFIRM'; }
  }
  return 'NOCONFIRM';
}"""
            )
            if r == "CONFIRM":
                break
            time.sleep(1)
        print(f"publish-2: {r}")
        if r != "CONFIRM":
            sys.exit(1)
        # 回读:「<App> 已发布」提示框出现才算发布成功;读完点「完成」关掉 —— 不关它会盖住下一次 app-edit 的输入框
        done = False
        for _ in range(15):
            done = pg.evaluate("()=>[...document.querySelectorAll('[role=dialog],[role=alertdialog]')]"
                               ".some(d=>(d.innerText||'').includes('已发布'))")
            if done:
                break
            time.sleep(1)
        print(
            "URL: "
            + pg.evaluate(
                "()=>{const d=document.querySelector('[role=dialog],[role=alertdialog]');"
                "if(d){const i=d.querySelector('input');if(i&&i.value)return i.value;"
                "const a=d.querySelector('a[href]');if(a)return a.href;}return location.href;}"
            )
        )
        if not done:
            print("publish-3: 15s 内没出现「已发布」提示框"); sys.exit(1)
        print(f"publish-3: {'CLOSED' if _click_exact(pg, '完成', tries=3) else '已发布框没关上'}")
    finally:
        _close(pw, b)


SHARE_BOX = "[role=dialog] input[role=combobox]"
# 名单里每个人 / 群组后面的角色按钮:「Change role for <名字>. Current role: 查看者」(中文界面下这句也是英文)
JS_SHARED = r"""() => [...document.querySelectorAll('[role=dialog] button[aria-label^="Change role for "]')]
  .map(b => { const m = /^Change role for (.+)\. Current role: (.+)$/.exec(b.getAttribute('aria-label')); return m && [m[1], m[2]] }).filter(Boolean)"""


def pick_person(options: list[str], who: str) -> int | None:
    """候选里恰好就是这个人 / 群组的那一条:某一行等于 who,或是「who@…」。没有或多于一条 ⇒ None。纯函数,有单测。"""
    w = who.strip().lower()
    hit = [i for i, o in enumerate(options)
           if any(ln.strip().lower() == w or ("@" not in w and ln.strip().lower().startswith(w + "@")) for ln in o.split("\n"))]
    return hit[0] if len(hit) == 1 else None


def _open_share(pg) -> None:
    r = _app_menu(pg, "共享")
    if "CLICKED" not in r[:7]:
        raise SystemExit(f"✗ 没打开共享框:{r}")
    pg.locator(SHARE_BOX).first.wait_for(state="visible", timeout=15000)
    pg.wait_for_timeout(2500)       # 名单比框晚到


def _shut_share(pg) -> None:
    pg.locator("[role=dialog]").get_by_role("button", name="取消", exact=True).first.click()


def share_app(app_id: str, who: str | None, yes: bool, remove: bool = False) -> int:
    """共享 App 给一个人 / 群组(查看者),撤掉,或列出现在共享给了谁。

    🔴 在候选里点一下 = 立刻共享,没有第二步确认(真机 2026-12-25)。所以不加 --yes 只搜、只列,一条都不点。
    """
    pw, b, pg = _app_page(app_id)
    try:
        _open_share(pg)
        now = dict(pg.evaluate(JS_SHARED))
        if who is None:
            print("\n".join(f"{n}\t{r}" for n, r in now.items()) or "(除了你自己,没有共享给别人)")
            return 0
        if remove:
            return _unshare(pg, who, now, yes)
        if who in now:
            print(f"✓ 『{who}』已经在名单里:{now[who]}")
            return 0
        box = pg.locator(SHARE_BOX).first
        box.click()
        box.press_sequentially(who, delay=60)
        opts, texts = None, []
        for _ in range(16):
            pg.wait_for_timeout(500)
            lid = box.get_attribute("aria-controls")
            opts = pg.locator(f"[id='{lid}'] [role=option]") if lid else None
            texts = opts.evaluate_all("es => es.map(e => e.innerText.trim())") if opts else []
            if texts:
                break
        k = pick_person(texts, who)
        if k is None or not yes:
            print(f"候选 {len(texts)} 个:" + " | ".join(" ".join(t.split()) for t in texts[:8]))
            if k is None:
                print(f"✗ 没有唯一一个恰好是『{who}』的,没有共享(写完整的用户名 / 邮箱 / 群组名)", file=sys.stderr)
                return 2
            print(f"⚠️ 会把 App 共享给:{' '.join(texts[k].split())}(查看者)。确认后加 --yes", file=sys.stderr)
            return 2
        opts.nth(k).click()
        for _ in range(20):
            pg.wait_for_timeout(500)
            new = {n: r for n, r in pg.evaluate(JS_SHARED) if n not in now}
            if new:
                print("✓ 已共享给 " + ", ".join(f"{n}({r})" for n, r in new.items()) + ";撤掉:unshare-app")
                return 0
        print("✗ 点了候选,名单里没出现;到共享框里看一眼有没有生效", file=sys.stderr)
        return 1
    finally:
        _shut_share(pg)
        _close(pw, b)


def _unshare(pg, who: str, now: dict, yes: bool) -> int:
    if who not in now:
        print(f"✗ 名单里没有『{who}』;现在有:{' | '.join(now) or '(只有你自己)'}", file=sys.stderr)
        return 2
    if not yes:
        print(f"⚠️ 会撤掉『{who}』({now[who]})的访问权限,确认后加 --yes", file=sys.stderr)
        return 2
    pg.locator("[role=dialog]").get_by_role("button", name=f"Change role for {who}. Current role: {now[who]}", exact=True).click()
    item = pg.get_by_role("option", name=re.compile("^(移除|Remove)$")).or_(pg.get_by_role("menuitem", name=re.compile("^(移除|Remove)$")))
    item.first.click(timeout=6000)
    for _ in range(20):
        pg.wait_for_timeout(500)
        if who not in dict(pg.evaluate(JS_SHARED)):
            print(f"✓ 已撤掉『{who}』")
            return 0
    print(f"✗ 点了移除,『{who}』还在名单里", file=sys.stderr)
    return 1


# ───────────────────────── dispatch ─────────────────────────


def _say(prefix: str, r: str) -> None:
    """打印契约结果;不是 CLICKED 就退 1(真机 2026-12-17:NOTFOUND / 未命中 全部退 0,调用方无从判断)。"""
    print(f"{prefix}: {r}")
    if not r.startswith("CLICKED"):
        sys.exit(1)

def _first_click_retry(pg, cands, tries: int = 8) -> str:
    """列表行的按钮比行文字晚挂载(真机 2026-12-17:goto 后立刻点「…的操作」NOTFOUND,1–3s 后才有)。"""
    r = ""
    for _ in range(tries):
        r = _first_click(pg, cands)
        if r.startswith("CLICKED"):
            return r
        time.sleep(1)
    return r


def _first_click(pg, cands) -> str:
    # 必须是列表:传进字符串会被逐字迭代,单个汉字「创」就能点中「创建」(真机 2026-12-17 踩过)
    if isinstance(cands, str) or not all(isinstance(c, str) and len(c) > 1 for c in cands):
        raise TypeError(f"_first_click 需要多字候选的列表,收到 {cands!r}")
    r = "NOTFOUND:" + " | ".join(cands)
    for cand in cands:
        r2 = _click_on(pg, cand)
        if r2.startswith("CLICKED"):
            return r2
    return r

def area_cmd(c: str, a: list[str]) -> None:
    """任意区的列表 / 行菜单 / 开关 / 收藏,与桌面端同一份实现(area_engine)。"""
    import area_engine as ae
    slug = AREA_ALIAS.get(a[0]) if a else None
    if slug is None:
        print(f"✗ {c} 要先给区名:{' | '.join(AREAS)} | skills | plugins | knowledge", file=sys.stderr)
        sys.exit(2)
    pw, b, pg = _page("quicksight")
    try:
        pg.goto(WEB_BASE + slug, wait_until="domcontentloaded")
        ae.dispatch(pg, c, a[1:])
    except ae.AreaError as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(e.code)
    finally:
        _close(pw, b)


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        return
    c = sys.argv[1]
    a = sys.argv[2:]

    if c == "tabs":
        tabs()
    elif c == "find":
        find(a[0])
    elif c == "state":
        state(a[0] if a else "quicksight")
    elif c == "buttons":
        buttons(a[0] if a else "quicksight")
    elif c == "click":
        click(a[0], a[1])
    elif c == "fill":
        fill(a[0], a[1], a[2])
    elif c == "eval":
        eval_js(a[0], a[1] if len(a) > 1 else sys.stdin.read())
    elif c == "evalf":
        eval_js(a[0], open(a[1]).read())
    elif c == "screenshot":
        screenshot(a[0] if a else "/tmp/quickweb.png")
    elif c == "goto":
        goto(a[0])
    elif c == "wait-text":
        wait_text(a[0], a[1] if len(a) > 1 else 20)
    elif c == "dump":
        dump(a[0] if a else "quicksight", a[1] if len(a) > 1 else None)
    elif c == "list":
        list_area(a[0] if a else "quicksight")
    elif c == "view":
        view(a[0])
    elif c == "tab":
        tab(a[0])
    elif c == "filter":
        filter_area(a[0])
    elif c == "sort":
        sort_area(a[0] if a else None)
    elif c == "page":
        page(a[0])
    elif c == "search":
        search_area(a[0])
    elif c == "open":
        open_item(a[0])
    elif c == "open-menu":
        open_menu(a[0])
    elif c == "dismiss-banner":
        dismiss_banner()
    elif c in ("help", "user-menu", "toggle-nav", "open-chat", "chat-search", "more-menu"):
        shell_cmd(c)
    elif c in ("area", "area-menu", "area-do", "area-toggle", "favorite", "rename"):
        area_cmd(c, a)
    elif c in ("chat-new", "chat-send", "chat-attach", "chat-export", "chat-read", "chat-stop", "chat-list", "chat-open", "chat-delete", "create"):
        import web_chat
        pw, b, pg = _page("quicksight")
        try:
            web_chat.dispatch(pg, c, a)
        finally:
            _close(pw, b)
    elif c in ("dashboard", "dashboard-pdf", "dataset"):
        import area_engine as ae
        import web_bi
        pw, b, pg = _page("quicksight")
        try:
            web_bi.dispatch(pg, c, a)
        except ae.AreaError as e:
            print(f"✗ {e}", file=sys.stderr)
            sys.exit(e.code)
        finally:
            _close(pw, b)
    elif c == "create-space":
        create_space(a[0])
    elif c == "delete-space":
        if "--confirm" not in a:
            print("⚠️ 高危:删除空间需加 --confirm。用法: delete-space <名> --confirm", file=sys.stderr)
            sys.exit(2)
        delete_space(a[0])
    elif c == "delete-app":
        if "--confirm" not in a:   # delete-app 把关(变异 M31 的锚点)
            print("⚠️ 高危:删除 App 需加 --confirm。用法: delete-app <完整名字> --confirm", file=sys.stderr)
            sys.exit(2)
        delete_app(a[0])
    elif c == "create-app":
        create_app(a[0])
    elif c == "approve-prompts":
        approve_prompts(need_app(a))
    elif c == "app-edit":
        sys.exit(app_edit(need_app(a), a[0]))
    elif c == "publish-app":
        publish_app(need_app(a))
    elif c == "share-app":
        sys.exit(share_app(need_app(a), None if a[0].startswith("--") else a[0], "--yes" in a))
    elif c == "unshare-app":
        sys.exit(share_app(need_app(a), a[0], "--yes" in a, remove=True))
    else:
        print(f"未知命令: {c}\n{__doc__}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    import cli_guard
    cli_guard.run(main, int(CDP.rsplit(":", 1)[1]), lambda p: "quicksight" in (p.url or ""))
