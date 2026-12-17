"""内容流水线(HTML 门户 → Space → App)的纯函数判据。

这些函数决定「灌没灌进去」「传没传上去」「该不该自动点」—— 每一条都对应一次真机踩坑。
无需浏览器;判据的变异验证见 CHANGELOG(还原缺陷后对应用例必须变红)。
"""
import os
import sys

import pytest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, SCRIPTS)

import app_editor as ed  # noqa: E402
import app_feed_parts as parts  # noqa: E402
import app_feed_svgs  # noqa: E402
import app_fill  # noqa: E402
import space_upload  # noqa: E402


# ---------- 版本号判据:只认单个按钮的完整文字 ----------

def test_version_reads_toolbar_button():
    assert ed.parse_version(["发布", "版本 12", "共享"]) == 12

def test_version_ignores_content_date_string():
    """2026-08-18 血案:灌进去的内容里有「版本 2026-08-18_01」,body 正则读出 2026。"""
    assert ed.parse_version(["版本 2026-08-18_01", "【逐字写入】版本 2026-09-06_01"]) is None

def test_version_none_when_toolbar_missing():
    """工具栏异常态:三按钮同时消失 → 必须是 None(触发自愈),不能是 0。"""
    assert ed.parse_version(["打开聊天", "预览"]) is None
    assert ed.parse_version([]) is None

def test_version_tolerates_no_space_and_padding():
    assert ed.parse_version(["  版本3  "]) == 3


def test_version_reads_published_status_suffix():
    # 真机 2026-12-15:发布后按钮是「版本 4 (已发布)」—— 旧正则读不出,每个已发布 App 的追加都判不了落地
    assert ed.parse_version(["版本 4 (已发布)"]) == 4
    assert ed.parse_version(["版本 7（草稿）"]) == 7
    # 括号状态之外仍整串锚定:内容里的日期 / 长句不能被读成版本号
    assert ed.parse_version(["版本 2026-08-18 (已发布)", "版本 4 (已发布) 之后又改了"]) is None


# ---------- 自动确认:精确匹配,拒绝项永不命中 ----------

@pytest.mark.parametrize("label", ["确认", "继续", "Allow once", "Allow", "允许", "同意", "allow"])
def test_confirm_accepts(label):
    assert ed.is_confirm_label(label)

@pytest.mark.parametrize("label", [
    "Deny", "拒绝", "全部拒绝", "不，我不想使用此应用程序", "Allow all and deny", "确认删除", "继续编辑", ""])
def test_confirm_rejects(label):
    """2026-08-16:子串匹配 /allow|deny/i 把 Deny 也点了,拒掉了 agent 创建。"""
    assert not ed.is_confirm_label(label)


# ---------- /view/ 结构判据 ----------

def test_duplicate_ids_detects_replace_degrading_to_append():
    secs = [{"id": "a"}, {"id": "b"}, {"id": "a"}, {"id": "-"}, {"id": "-"}]
    assert ed.duplicate_ids(secs) == ["a"]

def test_stub_ids_threshold():
    secs = [{"id": "x", "chars": 69}, {"id": "y", "chars": 6969}, {"id": "z", "chars": 600}]
    assert ed.stub_ids(secs, 600) == ["x"]


# ---------- Space 上传:文件名是否已在列表 ----------

def test_present_exact():
    assert space_upload._present({"a.html", "b.md"}, "a.html")

def test_present_ellipsis_truncated_name():
    assert space_upload._present({"Acme_Client360…2026.html"}, "Acme_Client360_Portal_v3_2026.html")

def test_present_no_cross_line_false_positive():
    """2026-09-06 假阳性:前缀命中旧文件、后缀命中页面别处 → 不存在也报存在。"""
    listing = "Acme_360Portal.html\n上传于 2026.html"
    assert not space_upload._present(listing, "Acme_360Portal_v2.html")

