#!/usr/bin/env python3
"""把 SVG 逐张喂进 Quick App(每张一条消息)。

与板块同理:**批量喂会被摘要 / 丢弃,必须一张一条消息**。完成判据 = 工具栏「版本 N」递增
(见 app_editor.wait_settled)。若门户的 SVG 是组装时插入的(不在 section 文件里),
灌板块时会被完全漏掉 —— 第一次就是 0/7 —— 所以图要单独走本脚本。

用法:
  uv run --with playwright python app_feed_svgs.py <app_id> <svg_dir> <plan.json> [--start N] [--polls N]

plan.json:
  [{"id":"svg-timeline","title":"沿革时间线","sec":"sec-profile"}, ...]
  → 读 <svg_dir>/<id>.svg,插进 id 为 <sec> 的板块。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import app_editor as ed

# 底板色:verify_app_visual.py 数这个颜色的像素占比来判「图是否渲染」—— 改了判据就失效
BOARD_COLOR = "#111823"


def svg_msg(o: dict, svg: str, i: int, n: int) -> str:
    return (
        f"【插图 {i}/{n} · 逐字原样】把下面这张 SVG **内联**插入到 id 为 `{o['sec']}` 的板块里,"
        f"外面用 figure 包一层,figcaption 文案是「图 · {o['title']}」。\n"
        # 位置规则:重试 + 「放在 h2 下方」曾覆盖掉同板块先到的另一张图(2026-08-19)
        f"🔴 **位置规则(很重要)**:若该板块**已经有 figure**,把这张**追加到已有 figure 之后**;"
        f"只有该板块还没有任何 figure 时,才放在标题(h2)下方。\n"
        f"🔴 **绝不要替换或删除该板块已存在的任何 figure** —— 一个板块可以有多张图。\n"
        f"🔴 若这张 SVG **已经存在**于该板块(内容相同),直接回答「已存在,无需插入」,**不要重复插入、也不要移动位置**。\n\n"
        "硬要求:\n"
        "1. **SVG 源码逐字原样内联,一个字符都不要改**;必须保留 xmlns 与 viewBox。\n"
        f"2. 🔴 **底板色 `{BOARD_COLOR}` 一个字符都不能改** —— 它是本项目视觉验证的像素判据。\n"
        "3. 🔴 **图里的 🔴 / ⚠️ / `[中]` / 「已废」/「非实测」/「旧口径」/「不可写成承诺」等限定语"
        "必须原样保留** —— 图最容易被单独截出去引用,限定语丢了就等于把存疑值说成了实测值。\n"
        f"4. figure 样式:`background:{BOARD_COLOR};border:1px solid #30363d;border-radius:12px;padding:16px;margin:16px 0`;"
        "figcaption 样式:`margin-top:10px;font-size:12px;color:#7d8590;text-align:center`\n"
        "5. **不要把 SVG 转成图片链接、不要重画、不要简化、不要自行补写解释性副标题。**\n"
        "6. 只改这一个板块,不要动其他板块。完成后只回答:插入的 SVG 多少字符、animate 元素几个。\n\n"
        "SVG 如下:\n\n" + svg
    )


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    app_id, svgdir, planf = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    start = int(sys.argv[sys.argv.index("--start") + 1]) if "--start" in sys.argv else 1
    polls = int(sys.argv[sys.argv.index("--polls") + 1]) if "--polls" in sys.argv else ed.DEFAULT_POLLS
    plan = json.loads(planf.read_text(encoding="utf-8"))

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(ed.CDP)
        pg = ed.editor_page(b, app_id)
        if pg is None:
            print(f"✗ 找不到 app_id={app_id} 的编辑器标签")
            return 1
        if "--no-preflight" not in sys.argv:
            d = ed.read_draft(pg, app_id)
            if d is None:
                print("✗ 读不到草稿 —— 没核对板块就不发(确认要跳过时加 --no-preflight)")
                return 1
            have = [s["id"] for s in d["sections"]]
            bad = sorted({o["sec"] for o in plan if have.count(o["sec"]) != 1})
            if bad:
                print(f"✗ 这些板块在草稿里不是恰好一个:{' | '.join(bad)};草稿里有:{' | '.join(have)}")
                return 1
        n = len(plan)
        print(f"共 {n} 张 SVG,从第 {start} 张开始\n", flush=True)
        ok = 0
        pending: list[str] = []
        for i, o in enumerate(plan, 1):
            if i < start:
                continue
            f = svgdir / f"{o['id']}.svg"
            if not f.is_file():
                print(f"[{i}/{n}] {o['id']} 无文件,记为待补", flush=True)
                pending.append(o["id"])
                continue
            svg = f.read_text(encoding="utf-8")
            if BOARD_COLOR not in svg:
                print(f"[{i}/{n}] ⚠️ {o['id']} 不含底板色 {BOARD_COLOR} —— 视觉验证会判它「没渲染」", flush=True)
            print(f"[{i}/{n}] {o['id']} → {o['sec']} ({len(svg):,} 字符)", flush=True)
            r = ed.send_change(pg, svg_msg(o, svg, i, n), o["id"], polls)
            if r is None:
                print("✗ 不能继续(原因见上一行),中止(用 --start 续跑)", flush=True)
                return 1
            if r:
                ok += 1
            else:
                pending.append(o["id"])
        print(f"\n✓ 完成:落地 {ok} 张,未确认 {len(pending)} 张", flush=True)
        if pending:
            print("⚠️ 待补(先 publish 再用 verify_app_visual 查实际渲染,别直接重发):", ", ".join(pending), flush=True)
    return 0 if not pending else 3


if __name__ == "__main__":
    sys.exit(main())
