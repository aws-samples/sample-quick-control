"""一次对话的完整性、端口锁、现场快照、自己的标签页、控制面板读取。不碰真机。"""
import fcntl
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import app_editor  # noqa: E402
import area_engine as ae  # noqa: E402
import chat_dom as cd  # noqa: E402
import cli_guard as g  # noqa: E402
import quick_chat as qc  # noqa: E402
import quick_ctl as q  # noqa: E402
import web_bi as wb  # noqa: E402
import web_chat as wc  # noqa: E402


def msg(mine, text, live=False):
    return {"id": "", "mine": mine, "live": live, "text": text}


# ───────── 只返回这一次的回复 ─────────
def test_reply_is_everything_after_my_last_message():
    ms = [msg(True, "旧问题"), msg(False, "旧回答"), msg(True, "17 * 23 ?"), msg(False, "先算"), msg(False, "391")]
    assert cd.reply_to("17*23?", ms) == "先算\n\n391"


def test_reply_is_empty_when_my_message_is_not_there():
    # 没发出去却把上一条回答当成这次的,比报错更糟
    assert cd.reply_to("新问题", [msg(True, "旧问题"), msg(False, "旧回答")]) == ""
    assert cd.reply_to("x", []) == ""


class FakeChat:
    def __init__(self, msgs, stop=0):
        self.msgs, self.stop = msgs, stop

    def evaluate(self, js, *a):
        return self.msgs


def test_generation_timeout_is_retry_later_not_an_answer(monkeypatch, capsys):
    monkeypatch.setattr(q.time, "sleep", lambda s: None)
    monkeypatch.setattr(q, "_generating", lambda pg: False)
    with pytest.raises(SystemExit) as e:
        q._wait_idle(FakeChat([msg(False, "写到一半", live=True)]), timeout=0.05)
    assert e.value.code == 5
    done = [msg(True, "a"), msg(False, "b")]
    assert q._wait_idle(FakeChat(done), timeout=5) == done


class Box:
    def __init__(self, had):
        self.had, self.log = had, []

    @property
    def first(self):
        return self

    def input_value(self):
        return self.had

    def fill(self, t):
        self.log.append(t)
        self.had = t

    def click(self): pass

    def press(self, k):
        self.had = ""


@pytest.mark.parametrize("had,ok", [("", True), ("你好", True), ("用户写了一半的草稿", False)])
def test_unsent_draft_is_never_overwritten(monkeypatch, had, ok):
    box = Box(had)
    monkeypatch.setattr(q, "_inp", lambda pg: box)
    monkeypatch.setattr(q.time, "sleep", lambda s: None)
    if ok:
        q._submit(None, "你好")
        assert box.log == ["你好"]
    else:
        with pytest.raises(SystemExit) as e:
            q._submit(None, "你好")
        assert e.value.code == 2 and box.had == had and not box.log


@pytest.mark.parametrize("title,yes", [("我的对话 – AWS Quick", True), ("Amazon Quick", True), ("Feed – AWS Quick", True),
                                       ("Mission control", False), ("", False)])
def test_main_window_is_recognised_by_title(title, yes):
    class P:
        url = "file:///chat"
        def title(self): return title
    assert bool(q.is_main_window(P())) is yes


# ───────── 同一时刻一条命令 ─────────
def test_second_command_waits_then_gives_up(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(g, "HOME", str(tmp_path))
    monkeypatch.setattr(g, "LOCK_WAIT_S", 0.1)
    held = g.acquire(1, "ask")
    with pytest.raises(SystemExit) as e:
        g.acquire(1, "send")
    assert e.value.code == g.EXIT_RETRY and "ask" in capsys.readouterr().err
    held.close()
    g.acquire(1, "send").close()                          # 放了就能拿
    g.acquire(2, "send").close()                          # 另一个端口互不影响


def test_lock_dies_with_its_process(tmp_path):
    # 进程被杀不能留下死锁:锁跟着文件描述符走,不是「文件存在就算锁着」
    code = f"import sys; sys.path.insert(0, {os.path.join(ROOT, 'scripts')!r}); import cli_guard as g; g.HOME={str(tmp_path)!r}; g.acquire(7,'x'); import os; os._exit(9)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 9
    with open(tmp_path / "lock-7") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)


@pytest.mark.parametrize("code,shot", [(1, True), (5, True), (2, False), (0, False), (3, False)])
def test_only_unexpected_failures_leave_a_snapshot(monkeypatch, tmp_path, code, shot):
    took = []
    monkeypatch.setattr(g, "HOME", str(tmp_path))
    monkeypatch.delenv("QUICK_NO_TRACE", raising=False)
    monkeypatch.setattr(g, "snapshot", lambda *a: took.append(a))
    monkeypatch.setattr(sys, "argv", ["x", "send"])
    with pytest.raises(SystemExit) as e:
        g.run(lambda: sys.exit(code), 1, None)
    assert e.value.code == code and bool(took) is shot


# ───────── 并行开 App 编辑页,各认各的标签 ─────────
def test_parallel_opens_claim_their_own_tab():
    class Session:
        def __init__(self, tid): self.tid = tid
        def send(self, m): return {"targetInfo": {"targetId": self.tid}}
        def detach(self): pass

    class Ctx:
        pages = [type("P", (), {"wait_for_timeout": lambda self, ms: None})()]
        def new_cdp_session(self, p): return Session(p)
    assert app_editor._claim_tab(Ctx(), ["T-other", "T-mine"], "T-mine") == "T-mine"
    with pytest.raises(Exception):                        # 只有别人的标签:报错,不拿来凑数
        app_editor._claim_tab(Ctx(), ["T-other"], "T-mine", timeout_s=0.05)


