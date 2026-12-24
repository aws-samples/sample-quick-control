#!/usr/bin/env python3
"""quick_ctl.py — 全功能控制本机 Amazon Quick Desktop（Electron + CDP）。

一律用: uv run --with playwright python quick_ctl.py <命令> [参数]
（首次会自动装 playwright；建议先 `uv run --with playwright python -m playwright install chromium` 一次。）

━━━ 连接/状态 ━━━
  ensure                     确保 Quick 带调试端口运行（未开则带 --remote-debugging-port 重启）
  status                     JSON 打印连接/URL/模型
  screenshot [路径]          截图（默认 /tmp/quick.png）
  map [路径]                 dump 当前界面所有可交互元素（建选择器/排错用）

━━━ 对话（最常用）━━━
  send "<文本>" [--no-wait]  输入并发送；默认等生成结束并回读末尾
  ask "<文本>"               = send（等回复）
  type "<文本>"              只输入不发送（现场演示：把词打进去给观众看）
  clear-input                清空输入框
  read [--full]              读当前对话消息（--full 打印全部可见文字）
  stop                       停止正在生成（点 Stop）
  new-chat                   开新对话
  regenerate                 重新生成上一条回复(新版:编辑最后一条用户消息 → 原样 Rerun)

━━━ 历史/会话 ━━━
  list-chats                 列出左侧 Recents 历史对话
  open-chat "<关键词>"|<id>  按标题打开历史对话(完整标题优先,否则唯一包含;有歧义退 2)。同名时用 list-chats --json 里的 id
  delete-chat "<完整标题>"|--current --yes   删除历史对话(不可逆;只认完整标题或当前打开的那个,删后回读)
  search-chats "<词>"        搜索对话,打印命中标题(结束时清掉搜索词)
  export [路径] [--with-tools]   把当前对话写成 Markdown 文件(PDF 走系统保存框,做不了)
  context-usage              上下文用了多少、离自动压缩还剩多少
  compact --yes              立即压缩上下文(前文只剩摘要)
  recap                      让 Quick 用一句话回顾当前对话
  sources                    最后一条带来源的回复引用了什么
  session-tabs               当前对话打开着哪些文件
  slash                      列出可用的斜杠命令(直接 send "/命令" 就能用)
  approvals                  哪些对话在等你批准、批准什么(只列,不替你点)

━━━ 模型/参数 ━━━
  set-model <Fast|Balanced|Smart>   切换模型质量
  set-effort <Low|Medium|High…>  切换思考强度(模型菜单 → Thinking 子菜单;有哪几档看当前模型,不对会列出)
  set-mode "<agent 名>"            切换输入框左上的 agent(新版「Switch agent」;回读按钮文字)

━━━ 上下文/附件（+ 号菜单）━━━
  attach <文件路径>          上传本地文件
  add-folder                 打开 Local folders 对话框,列出已授权的文件夹
  add-space                  打开 Spaces 对话框,列出可选空间
  web-search-toggle          开/关 Web search 上下文(回读勾选状态)

━━━ 导航 ━━━
  nav <Chat|Feed|Library|Customize|Routines|Apps|Spaces|Mission control>   (旧名 New chat/Activity feed/My stuff/Agents & skills 自动映射)
  settings <Settings|My context|Capabilities|My computer>   (2026-12:前两项在用户菜单,后两项 = 「Manage data sources and connections」)
  click "<可见文字>"         点任意含该文字的按钮
  click-role "<label>"       按 aria-label 精确点按钮

━━━ 个性化(Settings 子页 + Feed 设置;已是目标值不点,改完回读) ━━━
  settings-show              只读:JSON 打印 颜色模式 / 发送键 / 默认浏览器 / 回复偏好字数 / 模型
  set-theme <Light|Dark|System>
  set-send-key <Enter|Cmd+Enter|Ctrl+Enter>
  set-browser <System default|Google Chrome|Microsoft Edge|Brave|Firefox>
  set-response-pref "<文本>"  每条消息都带上的指令(≤4000 字;传 "" 清空)
  setting ["<名字>" [<值>]]    其余设置:时区 / 默认 agent / 语音 / 通知 / 并行任务数 / 防睡眠…(不带参数列全部;开关写 on|off)
  feed-sources               只读:列出 feed 来源及开关状态
  toggle-feed-source "<来源名>" [on|off]   给 on/off 时幂等;不给则翻转
  (set-feed-interval / clear-all-data:新版已无此入口 → 退 4)

━━━ 各功能区动作 ━━━
  feed [--ask "<问题>"]      Activity feed：列出条目 / 就 feed 提问
  feed-done "<条目关键词>"   把 feed 条目标记为 done
  agents [--search "<词>"]   Agents & skills：列出/搜索 agent
  run-agent "<agent名>" ["<要它做的事>"]   在新对话里 @ 该 agent;带第二个参数就发出并打印回答
  mission [--filter All|Needs input]   Mission Control 运行历史(Schedules → routines)
  routines [--search "<词>"]   左栏 Routines:列出例程
  run-routine "<例程名>" --yes  立即执行一次例程(⚠ 真实执行)
  connectors [--search "<词>"]   Capabilities：列出连接器
  artifacts                  Library：列出生成的交付物
  connectors / refresh-connections   右侧「All data and apps」面板的 CONNECTIONS(读后关面板)
  connect <连接器完整名> [超时秒]     登录一个连接器:授权页开到有登录态的 Chrome,等到登录完成(退 3 = 要人处理)
  list-folders               同一面板的 Local Folders
  add-folder-dialog          同一面板的「Add to Local Folders」(弹系统选择器,需人工)
  remove-folder              新版删除入口未定位 ⇒ 退 4(不猜,避免误删)
  context-graph [--search 词] / context-memory [--search 词] / refresh-graph   My context 的 Knowledge graph / Memories 标签

━━━ 任意区的列表(区:library routines apps spaces feed agents skills flows plugins connectors knowledge brand)━━━
  area <区> [--search 词] [--sort "<排序名>"]    列出条目(带开关 / 收藏状态);搜索与排序看完复原
  area-menu <区> "<完整名字>"                    列出这一行菜单里有什么
  area-do <区> "<完整名字>" "<菜单项>" [--yes]    点菜单项;会改动或对外的必须 --yes,弹窗不替你确认(删除除外)
  area-toggle <区> "<完整名字>" on|off           行内开关(例程 / 技能 / 连接器),回读
  favorite <区> "<完整名字>" on|off              收藏 / 取消收藏,回读
  rename <区> "<完整名字>" "<新名字>"            菜单里有 Rename 的才行,回读

━━━ 对话 / 信息流的零散动作 ━━━
  incognito on|off                              新对话的无痕开关
  chat-do "<对话完整标题>" "<菜单项>" [--yes]     Pin conversation / Mark as unread / Copy name / Archive…
  create-space "<名字>" ["<说明>"]                建空间;删除用 area-do spaces "<名字>" Delete --yes
  rename-chat "<完整标题>" "<新标题>"
  todos  |  todos add "<标题>" ["<备注>"]  |  todos done|delete "<完整标题>"   信息流的待办
  calendar                                      信息流的日历(今天的日程)
  feed-reply "<卡片完整标题>" "<正文>"            只填回复草稿,不发送
  connect-all --yes                             依次给所有「需 Sign in」的连接器登录(真实授权)

━━━ 消息操作(对当前对话最后一条消息;找不到退 1)━━━
  msg-copy / msg-react       回复上的 Copy / Add reaction(回读表情面板)
  msg-reply "<文本>"         在线程里回复最后一条回复,等回答并打印
  msg-edit "<文本>"          把最后一条我发的消息改成这段并重跑,打印新回答
  msg-more                   旧的 Agent actions 菜单新版已无 ⇒ 退 4

━━━ 已退役(新版无入口,退 4)━━━
  task-list                  旧顶栏按钮

━━━ 逃生舱 ━━━
  eval "<js>"                页面内执行 JS 返回结果
  wait-idle [超时秒]         等生成结束(看文字稳定)
  wait-done [超时秒]         只看 Stop 按钮判完成;超时退 5

退出码:0 成 · 1 失败 · 2 参数不对或拒绝执行 · 3 等人处理 · 4 新版已无此入口 · 5 稍后再试(没生成完 / 另一条命令正占着 Quick)
--json:send / ask / read / list-chats / area 可加,输出给程序读

覆盖度:每条命令最近一次真机验证见 docs/coverage.md(tools/cmd_coverage.py)

环境变量: QUICK_CDP_PORT（默认 9333）
"""
import sys, os, re, time, json, subprocess

import cli_guard
from chat_dom import CHAT_ROW, CONV_ID, JS_CHATS, JS_MSGS, as_turns, export_markdown, reply_to, switch_chat
from cli_guard import EXIT_RETRY

PORT = os.environ.get("QUICK_CDP_PORT", "9333")
CDP = f"http://127.0.0.1:{PORT}"
APP = "/Applications/Amazon Quick.app/Contents/MacOS/Amazon Quick"
APP_NAME = "Amazon Quick"
PH = "Ask a question"

# ---------- 2026-12 改版的界面映射(真机 2026-12-15 逐项点出来的;旧名继续可用,调用方不必改) ----------
# 左栏:旧名 → 新名。New chat 并入 Chat;Activity feed → Feed;My stuff → Library;Agents & skills → Customize。
NAV_ALIAS = {"New chat": "Chat", "Activity feed": "Feed", "My stuff": "Library", "Agents & skills": "Customize"}
NAV_LABELS = ("Chat", "Feed", "Library", "Customize", "Routines", "Apps", "Spaces", "Mission control")
# 旧 Settings 子页 → 新入口。("menu", X) = 用户菜单里的 X;("button", X) = 主界面上的 X 按钮。
# 旧「Customization」页已拆散:主题/发送键/浏览器/回复偏好在 Settings 子页(SETTINGS_TABS),feed 源在 Feed 设置对话框;
# feed 频率与 Clear all data 新版没有 —— 不猜,显式退 4。
SETTING_ROUTES = {
    "My context": ("menu", "My context"),
    "Settings": ("menu", "Settings"), "Account": ("menu", "Settings"),
    "Capabilities": ("button", "Manage data sources and connections"),
    "My computer": ("button", "Manage data sources and connections"),
}
# Settings 页的子页(真机 2026-12-16:URL 为 settings?tab=<key>)。个性化项在新版拆到了这几页 + Feed 的设置对话框。
SETTINGS_TABS = {"account": "Account", "appearance": "Appearance and language", "chat": "Chat",
                 "general": "General", "advanced": "Advanced"}
THEMES = ("Light", "Dark", "System")
BROWSERS = ("System default", "Google Chrome", "Microsoft Edge", "Brave", "Firefox")
SEND_KEYS = {"Enter": "Enter", "Cmd+Enter": "⌘ Enter", "Ctrl+Enter": "⌃ Enter"}   # 命令行写法 → 界面上的单选项名
MODELS = ("Fast", "Balanced", "Smart")
EFFORTS = ("Off", "Low", "Medium", "High")
EFFORT_ALIAS = {"med": "Medium"}          # 旧命令行写法
RESPONSE_PREF_MAX = 4000                  # 界面上的字数上限(「0 / 4000」)
MISSION_FILTERS = ("All", "Needs input")   # 旧的 Schedules 移到了左栏 Routines
CLICK_TRY_MS = 3000
EXIT_MOVED = 4   # 改版后入口未定位(与「失败」1 区分:不是点不到,是不知道该点哪)


