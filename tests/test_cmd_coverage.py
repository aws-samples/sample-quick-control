"""覆盖度登记表的判据 + 2026-12-17 逐条复核时新写的纯函数。不碰真机、不需要 git。"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import cmd_coverage as cov  # noqa: E402
import quick_ctl as q  # noqa: E402


def test_spec_help_and_ledger_agree():
    """两个 CLI 的命令清单(AST 现算)= 登记表;每条都在帮助文字里;登记表记录合法。"""
    assert cov.problems(cov.load()) == []


def test_command_lists_are_not_empty():
    # 读不出命令 = 上一条空转假绿
    assert len(cov.cli_commands(cov.CLIS["desktop"])) > 50 and len(cov.cli_commands(cov.CLIS["web"])) > 30


def test_unregistered_command_is_reported(monkeypatch):
    spec = {k: dict(v) for k, v in cov.SPEC.items()}
    del spec["desktop"]["status"]
    monkeypatch.setattr(cov, "SPEC", spec)
    assert "desktop:status 在 CLI 里但未登记(SPEC)" in cov.problems({})


def test_manual_tier_must_say_why(monkeypatch):
    spec = {k: dict(v) for k, v in cov.SPEC.items()}
    spec["desktop"]["feed-done"] = cov.Spec("manual")
    monkeypatch.setattr(cov, "SPEC", spec)
    assert any("没写为什么" in p for p in cov.problems({}))


def test_ledger_rejects_unknown_command_and_bad_result():
    bad = cov.problems({"desktop:nope": {"date": "2026-12-17", "result": "pass"},
                        "desktop:status": {"date": "2026-12-17", "result": "ok"}})
    assert "登记表里有未知命令 desktop:nope" in bad and any("结果 'ok' 不合法" in p for p in bad)


def test_strict_flags_never_failed_and_old_version():
    data = {"desktop:status": {"date": "2026-12-17", "app": "1.0", "result": "pass"},
            "desktop:read": {"date": "2026-12-17", "app": "2.0", "result": "fail"}}
    st = cov.stale(data, "2.0")
    assert "desktop:status 在 1.0 上验的,当前是 2.0" in st
    assert any(s.startswith("desktop:read 上次验证失败") for s in st)
    assert "desktop:list-chats 从未验证" in st
    assert not any(s.startswith("desktop:run-routine") for s in st)      # 人工档没记账不算过期


def test_ledger_stores_no_command_output():
    """登记表只能有这几个键 —— 命令输出里有客户名与同事名,绝不进库。"""
    allowed = {"date", "app", "result", "how", "note"}
    for key, rec in cov.load().items():
        assert set(rec) <= allowed, key
        assert len(rec.get("note", "")) <= 160, key


def test_report_is_in_sync_with_ledger():
    with open(cov.REPORT, encoding="utf-8") as fh:
        assert fh.read() == cov.render_report(cov.load())


# ───────── quick_ctl 新纯函数 ─────────
def test_match_title_exact_then_unique_substring():
    titles = ["QCPROBE-1217 response", "2026 SA Goal Status Query", "QCPROBE-0001 other"]
    assert q.match_title("2026 SA Goal Status Query", titles) == ("2026 SA Goal Status Query", ["2026 SA Goal Status Query"])
    assert q.match_title("goal", titles)[0] == "2026 SA Goal Status Query"
    hit, cands = q.match_title("QCPROBE", titles)
    assert hit is None and len(cands) == 2                     # 有歧义 ⇒ 不选
    assert q.match_title("nothing", titles) == (None, [])


def test_pane_rows_and_connector_status():
    pane = "All data and apps\nAGENT WORKSPACE\nSpaces\nLocal Folders\nDownloads\nSKILLS\n(60)\nCONNECTIONS\n(31)\n" \
           "AWS Slack V2\nAmazon Teams\nSign in\nCODING AGENTS\n(0)"
    assert q.pane_rows(pane, "Local Folders", ("SKILLS",)) == ["Downloads"]
    rows = q.pane_rows(pane, "CONNECTIONS", ("CODING AGENTS",))
    assert rows == ["AWS Slack V2", "Amazon Teams", "Sign in"]
    assert q.connector_rows(rows) == ["connected  AWS Slack V2", "需 Sign in  Amazon Teams"]


def test_agent_label_name():
    assert q.agent_label_name("Quick, default") == "Quick"
    assert q.agent_label_name("2026 CMHK SA Goal Check Assistant") == "2026 CMHK SA Goal Check Assistant"


def test_pane_never_click_lists_the_destructive_button():
    assert "Delete knowledge graph" in q.PANE_NEVER_CLICK


# ───────── chrome_as ─────────
def test_first_click_rejects_a_bare_string():
    """字符串会被逐字迭代,单个汉字就能点中「创建」(2026-12-17 真机踩过)。"""
    import chrome_as as c
    with pytest.raises(TypeError):
        c._first_click(None, "由我创建")
    with pytest.raises(TypeError):
        c._first_click(None, ["创"])
    for m in (c._FILTER_MAP, c._PAGE_MAP, c._SHELL_MAP, c._VIEW_MAP):
        assert all(isinstance(v, list) and all(len(x) > 1 for x in v) for v in m.values())


def test_app_delete_target_needs_the_whole_name():
    """确认框点名的 App 必须整名相等:「QC Sandbox」不能认成「QC Sandbox 2」(真机原文)。"""
    import chrome_as as c
    txt = "删除应用程序\n将对所有人永久删除“QC Sandbox 2”且无法撤消。\n取消\n删除"
    assert c.app_delete_target(txt) == "QC Sandbox 2"
    assert c.app_delete_target(txt) != "QC Sandbox"
    assert c.app_delete_target("应用程序\nQC Sandbox\nQC Sandbox 2") is None   # 没弹确认框
    assert c.app_delete_target("") is None


def test_say_exits_nonzero_unless_clicked(capsys):
    import chrome_as as c
    c._say("x", "CLICKED:ok")
    with pytest.raises(SystemExit) as e:
        c._say("x", "NOTFOUND:y")
    assert e.value.code == 1


def test_save_merges_instead_of_overwriting(tmp_path, monkeypatch):
    """两个进程同时跑(桌面 + 网页)时,后写的不能抹掉先写的记录。"""
    led = tmp_path / "coverage.json"
    led.write_text('{"web:tabs": {"date": "2026-12-17", "app": "web", "result": "pass"}}')
    monkeypatch.setattr(cov, "LEDGER", str(led))
    monkeypatch.setattr(cov, "_TOUCHED", set())
    data = {}                                   # 本进程启动时读到的旧版本(没有 web:tabs)
    cov.record(data, "desktop:status", "pass", "auto:read")
    cov.save(data)
    got = cov.load()
    assert set(got) == {"web:tabs", "desktop:status"}
