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
  regenerate                 重新生成上一条回复(New conversation/重试)

━━━ 历史/会话 ━━━
  list-chats                 列出左侧 Recents 历史对话
  open-chat "<关键词>"       按标题打开历史对话
  delete-chat "<关键词>"     删除指定历史对话（危险，需 --yes）
  search-chats "<词>"        搜索对话
  export                     导出当前对话

━━━ 模型/参数 ━━━
  set-model <Fast|Balanced|Smart>   切换模型质量
  set-effort <Off|Low|Medium|High>  切换思考强度(模型菜单 → Thinking 子菜单;Med 仍可用)
  set-mode <Quick|Agent|...>        切换左上模式下拉

━━━ 上下文/附件（+ 号菜单）━━━
  attach <文件路径>          上传本地文件
  add-folder                 选择文件夹（触发系统选择器）
  add-space                  打开 Spaces 选择
  web-search-toggle          开/关 Web search 上下文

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
  feed-sources               只读:列出 feed 来源及开关状态
  toggle-feed-source "<来源名>" [on|off]   给 on/off 时幂等;不给则翻转
  (set-feed-interval / clear-all-data:新版已无此入口 → 退 4)

━━━ 各功能区动作 ━━━
  feed [--ask "<问题>"]      Activity feed：列出条目 / 就 feed 提问
  feed-done "<条目关键词>"   把 feed 条目标记为 done
  agents [--search "<词>"]   Agents & skills：列出/搜索 agent
  run-agent "<agent名>"      在新对话里 @ 该 agent
  mission [--filter All|Needs input]   Mission Control 运行历史(Schedules → routines)
  routines [--search "<词>"]   左栏 Routines:列出例程
  run-routine "<例程名>" --yes  立即执行一次例程(⚠ 真实执行)
  connectors [--search "<词>"]   Capabilities：列出连接器
  artifacts                  My stuff：列出生成的交付物

━━━ 逃生舱 ━━━
  eval "<js>"                页面内执行 JS 返回结果
  wait-idle [超时秒]         等生成结束

