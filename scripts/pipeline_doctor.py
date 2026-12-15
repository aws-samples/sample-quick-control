#!/usr/bin/env python3
"""网页版通道 + 内容流水线的【只读】真机体检 —— 一条命令,单会话,出表格 + JSON + 退出码。

为什么有它(2026-12-15):v2.1 真机验证时为了逐项确认原语,临时写了 6 个 /tmp 脚本
(probe / diag ×3 / open_editor / areas)。每次 Quick 改版都要重做一遍 ⇒ 固化成命令。

**绝不写**:不发送消息、不发布、不改共享;输入框里有草稿只报告不清空。
唯一的界面动作是 composer() 解除遮挡(关升级公告 / 点「编辑」进编辑模式)—— 只切界面,不改 App 内容。

用法:
  uv run --with playwright python pipeline_doctor.py                     # 通道 + 登录 + 13 区路由
  uv run --with playwright python pipeline_doctor.py --app <app_id>      # 再加:已发布页结构 + 编辑器原语
  uv run --with playwright python pipeline_doctor.py --app <id> --no-areas --json /tmp/x.json

退出码:0 全部通过 · 1 有失败项 · 2 用法错 · 3 通道没起(先 web_ensure.py ensure)
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request

import app_editor as ed
import chrome_as as ca
import web_urls as qw

AREAS = ca.AREAS   # 唯一来源在 chrome_as


class Report:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, name: str, ok: bool, detail: str = "", secs: float | None = None, **data) -> None:
        self.items.append({"check": name, "ok": ok, "detail": detail, "secs": secs, **data})
        t = f"{secs:5.1f}s" if secs is not None else "      "
        print(f"  {'✓' if ok else '✗'} {name:26s} {t}  {detail}", flush=True)

    @property
    def failed(self) -> int:
        return sum(1 for i in self.items if not i["ok"])


def check_cdp(rep: Report) -> bool:
    try:
        with urllib.request.urlopen(f"{ed.CDP}/json/version", timeout=3) as r:
            v = json.loads(r.read().decode()).get("Browser", "?")
        rep.add("cdp", True, v)
        return True
    except Exception as e:
        rep.add("cdp", False, f"{ed.CDP} 不通({type(e).__name__})—— 先跑 web_ensure.py ensure")
        return False


def check_areas(rep: Report, pg) -> None:
    for a in AREAS:
        t = time.monotonic()
        pg.goto(ca.WEB_BASE + ca.AREA_ALIAS[a], wait_until="domcontentloaded")
        try:
            pg.wait_for_function(ca._JS_AREA_RENDERED, timeout=ca.GOTO_RENDER_MS)
            h1 = pg.evaluate(ca._JS_FIRST_H1)
            rep.add(f"area:{a}", True, f"h1={h1!r} → {qw.rel(pg.url)[:40]}", time.monotonic() - t)
        except Exception:
            rep.add(f"area:{a}", False, f"{ca.GOTO_RENDER_MS // 1000}s 未渲染 · url={pg.url[-50:]}", time.monotonic() - t)


def check_app(rep: Report, b, app_id: str) -> None:
    opened = []
    view = ed.open_tab(b, ed.APPS_LIST)
    opened.append(view)
    t = time.monotonic()
    r = ed.read_view(view, app_id)
    if r is None:
        rep.add("read_view", False, "读不到已发布页(未发布?app_id 错?)", time.monotonic() - t)
    else:
        secs = r["sections"]
        dup, stubs = ed.duplicate_ids(secs), ed.stub_ids(secs, 600)
        rep.add("read_view", True, f"{len(secs)} 板块 · {sum(s['tables'] for s in secs)} 表 · "
                f"{sum(s['svgs'] for s in secs)} SVG · {r['chars']:,} 字", time.monotonic() - t,
                sections=len(secs), chars=r["chars"])
        rep.add("view:duplicate_ids", not dup, f"{dup or '无'}")
        rep.add("view:stubs(<600字)", True, f"{stubs or '无'}(空壳是内容状态,不算体检失败)")

    t = time.monotonic()
    pg = ed.find_editor(b, app_id)
    # 2026-12 新版:打开 /edit 再点「编辑」= 新开一个编辑会话(Quick 还会先发一道开场选择题)。
    # 体检是只读的,不为它新开会话 —— 没有现成的编辑会话就跳过编辑器几项,并如实说明(不算失败)。
    rep.add("find_editor", True, qw.rel(pg.url)[:50] if pg else "没有现成的编辑会话 —— 编辑器几项跳过(不为体检新开会话)",
            time.monotonic() - t)
    if pg is None:
        return
    v = ed.read_base_version(pg, "doctor", timeout_s=20)
    rep.add("app_version", v is not None, f"版本 {v}" if v is not None else "工具栏读不到「版本 N」")
    t = time.monotonic()
    ta = ed.composer(pg)
    rep.add("composer", ta is not None, "可点" if ta else "找不到可点的修改输入框", time.monotonic() - t)
    if ta is not None:
        draft = ta.input_value()
        has = ed.foreign_draft(draft, "")
        rep.add("composer:draft", True, f"有 {len(draft.strip()):,} 字符未发送草稿 —— 写操作会拒绝清空" if has else "空")
    texts = pg.evaluate(ed._JS_BUTTON_TEXTS)
    risky = [x for x in texts if ed.is_confirm_label(x)]
    rep.add("confirm:pending", True, f"当前可自动点的按钮 {risky or '无'}")
    for p in opened:
        if p is not pg:
            p.close()


def main() -> int:
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        print(__doc__); return 0
    app_id = a[a.index("--app") + 1] if "--app" in a else None
    out = a[a.index("--json") + 1] if "--json" in a else "/tmp/quick-doctor.json"
    rep = Report()
    t0 = time.monotonic()
    print("网页版通道体检(只读)", flush=True)
    if not check_cdp(rep):
        return 3
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(ed.CDP)
        qs = [p for p in b.contexts[0].pages if "quicksight" in (p.url or "")]
        pg = qs[-1] if qs else ed.open_tab(b, ed.APPS_LIST)
        pg.wait_for_timeout(1500)
        signed = bool(pg.evaluate("()=>!/signin|auth|login/i.test(location.host+location.pathname)"))
        rep.add("signed_in", signed, pg.url.split("?")[0][-60:] if signed else "在登录页 —— 跑 web_ensure.py login")
        if signed and "--no-areas" not in a:
            check_areas(rep, pg)
        if signed and app_id:
            check_app(rep, b, app_id)
    total = time.monotonic() - t0
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"ok": rep.failed == 0, "secs": round(total, 1), "items": rep.items}, f, ensure_ascii=False, indent=1)
    print(f"\n{'✅ 全部通过' if not rep.failed else f'🔴 {rep.failed} 项失败'} · {len(rep.items)} 项 · {total:.0f}s · 明细 {out}")
    return 0 if not rep.failed else 1


if __name__ == "__main__":
    sys.exit(main())