def test_present_accepts_page_text_and_set():
    """2026-09-06:_listed 返回 set 而调用方当 str → AttributeError。两种输入都要接受。"""
    assert space_upload._present("x\na.html\ny", "a.html")
    assert space_upload._present(["a.html"], "a.html")


# ---------- 切分:按 h3 边界,内容不丢、不切断表格 ----------

def _section(n_sub: int, sub_len: int) -> str:
    body = "".join(f"<h3>小节{i}</h3><table><tr><td>{'字' * sub_len}</td></tr></table>" for i in range(n_sub))
    return f'<section id="s1" style="x"><h2>T</h2>{body}</section>'

def test_split_noop_when_short():
    html = _section(2, 100)
    assert parts.split_at_h3(html, 24000) == [html]

def test_split_preserves_content_and_bounds():
    html = _section(6, 5000)
    out = parts.split_at_h3(html, 12000)
    assert len(out) > 1
    assert all(len(p) <= 12000 for p in out)
    assert out[0].startswith('<section id="s1"') and out[0].endswith("</section>")
    assert all("<section" not in p for p in out[1:]), "续写段不得带 section 标签"
    rebuilt = out[0][: -len("</section>")] + "".join(out[1:]) + "</section>"
    assert rebuilt == html
    for p in out:                                   # 表格不能被切断
        assert p.count("<table") == p.count("</table>")
    assert all(p.startswith("<h3") for p in out[1:])

def test_split_does_not_hard_cut_without_h3():
    html = f'<section id="s"><p>{"字" * 30000}</p></section>'
    assert parts.split_at_h3(html, 24000) == [html]

def test_split_rejects_non_section():
    with pytest.raises(ValueError):
        parts.split_at_h3("<div>x</div>")


# ---------- 指令文字:关键约束不能被改丢 ----------

def test_parts_instruction_modes_distinct():
    a = parts.instruction("s", "text", True, "append")
    r = parts.instruction("s", "text", True, "replace")
    p = parts.instruction("s", "text", True, "prepend")
    c = parts.instruction("s", "text", False, "replace")
    f = parts.instruction("s", "fig", False, "append")
    assert "末尾追加" in a and "整块替换" in r and "最前面" in p
    assert "续写" in c and "不要新建 section" in c, "续写段即使在 replace 模式也不能替换"
    assert "紧跟在该 section 已有内容之后" in f
    assert "只能有**一个**" in r

def test_parts_message_carries_body_and_rules():
    m = parts.message({"sid": "s", "kind": "text"}, "<p>BODY</p>", "V1", 1, 3, True, "append")
    assert m.endswith("<p>BODY</p>") and "严禁摘要" in m and "限定语" in m and "版本 V1" in m

def test_svg_msg_keeps_board_color_and_position_rule():
    m = app_feed_svgs.svg_msg({"sec": "sec-a", "title": "T"}, "<svg/>", 1, 2)
    assert "#111823" in m and "追加到已有 figure 之后" in m and "已存在,无需插入" in m

def test_fill_msg_modes():
    seed = app_fill.msg_for("s", "<x/>", 1, 1, "seed")
    rep = app_fill.msg_for("s", "<x/>", 1, 1, "replace")
    top = app_fill.msg_for("s", "<x/>", 1, 1, "topup")
    assert "末尾追加" in seed and "整块替换" in rep and "几乎空白" in top
    assert all(m.endswith("<x/>") and "逐字" in m for m in (seed, rep, top))


# ---------- 输入框识别:新旧两版 placeholder 都认(2026-12 Quick 大改版) ----------

@pytest.mark.parametrize("ph", ["要求应用程序进行更改", "提问或键入 @ 以提醒代理...", "提问或输入 @ 以提及智能代理..."])
def test_composer_hint_accepts_old_and_new_ui(ph):
    assert ed.is_composer_hint(ph)

@pytest.mark.parametrize("ph", ["搜索", "Ask a question", "", "搜索姓名、别名或电子邮件"])
def test_composer_hint_rejects_other_inputs(ph):
    """共享框等别的输入框不能被当成修改输入框 —— 往共享框里粘 30K 字符的板块是事故。"""
    assert not ed.is_composer_hint(ph)