环境变量: QUICK_CDP_PORT（默认 9333）
"""
import sys, os, re, time, json, subprocess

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
    b = pw.chromium.connect_over_cdp(CDP)
    pg=None
    for c in b.contexts:
        for page in c.pages:
            try:
                if "Amazon Quick" in (page.title() or ""): pg=page;break
            except Exception: pass
        if pg: break
    if pg is None: pg=b.contexts[0].pages[0]
    return pw,b,pg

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


def _nav(pg, label: str) -> str:
    new = nav_label(label)
    # 先限定在左栏 <nav> 里找:页面正文里也有同名按钮(信息流卡片上的「Chat」、顶栏的「Feed」开关)
    side = pg.locator("nav").get_by_role("button", name=nav_name_re(new))
    loc = side.first if side.count() else pg.get_by_role("button", name=nav_name_re(new)).first   # Mission control 在顶栏
    _click(loc, new); time.sleep(1.0)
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
        lines=[l.strip() for l in _txt(pg).split("\n") if l.strip()]
        print(json.dumps({"connected":True,"port":PORT,"url":pg.url[:75],
            "model":next((l for l in lines if l in("Quick","Smart","Fast","Balanced")),"?")},ensure_ascii=False))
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

def _wait_idle(pg, before_len, timeout=240):
    """等生成结束：文字稳定 N 轮 + 无 Stop 按钮 + 尾部不再是 Thinking。
    思考停顿会让文字暂时不变,故要求更长稳定窗口(4轮≈6s)且不在生成态。"""
    stable=0; last=""
    dl=time.time()+timeout
    while time.time()<dl:
        time.sleep(1.5); cur=_txt(pg)
        gen=_generating(pg)
        if cur==last and not gen: stable+=1
        else: stable=0; last=cur
        if stable>=4 and len(cur)>before_len: break
    return last

def wait_done(timeout=300, start_grace=45):
    """纯看 Stop 按钮判生成完成(不读文字,最可靠,适合看板等长静默 artifact)。
    阶段A:等生成启动(出现 Stop 按钮),最多等 start_grace 秒。
    阶段B:Stop 按钮连续 5 轮(≈10s)不出现 = 完成。"""
    pw,b,pg=_page()
    try:
        dl=time.time()+timeout
        started=False
        ga=time.time()+start_grace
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
        print("TIMEOUT")
    finally:
        b.close(); pw.stop()

def send(text, wait=True):
    pw,b,pg=_page()
    try:
        box=_inp(pg); box.click(); box.press("Meta+A"); box.press("Backspace")
        box.type(text,delay=8); time.sleep(0.3)
        before=len(_txt(pg)); box.press("Enter")
        if not wait: print("✓ 已发送(不等回复)"); return
        last=_wait_idle(pg, before)
        nl=[l for l in last.split("\n") if l.strip()]
        print("=== 对话尾部 ==="); print("\n".join(nl[-14:]))
    finally: b.close();pw.stop()

def type_only(text):
    pw,b,pg=_page()
    try:
        box=_inp(pg); box.click(); box.press("Meta+A"); box.press("Backspace"); box.type(text,delay=10)
        print(f"✓ 已输入(未发送): {text[:60]}")
    finally: b.close();pw.stop()

def clear_input():
    pw,b,pg=_page()
    try: box=_inp(pg);box.click();box.press("Meta+A");box.press("Backspace");print("✓ 已清空")
    finally: b.close();pw.stop()

def read(full=False):
    pw,b,pg=_page()
    try:
        lines=[l for l in _txt(pg).split("\n") if l.strip()]
        print("\n".join(lines if full else lines[-40:]))
    finally: b.close();pw.stop()

def stop():
    pw,b,pg=_page()
    try:
        for name in ("Stop","停止"):
            if pg.get_by_role("button",name=name).count()>0: pg.get_by_role("button",name=name).first.click();print("✓ 已停止");return
        print("(未发现进行中的生成)")
    finally: b.close();pw.stop()

def new_chat():
    pw,b,pg=_page()
    try: _nav(pg, "New chat"); print("✓ 新对话")
    finally: b.close();pw.stop()

def regenerate():
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="New conversation").or_(pg.get_by_text("Retry",exact=False)).first.click()
        print("✓ 已触发重新生成")
    finally: b.close();pw.stop()

def list_chats():
    pw,b,pg=_page()
    try:
        items=pg.evaluate("""()=>Array.from(document.querySelectorAll('[role=option]')).map(e=>(e.getAttribute('aria-label')||e.innerText||'').trim()).filter(Boolean)""")
        print("\n".join(dict.fromkeys(items)) if items else "(无历史对话)")
    finally: b.close();pw.stop()

def open_chat(kw):
    pw,b,pg=_page()
    try: pg.get_by_role("option",name=kw).first.or_(pg.get_by_text(kw,exact=False).first).click();time.sleep(0.8);print(f"✓ 打开『{kw}』")
    finally: b.close();pw.stop()

def delete_chat(kw, yes=False):
    if not yes: print("⚠ 删除对话不可逆，需加 --yes 确认",file=sys.stderr); sys.exit(1)
    pw,b,pg=_page()
    try:
        row=pg.get_by_role("option",name=kw).first; row.hover()
        pg.get_by_role("button",name="Delete").first.click(); time.sleep(0.4)
        # 确认弹窗
        for c in ("Delete","确认","Confirm"):
            if pg.get_by_role("button",name=c).count()>0: pg.get_by_role("button",name=c).last.click();break
        print(f"✓ 已删除『{kw}』")
    finally: b.close();pw.stop()

def search_chats(q):
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="Search chats").first.click(); time.sleep(0.5)
        pg.keyboard.type(q,delay=15); time.sleep(1)
        print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def export():
    pw,b,pg=_page()
    try: pg.get_by_role("button",name="Export conversation").first.click();time.sleep(0.5);print("✓ 已触发导出")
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
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="Quick",exact=True).first.click(); time.sleep(0.5)
        pg.get_by_text(name,exact=False).first.click(); print(f"✓ 模式 → {name}")
    finally: b.close();pw.stop()

def attach(path):
    path=os.path.abspath(os.path.expanduser(path))
    pw,b,pg=_page()
    try:
        with pg.expect_file_chooser(timeout=8000) as fc:
            pg.get_by_role("button",name="Add context").first.click(); time.sleep(0.3)
            pg.get_by_text("Upload files",exact=False).first.click()
        fc.value.set_files(path); time.sleep(0.5); print(f"✓ 已上传 {path}")
    finally: b.close();pw.stop()

def add_context_item(item):
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="Add context").first.click(); time.sleep(0.4)
        pg.get_by_text(item,exact=False).first.click(); print(f"✓ Add context → {item}")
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
        _nav(pg, "Feed")
        if ask:
            pg.get_by_role("button",name="Ask Quick about your feed").first.click(); time.sleep(0.5)
            box=_inp(pg); box.click(); box.type(ask,delay=8); box.press("Enter")
            print(_wait_idle(pg,len(_txt(pg)))[-800:])
        else:
            print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def feed_done(kw):
    pw,b,pg=_page()
    try:
        _nav(pg, "Feed")
        # 找到含 kw 的条目附近的 Mark as done
        pg.get_by_role("button",name="Mark as done").first.click(); print("✓ 标记完成(第一条)")
    finally: b.close();pw.stop()

def agents(search=None):
    pw,b,pg=_page()
    try:
        if search:
            # 新版 agent 搜索在输入框左侧的 agent 选择器(按钮名是当前 agent,默认「Quick」)里
            _nav(pg, "Chat"); _click(_btn(pg, "Quick"), "agent picker"); time.sleep(0.8)
            pg.get_by_placeholder("Search agents", exact=False).first.fill(search); time.sleep(1.2)
            print(pg.get_by_role("dialog").filter(has=pg.get_by_placeholder("Search agents", exact=False)).first.inner_text()[:1500])
        else:
            _nav(pg, "Agents & skills"); print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def run_agent(name):
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="New chat").first.click(); time.sleep(0.5)
        box=_inp(pg); box.click(); box.type("@"+name,delay=25); time.sleep(1)
        pg.keyboard.press("Enter")  # 选中第一个匹配
        print(f"✓ 已 @{name}（可继续 send 指令）")
    finally: b.close();pw.stop()

def mission(flt=None):
    pw,b,pg=_page()
    try:
        if flt == "Schedules":
            print("(Schedules 已移到左栏 Routines ⇒ 改跑 `routines`)", file=sys.stderr); _routines(pg, None); return
        # 按钮是开关:面板已开着再点就关了 ⇒ 先看面板在不在(面板里一定有「Needs input」)
        if not pg.evaluate(_JS_MISSION_OPEN):
            _click(_btn(pg, "Mission control"), "Mission control"); time.sleep(1.2)
        if flt and not _click_text(pg, flt, scope="Mission control"):
            print(f"✗ Mission control 里没有筛选项『{flt}』(新版只有 {' / '.join(MISSION_FILTERS)})", file=sys.stderr); sys.exit(1)
        time.sleep(0.8)
        print((pg.evaluate(_JS_MISSION_TEXT) or _txt(pg))[:1800])
    finally: b.close();pw.stop()

def connectors(search=None):
    pw,b,pg=_page()
    try:
        _click_setting(pg, "Capabilities")
        if search: pg.get_by_placeholder("Search connectors",exact=False).first.fill(search); time.sleep(1)
        print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def artifacts():
    pw,b,pg=_page()
    try:
        _nav(pg, "My stuff"); print(_txt(pg)[:1500])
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
    try: print("✓ 已复制最后一条回复" if _act_in(pg,".message.assistant","Copy") else "✗ 未找到")
    finally: b.close();pw.stop()

def msg_react():
    pw,b,pg=_page()
    try: print("✓ 已打开表情反应" if _act_in(pg,".message.assistant","Add reaction") else "✗ 未找到"); time.sleep(0.4)
    finally: b.close();pw.stop()

def msg_reply():
    pw,b,pg=_page()
    try: print("✓ 已在线程回复最后一条" if _act_in(pg,".message.assistant","Reply in thread") else "✗ 未找到"); time.sleep(0.4)
    finally: b.close();pw.stop()

def msg_edit():
    """编辑用户自己最后一条消息(进入可编辑态)。"""
    pw,b,pg=_page()
    try:
        ok=_act_in(pg,".message.user","Edit message"); time.sleep(0.5)
        print("✓ 已进入编辑态" if ok else "✗ 未找到 Edit message")
    finally: b.close();pw.stop()

def msg_more():
    """assistant 消息的 Agent actions 菜单(重生成/分享等)。"""
    pw,b,pg=_page()
    try:
        _act_in(pg,".message.assistant","Agent actions"); time.sleep(0.6)
        items=pg.evaluate("""()=>[...document.querySelectorAll('[role=menuitem]')].map(e=>(e.innerText||'').trim()).filter(Boolean)""")
        print("Agent actions 菜单:", items if items else "(无弹出，可能需重试)")
    finally: b.close();pw.stop()

# ───────── 顶栏：任务列表 / 会话标签 ─────────
def task_list():
    pw,b,pg=_page()
    try: pg.get_by_role("button",name="Task list").first.click(); time.sleep(0.8); print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def session_tabs():
    pw,b,pg=_page()
    try:
        pg.get_by_role("button",name="Session tabs").first.click(); time.sleep(0.6)
        print(_txt(pg)[:1200])
    finally: b.close();pw.stop()

# ───────── My computer：本地文件夹 ─────────
def list_folders():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My computer")
        print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def add_folder_dialog():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My computer")
        pg.get_by_role("button",name="Add Folder").first.click(); time.sleep(0.8)
        print("✓ 已触发 Add Folder（系统文件夹选择器已弹出，需手动选或用 folder-pick）")
    finally: b.close();pw.stop()

def remove_folder():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My computer")
        pg.get_by_role("button",name="Remove folder").first.click(); time.sleep(0.5); print("✓ 已移除第一个文件夹")
    finally: b.close();pw.stop()

# ───────── Capabilities：连接器 ─────────
def refresh_connections():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"Capabilities")
        pg.get_by_role("button",name="Refresh connections").first.click(); time.sleep(1); print("✓ 已刷新连接")
    finally: b.close();pw.stop()

# ───────── My context：知识图谱 / 记忆 ─────────
def context_graph(search=None):
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My context")
        if search:
            pg.get_by_placeholder("Search entities",exact=False).first.fill(search); time.sleep(1)
        print(_txt(pg)[:1500])
    finally: b.close();pw.stop()

def context_memory():
    pw,b,pg=_page()
    try:
        _click_setting(pg,"My context")
        if not _click_text(pg, "Memories"): print("✗ 没找到 Memories 标签", file=sys.stderr); sys.exit(1)
        time.sleep(1.2)
        print(_txt(pg)[:1500])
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
            for c in choices:
                r = pg.get_by_role("radio", name=choice_name_re(c)).first
                if r.count() and r.get_attribute("aria-checked") == "true": return c
            return None
        out = {}
        _open_settings_tab(pg, "appearance"); out["theme"] = checked(THEMES)
        _open_settings_tab(pg, "general"); out["browser"] = checked(BROWSERS)
        ui = checked(tuple(SEND_KEYS.values())); out["send_key"] = next((k for k, v in SEND_KEYS.items() if v == ui), None)
        _open_settings_tab(pg, "chat")
        out["response_pref_chars"] = len(pg.get_by_role("textbox", name="Instructions", exact=True).first.input_value())
        _nav(pg, "Chat"); _close_feed_panel(pg)
        mb = _model_button(pg); out["model"] = (mb.inner_text() or "").strip() if mb.count() else None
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
    try: _wait_idle(pg,0,int(timeout)); print("✓ 生成结束/空闲")
    finally: b.close();pw.stop()

def main():
    if len(sys.argv)<2: print(__doc__); return
    c=sys.argv[1]; a=sys.argv[2:]
    def opt(flag): return flag in a
    def val(flag,d=None):
        return a[a.index(flag)+1] if flag in a and a.index(flag)+1<len(a) else d
    if c=="ensure": ensure()
    elif c=="status": status()
    elif c=="screenshot": screenshot(a[0] if a and not a[0].startswith("-") else "/tmp/quick.png")
    elif c=="map": do_map(a[0] if a else "/tmp/quick_screen.json")
    elif c in ("send","ask"): send(a[0], wait=not opt("--no-wait"))
    elif c=="type": type_only(a[0])
    elif c=="clear-input": clear_input()
    elif c=="read": read(full=opt("--full"))
    elif c=="stop": stop()
    elif c=="new-chat": new_chat()
    elif c=="regenerate": regenerate()
    elif c=="list-chats": list_chats()
    elif c=="open-chat": open_chat(a[0])
    elif c=="delete-chat": delete_chat(a[0], yes=opt("--yes"))
    elif c=="search-chats": search_chats(a[0])
    elif c=="export": export()
    elif c=="set-model": set_model(a[0])
    elif c=="set-effort": set_effort(a[0])
    elif c=="set-mode": set_mode(a[0])
    elif c=="attach": attach(a[0])
    elif c=="add-folder": add_context_item("Choose a folder")
    elif c=="add-space": add_context_item("Spaces")
    elif c=="web-search-toggle": add_context_item("Web search")
    elif c=="nav": nav(a[0])
    elif c=="settings": settings(a[0])
    elif c=="click": click(a[0])
    elif c=="click-role": click_role(a[0])
    elif c=="feed": feed(ask=val("--ask"))
    elif c=="feed-done": feed_done(a[0])
    elif c=="agents": agents(search=val("--search"))
    elif c=="run-agent": run_agent(a[0])
    elif c=="mission": mission(flt=val("--filter"))
    elif c=="connectors": connectors(search=val("--search"))
    elif c=="artifacts": artifacts()
    # 消息操作
    elif c=="msg-copy": msg_copy()
    elif c=="msg-reply": msg_reply()
    elif c=="msg-edit": msg_edit()
    elif c=="msg-react": msg_react()
    elif c=="msg-more": msg_more()
    # 顶栏
    elif c=="task-list": task_list()
    elif c=="session-tabs": session_tabs()
    # My computer 本地文件夹
    elif c=="list-folders": list_folders()
    elif c=="add-folder-dialog": add_folder_dialog()
    elif c=="remove-folder": remove_folder()
    # Capabilities
    elif c=="refresh-connections": refresh_connections()
    # My context
    elif c=="context-graph": context_graph(search=val("--search"))
    elif c=="context-memory": context_memory()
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
    elif c=="eval": do_eval(a[0])
    elif c=="wait-idle": wait_idle(a[0] if a else 180)
    elif c=="wait-done": wait_done(int(a[0]) if a else 300)
    else: print(f"未知命令: {c}\n{__doc__}",file=sys.stderr); sys.exit(1)

if __name__=="__main__": main()