# ───────── 斜杠命令 / 用量 / 待批准 ─────────
def test_usage_line():
    assert qc.usage_line("Context usage 8.6 percent", "76.4% remaining until auto-summarize.") == "已用 8.6%,距自动压缩还剩 76.4%"
    with pytest.raises(ae.AreaError):
        qc.usage_line("", "")


def test_compact_needs_yes_before_touching_the_page():
    with pytest.raises(ae.AreaError) as e:
        qc.compact(None, yes=False)
    assert e.value.code == 2


def test_approvals_skip_items_without_a_deny_button():
    assert qc.approval_lines([{"chat": "A", "text": "\nAllow X\nmore", "ask": True}, {"chat": "B", "text": "done", "ask": False}]) == ["A\tAllow X"]


class FakeMission:
    """浮层按钮与筛选项都是开关的最小替身(真页面版见 tests_browser)。既当页面又当定位器。"""
    def __init__(self, is_open, needs): self.open, self.needs, self.at = is_open, needs, "btn"
    def _as(self, at): x = FakeMission.__new__(FakeMission); x.__dict__ = {"root": getattr(self, "root", self), "at": at}; return x
    def __getattr__(self, k):
        if k in ("first", "last"): return self
        raise AttributeError(k)
    def locator(self, sel): return self._as("btn" if sel == q.MISSION_BTN else "pop" if sel == q.MISSION_POP else "tab")
    def filter(self, has_text): return self._as("needs" if has_text.search("Needs input") else "all")
    def count(self): return 1
    def wait_for(self, **_):
        if not self.root.open: raise TimeoutError
    def wait_for_timeout(self, _): pass
    def get_attribute(self, _):
        r = self.root
        return str({"btn": r.open, "needs": r.needs, "all": not r.needs}[self.at]).lower()
    def evaluate(self, _):
        r = self.root
        if self.at == "btn": r.open = not r.open
        else: r.needs = self.at == "needs" and not r.needs
    def inner_text(self): return "needs" if self.root.needs else "all"


@pytest.mark.parametrize("is_open", [False, True])
@pytest.mark.parametrize("needs", [False, True])
def test_mission_filter_already_on_is_not_clicked_off(is_open, needs):
    pg = FakeMission(is_open, needs)
    assert q.open_mission(pg, "Needs input").inner_text() == "needs"
    assert q.open_mission(pg, "All").inner_text() == "all" and pg.open


# ───────── 网页版 ─────────
@pytest.mark.parametrize("cid", ["", "abc", "../../x", "88576321-7262-4d25-ba4b-f174e2dc23fd\n"])
def test_conversation_id_is_checked_before_navigating(cid):
    with pytest.raises(SystemExit) as e:
        wc._go_conversation(None, cid)
    assert e.value.code == 2


def test_open_tab_with_that_conversation_is_reused():
    cid = "88576321-7262-4d25-ba4b-f174e2dc23fd"

    class P:
        def __init__(self, url): self.url = url
    other, mine = P("https://x/start/chat?conversationId=" + "0" * 8 + cid[8:]), P("https://x/start/chat?conversationId=" + cid)
    other.context = type("C", (), {"pages": [other, mine]})()
    assert wc._go_conversation(other, cid) is mine


def test_not_loaded_yet_is_not_empty():
    # 数据区冷加载 20-22 秒,期间没有行也没有加载指示
    assert not ae.empty_enough(22, says_empty=False)
    assert ae.empty_enough(8, says_empty=True) and ae.empty_enough(30, says_empty=False)


def test_dataset_columns_and_sheet_text():
    text = "数据集\n摘要\n列 (3)\n名称\n类型\n描述\n\nregion_id\n\nInteger\n\nname\n\nString\n\nString\n"
    assert wb.columns(text)[:2] == [("region_id", "Integer"), ("name", "String")]
    assert wb.tidy("A\n\nA\n总览 - 使用箭头键在工作表之间导航。\nB") == ["A", "B"]


@pytest.mark.parametrize("st,bad", [("FAILED", True), ("RUNNING", False), ("COMPLETED", False), ("", False)])
def test_pdf_job_failure(st, bad):
    assert wb.job_failed(st) is bad


def test_a_stuck_page_cannot_hang_the_command_forever():
    code = f"import sys,time; sys.path.insert(0, {os.path.join(ROOT, 'scripts')!r}); import cli_guard as g; g.deadline('ask', 0.2); time.sleep(20)"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
    assert r.returncode == g.EXIT_RETRY and "ask" in r.stderr


def test_playwright_error_becomes_one_line():
    msg = "Locator.evaluate: Timeout 30000ms exceeded.\nCall log:\n  - waiting for get_by_role(\"button\")\n"
    assert g.brief(Exception(msg)) == 'Locator.evaluate: Timeout 30000ms exceeded.(waiting for get_by_role("button"))'
    assert g.brief(Exception("")) == "Exception"


def test_open_chat_waits_for_the_new_conversation():
    """切换前地址里就有旧 id:选中行没换、或正文还是旧的那批,都不算打开。"""
    old, new = [["m1", True, "旧"]], [["m9", True, "新"]]
    assert not cd.arrived("B", "A", old, old, old, False)      # 还停在旧对话
    assert not cd.arrived("B", "B", old, old, old, False)      # 行已选中,正文没换
    assert not cd.arrived("B", "B", old, [], [], False)        # 清空了,还没到
    assert not cd.arrived("B", "B", old, new, old, False)      # 刚到,还没稳定
    assert cd.arrived("B", "B", old, new, new, False)
    assert cd.arrived("A", "A", old, old, old, True)           # 本来就开着它