def nav_label(label: str) -> str:
    """左栏按钮名:旧名映射到 2026-12 新名,其余原样。"""
    return NAV_ALIAS.get(label, label)


def setting_route(sub: str) -> tuple[str, str] | None:
    """旧 Settings 子页在新版的入口;None = 新版没有对应入口。"""
    return SETTING_ROUTES.get(sub)


def pick_choice(value: str, choices) -> str | None:
    """把命令行参数对到界面选项:忽略大小写的完全相等,否则**唯一**前缀;对不上或有歧义 ⇒ None。
    不做子串匹配 —— 「System」会同时命中「System default」,选错设置比报错糟。"""
    v = value.strip().lower()
    if not v:
        return None
    for c in choices:
        if c.lower() == v:
            return c
    hits = [c for c in choices if c.lower().startswith(v)]
    return hits[0] if len(hits) == 1 else None


def need_choice(value: str, choices, what: str) -> str:
    c = pick_choice(value, choices)
    if c is None:
        print(f"✗ {what}:{value!r} 不在可选项里 —— 可选:{' | '.join(choices)}", file=sys.stderr)
        sys.exit(2)
    return c


def choice_name_re(label: str) -> "re.Pattern[str]":
    """单选项 / 菜单项的可访问名:label 开头,后面可带说明文字(「Enter Press Enter to send…」)。
    锚定开头:「Enter」不能命中「⌘ Enter」。"""
    return re.compile(rf"^{re.escape(label)}(\s|$)")


def _moved(what: str) -> None:
    print(f"✗ {what}:2026-12 改版后未定位到入口(不是点击失败)。先跑 `map` 看当前界面,再补进 SETTING_ROUTES",
          file=sys.stderr)
    sys.exit(EXIT_MOVED)

# ---------- 连接底座 ----------
def _http_ok():
    import urllib.request
    try:
        urllib.request.urlopen(f"{CDP}/json/version", timeout=2).read(); return True
    except Exception:
        return False

