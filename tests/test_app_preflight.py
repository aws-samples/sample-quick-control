"""灌 App 之前的体检:板块对应、重复、续跑、id 改写、注释。样例全是假的。"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import app_diff as d  # noqa: E402
import app_editor as ed  # noqa: E402
import app_preflight as pf  # noqa: E402


def sec(sid, *lines):
    return f'<section id="{sid}">' + "".join(f"<p>{x}</p>" for x in lines) + "</section>"


LOCAL = d.parse(sec("exec-summary", "甲", "乙", "丙") + sec("profile", "丁", "戊"))


def test_renamed_section_is_found_by_content():
    p = pf.plan(LOCAL, d.parse(sec("judgment", "甲", "乙", "丙")), "replace")
    assert (p.ids, p.new, p.stop) == ({"exec-summary": "judgment"}, ["profile"], [])


def test_add_refuses_what_is_already_in_the_draft():
    p = pf.plan(LOCAL, d.parse(sec("judgment", "甲", "乙", "丙")), "add")
    assert len(p.stop) == 1 and "judgment" in p.stop[0]


def test_resuming_does_not_count_finished_sections_as_duplicates():
    p = pf.plan(LOCAL, d.parse(sec("judgment", "甲", "乙")), "add", frozenset({"exec-summary"}))
    assert (p.stop, p.ids) == ([], {"exec-summary": "judgment"})


def test_existing_duplicates_stop_everything():
    assert pf.plan(LOCAL, d.parse(sec("x", "一") + sec("x", "一")), "replace").stop
    twice = pf.plan(LOCAL, d.parse(sec("exec-summary", "甲", "乙", "丙") + sec("copy", "甲", "乙", "丙")), "replace")
    assert twice.stop and "copy" in twice.stop[0]


def test_lookalike_sections_pick_the_closest_one():
    """真机 2026-12-25:沙盒里四张表只差标题和一格,最像的那张才是它。"""
    draft = d.parse(sec("s2", "甲", "乙", "丙") + sec("s3", "甲", "乙", "别的"))
    assert pf.plan(LOCAL[:1], draft, "replace").ids == {"exec-summary": "s2"}


def test_a_section_matched_by_id_is_not_given_to_another():
    draft = d.parse(sec("profile", "甲", "乙", "丙", "丁", "戊"))
    p = pf.plan(LOCAL, draft, "replace")
    assert (p.ids, p.new) == ({"profile": "profile"}, ["exec-summary"])


def test_empty_app_takes_everything_as_new():
    p = pf.plan(LOCAL, [], "add")
    assert (p.new, p.stop) == (["exec-summary", "profile"], [])


def test_body_carries_the_same_id_as_the_instruction():
    assert pf.rename_section('\n<section class="c" id="a"><p id="a">x</p></section>', "b") == '\n<section class="c" id="b"><p id="a">x</p></section>'
    assert pf.rename_section("<h3>续写</h3><section id='in'></section>", "b") == "<h3>续写</h3><section id='in'></section>"


def test_comments_never_reach_the_app():
    assert ed.strip_comments("<svg><!-- a\n b --><text>1</text><!--c--></svg>") == "<svg><text>1</text></svg>"


def test_toolbar_tells_whether_the_draft_is_published():
    assert ed.is_published_label(["发布", "版本 4 (已发布)"])
    assert not ed.is_published_label(["已发布", "版本 5", "共享"])


def test_parts_are_joined_back_into_whole_sections(tmp_path):
    for n, t in {"a1": '<section id="a"><p>一</p></section>', "a2": "<p>二</p>", "f": "<figure><svg><text>图</text></svg></figure>"}.items():
        (tmp_path / n).write_text(t, encoding="utf-8")
    parts = [{"sid": "a", "file": f, "kind": k} for f, k in (("a1", "text"), ("a2", "text"), ("f", "fig"))]
    (tmp_path / "_ORDER.json").write_text(json.dumps({"version": "1", "parts": parts}), encoding="utf-8")
    [s] = d.load_source(tmp_path)
    assert ([x.text for x in s.items], s.svgs) == (["一", "二", "图"], 1)


class Frame:
    def __init__(self, url, parent=None):
        self.url, self.parent_frame = url, parent


def test_draft_is_read_from_the_preview_not_from_the_chat_page():
    top = Frame("https://q.test/start/chat?app=APPID")
    embed = Frame("https://q.test/embed/APPID/view", top)
    assert ed.in_app_frame(Frame("", embed), "APPID") and ed.in_app_frame(embed, "APPID")
    assert not ed.in_app_frame(top, "APPID") and not ed.in_app_frame(Frame("", top), "APPID")
