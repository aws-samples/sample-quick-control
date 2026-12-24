"""区域引擎 / 网页聊天 / 界面清单的判据。不碰真机。"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("tools", "scripts"):
    sys.path.insert(0, os.path.join(ROOT, d))

import area_engine as ae  # noqa: E402
import quick_ctl as q  # noqa: E402
import quick_more as qm  # noqa: E402
import ui_inventory as ui  # noqa: E402
import web_chat as wc  # noqa: E402


@pytest.mark.parametrize("item", ["Delete", "删除…", "删除空间", "Share", "共享…", "Publish", "Duplicate", "复制",
                                  "Uninstall", "Discard draft", "Archive", "Run", "运行", "以后新增的菜单项"])
def test_mutating_items_need_yes(item):
    assert not ae.is_safe(item)


@pytest.mark.parametrize("item", ["Open", "打开", "Copy link", "复制链接", "Add to favorites", "添加到收藏夹", "Chat\n说明文字"])
def test_view_only_items_do_not(item):
    assert ae.is_safe(item)


def test_menu_item_matches_across_languages():
    assert ae.pick_item(["打开", "删除…"], "Delete") == "删除…"
    assert ae.pick_item(["查看", "删除空间"], "delete") == "删除空间"
    assert ae.pick_item(["Copy link", "Copy name"], "Copy") is None      # 不做包含匹配


def test_row_is_picked_by_whole_name_only():
    rows = [{"name": "Copy of QC Sandbox"}, {"name": "QC Sandbox"}]
    assert ae.pick_row(rows, "QC Sandbox") == (1, "")
    assert ae.pick_row(rows, "Sandbox")[0] is None


def test_duplicate_names_are_refused():
    i, why = ae.pick_row([{"name": "A"}, {"name": "A"}], "A")
    assert i is None and "2" in why


@pytest.mark.parametrize("label,name", [("Actions for QC Sandbox", "QC Sandbox"), ("QC Sandbox 的操作", "QC Sandbox"),
                                        ("Space actions", None), ("Agent actions", None), ("空间操作", None), ("", None)])
def test_name_from_menu_label(label, name):
    assert ae.action_name(label) == name


class FakePage:
    """settled_rows 只用到 evaluate / wait_for_timeout。"""

    def __init__(self, frames, failed=None):
        self.frames, self.n, self.failed, self.retries = frames, 0, failed, 0

    def evaluate(self, js):
        busy, names = self.frames[min(self.n, len(self.frames) - 1)]
        if js is ae.JS_LOADING:
            return busy
        if js is ae.JS_RETRY:
            self.retries += 1
            return True
        if js in (ae.JS_SAYS_EMPTY, ae.JS_FAILED):
            return True if js is ae.JS_SAYS_EMPTY else self.failed
        self.n += 1
        return [{"menu": "", "title": n, "aria": ""} for n in names]

    def wait_for_timeout(self, ms):
        pass


def test_skeleton_rows_are_not_a_settled_list():
    got = ae.settled_rows(FakePage([(True, ["", ""]), (True, ["", ""]), (False, ["A", "B"]), (False, ["A", "B"])]))
    assert [r["name"] for r in got] == ["A", "B"]


def test_still_loading_is_an_error_not_an_empty_list():
    with pytest.raises(ae.AreaError, match="没有加载稳定"):
        ae.settled_rows(FakePage([(True, [])]), timeout_s=0.05)


def test_really_empty_list_is_empty(monkeypatch):
    monkeypatch.setattr(ae, "EMPTY_FAST_S", 0.0)
    assert ae.settled_rows(FakePage([(False, [])])) == []


def test_failed_area_is_not_reported_as_empty(monkeypatch):
    monkeypatch.setattr(ae, "EMPTY_FAST_S", 0.0)
    pg = FakePage([(False, [])], failed="无法加载 重试")
    with pytest.raises(ae.AreaError, match="加载失败"):
        ae.settled_rows(pg)
    assert pg.retries == 1                       # 只替用户点一次,不无限重试


def test_retry_recovers_a_failed_area(monkeypatch):
    monkeypatch.setattr(ae, "EMPTY_FAST_S", 0.0)
    pg = FakePage([(False, []), (False, ["A"]), (False, ["A"])], failed="无法加载 重试")
    assert [r["name"] for r in ae.settled_rows(pg)] == ["A"]


def test_delete_without_yes_never_touches_the_page():
    with pytest.raises(ae.AreaError) as e:
        ae.cmd_do(None, "X", "Delete", yes=False)      # pg=None:一碰页面就会 AttributeError
    assert e.value.code == 2


def test_history_selector_covers_pinned_chats():
    # 两处各写一份选择器:少了 folder-item,置顶过的对话就找不到(2026-12-24)
    for sel in q.HISTORY_ITEM.split(","):
        assert sel in q._JS_HISTORY
    assert "chat-history-folder-item" in q.HISTORY_ITEM and "chat-history-folder-item" in wc.HISTORY


def test_browser_login_state_needs_yes():
    assert ("Connect to my browser", "on") in qm.NEEDS_YES
    assert "Language" not in qm.SETTINGS                # 改界面语言会让英文标签全部失效


def test_connect_all_without_yes_only_lists(monkeypatch, capsys):
    class X:
        def close(self): pass
        def stop(self): pass
    monkeypatch.setattr(q, "_page", lambda: (X(), X(), None))
    monkeypatch.setattr(q, "_connectors_now", lambda pg: ["connected  A", "需 Sign in  B"])
    monkeypatch.setattr(q, "_close_pane", lambda pg: None)
    monkeypatch.setattr(q, "connect", lambda n: pytest.fail("没有 --yes 就去授权了"))
    with pytest.raises(ae.AreaError):
        qm.connect_all(yes=False)
    assert "B" in capsys.readouterr().out


# ───────── 界面清单 ─────────
def test_inventory_registry_is_valid_and_report_fresh():
    reg = ui.load()
    assert len(reg) > 150 and ui.problems(reg) == []
    assert open(ui.REPORT, encoding="utf-8").read() == ui.render({k: ui.load(k) for k in ui.SIDES})


def test_inventory_rejects_unknown_command_and_missing_reason():
    bad = ui.problems({"A": "cmd:nosuch", "B": "skip:", "C": "whatever"})
    assert len(bad) == 3


@pytest.mark.parametrize("label,names,want", [
    ("Actions for 某客户 360", ["某客户 360"], "Actions for <名字>"),
    ("Actions for 某客户 360", [], "Actions for <名字>"),
    ("客户周会, 9:00 AM to 10:00 AM", [], "<日程>"),
    ("Focus — 1:00 AM – 8:00 AM", [], "Focus — <时段>"),
    ("User menu: Someone", [], "User menu"),
    ("Sort by Last viewed (newest)", [], "Sort by …"),
    ("Run 某例程 now", [], "Run <名字> now"),
])
def test_inventory_never_keeps_names(label, names, want):
    assert ui.normalize(label, names) == want


def test_create_space_entry_is_matched_exactly():
    # 包含匹配会点到左栏历史里的「创建 Quick 应用程序」(2026-12-24)
    import inspect

    import chrome_as
    src = inspect.getsource(chrome_as.create_space)
    assert "_first_click(" not in src and "_click_exact(" in src


@pytest.mark.parametrize("text,ok", [("版本 9", True), ("版本 9 (已发布)", True), ("版本 9（已发布）", True), ("版本历史 9", False)])
def test_version_control_is_found_when_already_published(text, ok):
    """已发布的版本写作「版本 9 (已发布)」;只认「版本 9」时 publish-app 找不到菜单。"""
    import re

    import chrome_as
    pat = re.search(r"/(\^版本.+?\$)/\.test", chrome_as._JS_OPEN_APP_ACTIONS)[1]
    assert bool(re.match(pat, text)) is ok


class ChatPage:
    """send() 用到的最小页面:busy 期间不接 Enter,之后按一次就清空。"""

    def __init__(self, busy_polls):
        self.busy, self.value, self.sent = busy_polls, "", 0

    def locator(self, _):
        return self
    first = property(lambda self: self)

    def fill(self, v):
        self.value = v

    def input_value(self):
        return self.value

    def press(self, _):
        if self.busy <= 0:
            self.value, self.sent = "", self.sent + 1

    def wait_for_timeout(self, _):
        self.busy -= 1

    def evaluate(self, js):
        return self.busy > 0 if js is wc.JS_BUSY else ""
    url = ""


def test_send_waits_out_a_reply_still_being_generated():
    pg = ChatPage(busy_polls=40)          # 20 秒:创建技能的开场白比旧的 12 秒上限长
    wc.send(pg, "hi", wait=False)
    assert pg.sent == 1 and pg.value == ""


def test_pin_is_reported_only_after_the_menu_flips(monkeypatch):
    class Pg:
        keyboard = type("K", (), {"press": staticmethod(lambda _: None)})()
        def locator(self, _): return self
        def nth(self, _): return self
        def wait_for_timeout(self, _): pass
    monkeypatch.setattr(qm.ae, "_dom_click", lambda _: None)
    monkeypatch.setattr(qm, "_chat_menu", lambda *_: ["Rename", "Pin conversation"])
    with pytest.raises(ae.AreaError, match="Unpin"):
        qm.chat_do(Pg(), "t", "Pin conversation", False)
