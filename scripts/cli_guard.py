"""cli_guard.py — quick_ctl / chrome_as 共用的外壳:同一端口一次只跑一条命令;失败时自动留现场。

锁(2026-12-24):「不要并发」以前只写在规程里。外层 agent 超时重试时第一条往往还活着,两条命令会互抢输入框。
  按端口用 flock 占一个文件,进程死掉系统自动放锁。等 LOCK_WAIT_S 还拿不到 ⇒ 退 5 并说明被谁占着。
  FREE 里的命令不占锁:它们只看不动;stop 必须能打断正在等回复的那条。
现场:set-mode 偶发失败查了几轮查不出原因,因为失败时只有一行字。退 1 / 4 / 5 或异常时,把截图和可点控件存到
  ~/.cache/quick-control/failures/<时间>-<命令>/(只在本机,目录 0700,留最近 KEEP 份)。命令参数不落盘。
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import shutil
import signal
import sys
import time

EXIT_RETRY = 5          # 暂时没好:生成超时 / 另一条命令占着。稍后重试或用 read 再看
MAX_S = float(os.environ.get("QUICK_MAX_SECONDS", "1800"))
LOCK_WAIT_S = float(os.environ.get("QUICK_LOCK_WAIT", "20"))
FREE = {"ensure", "status", "screenshot", "stop", "wait-idle", "wait-done", "tabs", "chat-stop", "help", "-h", "--help"}
TRACE_CODES = (1, 4, EXIT_RETRY)
KEEP = 20
HOME = os.path.expanduser("~/.cache/quick-control")
JS_CONTROLS = """() => ({url: location.href, title: document.title,
  dialogs: [...document.querySelectorAll('[role=dialog],[role=alertdialog]')].map(e => e.innerText.slice(0, 300)),
  controls: [...document.querySelectorAll('button,a,[role=button],[role=menuitem],[role=tab],[role=switch],input,textarea')]
    .filter(e => e.getBoundingClientRect().width > 0)
    .map(e => (e.getAttribute('role') || e.tagName.toLowerCase()) + ' | ' +
              (e.getAttribute('aria-label') || e.innerText || e.placeholder || '').trim().split('\\n')[0].slice(0, 80))})"""


def acquire(port: int, cmd: str):
    """拿锁,返回文件对象(别关,关了就放锁)。拿不到 ⇒ 退 EXIT_RETRY。"""
    os.makedirs(HOME, mode=0o700, exist_ok=True)
    fh = open(os.path.join(HOME, f"lock-{port}"), "a+", encoding="utf-8")
    t0 = time.monotonic()
    while True:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.monotonic() - t0 > LOCK_WAIT_S:
                fh.seek(0)
                print(f"✗ :{port} 正被另一条命令占着({fh.read().strip() or '未知'}),等了 {LOCK_WAIT_S:.0f}s。稍后重试", file=sys.stderr)
                sys.exit(EXIT_RETRY)
            time.sleep(0.2)
    fh.seek(0)
    fh.truncate()
    fh.write(f"pid {os.getpid()} · {cmd}")
    fh.flush()
    return fh


def deadline(cmd: str, seconds: float = MAX_S) -> None:
    """整条命令的硬上限。Playwright 的 evaluate 没有超时:页面卡住,命令就永远不返回、锁也一直占着(真机 2026-12-24)。
    到点直接结束进程 —— 这时事件循环已经卡住,走正常清理只会一起卡;锁跟着进程走,不会留下。"""
    def boom(*_):
        print(f"✗ {cmd} 跑了 {seconds:.0f}s 还没结束,多半是页面卡死,已中止。刷新页面后重试", file=sys.stderr, flush=True)
        os._exit(EXIT_RETRY)
    signal.signal(signal.SIGALRM, boom)
    signal.setitimer(signal.ITIMER_REAL, seconds)


def _prune(root: str) -> None:
    for d in sorted(os.listdir(root))[:-KEEP]:
        shutil.rmtree(os.path.join(root, d), ignore_errors=True)


def snapshot(cdp: str, want, cmd: str, code) -> str | None:
    """重新接一次,把当前画面存下来。自己出错只留一行说明,绝不盖住原来的错误。"""
    try:
        from playwright.sync_api import sync_playwright
        root = os.path.join(HOME, "failures")
        out = os.path.join(root, f"{dt.datetime.now():%Y%m%d-%H%M%S}-{cmd}")
        os.makedirs(out, mode=0o700, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.connect_over_cdp(cdp, no_defaults=True, timeout=5000)
            pages = [p for c in b.contexts for p in c.pages if want(p)]
            info = {"command": cmd, "exit": code, "at": dt.datetime.now().isoformat(timespec="seconds"), "pages": len(pages)}
            if pages:
                info.update(pages[0].evaluate(JS_CONTROLS))
                pages[0].screenshot(path=os.path.join(out, "screen.png"), timeout=5000)
            b.close()
        with open(os.path.join(out, "state.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        _prune(root)
        return out
    except Exception as e:
        print(f"(现场没留成:{type(e).__name__})", file=sys.stderr)
        return None


def brief(e: BaseException) -> str:
    """Playwright 的报错:第一行原因 + 在等哪个元素。"""
    lines = [x.strip(" -") for x in str(e).splitlines() if x.strip()]
    wait = next((x for x in lines[1:] if x.startswith("waiting for")), "")
    return (lines[0] if lines else type(e).__name__) + (f"({wait[:160]})" if wait else "")


def run(main, port: int, want) -> None:
    """want(page) -> 是不是要截的那个页面。"""
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    lock = None if cmd in FREE else acquire(port, cmd)
    deadline(cmd)
    code: object = 0
    try:
        main()
    except SystemExit as e:
        code = e.code
        raise
    except BaseException as e:
        code = 1
        # 界面没按预期出现时给一行话,不甩整屏堆栈;现场照存。要堆栈:QUICK_DEBUG=1
        if type(e).__module__.startswith("playwright.") and os.environ.get("QUICK_DEBUG") != "1":
            print(f"✗ {cmd}:界面没有按预期响应 —— {brief(e)}", file=sys.stderr)
            raise SystemExit(1) from None
        raise
    finally:
        if code in TRACE_CODES and os.environ.get("QUICK_NO_TRACE") != "1":
            where = snapshot(f"http://127.0.0.1:{port}", want, cmd if cmd.replace("-", "").isalnum() else "unknown", code)
            if where:
                print(f"(现场:{where})", file=sys.stderr)
        if lock is not None:
            lock.close()
