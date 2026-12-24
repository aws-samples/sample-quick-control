"""app_diff:逐条核对的判据。样例 HTML 全是假的,结构取自真机见过的几种失真。"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import app_diff as d  # noqa: E402

FIG = '<figure><svg><text>{0} 起点</text><text>{0} 终点</text></svg></figure>'
SRC = ('<nav>导航不算</nav><section id="a"><h2>标题</h2><p>第一段 <b>加粗</b>。</p>'
       '<table><tr><td>营收</td><td>100</td></tr><tr><td>成本<td>100</table>' + FIG.format("图一") + FIG.format("图二") + "</section>")


def run(app: str, src: str = SRC):
    rows = d.diff(d.parse(src), d.parse(app))
    t = d.totals(rows)
    return {k: t[k] for k in ("missing", "changed", "dup", "extra")}, d.is_clean(rows), rows


NONE = {"missing": 0, "changed": 0, "dup": 0, "extra": 0}


def test_html_is_split_into_items_by_block():
    got = [(x.kind, x.text) for x in d.parse(SRC)[0].items]
    assert got[:6] == [("标题", "标题"), ("正文", "第一段 加粗。"), ("单元格", "营收"), ("单元格", "100"), ("单元格", "成本"), ("单元格", "100")]
    assert got[6:] == [("图中文字", x) for x in ("图一 起点", "图一 终点", "图二 起点", "图二 终点")]


def test_identical_content_is_clean_whatever_the_whitespace():
    assert run(SRC.replace("<p>", "\n  <p>\n ").replace("<td>", "<td> "))[:2] == (NONE, True)


def test_one_lost_and_one_doubled_figure_do_not_cancel_out():
    """真机 2026-12-25:一张图没了、另一张出现两次,图数 22/22、字数 99.9%,旧判据全过。"""
    n, clean, rows = run(SRC.replace(FIG.format("图二"), FIG.format("图一")))
    assert rows[0]["svgs"] == (2, 2)
    assert (n["missing"], n["dup"], clean) == (2, 2, False)


def test_a_missing_repeat_is_still_missing():
    n, clean, _ = run(SRC.replace("<td>成本<td>100", "<td>成本<td>"))       # 100 在别处还有一个
    assert n == {**NONE, "missing": 1} and not clean


def test_changed_wording_is_shown_with_both_sides():
    _, clean, rows = run(SRC.replace("第一段 <b>加粗</b>。", "第一段 <b>加黑</b>。"))
    (a, b), = rows[0]["changed"]
    assert (a.text, b.text, clean) == ("第一段 加粗。", "第一段 加黑。", False) and not d.only_punct(a, b)


def test_punctuation_swaps_are_changes_but_named_as_such():
    src = '<section id="a"><p>说“必须(马上)恢复”才行</p></section>'
    _, clean, rows = run(src.replace("“", '"').replace("”", '"').replace("(", "（").replace(")", "）"), src)
    assert d.only_punct(*rows[0]["changed"][0]) and not clean and d.totals(rows)["punct"] == 1


def test_same_words_split_into_two_paragraphs_is_not_a_difference():
    src = '<section id="a"><p>前半句,后半句。</p></section>'
    app = '<section id="a"><p>前半句,</p><p>后半句。</p></section>'
    assert run(app, src)[:2] == (NONE, True) and run(src, app)[:2] == (NONE, True)


def test_a_doubled_paragraph_alone_is_a_difference():
    """没有缺、没有改,表数图数也没变 —— 只多出一段重复的字。"""
    n, clean, _ = run(SRC.replace("<table>", "<p>第一段 加粗。</p><table>"))
    assert n == {**NONE, "dup": 1} and not clean


def test_section_added_twice_and_renamed_section():
    n, clean, rows = run(SRC + SRC)
    assert rows[0]["copies"] == 2 and n == {**NONE, "dup": 10} and not clean
    assert run(SRC.replace('id="a"', 'id="overview"'))[:2] == (NONE, True)    # App 会自行改板块 id


def test_missing_and_unknown_sections_are_named():
    _, clean, rows = run('<section id="zzz"><p>毫不相干的内容</p></section>')
    text = d.report(rows)
    assert "App 里没有这个板块" in text and "原文没有这个板块" in text and not clean


def test_counts_mode_prints_no_content():
    _, _, rows = run(SRC.replace("营收", "利润表"))
    assert "营收" in d.report(rows) and "营收" not in d.report(rows, counts=True) and "利润表" not in d.report(rows, counts=True)


def test_source_from_sections_dir(tmp_path):
    (tmp_path / "_ORDER.txt").write_text("b\n\na\n", encoding="utf-8")
    for s in "ab":
        (tmp_path / f"{s}.html").write_text(f'<section id="{s}"><p>{s}</p></section>', encoding="utf-8")
    assert [s.id for s in d.load_source(tmp_path)] == ["b", "a"]


@pytest.mark.parametrize("argv", [[], ["id"], ["id", "/nope/x.html"], ["id", "x", "--limit", "many"], ["id", "x", "--json"]])
def test_bad_usage_is_2(argv):
    assert d.main(argv) == 2


def test_source_without_sections_is_refused(tmp_path):
    f = tmp_path / "x.html"
    f.write_text("<p>没有板块</p>", encoding="utf-8")
    assert d.main(["id", str(f)]) == 2
