#!/usr/bin/env python3
"""把门户板块 HTML 逐个灌进 Quick App(seed / topup / replace 三模式)。

为什么必须一板块一条消息(2026-08-17 实测,别再试批量):
  - App 编辑器**读不到附件、也读不到 Space 文件**("cannot faithfully reproduce it 1:1")。
  - 分 15 批各 ~33K 字符喂 → 30 个 section 多数是 69–143 字符的**空壳**,保真仅 27%。
  - 一条消息一个板块 → 该板块从 69 字符补到 6,969 字符 / 2 表格。

三个模式:
  seed    —— 新建 App、还没有板块时。按 `_ORDER.txt` 顺序逐个**追加**。
  topup   —— 发布过一轮后。读**已发布的 /view/** 找出字符数 < MIN_CHARS 的空壳并重发。
              ⚠️ 必须先 publish:读未发布状态会把已补好的板块当空壳重发(白烧一轮)。
  replace —— 本地门户改了,同步进已有 App。不给 --map 时按草稿内容自动对应;也可以给映射 JSON:
              [{"app": "<App 侧 section id>", "local": "<本地 section 文件名(不含 .html)>"}, ...]
              ⚠️ App 会**自行重命名 section id**(本地 `exec-summary` → App `judgment`),发之前会读编辑器草稿核对。
              ⚠️ 「替换」类指令可能退化成追加 → 重复板块。草稿里找不到、或已有重复就一条都不发。
              灌完先核对草稿再发布:app_diff.py <app_id> <sections_dir> --draft

一个板块 >24K 字符就切分,改用 `app_feed_parts.py`(单条消息上限约 24–30K)。

用法:
  uv run --with playwright python app_fill.py <app_id> <sections_dir> seed    [--start N] [--polls N]
  uv run --with playwright python app_fill.py <app_id> <sections_dir> topup   [--polls N]
  uv run --with playwright python app_fill.py <app_id> <sections_dir> replace [--map <map.json>] [--start N] [--polls N]

  <sections_dir> 里需有 `_ORDER.txt`(每行一个 section id)以及同名的 `<section id>.html`。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import app_diff
import app_editor as ed
import app_preflight as pf

MIN_CHARS = 600          # 低于此字符数判为空壳


def order_of(secdir: Path) -> list[str]:
    f = secdir / "_ORDER.txt"
    if not f.is_file():
        raise SystemExit(f"缺少 {f} —— 请先写入板块顺序(每行一个 section id)")
    return [ln.strip() for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]


def msg_for(sid: str, html: str, i: int, n: int, mode: str) -> str:
    if mode == "seed":
        verb = "在应用程序**末尾追加**一个新的 section"
    elif mode == "replace":
        verb = (f"**整块替换掉**当前 id 为 `{sid}` 的板块内容(该板块的本地源文件已更新,"
                f"App 里的是旧版)。**保留该板块在页面里的位置与它已有的 figure/SVG**,只换文字与表格内容;"
                f"若新内容里没有图而原板块有图,**把原有的 figure 保留在标题下方**。"
                f"⚠️ 不要新建第二个 id 为 `{sid}` 的 section")
    else:
        verb = f"**替换掉**当前 id 为 `{sid}` 的那个几乎空白的板块(不要新建第二个同 id 的 section)"
    return (
        f"【单板块逐字写入 · 第 {i}/{n} 个 · 严禁摘要】\n"
        f"把下面这一个 section 的 HTML **逐字原样**{verb},并在左侧导航加上对应条目。\n\n"
        "硬要求:\n"
        "1. **逐字复制,一个字都不要改、不要精简、不要摘要、不要补充。** 这是已定稿的内容。\n"
        "2. 表格必须是真正的 `<table>` 元素,**不能降级成文字列表或段落**。\n"
        "3. inline style 全部保留(深色主题)。section 的 id 保留原样。\n"
        "4. 凡「两套口径并列」「待核实」「素材未提及」「旧口径」「勿引用」等**限定语必须原样保留**——\n"
        "   这些限定语是内容的一部分,删掉它们会让读者误读。\n"
        "5. 只处理这一个板块,**不要动其他板块**。\n"
        "6. 完成后只回答:写入了多少字符、多少个 `<table>`。\n\n"
        "HTML 如下:\n\n" + html
    )


def find_stubs(browser, app_id: str) -> list[str] | None:
    """从【已发布的】/view/ 读出空壳板块 id;读不到返回 None(≠ 没有空壳)。

    用单独的标签读,不动编辑器标签 —— read_view 要导航(先回列表页再进 /view)。
    """
    view = ed.open_tab(browser, ed.APPS_LIST)
    try:
        r = ed.read_view(view, app_id)
    finally:
        view.close()
    if r is None:
        return None
    for s in r["sections"]:
        print(f"    {s['id']:34s} {s['chars']:7,d} 字 · 表 {s['tables']} · 图 {s['svgs']}", flush=True)
    dup = ed.duplicate_ids(r["sections"])
    if dup:
        print(f"    🔴 重复板块 id:{dup} —— 「替换」退化成了追加,需人工删除多余的那个", flush=True)
    return ed.stub_ids(r["sections"], MIN_CHARS)


def _flag(name: str) -> str | None:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    app_id, secdir, mode = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    if mode not in ("seed", "topup", "replace"):
        print(f"✗ 未知模式 {mode!r}(seed / topup / replace)")
        return 2
    start = int(_flag("--start") or 1)
    polls = int(_flag("--polls") or ed.DEFAULT_POLLS)
    if "--slug" in sys.argv:
        print("(--slug 已不需要:topup 现按 app_id 读 /apps/<id>/view,忽略该参数)", flush=True)

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(ed.CDP)
        pg = ed.editor_page(b, app_id)
        if pg is None:
            print(f"✗ 找不到 app_id={app_id} 的编辑器标签")
            return 1

        remap: dict[str, str] = {}
        if mode == "topup":
            print("读已发布 /view/ 判空壳:", flush=True)
            todo = find_stubs(b, app_id)
            if todo is None:
                print("✗ 读不到已发布页 —— 无法判定空壳(不是「没有空壳」)。先 publish-app 再重试")
                return 1
        elif mode == "replace":
            mp = _flag("--map")
            m = json.loads(Path(mp).read_text(encoding="utf-8")) if mp else [{"app": s, "local": s} for s in order_of(secdir)]
            todo = [x["app"] for x in m]
            remap = {x["app"]: x["local"] for x in m}
            print(f"replace 映射 {len(remap)} 条(App id ← 本地文件)", flush=True)
        else:
            todo = order_of(secdir)

        if mode != "topup" and "--no-preflight" not in sys.argv:
            names = [remap.get(s, s) for s in todo]
            local = [x for n in names if (secdir / f"{n}.html").is_file()
                     for x in app_diff.parse((secdir / f"{n}.html").read_text(encoding="utf-8"))]
            got = pf.check(pg, app_id, local, "add" if mode == "seed" else "replace",
                           frozenset(todo[:start - 1]))
            if got is None:
                return 1
            if mode == "replace":
                lost = [s for s in todo if s not in got.have] if _flag("--map") else got.new    # 给了映射表就以它为准
                if lost:
                    print(f"✗ 草稿里找不到这些板块,没法替换:{' | '.join(lost)}(要新增请用 seed)\n  草稿里有:{' | '.join(got.have)}")
                    return 1
                if not _flag("--map"):          # 没给映射表 ⇒ 用草稿里读到的真实 id
                    todo = [got.ids.get(s, s) for s in todo]
                    remap = {got.ids.get(s, s): s for s in remap}

        print(f"\n模式={mode} 待处理 {len(todo)} 个板块,从第 {start} 个开始,每条最多等 {polls * ed.POLL_SEC}s\n", flush=True)
        ok = 0
        pending: list[str] = []
        for i, sid in enumerate(todo, 1):
            if i < start:
                continue
            f = secdir / f"{remap.get(sid, sid)}.html"
            if not f.is_file():
                print(f"[{i}/{len(todo)}] {sid} → 无本地文件 {f.name},记为待补", flush=True)
                pending.append(sid)
                continue
            html = pf.rename_section(f.read_text(encoding="utf-8"), sid)
            print(f"[{i}/{len(todo)}] {sid} ({len(html):,} 字符)", flush=True)
            r = ed.send_change(pg, msg_for(sid, html, i, len(todo), mode), sid, polls)
            if r is None:
                print("✗ 不能继续(原因见上一行),中止(已落地的不受影响;用 --start 续跑)", flush=True)
                return 1
            if r:
                ok += 1
            else:
                pending.append(sid)
        print(f"\n✓ 完成:落地 {ok} 个,未确认 {len(pending)} 个", flush=True)
        if pending:
            print("⚠️ 未确认(publish 后跑 topup 复查,别直接重发):", ", ".join(pending), flush=True)
        if mode != "topup":
            pf.next_step(app_id, secdir)
    return 0 if not pending else 3


if __name__ == "__main__":
    sys.exit(main())
