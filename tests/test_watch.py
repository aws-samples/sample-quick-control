"""对话状态、前后切换、例程结果、共享候选:判断都在纯函数里,不碰真机。"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import area_engine as ae  # noqa: E402
import chrome_as as c  # noqa: E402
import quick_watch as w  # noqa: E402


@pytest.mark.parametrize("mark,active,gen,ask,want", [
    ("running", False, False, False, "thinking"),
    ("approval", False, False, False, "needs_input"),
    ("queued", False, False, False, "queued"),
    ("unread", False, False, False, "unread"),
    ("", False, True, True, "idle"),              # 正在写的是打开着的那个,不能算到别的对话头上
    ("", True, True, False, "thinking"),
    ("", True, False, True, "needs_input"),       # 选择题在侧栏没有标记,只有打开着才知道
    ("running", True, True, True, "needs_input"),  # 等人的事优先
    ("", True, False, False, "done"),
])
def test_chat_state(mark, active, gen, ask, want):
    assert w.state_of(mark, active, gen, ask) == want


def test_next_and_previous_wrap_around():
    ids = ["a", "b", "c"]
    assert [w.neighbour(ids, "c", 1), w.neighbour(ids, "a", -1), w.neighbour(ids, "a", 1)] == ["a", "c", "b"]
    assert [w.neighbour(ids, None, 1), w.neighbour(ids, None, -1), w.neighbour([], None, 1)] == ["a", "c", None]


def test_asked_chats_keep_order_and_missing_ones_are_reported():
    rows = [{"id": "1", "title": "甲", "active": False, "state": "idle"}, {"id": "2", "title": "乙", "active": False, "state": "done"}]
    got = w.pick_states(rows, ["2", "没有", "甲"])
    assert [(r["title"], r["found"]) for r in got] == [("乙", True), ("没有", False), ("甲", True)]
    assert w.pick_states(rows, []) == rows


def test_routine_result_is_the_last_line():
    assert w.run_result("R\n\nTriggers Quick • Daily at 9 AM\n\nFailed just now\n") == "Failed just now"


def test_routines_refuse_before_touching_the_page():
    # pg=None:一碰页面就会 AttributeError
    for call in (lambda: w.run_routine(None, "R", False, False), lambda: w.create_routine(None, "R", "x", "09:00", False),
                 lambda: w.create_routine(None, "R", "x", "25:00", True)):
        with pytest.raises(ae.AreaError) as e:
            call()
        assert e.value.code == 2


def test_share_only_picks_the_exact_person():
    """选中候选 = 立刻共享(真机 2026-12-25),所以只认完整的名字。名字全是假的。"""
    opts = ["ana-team", "Ana Q\nana@x.test", "Anabel\nanabel@x.test"]
    assert c.pick_person(opts, "ana") == 1
    assert c.pick_person(opts, "ANA-team") == 0
    assert c.pick_person(opts, "an") is None
    assert c.pick_person(["ana@x.test", "ana@y.test"], "ana") is None


A, B = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002"


def test_web_same_title_needs_id(capsys):
    """真机 2026-12-25:两个「创建新技能」,按标题删被拒,而当时 chat-delete 又不收 id ⇒ 删不掉。"""
    import web_chat
    rows = [{"id": A, "title": "创建新技能"}, {"id": B, "title": "创建新技能"}, {"id": "", "title": "没有 id"}]
    assert web_chat.pick_chat(rows, B)["id"] == B
    for kw in ("创建新技能", "没有 id", "新技能"):          # 重名、拿不到 id、只写了一部分,都不选
        with pytest.raises(SystemExit) as e:
            web_chat.pick_chat(rows, kw)
        assert e.value.code == 2
    with pytest.raises(SystemExit):
        web_chat.pick_chat(rows, "创建新技能")
    err = capsys.readouterr()
    assert A in err.err + err.out and B in err.err + err.out


class _Pg:
    """假页面:前 n 次读不到消息,之后读到一条。"""

    def __init__(self, blank: int, url: str):
        self.blank, self.url, self.waits = blank, url, 0

    def evaluate(self, js):
        import web_chat
        if js == web_chat.JS_CHAT:
            return "欢迎页" if self.blank >= 0 else "标题\n第一 条\n回答"
        self.blank -= 1
        return [] if self.blank > 3 else [{"text": "第一条"}, {"text": "回答"}]      # 最后几次:消息已在,屏幕还是欢迎页

    def wait_for_timeout(self, _ms):
        self.waits += 1


def test_web_read_waits_out_blank_page():
    """真机 2026-12-25:对话刚打开时读到的是空白欢迎页。有对话 id ⇒ 等到消息,等不到退 5;新对话不久等。"""
    import web_chat
    pg = _Pg(12, "https://x/start/chat?conversationId=" + A)
    web_chat.wait_messages(pg)
    assert pg.waits == 12
    with pytest.raises(SystemExit) as e:
        web_chat.wait_messages(_Pg(999, "https://x/start/chat?conversationId=" + A))
    assert e.value.code == 5
    new = _Pg(999, "https://x/start/chat")
    web_chat.wait_messages(new)
    assert new.waits <= 7


def test_desktop_export_stops_before_the_native_dialog():
    """行为由 tests_browser 那条验;这里只保证那一行还在(变异跑的是本目录,不开浏览器)。"""
    import chat_dom
    assert "quickwork?.downloadFile === 'function') throw" in chat_dom.JS_CATCH
