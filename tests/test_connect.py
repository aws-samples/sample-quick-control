"""连接器登录(connect / auth_browser)与 2026-12-24 那轮修的判据。不碰真机、不启动 Chrome。"""
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import auth_browser as ab  # noqa: E402
import cmd_coverage as cov  # noqa: E402
import quick_ctl as q  # noqa: E402

TWO = {"profile": {"info_cache": {"Default": {}, "Profile 1": {}}, "last_used": "Profile 1"}}


def test_pick_profile_uses_last_used_and_honours_wanted():
    assert ab.pick_profile(TWO, None) == "Profile 1"
    assert ab.pick_profile(TWO, "Default") == "Default"
    assert ab.pick_profile({"profile": {"info_cache": {"Default": {}}}}, None) == "Default"


def test_pick_profile_never_silently_switches_account():
    with pytest.raises(ValueError, match="Default"):
        ab.pick_profile(TWO, "Profile 9")
    with pytest.raises(ValueError):
        ab.pick_profile({"profile": {"info_cache": {"Default": {}, "Profile 1": {}}}}, None)
    with pytest.raises(ValueError):
        ab.pick_profile({}, None)


@pytest.mark.parametrize("bad", ["http://example.com/a", "--load-extension=/tmp/x", "file:///etc/hosts", "https://", ""])
def test_safe_url_rejects_everything_but_https(bad):
    with pytest.raises(ValueError):
        ab.safe_url(bad)


def test_open_url_targets_the_profile_and_hides_the_query(monkeypatch, tmp_path):
    (tmp_path / "Local State").write_text('{"profile":{"info_cache":{"Default":{}},"last_used":"Default"}}', encoding="utf-8")
    monkeypatch.setenv("QUICK_AUTH_USER_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("QUICK_AUTH_PROFILE", raising=False)
    calls = []
    monkeypatch.setattr(ab.subprocess, "Popen", lambda cmd, **k: calls.append(cmd))
    said = ab.open_url("https://example.com/auth?state=one-time")
    assert calls == [[ab.CHROME, f"--user-data-dir={tmp_path}", "--profile-directory=Default",
                      "https://example.com/auth?state=one-time"]]
    assert "one-time" not in said


def test_connector_state_matches_whole_names():
    rows = q.connector_rows(["Slack", "Slack V2", "Sign in"])
    assert q.connector_state(rows, "Slack") == "connected"
    assert q.connector_state(rows, "Slack V2") == "需 Sign in"
    assert q.connector_state(rows, "Sla") is None


def test_effort_reads_only_levels_that_are_present():
    items = [("Low\nfast", "false"), ("High", "true"), ("Web search", "true")]
    assert q.effort_from_items(items) == (["Low", "High"], "High")
    assert q.effort_from_items([]) == ([], None)


def test_title_index_is_whole_title_not_substring():
    # 删「X」时「X 续」排在前面:包含匹配会删错对话,而删除不可逆
    assert q.title_index(["Rivers 续", "Rivers"], "Rivers") == 1
    assert q.title_index(["Rivers 续"], "Rivers") is None


def test_desktop_attach_never_overrides_color_scheme():
    """Playwright 默认把 prefers-color-scheme 强制成 light:Quick 主题为 System 时每条命令黑白闪一次。"""
    for f in ("quick_ctl.py", "crawl_all.py", "probe_settings.py"):
        with open(os.path.join(ROOT, "scripts", f), encoding="utf-8") as fh:
            calls = re.findall(r"connect_over_cdp\((.*)", fh.read())
        assert calls and all("no_defaults=True" in c for c in calls), f


def test_chat_id_ignores_the_slug():
    assert cov._chat_id("file:///chat/024ca9ff/new-chat") == cov._chat_id("file:///chat/024ca9ff/essay") == "024ca9ff"
    assert cov._chat_id("file:///chat/a/x") != cov._chat_id("file:///chat/b/x")
