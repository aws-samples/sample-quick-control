"""页面里跑的那些 JS,放进真浏览器对着固定 HTML 测。

为什么单独一套:单测只能测 Python 部分,选择器和取文字的 JS 以前只有真机能验。这里的 HTML 是按真机结构手写的最小样本,
名字全是假的。要 Chromium:本机用装好的 Chrome,CI 里 `playwright install chromium`。

  uv run --with pytest --with playwright python -m pytest tests_browser -q
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("tools", "scripts"):
    sys.path.insert(0, os.path.join(ROOT, d))

import app_diff  # noqa: E402
import app_editor as ed  # noqa: E402
import area_engine as ae  # noqa: E402
import chat_dom as cd  # noqa: E402
import chrome_as as c  # noqa: E402
import quick_chat as qc  # noqa: E402
import quick_ctl as q  # noqa: E402
import ui_inventory as ui  # noqa: E402
import web_bi as wb  # noqa: E402


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        channel = None if os.environ.get("CI") else "chrome"
        b = pw.chromium.launch(channel=channel, headless=True)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    p = browser.new_page()
    yield p
    p.close()


def show(page, body: str):
    page.set_content(f"<main>{body}</main>")
    return page


TABLE = """<table><thead><tr><th>Name</th></tr></thead><tbody>
 <tr><td><a href="https://x.test/d/1">季度报表</a></td><td><button aria-label="季度报表 的操作" aria-haspopup="menu">…</button></td></tr>
 <tr><td><a href="https://x.test/d/2">Alpha</a></td><td><button role="switch" aria-checked="true" aria-label="Toggle Alpha">.</button></td></tr>
 <tr><td colspan="2">No results found</td></tr></tbody></table>"""


def test_rows_from_a_table(page):
    rs = ae.rows(show(page, TABLE))
    assert [(r["name"], r["hasMenu"], r["sw"]) for r in rs] == [("季度报表", True, None), ("Alpha", False, True)]
    assert page.evaluate(wb.JS_HREF, 0) == "https://x.test/d/1"


def test_rows_from_a_data_grid_with_unlabelled_menu(page):
    # 数据区:MUI 表格,行菜单按钮没有文字也没有 aria-label,只有 data-automation-id
    rs = ae.rows(show(page, """<div role="grid"><div role="row"><div role="columnheader">名称</div></div>
      <div role="row"><div role="cell"><a href="/d">demo.sales</a></div><div role="cell"><button data-automation-id="context_menu_dataset">.</button></div></div></div>"""))
    assert [(r["name"], r["hasMenu"]) for r in rs] == [("demo.sales", True)]


def test_empty_loading_and_failed_look_different(page):
    show(page, "<p>没有找到匹配的数据集</p>")
    assert page.evaluate(ae.JS_SAYS_EMPTY) and page.evaluate(ae.JS_FAILED) is None
    show(page, "<div><span>无法加载技能</span><button>重试</button></div>")
    assert "无法加载" in page.evaluate(ae.JS_FAILED)
    show(page, "<h1>数据集</h1>")
    assert not page.evaluate(ae.JS_SAYS_EMPTY)                    # 标题出来了、行还没来:不能快判为空


CHAT = """<div class="message user" data-message-id="m1"><div class="message-content">17*23?</div></div>
 <div class="message assistant" data-message-id="m2"><button>Quick</button><div class="message-content">391</div></div>"""
THREAD = """<div class="_dockContent_1"><div class="message user"><div class="message-content">6*7?</div></div>
 <div class="message assistant"><div class="message-content">42</div></div><textarea placeholder="Reply in thread..."></textarea></div>"""


def test_messages_skip_the_open_thread_panel(page):
    show(page, CHAT + THREAD)
    got = page.evaluate(cd.JS_MSGS)
    assert [m["text"] for m in got] == ["17*23?", "391"]
    assert cd.reply_to("17*23?", got) == "391"
    assert [m["text"] for m in page.evaluate(qc.JS_THREAD)] == ["6*7?", "42"]


def test_streaming_reply_is_marked_live(page):
    show(page, '<div class="message assistant streaming"><div class="message-content">写到一</div></div>')
    assert page.evaluate(cd.JS_MSGS)[0]["live"]


def test_export_capture_never_navigates_or_downloads(page):
    show(page, "<p>x</p>")
    page.evaluate(cd.JS_CATCH)
    seen = []
    page.on("download", lambda d: seen.append(d))
    text = page.evaluate("""async () => { const u = URL.createObjectURL(new Blob(['# 标题'], {type: 'text/markdown'}));
      const a = document.createElement('a'); a.href = u; a.download = 'x.md'; document.body.append(a); a.click(); return await window.__qcx.text() }""")
    page.wait_for_timeout(300)
    assert text == "# 标题" and not seen and page.locator("p").count() == 1
    page.evaluate("() => window.__qcr()")
    assert page.evaluate("() => URL.createObjectURL(new Blob(['a'])).startsWith('blob:')")          # 用完还原


def test_desktop_export_never_reaches_the_native_save_dialog(page):
    """真机 2026-12-25:桌面端把地址交给主进程,主进程弹「Save file」等人点。内容要拿到,而那一步不能发生。"""
    show(page, """<div role="alert">以前就有的<button aria-label="close" onclick="this.parentElement.remove()">x</button></div><script>
      window.saved = 0; window.quickwork = Object.freeze({ downloadFile: async () => { window.saved++; return { ok: true } } });
      window.exportIt = async () => { try { const u = URL.createObjectURL(new Blob(['# 标题'], {type: 'text/markdown'})); await quickwork.downloadFile({ url: u, saveAs: true }) }
        catch (e) { const d = document.createElement('div'); d.setAttribute('role', 'alert'); d.id = 'new'; d.innerHTML = 'failed<button aria-label="close" onclick="this.parentElement.remove()">x</button>'; document.body.append(d) } }</script>""")
    page.evaluate(cd.JS_CATCH)
    assert page.evaluate("async () => { await exportIt(); return await window.__qcx.text() }") == "# 标题"
    assert page.evaluate("window.saved") == 0
    assert page.evaluate(cd.JS_CLOSE_NEW_ALERT) == 1 and page.locator("[role=alert]").count() == 1      # 只关新冒出来的那条


def test_approvals_list_only_what_waits_for_a_person(page):
    show(page, """<div role="dialog">Mission control
      <section><p>Allow tool X?</p><button>Deny</button><button aria-label="Open in chat: 对话甲">o</button></section>
      <section><p>Done</p><button aria-label="Open in chat: 对话乙">o</button></section></div>""")
    assert qc.approval_lines(page.evaluate(qc.JS_APPROVALS)) == ["对话甲\tAllow tool X?"]


MISSION = """<button data-automation-id="nav-mission-control-popover" aria-expanded="false" onclick="flip()">m</button><div id="h"></div><script>
  let on = %s;   // Quick 记住的筛选
  const btn = document.querySelector('button'), h = document.getElementById('h');
  const row = (t, b) => `<section><p>${t}</p>${b}<button aria-label="Open in chat: ${t}">o</button></section>`;
  function draw() { h.innerHTML = btn.ariaExpanded !== 'true' ? '' : `<div role="dialog"><button data-testid="mc-popover-header">Mission control</button>
    <button aria-pressed="${!on}" onclick="on=false;draw()">All</button><button aria-pressed="${on}" onclick="on=!on;draw()">Needs input 1</button>
    ${row('waiting', '<button>Deny</button>')}${on ? '' : row('finished', '')}</div>`; }
  function flip() { btn.ariaExpanded = String(btn.ariaExpanded !== 'true'); draw(); }
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && btn.ariaExpanded === 'true') flip(); });
</script>"""


@pytest.mark.parametrize("already_open", [False, True])
@pytest.mark.parametrize("remembered", ["false", "true"])
def test_mission_reads_the_asked_filter_whatever_state_it_was_left_in(page, capsys, already_open, remembered):
    """按钮和筛选项都是开关:已开着 / 已选中时再点会关掉 / 变回 All。"""
    page.set_content(MISSION % remembered)
    if already_open:
        page.evaluate("() => flip()")
    assert "finished" not in q.open_mission(page, "Needs input").inner_text()
    assert "finished" in q.open_mission(page, "All").inner_text()
    qc.approvals(page)
    assert capsys.readouterr().out == "waiting\twaiting\n"
    assert page.locator("[role=dialog]").count() == 0          # 用完关掉


def test_inventory_scan_hides_names_inside_rows(page):
    show(page, TABLE + '<button aria-label="刷新">r</button>')
    names = [r["name"] for r in ae.rows(page)]
    got = {ui.normalize(x.partition("|")[2], names if x.startswith("row|") else []) for x in page.evaluate(ui.JS_SCAN)}
    assert "刷新" in got and not any("季度报表" in x or "Alpha" in x for x in got)


def test_sheet_names(page):
    show(page, '<div data-automation-id="sheetTabsContainer"><div role="tab">总览</div><div role="tab">明细</div></div>')
    assert page.evaluate(wb.JS_SHEETS) == ["总览", "明细"]


def test_confirm_clicks_only_the_dialog_that_names_the_item(page):
    """确认框写的不是这个名字、或同名按钮不唯一 ⇒ 不点。"""
    page.set_content("""<button onclick="window.hit='page'">Delete</button>
      <div role="alertdialog"><p>"probe.md" will be removed</p><button>Cancel</button><button onclick="window.hit='dlg'">Delete</button></div>""")
    assert page.evaluate(ae.JS_CONFIRM, ["other.md", "Delete"]) is False
    assert page.evaluate("() => window.hit") is None
    assert page.evaluate(ae.JS_CONFIRM, ["probe.md", "Delete"]) is True
    assert page.evaluate("() => window.hit") == "dlg"


def test_view_html_takes_outermost_sections_only(page):
    page.set_content('<nav>n</nav><section id="a"><p>甲</p><section id="b"><p>乙</p></section></section><section id="c"><p>丙</p></section>')
    got = app_diff.parse(page.evaluate(ed._JS_VIEW_HTML))
    assert [(s.id, [x.text for x in s.items]) for s in got] == [("a", ["甲", "乙"]), ("c", ["丙"])]


def virtual_list(page, n: int, height: int = 200) -> None:
    """只渲染看得见的几行的侧栏,行高 20。"""
    page.set_content(f"""<div id="box" style="height:{height}px;overflow-y:auto"><div id="in" style="position:relative;height:{n * 20}px"></div></div>
      <script>const box=document.getElementById('box'),inn=document.getElementById('in');
      function draw(){{ const a=Math.floor(box.scrollTop/20), out=[];
        for(let i=a;i<Math.min({n},a+{height // 20});i++) out.push(`<div data-automation-id="chat-history-item" data-conv-id="c${{i}}" aria-setsize="{n}"
          style="position:absolute;top:${{i*20}}px;height:20px"><span class="history-item-title">T${{i}}</span></div>`);
        inn.innerHTML=out.join('') }} box.onscroll=draw; draw();</script>""")


def test_every_chat_is_read_not_only_the_visible_ones(page):
    """真机 2026-12-25:56 个对话只渲染 19 行,更早的被当成不存在。"""
    virtual_list(page, 56)
    page.evaluate("() => { document.getElementById('box').scrollTop = 300 }")
    page.wait_for_timeout(100)
    assert [r["id"] for r in cd.chats(page)] == [f"c{i}" for i in range(56)]
    assert page.evaluate("() => document.getElementById('box').scrollTop") == 300        # 看完放回原处


def test_a_far_away_chat_is_scrolled_into_the_page(page):
    virtual_list(page, 56)
    assert cd.chat_row(page, "c50").inner_text() == "T50"


def test_sidebar_marks(page):
    row = '<div data-automation-id="chat-history-item" data-conv-id="{0}"><span class="history-item-title">{0}</span>{1}</div>'
    show(page, row.format("a", '<span class="approval-dot" role="status" aria-label="Awaiting approval"></span>')
         + row.format("r", '<span role="status" aria-label="Running"></span>')
         + row.format("u", '<span class="unread-dot" role="status"></span>')
         + row.format("q", '<span data-automation-id="early-queue-row-label">Not sent</span>') + row.format("i", ""))
    assert {r["id"]: r["mark"] for r in cd.chats(page)} == {"a": "approval", "r": "running", "u": "unread", "q": "queued", "i": ""}


def test_panel_opens_the_latest_version(page):
    """真机 2026-12-25:每张卡对应一个旧版本,点到最早那张会把基准版本读低。"""
    card = '<button onclick="window.hit={0}"><span>A</span><i>App preview,在会话标签页中打开</i></button>'
    show(page, card.format(1) + card.format(2).replace("<i>", "<b><i>").replace("</i>", "</i></b>"))
    page.evaluate(ed._JS_OPEN_SESSION_PANEL)
    assert page.evaluate("() => window.hit") == 2


def test_leftover_search_is_cleared_before_listing(page):
    """真机 2026-12-25:上一条命令留下的词把例程列表过滤空,报成「没有条目」。"""
    show(page, '<input aria-label="Search routines" value="probe">' + TABLE)
    ae.clear_search(page)
    assert page.locator("input").input_value() == ""


def test_shared_with(page):
    page.set_content("""<div role="dialog"><button aria-label="Change role for team-a. Current role: 查看者">查看者</button><button>取消</button></div>""")
    assert page.evaluate(c.JS_SHARED) == [["team-a", "查看者"]]