def ensure():
    if _http_ok():
        print(f"✓ Quick 已在调试模式 (port {PORT})"); return
    if subprocess.run(["pgrep","-f","MacOS/Amazon Quick"],capture_output=True).returncode==0:
        print("重启 Quick 以开调试端口..."); subprocess.run(["killall",APP_NAME],capture_output=True); time.sleep(2)
    subprocess.Popen([APP,f"--remote-debugging-port={PORT}"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(25):
        time.sleep(1)
        if _http_ok(): print(f"✓ 已带调试端口启动 (port {PORT})"); return
    print("✗ 无法连接 CDP",file=sys.stderr); sys.exit(1)

def _page():
    from playwright.sync_api import sync_playwright
    if not _http_ok():
        print("✗ 未在调试模式，先跑 ensure",file=sys.stderr); sys.exit(1)
    pw = sync_playwright().start()
    # no_defaults:否则 Playwright 接入时把 prefers-color-scheme 强制成 light,断开又还原 ——
    # 主题为 System 且系统深色时,每条命令都让 Quick 黑白闪一次(真机 2026-12-24)
    b = pw.chromium.connect_over_cdp(CDP, no_defaults=True)
    pg = next((p for c in b.contexts for p in c.pages if is_main_window(p)), None)
    if pg is None:
        n = sum(len(c.pages) for c in b.contexts)
        b.close(); pw.stop()
        print(f"✗ :{PORT} 上有 {n} 个页面,没有一个是 Quick 主窗口", file=sys.stderr); sys.exit(1)
    return pw,b,pg


def is_main_window(page) -> bool:
    """主窗口标题以产品名结尾。2026-11 起改叫 AWS Quick;旧代码只认 Amazon Quick,认不到就拿第一个页面顶替 ——
    改名后每条命令都在靠这个兜底(真机 2026-12-24)。兜底已删:认不出就报错。"""
    try:
        return bool(re.search(r"(Amazon|AWS) Quick$", page.title() or ""))
    except Exception:      # 页面正在关闭
        return False

# 卡在「关闭中」的对话框遮罩:data-closed / data-ending-style 都在,却还挂在 DOM 上拦截指针
_JS_STUCK_OVERLAY = "()=>!!document.querySelector('[data-slot=dialog-overlay][data-ending-style]')"
_stuck_noted = False


def _click(loc, what: str = "") -> None:
    """先真实点击(isTrusted);被遮挡就退到 DOM click 并在 stderr 留痕。
    真机 2026-12-15:Base UI 对话框关闭后,遮罩卡在 data-ending-style(窗口在后台时过渡动画不结束),
    整页 pointer events 被它吃掉 —— 真实点击等满超时。DOM click 不经命中测试,不受影响。
    检测到卡住的遮罩就直接 DOM click(省每次 3s),每个进程只提示一次。"""
    global _stuck_noted
    if loc.page.evaluate(_JS_STUCK_OVERLAY):
        if not _stuck_noted:
            print("(有卡在关闭动画里的对话框遮罩,本次全部用 DOM click;重启 Quick 或把窗口切到前台可消除)", file=sys.stderr)
            _stuck_noted = True
        loc.evaluate("el => el.click()"); return
    try:
        loc.click(timeout=CLICK_TRY_MS)
    except Exception as e:  # 只吞超时/遮挡;元素不存在时 evaluate 会再抛出,不静默
        print(f"(click {what or ''}: 真实点击未成功,改用 DOM click —— {type(e).__name__})", file=sys.stderr)
        loc.evaluate("el => el.click()")


# 按「可见文字完全相等」找最内层元素点击 —— 新版的筛选项 / 标签页很多不是 role=button
_JS_CLICK_TEXT = """([t, scope]) => {
  // scope = 同时含 scope 与目标文字的最小容器(只含 scope 的最小元素往往就是那个按钮本身)
  const root = scope ? [...document.querySelectorAll('*')].filter(e => { const s = e.innerText||''; return s.includes(scope) && s.includes(t) && s !== t; })
                          .sort((a,b)=>a.innerText.length-b.innerText.length)[0] : document.body;
  if (!root) return false;
  const hit = [...root.querySelectorAll('button,[role=tab],[role=radio],[role=option],a,span,div')]
    .filter(e => (e.innerText||'').trim() === t && e.getBoundingClientRect().width > 0)
    .sort((a,b) => a.querySelectorAll('*').length - b.querySelectorAll('*').length)[0];
  if (!hit) return false;
  (hit.closest('button,[role=tab],[role=radio],[role=option],a') || hit).click(); return true;
}"""


def _click_text(pg, text: str, scope: str = "") -> bool:
    return bool(pg.evaluate(_JS_CLICK_TEXT, [text, scope]))


def _btn(pg, name: str, exact: bool = True):
    return pg.get_by_role("button", name=name, exact=exact).first


def nav_name_re(label: str) -> "re.Pattern[str]":
    """左栏按钮的可访问名:完全等于 label,或 label 后跟未读徽标(真机 2026-12-16:有未读时是「Feed 1 1 unread」,
    精确匹配「Feed」等满 30s 超时)。锚定开头 + 空白分界,所以「Feed」不会命中「Feedback」。"""
    return re.compile(rf"^{re.escape(label)}(\s+\d.*)?$")


# Quick 记住每个区上次停的标签:停在 To-dos 时,信息流读出来是空的(真机 2026-12-24)⇒ 进区就切回默认标签
_HOME_TAB = {"Feed": "Activity", "Library": "All", "Spaces": "All"}
_JS_HOME_TAB = """t => { const e=[...document.querySelectorAll('main [role=tab],main [data-automation-id^=feed-tab]')]
  .find(x=>x.getBoundingClientRect().width>0 && x.innerText.trim().split('\\n')[0]===t);
  if(!e || e.getAttribute('aria-selected')==='true' || e.getAttribute('aria-current')==='page') return false; e.click(); return true }"""


def _nav(pg, label: str) -> str:
    new = nav_label(label)
    if pg.locator("[role=alertdialog]:visible").count():   # 上一条命令中断留下的确认框:挡住整页,后面每条命令都会超时。Esc = 取消,不会执行它
        print("(有个没处理的确认框,已按 Esc 取消)", file=sys.stderr)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(600)
    # 先限定在左栏 <nav> 里找:页面正文里也有同名按钮(信息流卡片上的「Chat」、顶栏的「Feed」开关)
    side = pg.locator("nav").get_by_role("button", name=nav_name_re(new))
    loc = side.first if side.count() else pg.get_by_role("button", name=nav_name_re(new)).first   # Mission control 在顶栏
    _click(loc, new); time.sleep(1.0)
    if new in _HOME_TAB and pg.evaluate(_JS_HOME_TAB, _HOME_TAB[new]): time.sleep(1.0)
    return new


def _inp(pg): return pg.get_by_placeholder(PH, exact=False)
def _txt(pg): return pg.evaluate("()=>document.body.innerText")

MAPJS = r"""
() => {
  const vis=el=>{const r=el.getBoundingClientRect();const s=getComputedStyle(el);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none';};
  const pick=el=>({tag:el.tagName.toLowerCase(),role:el.getAttribute('role')||'',aria:el.getAttribute('aria-label')||'',testid:el.getAttribute('data-testid')||'',ph:el.getAttribute('placeholder')||'',title:el.getAttribute('title')||'',text:(el.innerText||'').trim().slice(0,45),disabled:el.disabled||el.getAttribute('aria-disabled')==='true'||false,box:(()=>{const r=el.getBoundingClientRect();return[Math.round(r.x),Math.round(r.y)];})()});
  const sel='button,[role=button],[role=tab],[role=menuitem],[role=option],[role=switch],[role=checkbox],a[href],[contenteditable=true],textarea,input,select,[data-testid]';
  const out=[],seen=new Set();
  document.querySelectorAll(sel).forEach(el=>{if(vis(el)){const p=pick(el);const k=(p.aria||p.testid||p.ph||p.title||p.text)+'|'+p.box.join(',');if((p.aria||p.testid||p.ph||p.title||p.text||p.role)&&!seen.has(k)){seen.add(k);out.push(p);}}});
  return {url:location.href,title:document.title,headings:[...document.querySelectorAll('h1,h2,h3,h4')].filter(vis).map(h=>h.innerText.trim().slice(0,50)),elements:out};
}
"""

# ---------- 命令 ----------
def status():
    pw,b,pg=_page()
    try:
        m = _model_button(pg)
        model = (m.inner_text() or "").strip() if m.count() else None   # 只有聊天页有模型按钮;别处给 null,不猜
        chat = next((h["title"] for h in _history(pg) if h["active"]), None)   # 当前对话的标题(新对话 Quick 会自动起名)
        print(json.dumps({"connected": True, "port": PORT, "url": _href(pg)[:75], "model": model, "chat_title": chat},
                         ensure_ascii=False))
    finally: b.close();pw.stop()

def screenshot(path="/tmp/quick.png"):
    pw,b,pg=_page()
    try: pg.screenshot(path=path); print(f"✓ 截图 → {path}")
    finally: b.close();pw.stop()

def do_map(path="/tmp/quick_screen.json"):
    pw,b,pg=_page()
    try:
        d=pg.evaluate(MAPJS); json.dump(d,open(path,"w"),ensure_ascii=False,indent=1)
        print(f"URL:{d['url'][:60]} headings={d['headings'][:4]}")
        seen=set()
        for e in d['elements']:
            lab=e['aria'] or e['ph'] or e['testid'] or e['text'] or e['title'] or e['role']
            if lab and lab not in seen:
                seen.add(lab); print(f"  <{e['tag']}{'/'+e['role'] if e['role'] else ''}> {lab!r}{' [x]' if e['disabled'] else ''}")
        print(f"→ {path}")
    finally: b.close();pw.stop()

def _generating(pg):
    """是否仍在生成：有 Stop 按钮，或页面末尾还停在 Thinking/Thought(无正文)。"""
    if pg.get_by_role("button",name="Stop").count()>0: return True
    if pg.get_by_text("Stop",exact=True).count()>0: return True
    # 输入框被禁用通常表示生成中
    try:
        if pg.get_by_role("button",name="Stop generating").count()>0: return True
    except Exception: pass
    return False


def _wait_idle(pg, timeout=240):
    """等生成结束:没有 Stop 按钮、没有正在写的消息、文字 4 轮(约 6 秒)不变。
    到时没等到 ⇒ 退 5。以前超时也照常返回,ask 会把写了一半的回答当完整回答(2026-12-24 读代码发现)。"""
    stable, last, dl = 0, None, time.time() + timeout
    while time.time() < dl:
        time.sleep(1.5)
        cur = pg.evaluate(JS_MSGS)
        stable = stable + 1 if cur == last and not _generating(pg) and not any(m["live"] for m in cur) else 0
        last = cur
        if stable >= 4: return cur
    _fail(f"{timeout:.0f}s 内没有生成完(还在写;稍后用 read 看,或 stop)", EXIT_RETRY)


def _submit(pg, text: str) -> None:
    """填进输入框并发出。
    输入框里有别的字 = 用户没发完的草稿 ⇒ 拒绝(2),不清空;确认可丢就先跑 clear-input。"""
    box = _inp(pg).first
    had = (box.input_value() or "").strip()
    if had and had != text.strip():
        _fail(f"输入框里有 {len(had)} 字没发出的草稿,没有动它。确认不要了就先 clear-input", 2)
    box.click(); box.fill(text)
    for k in range(20):
        if k % 5 == 0: box.press("Enter")     # 输入框没清空 = 没发出去,再按不会发两遍
        time.sleep(0.4)
        if not (box.input_value() or "").strip(): return
    _fail("按了 Enter,输入框没有清空 —— 可能没发出去")


def wait_done(timeout=300, start_grace=45):
    """纯看 Stop 按钮判生成完成(不读文字,最可靠,适合看板等长静默 artifact)。
    阶段A:等生成启动(出现 Stop 按钮),最多等 start_grace 秒。
    阶段B:Stop 按钮连续 5 轮(≈10s)不出现 = 完成。"""
    pw,b,pg=_page()
    try:
        dl=time.time()+timeout
        started=False
        ga=min(time.time()+start_grace, dl)   # 等启动也受总超时约束(真机 2026-12-17:wait-done 10 跑了 46s)
        while time.time()<ga:
            # started 目前只作阶段A的记录,下游不读(阶段B 纯看 Stop 按钮消失计数)。
            # 保留赋值不动:是否该据此区分"从未开始生成"属行为变更,另案处理。
            if _generating(pg): started=True; break  # noqa: F841
            time.sleep(1.5)
        gone=0
        while time.time()<dl:
            time.sleep(2)
            if _generating(pg):
                gone=0
            else:
                gone+=1
                if gone>=5:   # Stop 连续消失 ≈10s,确认完成
                    print("DONE"); return
        print("TIMEOUT"); sys.exit(EXIT_RETRY)   # 超时必须与完成区分(真机 2026-12-17:曾打印 TIMEOUT 仍退 0)
    finally:
        b.close(); pw.stop()

def send(text, wait=True, timeout=240, as_json=False):
    """发一条并只打印这一次的回复全文(以前打印整页最后 14 行:长回复被截断,还混进界面文字)。"""
    pw,b,pg=_page()
    try:
        _submit(pg, text)
        if not wait: print(json.dumps({"ok": True, "waited": False}) if as_json else "✓ 已发送(不等回复)"); return
        out = reply_to(text, _wait_idle(pg, timeout))
        if not out: _fail("生成结束了,但没有出现新的回复")
        print(json.dumps({"ok": True, "waited": True, "sent": text, "reply": out, "url": _href(pg)}, ensure_ascii=False) if as_json else out)
    finally: b.close();pw.stop()

def type_only(text):
    pw,b,pg=_page()
    try:
        box=_inp(pg).first; had=(box.input_value() or "").strip()
        if had and had != text.strip():
            _fail(f"输入框里有 {len(had)} 字没发出的草稿,没有动它。确认不要了就先 clear-input", 2)
        box.click(); box.fill(text)
        print(f"✓ 已输入(未发送): {text[:60]}")
    finally: b.close();pw.stop()

def clear_input():
    pw,b,pg=_page()
    try: box=_inp(pg);box.click();box.press("Meta+A");box.press("Backspace");print("✓ 已清空")
    finally: b.close();pw.stop()

def read(full=False, as_json=False):
    """只读对话气泡(.message);当前页没有气泡时退回 <main>。"""
    pw,b,pg=_page()
    try:
        if as_json:
            print(json.dumps(as_turns(pg.evaluate(JS_MSGS)), ensure_ascii=False)); return
        msgs = pg.locator(".message").all_inner_texts()
        text = "\n".join(msgs) if msgs else _main_text(pg)
        lines=[l for l in text.split("\n") if l.strip()]
        print("\n".join(lines if full else lines[-40:]))
    finally: b.close();pw.stop()

def stop():
    pw,b,pg=_page()
    try:
        btn = pg.get_by_role("button", name=re.compile(r"^(Stop|Stop generating|停止)$"))
        for _ in range(10):   # send --no-wait 之后 Stop 按钮要 1–3s 才出现(真机 2026-12-17 抢在它前面判了「没在生成」)
            if btn.count(): break
            time.sleep(0.5)
        if not btn.count():
            print("(未发现进行中的生成)"); return
        _click(btn.first, "Stop")
        for _ in range(10):
            time.sleep(0.5)
            if not _generating(pg):
                print("✓ 已停止"); return
        _fail("点了 Stop,10 轮后仍在生成")
    finally: b.close();pw.stop()

def new_chat():
    pw,b,pg=_page()
    try: _nav(pg, "New chat"); print("✓ 新对话")
    finally: b.close();pw.stop()

def regenerate():
    """新版没有「重新生成」按钮:编辑最后一条用户消息 → 原样点 Rerun(真机 2026-12-17)。已在编辑态就直接 Rerun。"""
    pw,b,pg=_page()
    try:
        if not pg.locator(".message.assistant").count():
            _fail("当前对话没有回复可重新生成")
        rerun = pg.locator(".message.user").last.get_by_role("button", name="Rerun")
        if not rerun.count():
            if not _act_in(pg, ".message.user", "Edit message"):
                _fail("最后一条用户消息上没有 Edit message")
            time.sleep(0.6)
        if not rerun.count():
            _fail("进入编辑态后没有 Rerun 按钮")
        _click(rerun.first, "Rerun"); time.sleep(2)
        _wait_idle(pg)
        if rerun.count():
            _fail("点了 Rerun 仍停在编辑态")
        print("✓ 已重新生成")
    finally: b.close();pw.stop()

def list_chats(as_json=False):
    pw,b,pg=_page()
    try:
        _clear_chat_search(pg)
        items = [h["title"] for h in _history(pg)]
        if as_json: print(json.dumps(pg.evaluate(JS_CHATS), ensure_ascii=False)); return   # 带 id:同名对话靠它区分
        print("\n".join(dict.fromkeys(items)) if items else "(无历史对话)")
    finally: b.close();pw.stop()

def open_chat(kw):
    pw,b,pg=_page()
    try:
        by_id = bool(CONV_ID.fullmatch(kw))
        t = kw if by_id else _pick_history(pg, kw, exact_only=False)
        if by_id: _clear_chat_search(pg)
        hit = [r for r in pg.evaluate(JS_CHATS) if (r["id"] if by_id else r["title"]) == t]
        if len(hit) != 1 or not hit[0]["id"]:
            _fail(f"『{t}』对应的对话有 {len(hit)} 个(应为 1)" + "".join(f"\n  {r['id']}  {r['title']}" for r in hit)
                  + ("\n同名的用上面的 id 打开" if len(hit) > 1 else ""), 2)
        row = pg.locator(f"[data-conv-id='{hit[0]['id']}']").first
        if not switch_chat(pg, hit[0]["id"], lambda: _click(row, hit[0]["title"])):
            _fail(f"点了『{hit[0]['title']}』,20 秒内没等到它的内容", EXIT_RETRY)
        print(f"✓ 打开『{hit[0]['title']}』")
    finally: b.close();pw.stop()

def delete_chat(kw, yes=False):
    """kw = 完整标题;或 --current = 当前打开的对话(同名对话有多个时,先打开看清内容再删它)。"""
    if not yes: print("⚠ 删除对话不可逆，需加 --yes 确认",file=sys.stderr); sys.exit(1)
    pw,b,pg=_page()
    try:
        hist = _history(pg)
        if kw == "--current":
            act = [i for i, h in enumerate(hist) if h["active"]]
            if len(act) != 1:
                _fail(f"Recents 里标为当前的对话有 {len(act)} 个(应为 1),没有删", 2)
            t = hist[act[0]]["title"]
            row = pg.locator(HISTORY_ITEM).nth(act[0])
        else:
            t = _pick_history(pg, kw, exact_only=True)   # 不可逆 ⇒ 只认完整标题,不做包含匹配
            row = _history_row(pg, t)
        before = [h["title"] for h in hist].count(t)
        row.hover(); time.sleep(0.3)
        _click(row.get_by_role("button", name="More", exact=True), "More"); time.sleep(0.5)
        _click(pg.get_by_role("menuitem", name="Delete", exact=True).first, "Delete"); time.sleep(0.6)
        dlg = pg.get_by_role("alertdialog").or_(pg.get_by_role("dialog")).last
        if dlg.count():
            _click(dlg.get_by_role("button", name=re.compile(r"^(Delete|确认|Confirm)$")).last, "确认删除"); time.sleep(1.0)
        if [h["title"] for h in _history(pg)].count(t) != before - 1:
            _fail(f"『{t}』仍在 Recents 里")
        print(f"✓ 已删除『{t}』")
    finally: b.close();pw.stop()

def search_chats(q):
    """搜索 Recents,打印命中的标题;结束时清掉搜索词(否则之后的 list-chats 只剩匹配项)。"""
    pw,b,pg=_page()
    try:
        box = pg.get_by_role("textbox", name="Search chats")
        if not box.count():   # 没在搜索时它是个按钮,点了才出输入框(真机 2026-12-17)
            btn = _btn(pg, "Search chats")
            if btn.count(): _click(btn, "Search chats"); time.sleep(0.6)
        if not box.count():
            _fail("没有「Search chats」输入框")
        box.first.fill(q); time.sleep(1.5)
        items = [h["title"] for h in _history(pg)]
        print("\n".join(dict.fromkeys(items)) if items else "(无匹配)")
        box.first.fill(""); time.sleep(0.4)
    finally: b.close();pw.stop()

# 导出的内容由页面生成后交给系统保存窗口,会停在那里等人选位置 ⇒ 在页面里接住内容,自己写文件。用完还原
def export(path=None, tools=False):
    """导出当前对话为 Markdown 文件。PDF 由系统保存窗口处理,接不住,不做。"""
    path = os.path.expanduser(path or f"~/Downloads/quick-{time.strftime('%Y%m%d-%H%M%S')}.md")
    if os.path.exists(path): _fail(f"{path} 已存在,不覆盖", 2)
    pw,b,pg=_page()
    try:
        btn = _btn(pg, "Export conversation")
        if not btn.count():
            _fail("当前页没有 Export conversation(先 open-chat 打开一个对话)")
        n = export_markdown(pg, path, lambda: _click(btn, "Export conversation"), tools)
        if not n: _fail("选了 Markdown,9 秒内没有生成内容")
        print(f"✓ 已导出 {n} 字 → {path}")
    finally: b.close();pw.stop()

def _open_menu_pick(pg, opener_text, item_text):
    """通用：点开某下拉/菜单再选项。"""
    pg.get_by_text(opener_text,exact=True).first.click(); time.sleep(0.5)
    pg.get_by_text(item_text,exact=False).first.click(); time.sleep(0.4)

def _close_feed_panel(pg) -> None:
    """聊天页右侧的 Feed 面板开着时输入框变窄,模型按钮被收进「⋮」菜单 —— 先关掉面板。"""
    c = pg.get_by_role("button", name="Close feed", exact=True)
    if c.count():
        _click(c.first, "Close feed"); time.sleep(0.6)


def _model_button(pg):
    return pg.get_by_role("button", name=re.compile(rf"^({'|'.join(MODELS)})$")).first


def _open_model_menu(pg):
    _nav(pg, "Chat"); _close_feed_panel(pg)
    btn = _model_button(pg)
    if not btn.count():
        print("✗ 没找到模型按钮(Fast / Balanced / Smart)", file=sys.stderr); sys.exit(1)
    _click(btn, "模型菜单"); time.sleep(0.6)


def set_model(name):
    name = need_choice(name, MODELS, "模型")
    pw,b,pg=_page()
    try:
        _open_model_menu(pg)
        item = pg.get_by_role("menuitemcheckbox", name=choice_name_re(name)).first
        if item.get_attribute("aria-checked") == "true":
            pg.keyboard.press("Escape"); print(f"✓ 模型已是 {name}"); return
        _click(item, name); time.sleep(0.8)
        now = (_model_button(pg).inner_text() or "").strip()   # 回读:按钮上的字就是当前模型
        if now != name:
            print(f"✗ 点了 {name},但按钮显示 {now!r}", file=sys.stderr); sys.exit(1)
        print(f"✓ 模型 → {name}")
    finally: b.close();pw.stop()

def effort_from_items(items):
    """Thinking 子菜单 [(文字, aria-checked)] → (在场档位, 当前档位)。纯函数,有单测。

    档位随模型与版本变(真机 2026-12-24,Quick 1.2.5120:Smart 只剩 Low / Medium / High,没有 Off)。
    只看在场的项:按固定清单逐个取属性,缺一档就等满 30s 超时崩溃。
    """
    seen = {}
    for text, checked in items:
        first = (text or "").strip().split("\n")[0].strip()
        if first in EFFORTS:
            seen[first] = checked == "true"
    return list(seen), next((e for e, on in seen.items() if on), None)


def _effort_items(pg):
    return effort_from_items(pg.evaluate(
        "()=>[...document.querySelectorAll('[role=menuitemcheckbox]')].filter(e=>e.getBoundingClientRect().width>0)"
        ".map(e=>[e.innerText, e.getAttribute('aria-checked')])"))


def _current_effort(pg):
    """模型菜单 → Thinking 子菜单里勾着的那一档;当前模型没有 Thinking 档位 ⇒ None。看完关菜单。"""
    _open_model_menu(pg)
    th = pg.get_by_role("menuitem", name=re.compile(r"^Thinking(\s|$)")).first
    if not th.count():
        pg.keyboard.press("Escape"); return None
    _click(th, "Thinking"); time.sleep(0.6)
    _, cur = _effort_items(pg)
    pg.keyboard.press("Escape"); pg.keyboard.press("Escape"); time.sleep(0.3)
    return cur

def set_effort(level):
    level = need_choice(EFFORT_ALIAS.get(level.strip().lower(), level), EFFORTS, "思考强度")
    pw,b,pg=_page()
    try:
        def open_sub():
            _open_model_menu(pg)
            th = pg.get_by_role("menuitem", name=re.compile(r"^Thinking(\s|$)")).first
            if not th.count():
                pg.keyboard.press("Escape")
                print("✗ 当前模型的菜单里没有 Thinking 档位", file=sys.stderr); sys.exit(1)
            _click(th, "Thinking"); time.sleep(0.6)
            return pg.get_by_role("menuitemcheckbox", name=choice_name_re(level)).first
        item = open_sub()
        have, _ = _effort_items(pg)
        if level not in have:
            pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
            _fail(f"当前模型没有 {level} 这一档;可选:{' | '.join(have) or '(无)'}", 2)
        if item.get_attribute("aria-checked") == "true":
            pg.keyboard.press("Escape"); pg.keyboard.press("Escape"); print(f"✓ 思考强度已是 {level}"); return
        _click(item, level); time.sleep(0.6); pg.keyboard.press("Escape"); time.sleep(0.4)
        ok = open_sub().get_attribute("aria-checked") == "true"   # 回读:重开子菜单看勾选
        pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
        if not ok:
            print(f"✗ 点了 {level},回读未勾选", file=sys.stderr); sys.exit(1)
        print(f"✓ 思考强度 → {level}")
    finally: b.close();pw.stop()

def set_mode(name):
    """新版没有「模式」下拉:输入框左上的按钮是 agent 切换器(Switch agent)。按名字切 agent,回读按钮文字。"""
    pw,b,pg=_page()
    try:
        _nav(pg, "Chat")
        if pg.get_by_role("dialog", name="Switch agent").count():   # 上一条命令留下的对话框先关掉
            pg.keyboard.press("Escape"); time.sleep(0.5)
        opener = _agent_opener(pg)
        if (opener.inner_text() or "").strip() == name:
            print(f"✓ agent 已是 {name}"); return
        _click(opener, "Switch agent"); time.sleep(0.8)
        dlg = pg.get_by_role("dialog", name="Switch agent")
        if not dlg.count():
            _fail("没打开 Switch agent 对话框")
        opts = dlg.get_by_role("option")
        names = [agent_label_name(opts.nth(i).get_attribute("aria-label")) for i in range(opts.count())]
        if name not in names:
            pg.keyboard.press("Escape"); _fail(f"没有名为『{name}』的 agent;可选:{' | '.join(dict.fromkeys(names))[:300]}", 2)
        _click(opts.nth(names.index(name)), name)
    finally: b.close();pw.stop()
    # 回读用新连接 + 轮询:真机 2026-12-17 连跑时偶发 TargetClosedError(切 agent 后旧连接上的页面对象失效),
    # 单次立即读也会读到切换前的字
    now = ""
    for _ in range(6):
        time.sleep(0.5)
        pw,b,pg=_page()
        try: now = (_agent_opener(pg).inner_text() or "").strip()
        finally: b.close();pw.stop()
        if now == name: break
    if now != name:
        _fail(f"选了 {name},按钮显示 {now!r}")
    print(f"✓ agent → {name}")

def attach(path):
    path=os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(path):
        _fail(f"文件不存在:{path}", 2)
    pw,b,pg=_page()
    try:
        with pg.expect_file_chooser(timeout=8000) as fc:
            _click(_btn(pg, "Add context"), "Add context"); time.sleep(0.4)
            _click(pg.get_by_role("menuitem", name="Upload files").first, "Upload files")
        fc.value.set_files(path); time.sleep(1.5)
        if os.path.basename(path) not in _main_text(pg):
            _fail(f"已选文件,但输入框旁没出现 {os.path.basename(path)}")
        print(f"✓ 已上传 {path}")
    finally: b.close();pw.stop()

def add_context_item(item, *old_names):
    """Add context 菜单(真机 2026-12-17):Web search / Smart approvals 是就地开关,菜单不关,回读 aria-checked;
    Local folders / Spaces 点了弹出对话框(不是子菜单),列出对话框内容后关掉。"""
    pw,b,pg=_page()
    try:
        _nav(pg, "Chat")
        _click(_btn(pg, "Add context"), "Add context"); time.sleep(0.5)
        chk = pg.get_by_role("menuitemcheckbox", name=item)
        if chk.count():
            was = chk.first.get_attribute("aria-checked") == "true"
            _click(chk.first, item); time.sleep(0.6)
            now = chk.first.get_attribute("aria-checked") == "true" if chk.count() else was
            pg.keyboard.press("Escape")
            if now == was:
                _fail(f"{item} 点了没变(仍是 {'on' if now else 'off'})")
            print(f"✓ {item} → {'on' if now else 'off'}"); return
        for nm in (item, *old_names):   # 1.2.5120 起「Local folders」改名「Folder access」;旧版仍是旧名
            it = pg.get_by_role("menuitem", name=re.compile(rf"^{re.escape(nm)}(\s|$)"))
            if it.count(): item = nm; break
        if not it.count():
            pg.keyboard.press("Escape"); _moved(f"Add context → {item}")
        _click(it.first, item); time.sleep(1.2)
        dlg = pg.get_by_role("dialog").filter(has_text=item)
        if not dlg.count():
            _fail(f"点了 {item},没弹出对话框")
        rows = [x.strip() for x in dlg.last.inner_text().split("\n") if x.strip()]
        # Escape 关不掉这个对话框(真机 2026-12-17:它一直开着,挡住后面的 run-agent / send)⇒ 点它自己的 Close 并回读
        close = dlg.last.get_by_role("button", name="Close", exact=True)
        if close.count(): _click(close.first, "Close")
        else: pg.keyboard.press("Escape")
        time.sleep(0.6)
        if pg.get_by_role("dialog").filter(has_text=item).count():
            _fail(f"{item} 对话框关不掉")
        print(f"✓ Add context → {item}:" + " | ".join(rows[:12]))
    finally: b.close();pw.stop()

def nav(label):
    pw,b,pg=_page()
    try: new=_nav(pg, label); print(f"✓ 导航: {new}" + (f"(旧名 {label})" if new != label else ""))
    finally: b.close();pw.stop()

def _click_setting(pg, sub):
    """打开旧 Settings 子页在新版的对应入口(SETTING_ROUTES);没有对应入口 ⇒ 退 EXIT_MOVED。"""
    route = setting_route(sub)
    if route is None:
        _moved(f"Settings → {sub}")
    kind, label = route
    if kind == "menu":
        _click(pg.get_by_role("button", name="User menu", exact=False).first, "User menu"); time.sleep(0.6)
        _click(pg.get_by_role("menuitem", name=label, exact=True).first, label)
    else:
        _nav(pg, "Chat")   # 「Manage data sources…」只在聊天页的输入框旁
        _click(_btn(pg, label, exact=False), label)
    time.sleep(1.5)

def settings(sub):
    pw,b,pg=_page()
    try:
        _click_setting(pg, sub); print(f"✓ Settings → {sub} ({pg.url.split('/')[-1] or 'root'})")
    finally: b.close();pw.stop()

def click(text):
    pw,b,pg=_page()
    try: pg.get_by_text(text,exact=False).first.click();time.sleep(0.4);print(f"✓ 点: {text}")
    finally: b.close();pw.stop()

def click_role(label):
    pw,b,pg=_page()
    try: pg.get_by_role("button",name=label).first.click();time.sleep(0.4);print(f"✓ 点: {label}")
    finally: b.close();pw.stop()

def feed(ask=None):
    pw,b,pg=_page()
    try:
        t = _area_text(pg, "Feed")
        if ask:
            btn = _btn(pg, "Ask Quick about your feed", exact=False)
            if not btn.count():
                _moved("Feed → Ask Quick about your feed")
            _click(btn, "Ask feed"); time.sleep(0.5)
            _submit(pg, ask)
            print(reply_to(ask, _wait_idle(pg)) or _fail("生成结束了,但没有出现新的回复"))
        else:
            print(t[:1500])
    finally: b.close();pw.stop()

def feed_done(kw):
    """把**含 kw 的那一张** feed 卡标记完成(旧实现忽略 kw,永远点第一张)。没有 / 多于一张 ⇒ 不点。"""
    pw,b,pg=_page()
    try:
        _area_text(pg, "Feed")
        cards = pg.locator("*:has(> * [data-automation-id=feed-card-mark-done]), *:has(> [data-automation-id=feed-card-mark-done])")
        hits = [i for i in range(cards.count()) if kw.lower() in (cards.nth(i).inner_text() or "").lower()]
        if len(hits) != 1:
            _fail(f"含『{kw}』的 feed 卡有 {len(hits)} 张(应为 1)", 2 if hits else 1)
        card = cards.nth(hits[0])
        _click(card.locator("[data-automation-id=feed-card-mark-done]").first, "Mark as done"); time.sleep(1.0)
        print(f"✓ 已标记完成:{_first_line(card.inner_text() if card.count() else kw)[:60]}")
    finally: b.close();pw.stop()

def agents(search=None):
    pw,b,pg=_page()
    try:
        if search:
            # 新版 agent 搜索在输入框左侧的 agent 选择器(按钮名是当前 agent,默认「Quick」)里
            _nav(pg, "Chat"); _click(_btn(pg, "Quick"), "agent picker"); time.sleep(0.8)
            pg.get_by_placeholder("Search agents", exact=False).first.fill(search); time.sleep(1.2)
            print(pg.get_by_role("dialog").filter(has=pg.get_by_placeholder("Search agents", exact=False)).first.inner_text()[:1500])
            pg.keyboard.press("Escape")
        else:
            _area_text(pg, "Customize")
            if not _click_text(pg, "Agents", scope="Discover"):
                _moved("Customize → Agents 标签")
            time.sleep(1.2); print(_main_text(pg)[:1500])
    finally: b.close();pw.stop()

def run_agent(name, text=None):
    """@ 一个 agent;带 text 就连同指令一起发出并等回复。从候选里点名字整个相等的那一项 ——
    以前是按 Enter 选第一个,再看输入框是不是以 @名字 开头:一个都没选中时这个检查也成立。"""
    pw,b,pg=_page()
    try:
        _nav(pg, "Chat")
        box=_inp(pg).first
        if (box.input_value() or "").strip(): _fail("输入框里有没发出的草稿,没有动它。确认不要了就先 clear-input", 2)
        box.click(); box.type("@"+name, delay=25)
        seen=[]
        for _ in range(15):
            pg.wait_for_timeout(400)
            opts = pg.locator("[role=option]:visible:not([data-automation-id^=chat-history]):not([data-automation-id^=chat-history] *)")
            seen = [x.strip().split("\n")[0] for x in opts.all_inner_texts()]
            if name in seen: break
        else:
            box.fill(""); _fail(f"@ 候选里没有『{name}』;看到的:{' | '.join(seen[:8]) or '(无)'}", 2)
        opts.nth(seen.index(name)).click(); time.sleep(0.5)
        if not text:
            print(f"✓ 已 @{name}(未发送;要发就用 run-agent \"{name}\" \"<指令>\")"); return
        head = box.input_value() or ""
        box.press("End"); box.type((" " if head and not head.endswith(" ") else "") + text, delay=5); box.press("Enter")
        print(reply_to(text, _wait_idle(pg)) or _fail("生成结束了,但没有出现新的回复"))
    finally: b.close();pw.stop()

def _click_mission_filter(pg, flt: str) -> bool:
    """有待处理项时按钮文字带计数(「Needs input 3」),按「名字 + 可选数字」认(同左栏未读徽标)。"""
    b = pg.get_by_role("button", name=nav_name_re(flt)).or_(pg.get_by_role("tab", name=nav_name_re(flt))).or_(
        pg.get_by_role("radio", name=nav_name_re(flt)))
    if not b.count(): return False
    b.last.evaluate("e => e.click()"); return True

def mission(flt=None):
    pw,b,pg=_page()
    try:
        if flt == "Schedules":
            print("(Schedules 已移到左栏 Routines ⇒ 改跑 `routines`)", file=sys.stderr); _routines(pg, None); return
        # 按钮是开关:面板已开着再点就关了 ⇒ 先看面板在不在(面板里一定有「Needs input」)
        if not pg.evaluate(_JS_MISSION_OPEN):
            _click(_btn(pg, "Mission control"), "Mission control")
            for _ in range(20):   # 面板滑出来要时间;固定睡 1.2s 时偶发「没有筛选项」(真机 2026-12-24)
                if pg.evaluate(_JS_MISSION_OPEN): break
                time.sleep(0.4)
            else: _fail("点了 Mission control,面板没出来")
        if flt and not any(_click_mission_filter(pg, flt) or time.sleep(0.5) for _ in range(6)):
            print(f"✗ Mission control 里没有筛选项『{flt}』(新版只有 {' / '.join(MISSION_FILTERS)})", file=sys.stderr); sys.exit(1)
        time.sleep(0.8)
        t = pg.evaluate(_JS_MISSION_TEXT)
        if t is None: _fail("读不到 Mission control 面板的内容")   # 旧实现拿整页文字顶替,看着像成功
        print(t[:1800])
    finally: b.close();pw.stop()

def connectors(search=None):
    """右侧「All data and apps」面板 → CONNECTIONS。每行:状态 + 名字(名字下一行是「Sign in」⇒ 需登录)。"""
    pw,b,pg=_page()
    try:
        rows = pane_rows(_pane_section(pg, "CONNECTIONS"), "CONNECTIONS", ("CODING AGENTS", "SKILLS"))
        _close_pane(pg)
        out = connector_rows(rows)
        if search: out = [o for o in out if search.lower() in o.lower()]
        print("\n".join(out) if out else "(没有连接器)")
    finally: b.close();pw.stop()

def artifacts():
    pw,b,pg=_page()
    try: print(_area_text(pg, "Library")[:1500])
    finally: b.close();pw.stop()

# ───────── 消息操作（悬停消息后出现的操作栏）─────────
def _hover_last_quick(pg):
    """悬停到最后一条 Quick(assistant) 回复气泡上，露出 .message-action-bar 操作栏。"""
    try:
        pg.locator(".message.assistant").last.hover(timeout=5000); time.sleep(0.5); return True
    except Exception:
        try: pg.locator(".message.assistant").last.scroll_into_view_if_needed(); pg.locator(".message.assistant").last.hover(); time.sleep(0.5); return True
        except Exception: return False

# 实测消息操作栏：user=[Copy,Reply in thread,Edit message] assistant=[Agent actions,Copy,Reply in thread,Add reaction]
def _act_in(pg, sel, label):
    """在指定消息气泡内点操作按钮(用 JS click 规避 hover 丢失)。"""
    return pg.locator(sel).last.evaluate(
        f"""el=>{{const b=[...el.querySelectorAll('button')].find(x=>(x.getAttribute('aria-label')||'').includes({label!r}));if(b){{b.click();return true;}}return false;}}""")

def msg_copy():
    pw,b,pg=_page()
    try:
        if not _act_in(pg,".message.assistant","Copy"): _fail("最后一条回复上没有 Copy")
        print("✓ 已复制最后一条回复")
    finally: b.close();pw.stop()

def msg_react():
    pw,b,pg=_page()
    try:
        if not _act_in(pg,".message.assistant","Add reaction"): _fail("最后一条回复上没有 Add reaction")
        time.sleep(0.5)
        if not pg.get_by_role("dialog", name="Choose a reaction").count(): _fail("表情面板没出现")
        print("✓ 已打开表情反应")
    finally: b.close();pw.stop()

def msg_more():
    _moved("消息的 Agent actions 菜单(新版回复上只剩 Copy / Add reaction / Speak message)")

# ───────── 顶栏：任务列表 / 会话标签 ─────────
def task_list():
    _moved("顶栏 Task list")


# ───────── My computer：本地文件夹 ─────────
def list_folders():
    pw,b,pg=_page()
    try:
        rows = pane_rows(_pane_section(pg, "Local Folders"), "Local Folders", ("SKILLS", "CONNECTIONS", "Spaces"))
        _close_pane(pg)
        print("\n".join(rows) if rows else "(没有本地文件夹)")
    finally: b.close();pw.stop()

def add_folder_dialog():
    pw,b,pg=_page()
    try:
        _open_pane(pg)
        _click(_btn(pg, "Add to Local Folders"), "Add to Local Folders"); time.sleep(0.8)
        print("✓ 已触发 Add Folder(系统文件夹选择器已弹出,需人工选)")
    finally: b.close();pw.stop()

def remove_folder():
    _moved("移除本地文件夹(新版在「All data and apps」面板里,删除入口未定位;不猜,避免误删)")

# ───────── Capabilities：连接器 ─────────
def refresh_connections():
    pw,b,pg=_page()
    try:
        _open_pane(pg)
        btn = _btn(pg, "Refresh connections")
        if not btn.count(): _fail("面板里没有 Refresh connections")
        _click(btn, "Refresh connections"); time.sleep(1.5); _close_pane(pg); print("✓ 已刷新连接")
    finally: b.close();pw.stop()

# ───────── My context：知识图谱 / 记忆 ─────────
def context_graph(search=None):
    pw,b,pg=_page()
    try:
        _context_tab(pg, "Knowledge graph")
        if search:
            pg.get_by_placeholder("Search entities",exact=False).first.fill(search); time.sleep(1)
        print(_main_text(pg)[:1500])
    finally: b.close();pw.stop()

def context_memory(search=None):
    pw,b,pg=_page()
    try:
        _context_tab(pg, "Memories")
        t = _main_text(pg)
        for _ in range(16):   # 记忆列表异步加载:先显示「Showing 0 of 0」再填充(真机 2026-12-17)
            if "Showing 0 of 0" not in t: break
            time.sleep(0.5); t = _main_text(pg)
        if search:
            import area_engine as ae
            try:
                ae.search(pg, search); t = _main_text(pg); ae.search(pg, "")
            except ae.AreaError as e: _fail(str(e), e.code)
        print(t[:1500])
    finally: b.close();pw.stop()

def refresh_graph():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My context")
        # graph 标签下是 "Refresh graph"，Memory 标签下是 "Refresh memories"
        for name in ("Refresh graph","Refresh memories","Refresh"):
            if pg.get_by_role("button",name=name).count()>0:
                pg.get_by_role("button",name=name).first.click(); time.sleep(1); print(f"✓ {name}"); return
        print("(未找到刷新按钮，可能当前标签无此操作)")
    finally: b.close();pw.stop()

# ───────── 个性化(2026-12-16 真机重新定位:Settings 的 Appearance / Chat / General 子页 + Feed 设置对话框) ─────────
def _href(pg) -> str:
    """当前地址,问页面自己。不用 pg.url:SPA 内跳转后它会滞后甚至停在旧值
    (真机 2026-12-16:子页已切过去,pg.url 仍是 file:///settings,3/14 次)。"""
    return pg.evaluate("() => location.href")


def _open_settings_tab(pg, key: str) -> None:
    _click_setting(pg, "Settings")
    label = SETTINGS_TABS[key]
    link = pg.locator(f'a[href$="tab={key}"]').first      # 子页是 <a href="/settings?tab=general">
    for attempt in range(2):
        if f"tab={key}" in _href(pg): return
        if not link.count():
            print(f"✗ Settings 页里没找到子页「{label}」", file=sys.stderr); sys.exit(1)
        if attempt:
            # 上次停在这个子页时,再进 Settings 地址是不带 tab 的 /settings,而点「当前子页」的链接是空操作
            # (真机 2026-12-16:连续两次 set-response-pref,第二次必现)。先绕到另一个子页再点回来。
            other = "advanced" if key == "account" else "account"
            _click(pg.locator(f'a[href$="tab={other}"]').first, SETTINGS_TABS[other]); time.sleep(0.8)
        _click(link, label)
        for _ in range(10):
            time.sleep(0.5)
            if f"tab={key}" in _href(pg): return
    print(f"✗ 点了「{label}」但地址是 {_href(pg)[-40:]}", file=sys.stderr); sys.exit(1)   # 回读:点了不等于到了


def _set_radio(pg, label: str, what: str) -> None:
    """选中一个单选项:已选中不点;点完回读 aria-checked。"""
    r = pg.get_by_role("radio", name=choice_name_re(label)).first
    if not r.count():
        print(f"✗ {what}:没找到单选项「{label}」", file=sys.stderr); sys.exit(1)
    if r.get_attribute("aria-checked") == "true":
        print(f"✓ {what}已是 {label}"); return
    _click(r, label); time.sleep(0.6)
    if r.get_attribute("aria-checked") != "true":
        print(f"✗ {what}:点了「{label}」,回读未选中", file=sys.stderr); sys.exit(1)
    print(f"✓ {what} → {label}")


def set_theme(name):
    name = need_choice(name, THEMES, "颜色模式")
    pw,b,pg=_page()
    try: _open_settings_tab(pg, "appearance"); _set_radio(pg, name, "颜色模式")
    finally: b.close();pw.stop()

def set_send_key(val):
    key = need_choice(val, tuple(SEND_KEYS), "发送键")
    pw,b,pg=_page()
    try: _open_settings_tab(pg, "general"); _set_radio(pg, SEND_KEYS[key], "发送键")
    finally: b.close();pw.stop()

def set_browser(name):
    name = need_choice(name, BROWSERS, "默认浏览器")
    pw,b,pg=_page()
    try: _open_settings_tab(pg, "general"); _set_radio(pg, name, "默认浏览器")
    finally: b.close();pw.stop()

def set_response_pref(text):
    if len(text) > RESPONSE_PREF_MAX:
        print(f"✗ 回复偏好 {len(text)} 字 > 上限 {RESPONSE_PREF_MAX}", file=sys.stderr); sys.exit(2)
    pw,b,pg=_page()
    try:
        _open_settings_tab(pg, "chat")
        ta = pg.get_by_role("textbox", name="Instructions", exact=True).first
        ta.fill(text); ta.blur(); time.sleep(1.5)
        save = pg.get_by_role("button", name=re.compile(r"^Save"))     # 有保存按钮就点;没有 = 失焦即存
        if save.count() and save.first.is_enabled():
            _click(save.first, "Save"); time.sleep(1.0)
        _nav(pg, "Chat"); _open_settings_tab(pg, "chat")              # 回读:离开再回来,读到的才是存下来的
        got = pg.get_by_role("textbox", name="Instructions", exact=True).first.input_value()
        if got != text:
            print(f"✗ 回复偏好没存住:回读 {len(got)} 字,应为 {len(text)} 字", file=sys.stderr); sys.exit(1)
        print(f"✓ 已保存回复偏好({len(text)} 字)")
    finally: b.close();pw.stop()

_JS_FEED_SOURCES = """(dlg) => {
  // 开关自己没有可访问名(真机 2026-12-16);来源名 = 往上第一个有文字的祖先的第一行。
  // 不能按「只含一个开关的最大祖先」找:单来源的分组会一路爬到分组标题(Mail / Calendar)
  return [...dlg.querySelectorAll('[role=switch]')].map((sw, i) => {
    let row = sw.parentElement;
    while (row && row !== dlg && !(row.innerText || '').trim()) row = row.parentElement;
    return {i, name: ((row && row.innerText) || '').trim().split(String.fromCharCode(10))[0].trim(),
            on: sw.getAttribute('aria-checked') === 'true', disabled: sw.disabled || sw.getAttribute('aria-disabled') === 'true'};
  });
}"""

def _feed_settings(pg):
    _nav(pg, "Feed"); time.sleep(1.0)
    _click(pg.get_by_role("button", name="More feed actions", exact=True).first, "More feed actions"); time.sleep(0.6)
    _click(pg.get_by_role("menuitem", name="Feed settings", exact=True).first, "Feed settings")
    dlg = pg.get_by_role("dialog").filter(has_text="Feed settings").first
    for _ in range(30):                       # 来源列表是异步加载的(真机 ~2s)
        time.sleep(0.5)
        if dlg.count() and "Loading" not in dlg.inner_text() and dlg.get_by_role("switch").count():
            return dlg
    print("✗ Feed settings 对话框 15s 内没加载出来源列表", file=sys.stderr); sys.exit(1)

def _close_feed_settings(pg, dlg) -> None:
    _click(dlg.get_by_role("button", name="Close", exact=True).first, "Close"); time.sleep(0.5)
    _close_feed_panel(pg)

def feed_sources():
    pw,b,pg=_page()
    try:
        dlg = _feed_settings(pg)
        for r in dlg.evaluate(_JS_FEED_SOURCES): print(f"{'on ' if r['on'] else 'off'} {r['name']}")
        _close_feed_settings(pg, dlg)
    finally: b.close();pw.stop()

def toggle_feed_source(name, state=None):
    """state = on / off 时幂等(已是该状态不点);不给则翻转。"""
    if state not in (None, "on", "off"):
        print("✗ 用法: toggle-feed-source <来源名> [on|off]", file=sys.stderr); sys.exit(2)
    pw,b,pg=_page()
    try:
        dlg = _feed_settings(pg)
        rows = dlg.evaluate(_JS_FEED_SOURCES)
        hit = pick_choice(name, [r["name"] for r in rows])
        if hit is None:
            _close_feed_settings(pg, dlg)
            print(f"✗ feed 来源 {name!r} 对不上 —— 现有:{' | '.join(r['name'] for r in rows)}", file=sys.stderr); sys.exit(2)
        row = next(r for r in rows if r["name"] == hit)
        want = (not row["on"]) if state is None else (state == "on")
        if row["on"] == want:
            _close_feed_settings(pg, dlg); print(f"✓ feed 来源 {hit} 已是 {'on' if want else 'off'}"); return
        if row["disabled"]:
            _close_feed_settings(pg, dlg); print(f"✗ feed 来源 {hit} 的开关不可用(未连接?)", file=sys.stderr); sys.exit(1)
        _click(dlg.get_by_role("switch").nth(row["i"]), hit); time.sleep(1.0)
        now = next(r for r in dlg.evaluate(_JS_FEED_SOURCES) if r["name"] == hit)["on"]
        _close_feed_settings(pg, dlg)
        if now != want:
            print(f"✗ feed 来源 {hit}:点了开关,回读仍是 {'on' if now else 'off'}(可能已达来源数上限)", file=sys.stderr); sys.exit(1)
        print(f"✓ feed 来源 {hit} → {'on' if want else 'off'}")
    finally: b.close();pw.stop()

def settings_show():
    """只读:打印当前个性化设置(改之前先看;也用来在 Quick 改版后验证入口还在)。"""
    pw,b,pg=_page()
    try:
        def checked(choices):
            for _ in range(8):   # 子页的单选组异步渲染:刚切过去时一个都没勾(真机 2026-12-17 偶发读到 null)
                for c in choices:
                    r = pg.get_by_role("radio", name=choice_name_re(c)).first
                    if r.count() and r.get_attribute("aria-checked") == "true": return c
                time.sleep(0.4)
            return None
        out = {}
        _open_settings_tab(pg, "appearance"); out["theme"] = checked(THEMES)
        _open_settings_tab(pg, "general"); out["browser"] = checked(BROWSERS)
        ui = checked(tuple(SEND_KEYS.values())); out["send_key"] = next((k for k, v in SEND_KEYS.items() if v == ui), None)
        _open_settings_tab(pg, "chat")
        out["response_pref_chars"] = len(pg.get_by_role("textbox", name="Instructions", exact=True).first.input_value())
        _nav(pg, "Chat"); _close_feed_panel(pg)
        mb = _model_button(pg); out["model"] = (mb.inner_text() or "").strip() if mb.count() else None
        out["effort"] = _current_effort(pg) if mb.count() else None   # 有了它 set-effort 才能自动往返复原
        print(json.dumps(out, ensure_ascii=False))
        if None in out.values(): sys.exit(1)     # 读不到 = 入口又变了,不当成功
    finally: b.close();pw.stop()

def set_feed_interval(val):
    _moved("feed 刷新频率(新版 Feed 设置里只剩来源开关,没有频率项)")

def clear_all_data(yes=False):
    _moved("Clear all data(新版 Settings 五个子页里都没有;Feed 菜单的 Clear feed 是另一回事)")

_JS_MISSION_OPEN = """()=>[...document.querySelectorAll('aside,[role=complementary],[role=dialog],section')]
  .some(e=>e.getBoundingClientRect().width>0 && (e.innerText||'').includes('Mission control') && (e.innerText||'').includes('Needs input'))"""

_JS_MISSION_TEXT = """()=>{const c=[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().width>0
  && (e.innerText||'').includes('Mission control') && (e.innerText||'').includes('Needs input'))
  .sort((a,b)=>a.innerText.length-b.innerText.length); return c.length ? c[0].innerText : null}"""

def _routines(pg, search):
    _nav(pg, "Routines")
    if search:
        pg.get_by_placeholder("Search routines", exact=False).first.fill(search); time.sleep(1.2)
    names = pg.evaluate("""()=>[...document.querySelectorAll('main h2,main h3')].map(h=>h.innerText.trim()).filter(Boolean)""")
    print("\n".join(names) if names else "(没有例程)")

def routines(search=None):
    pw,b,pg=_page()
    try: _routines(pg, search)
    finally: b.close();pw.stop()

def run_routine(name, yes=False):
    """立刻跑一次例程 —— 会真的执行(发邮件/写数据都可能),必须 --yes。"""
    if not yes: print("⚠ run-routine 会真实执行该例程,需加 --yes 确认", file=sys.stderr); sys.exit(1)
    pw,b,pg=_page()
    try:
        _nav(pg, "Routines")
        btn = pg.get_by_role("button", name=f"Run {name}", exact=False).first
        if btn.count() == 0: print(f"✗ 没找到例程『{name}』的 Run 按钮(先跑 routines 看准名字)", file=sys.stderr); sys.exit(1)
        _click(btn, f"Run {name}"); time.sleep(1); print(f"✓ 已触发例程『{name}』")
    finally: b.close();pw.stop()

def do_eval(js):
    pw,b,pg=_page()
    try: print(json.dumps(pg.evaluate(js),ensure_ascii=False,default=str))
    finally: b.close();pw.stop()

def wait_idle(timeout=180):
    pw,b,pg=_page()
    try: _wait_idle(pg,int(timeout)); print("✓ 生成结束/空闲")
    finally: b.close();pw.stop()


# ---------- 2026-12-17 真机逐条复核后的重写:做完回读,做不到退非 0 ----------
AREA_TITLES = ("Feed", "Library", "Customize", "Routines", "Apps", "Spaces")   # 这几区 <main> 第一行就是区名

# 右侧「All data and apps」面板里绝不能点的按钮(清掉知识图谱 / 删资料,不可撤回)。探针与命令都只读这份名单
PANE_NEVER_CLICK = ("Delete knowledge graph",)

_JS_PANE = """() => { const h=[...document.querySelectorAll('*')].find(e=>e.childElementCount===0&&(e.innerText||'').trim()==='All data and apps');
  if(!h) return null; let p=h; while(p && !(p.innerText||'').includes('CONNECTIONS')) p=p.parentElement; return p ? p.innerText : null }"""

# 面板里某一节(CONNECTIONS / Local Folders / Spaces / SKILLS)展开:点节标题;已展开不点
_JS_PANE_EXPAND = """(name) => { const h=[...document.querySelectorAll('*')].find(e=>e.childElementCount===0&&(e.innerText||'').trim()==='All data and apps');
  let p=h; while(p && !(p.innerText||'').includes('CONNECTIONS')) p=p.parentElement; if(!p) return 'no-pane';
  const btn=[...p.querySelectorAll('button')].find(b=>b.innerText.trim().split('\\n')[0]===name);
  const leaf=btn||[...p.querySelectorAll('*')].find(e=>e.childElementCount===0&&(e.innerText||'').trim()===name);
  if(!leaf) return 'no-section'; const t=leaf.closest('button,[role=button],[role=treeitem]')||leaf;
  if(t.getAttribute('aria-expanded')==='true') return 'open'; t.click(); return 'clicked' }"""

_JS_HISTORY = """() => [...document.querySelectorAll('[data-automation-id=chat-history-item],[data-automation-id=chat-history-folder-item]')].map(e => ({
  title: (e.querySelector('.history-item-title')||e).innerText.trim(), active: e.getAttribute('aria-selected')==='true' }))"""

def _fail(msg: str, code: int = 1) -> None:
    print(f"✗ {msg}", file=sys.stderr); sys.exit(code)

def _main_text(pg) -> str:
    return pg.evaluate("()=>(document.querySelector('main')||document.body).innerText")

def _first_line(text: str) -> str:
    return next((ln.strip() for ln in text.split("\n") if ln.strip()), "")

def _area_text(pg, label: str) -> str:
    """导航到左栏某区并返回 <main> 的文字。<main> 第一行不是区名 ⇒ 没到,退 1(旧实现打印整页 body,侧栏文字冒充正文)。"""
    new = _nav(pg, label)
    first = ""
    for _ in range(12):
        t = _main_text(pg); first = _first_line(t)
        if first == new:
            return t
        time.sleep(0.5)
    _fail(f"导航到 {new} 后正文标题是 {first!r}")

def _clear_chat_search(pg) -> None:
    """侧栏「Search chats」里残留的词会过滤 Recents(真机 2026-12-17:search-chats 之后 list-chats 只剩匹配项)。"""
    box = pg.get_by_role("textbox", name="Search chats")
    if box.count() and (box.first.input_value() or ""):
        box.first.fill(""); time.sleep(0.6)

# 后一种 = 置顶 / 文件夹里的对话;漏了它,置顶过的对话就找不到(真机 2026-12-24)。两处选择器必须一致,有单测
HISTORY_ITEM = CHAT_ROW

def _history(pg) -> list:
    return pg.evaluate(_JS_HISTORY)

def title_index(titles: list, t: str) -> int | None:
    """标题整个相等的第一行的下标;没有 ⇒ None。不能用 filter(has_text=):那是包含匹配,
    删「X」时「X 续」排在前面就会删错(纯函数,有单测)。"""
    return titles.index(t) if t in titles else None

def _history_row(pg, t: str):
    i = title_index([h["title"] for h in _history(pg)], t)
    if i is None:
        _fail(f"『{t}』已不在 Recents 里")
    return pg.locator(HISTORY_ITEM).nth(i)

def match_title(kw: str, titles) -> tuple[str | None, list]:
    """标题匹配:完全相等优先;否则唯一包含。返回 (命中, 候选)。命中 None 且候选多于 1 = 有歧义。"""
    titles = list(dict.fromkeys(titles))
    if kw in titles:
        return kw, [kw]
    hits = [t for t in titles if kw.lower() in t.lower()]
    return (hits[0] if len(hits) == 1 else None), hits

def _open_pane(pg) -> str:
    if pg.evaluate(_JS_PANE) is None:
        _nav(pg, "Chat")
        _click(_btn(pg, "Manage data sources and connections", exact=False), "data pane"); time.sleep(1.2)
    t = pg.evaluate(_JS_PANE)
    if t is None:
        _fail("「All data and apps」面板没打开")
    return t

def _pane_section(pg, name: str) -> str:
    _open_pane(pg)
    r = pg.evaluate(_JS_PANE_EXPAND, name)
    if r in ("no-pane", "no-section"):
        _fail(f"面板里没有「{name}」一节({r})")
    time.sleep(1.0)
    return pg.evaluate(_JS_PANE)

def pane_rows(pane_text: str, start: str, stops) -> list:
    """面板文字里 start 节标题之后、下一节标题之前的行(纯函数,供测试)。"""
    rows, on = [], False
    for ln in (x.strip() for x in pane_text.split("\n")):
        if not ln:
            continue
        if ln == start:
            on = True; continue
        if on and (ln in stops or ln.isupper()):
            break
        if on and not re.fullmatch(r"\(\d+\)", ln):
            rows.append(ln)
    return rows

def _pick_history(pg, kw: str, exact_only: bool) -> str:
    _clear_chat_search(pg)
    titles = [h["title"] for h in _history(pg)]
    if exact_only:
        if titles.count(kw) != 1:
            _fail(f"Recents 里标题恰好等于『{kw}』的对话有 {titles.count(kw)} 个(删除只认完整标题;先跑 list-chats)", 2)
        return kw
    hit, cands = match_title(kw, titles)
    if hit is None:
        _fail(f"『{kw}』{'有歧义:' + ' | '.join(cands[:6]) if cands else '没有匹配的对话'}", 2 if cands else 1)
    return hit


_JS_PANE_CLOSE = """() => { const h=[...document.querySelectorAll('*')].find(e=>e.childElementCount===0&&(e.innerText||'').trim()==='All data and apps');
  let p=h; while(p && !(p.innerText||'').includes('CONNECTIONS')) p=p.parentElement; if(!p) return false;
  const c=[...p.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')==='Close'); if(c){c.click(); return true} return false }"""

def _close_pane(pg) -> None:
    """读完把面板关回去 —— 它开着时挤进 <main>,read 会把面板文字当对话读(真机 2026-12-17)。"""
    pg.evaluate(_JS_PANE_CLOSE); time.sleep(0.4)

def connector_rows(rows) -> list:
    """面板行 → 「connected  X」/「需 Sign in  X」。「Sign in」跟在它所属连接器的下一行(纯函数,供测试)。"""
    out = []
    for r in rows:
        if r == "Sign in":
            if out: out[-1] = out[-1].replace("connected", "需 Sign in", 1)
        else:
            out.append(f"connected  {r}")
    return out


# 授权链接在 Response.json() 这一层截:1.2.5120 的请求走 Electron IPC(nookInvokeAgent),页面网络层看不见,
# pg.route 永远不触发;window.quickwork 又是冻结的,包不住 openExternal。HTTP 与 IPC 两条路都会调 .json()。
_JS_AUTH_HOOK = """() => { if (window.__qcAuth) return; const orig = Response.prototype.json; const s = window.__qcAuth = {orig, urls: []};
  Response.prototype.json = async function () { const j = await orig.call(this);
    if (j && typeof j === 'object' && typeof j.auth_url === 'string' && j.auth_url) { s.urls.push(j.auth_url); return {} } return j } }"""
_JS_AUTH_UNHOOK = """() => { if (window.__qcAuth) { Response.prototype.json = window.__qcAuth.orig; delete window.__qcAuth } }"""
AUTH_WAIT_S = 180   # 登录态过期时要人碰一次安全密钥,留足时间

_JS_SIGN_IN = """(name) => { const bs=[...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='Sign in' && b.getBoundingClientRect().width>0
  && (b.parentElement.innerText||'').trim().split('\\n')[0].trim()===name);
  if(bs.length===1) bs[0].click(); return bs.length }"""


def connector_state(rows: list, name: str) -> str | None:
    """连接器行里 name 的状态:「connected」/「需 Sign in」/ None(没有这个名字)。整名相等(纯函数,供测试)。"""
    for r in rows:
        state, _, n = r.partition("  ")
        if n == name:
            return state
    return None


def _connectors_now(pg) -> list:
    return connector_rows(pane_rows(_pane_section(pg, "CONNECTIONS"), "CONNECTIONS", ("CODING AGENTS", "SKILLS")))


def connect(name, timeout=AUTH_WAIT_S):
    """给一个连接器登录:点 Sign in → 截下授权链接 → 开到有登录态的 Chrome → 轮询到「Sign in」消失。

    截链接而不是放行:Quick 会把它交给系统默认打开方式,落到哪个 Chrome 实例不可控(见 auth_browser.py)。
    截下后回给 Quick 一个空结果,它就不会再开第二个窗口;登录是否完成以面板状态为准,不看浏览器页面。
    """
    import auth_browser as ab
    try:
        ab.target()   # 先确认有地方可开,再去点 Sign in(点了会生成一次性链接)
    except ValueError as e:
        _fail(str(e), 2)
    got = []
    pw,b,pg=_page()
    try:
        rows = _connectors_now(pg)
        st = connector_state(rows, name)
        if st is None:
            _close_pane(pg)
            near = [x.partition("  ")[2] for x in rows if name.lower() in x.lower()]
            _fail(f"没有名为『{name}』的连接器(只认完整名字)" + (f";相近的:{' | '.join(near)}" if near else ",先跑 connectors 看清单"), 2)
        if st == "connected":
            _close_pane(pg); print(f"✓ {name} 已登录,不用再授权"); return

        pg.evaluate(_JS_AUTH_HOOK)
        try:
            n = pg.evaluate(_JS_SIGN_IN, name)
            if n != 1:
                _fail(f"『{name}』的 Sign in 按钮有 {n} 个(应为 1),没有点")
            for _ in range(40):
                pg.wait_for_timeout(500)
                got = pg.evaluate("() => window.__qcAuth.urls")
                if got: break
        finally:
            pg.evaluate(_JS_AUTH_UNHOOK)
        if not got:
            _fail(f"点了 {name} 的 Sign in,20s 内没拿到授权链接")
        try:
            where = ab.open_url(got[0])
        except ValueError as e:
            _fail(str(e))
        print(f"→ 授权页已在 {where} 打开;等 {name} 登录完成(最多 {timeout}s)…", flush=True)
        t0, seen = time.time(), 0
        while time.time() - t0 < timeout:
            pg.wait_for_timeout(2500)
            btn = _btn(pg, "Refresh connections")
            # 直接 DOM click:刷新中按钮被转圈盖住,真实点击每次白等 8s
            if btn.count(): btn.first.evaluate("b => b.click()"); pg.wait_for_timeout(1500)
            # 连续两次都是 connected 才算 —— 刷新瞬间 Sign in 按钮可能短暂不在
            seen = seen + 1 if connector_state(_connectors_now(pg), name) == "connected" else 0
            if seen == 2:
                _close_pane(pg); print(f"✓ {name} 已登录({time.time()-t0:.0f}s)"); return
        _close_pane(pg)
        _fail(f"{timeout}s 内 {name} 仍显示 Sign in —— 看一下刚打开的授权页是否在等你点同意或碰安全密钥", 3)
    finally: b.close();pw.stop()


def agent_label_name(label: str) -> str:
    """Switch agent 里选项的 aria-label 就是 agent 名;默认那个是「Quick, default」(纯函数,供测试)。"""
    return re.sub(r",\s*default$", "", (label or "").strip())

def _agent_opener(pg):
    comp = pg.locator("textarea").first.locator("xpath=ancestor::*[.//button[@data-automation-id='chat-attach']][1]")
    return comp.get_by_role("button").filter(has_not=pg.locator("[aria-label]")).first


def _context_tab(pg, name: str) -> None:
    """My context 的两个标签(Knowledge graph / Memories)。标签状态跨命令保留 ⇒ 每次都显式选,回读 aria-selected。"""
    _click_setting(pg, "My context")
    tab = pg.get_by_role("tab", name=name)
    if not tab.count(): _moved(f"My context → {name} 标签")
    if tab.first.get_attribute("aria-selected") != "true":
        _click(tab.first, name); time.sleep(1.0)
    if tab.first.get_attribute("aria-selected") != "true": _fail(f"点了 {name},标签没切过去")

# 区名 → (左栏区, Customize 子页文字, URL 片段);子页到没到只看 URL
AREA_ROUTES = {
    "library": ("Library", None, "/my-stuff"), "routines": ("Routines", None, "/routines"),
    "apps": ("Apps", None, "/apps"), "spaces": ("Spaces", None, "/spaces"), "feed": ("Feed", None, "/feed"),
    "agents": ("Customize", "Agents", "/customize/agents"), "skills": ("Customize", "Skills", "/customize/skills"),
    "flows": ("Customize", "Flows", "/customize/flows"), "plugins": ("Customize", "Plugins", "/customize/plugins"),
    "connectors": ("Customize", "Connectors", "/customize/connections"),
    "knowledge": ("Customize", "Knowledge", "/customize/knowledge"),
    "brand": ("Customize", "Brand assets", "/customize/brand-kits"),
}

_JS_SUBPAGE = """n => { const e=[...document.querySelectorAll('button,a,[role=tab]')].find(x=>x.innerText.trim()===n
  && x.getBoundingClientRect().width>0 && !x.closest('table')); if(e) e.click(); return !!e }"""


def _goto_area(pg, area: str) -> None:
    r = AREA_ROUTES.get(area.strip().lower())
    if r is None:
        _fail(f"没有『{area}』这个区;可选:{' | '.join(AREA_ROUTES)}", 2)
    side, sub, frag = r
    _nav(pg, side)
    if sub:
        for _ in range(10):
            if pg.evaluate(_JS_SUBPAGE, sub): break
            pg.wait_for_timeout(400)
    for _ in range(20):
        if frag in _href(pg): return
        pg.wait_for_timeout(300)
    _fail(f"没到 {area}(当前 {_href(pg)})")


def area_cmd(c, a):
    import area_engine as ae
    if not a: _fail(f"{c} 要先给区名:{' | '.join(AREA_ROUTES)}", 2)
    pw,b,pg=_page()
    try:
        _goto_area(pg, a[0]); ae.dispatch(pg, c, a[1:])
    except ae.AreaError as e: _fail(str(e), e.code)
    finally: b.close();pw.stop()


def main():
    if len(sys.argv)<2: print(__doc__); return
    c=sys.argv[1]; a=sys.argv[2:]
    def need(xs, i, usage):
        if len(xs) <= i or not xs[i].strip(): _fail(f"用法: {usage}", 2)
        return xs[i]
    def opt(flag): return flag in a
    def val(flag,d=None):
        return a[a.index(flag)+1] if flag in a and a.index(flag)+1<len(a) else d
    if c=="ensure": ensure()
    elif c=="status": status()
    elif c=="screenshot": screenshot(a[0] if a and not a[0].startswith("-") else "/tmp/quick.png")
    elif c=="map": do_map(a[0] if a else "/tmp/quick_screen.json")
    elif c in ("send","ask"): send(need(a, 0, f'{c} "<文本>"'), wait=not opt("--no-wait"), as_json=opt("--json"))
    elif c=="type": type_only(a[0])
    elif c=="clear-input": clear_input()
    elif c=="read": read(full=opt("--full"), as_json=opt("--json"))
    elif c=="stop": stop()
    elif c=="new-chat": new_chat()
    elif c=="regenerate": regenerate()
    elif c=="list-chats": list_chats(as_json=opt("--json"))
    elif c=="open-chat": open_chat(a[0])
    elif c=="delete-chat": delete_chat("--current" if opt("--current") else a[0], yes=opt("--yes"))
    elif c=="search-chats": search_chats(a[0])
    elif c=="export": export(next((x for x in a if not x.startswith("--")), None), tools=opt("--with-tools"))
    elif c=="set-model": set_model(a[0])
    elif c=="set-effort": set_effort(a[0])
    elif c=="set-mode": set_mode(a[0])
    elif c=="attach": attach(a[0])
    elif c=="add-folder": add_context_item("Folder access", "Local folders")
    elif c=="add-space": add_context_item("Spaces")
    elif c=="web-search-toggle": add_context_item("Web search")
    elif c=="nav": nav(a[0])
    elif c=="settings": settings(a[0])
    elif c=="click": click(a[0])
    elif c=="click-role": click_role(a[0])
    elif c=="feed": feed(ask=val("--ask"))
    elif c=="feed-done": feed_done(a[0])
    elif c=="agents": agents(search=val("--search"))
    elif c=="run-agent": run_agent(a[0], a[1] if len(a) > 1 else None)
    elif c=="mission": mission(flt=val("--filter"))
    elif c=="connectors": connectors(search=val("--search"))
    elif c=="artifacts": artifacts()
    # 消息操作
    elif c=="msg-copy": msg_copy()
    elif c=="msg-react": msg_react()
    elif c=="msg-more": msg_more()
    # 顶栏
    elif c=="task-list": task_list()
    elif c in ("context-usage","compact","slash","recap","sources","session-tabs","approvals"):
        import quick_chat; quick_chat.dispatch(c, a)
    elif c in ("msg-reply","msg-edit"):
        import quick_chat; quick_chat.dispatch(c, [need(a, 0, f'{c} "<文本>"')])
    # My computer 本地文件夹
    elif c=="list-folders": list_folders()
    elif c=="add-folder-dialog": add_folder_dialog()
    elif c=="remove-folder": remove_folder()
    # Capabilities
    elif c=="refresh-connections": refresh_connections()
    elif c=="connect": connect(a[0], int(a[1]) if len(a) > 1 else AUTH_WAIT_S)
    # My context
    elif c=="context-graph": context_graph(search=val("--search"))
    elif c=="context-memory": context_memory(search=val("--search"))
    elif c=="refresh-graph": refresh_graph()
    # Customization
    elif c=="set-theme": set_theme(a[0])
    elif c=="set-feed-interval": set_feed_interval(a[0])
    elif c=="set-send-key": set_send_key(a[0])
    elif c=="set-browser": set_browser(a[0])
    elif c=="set-response-pref": set_response_pref(a[0])
    elif c=="toggle-feed-source": toggle_feed_source(a[0], a[1] if len(a) > 1 else None)
    elif c=="feed-sources": feed_sources()
    elif c=="settings-show": settings_show()
    elif c=="clear-all-data": clear_all_data(yes=opt("--yes"))
    elif c=="routines": routines(search=val("--search"))
    elif c=="run-routine": run_routine(a[0], yes=opt("--yes"))
    elif c in ("area","area-menu","area-do","area-toggle","favorite","rename"): area_cmd(c, a)
    elif c in ("setting","incognito","chat-do","rename-chat","create-space","todos","calendar","feed-reply","connect-all"):
        import quick_more; quick_more.dispatch(c, a)
    elif c=="eval": do_eval(a[0])
    elif c=="wait-idle": wait_idle(a[0] if a else 180)
    elif c=="wait-done": wait_done(int(a[0]) if a else 300)
    else: print(f"未知命令: {c}\n{__doc__}",file=sys.stderr); sys.exit(1)

if __name__=="__main__": cli_guard.run(main, PORT, is_main_window)