# ---------- 草稿保护:输入框里别人的草稿不能被清空 ----------

def test_foreign_draft_detected():
    assert ed.foreign_draft("各种自评的吧。总之……", "<section>…</section>")

@pytest.mark.parametrize("existing", ["", "   \n ", "<p>同一条重试</p>"])
def test_foreign_draft_not_for_empty_or_own_retry(existing):
    assert not ed.foreign_draft(existing, "<p>同一条重试</p>")


# ---------- 已发布页渲染完成判据:连续两次一致才算 ----------

_V = {"chars": 222399, "sections": [{"id": "a"}] * 35}

def test_view_settled_requires_two_identical_probes():
    assert ed.view_settled(_V, dict(_V))
    assert not ed.view_settled(None, _V), "第一次探针不能直接返回(可能渲染到一半)"

def test_view_settled_rejects_still_growing():
    half = {"chars": 120000, "sections": [{"id": "a"}] * 19}
    assert not ed.view_settled(half, _V)

def test_view_settled_rejects_tiny_body():
    tiny = {"chars": 90, "sections": []}
    assert not ed.view_settled(tiny, dict(tiny)), "外层壳 bodyLen:90 稳定也不算正文"
    shell = {"chars": 34, "sections": [{"id": "-"}] * 3}          # 真机:/view 顶层文档就是这样
    assert not ed.view_settled(shell, dict(shell))


def test_view_settled_accepts_small_real_app():
    # 真机 2026-12-15 沙盒 App:4 板块 · 1,141 字。旧阈值 1500 让它永远读不出来
    small = {"chars": 1141, "sections": [{"id": "s1"}, {"id": "s2"}, {"id": "s3"}, {"id": "s4"}]}
    assert ed.view_settled(small, dict(small))


# ---------- 2026-12 新版编辑会话:选择题反问 / 会话标签认领(真机 2026-12-15) ----------

Q_NEXT = {"legend": "下一步做什么?", "options": ["修改 s1 的内容", "新增一个 section", "发布这个版本"], "answered": False}
Q_EDIT = {"legend": "想对 QC Sandbox 做什么修改?", "options": ["修改现有文本", "新增区块"], "answered": False}


def test_pending_decision_only_counts_questions_after_send():
    # 会话历史里那道旧题(App 建好后给的「下一步做什么?」)不能让新消息被判成「在等回答」
    assert ed.pending_decision([Q_NEXT], seen_before=1) is None
    assert ed.pending_decision([Q_NEXT, Q_EDIT], seen_before=1) == Q_EDIT
    assert ed.pending_decision([], seen_before=0) is None


def test_pending_decision_ignores_answered_questions():
    answered = dict(Q_EDIT, answered=True)
    assert ed.pending_decision([answered], seen_before=0) is None
    assert ed.pending_decision([answered, Q_EDIT], seen_before=0) == Q_EDIT


def test_editor_tab_matching_old_url_and_new_chat_session():
    app = "11111111-2222-4333-8444-555555555555"
    assert ed.is_editor_url(f"{ed.APPS_BASE}/{app}/edit", app)
    assert not ed.is_editor_url(f"{ed.APPS_BASE}/{app}/view", app)
    assert not ed.is_editor_url(f"{ed.APPS_BASE}/other-id/edit", app)      # 别的 App 的编辑页
    assert not ed.is_editor_url(f"{ed.APPS_BASE}/{app}/edit", "")          # 空 id 不得匹配一切
    # 点「编辑」后同一标签跳到聊天会话,URL 里没有 app_id —— 只能当候选,由 DOM 认领
    assert ed.is_chat_session_url("https://x/sn/account/a/start/chat?conversationId=66f3e123")
    assert not ed.is_chat_session_url("https://x/sn/account/a/start/chat")   # 新对话首页不是会话
