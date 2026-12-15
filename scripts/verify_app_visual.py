#!/usr/bin/env python3
"""密集逐屏截图 + 像素判据,客观验证已发布 Quick App 的图形内容是否真的渲染。

为什么需要这个:
  App 内容在 srcdoc 沙箱层,DOM 探测恒返 bodyLen:90 / svg:0 —— 截图是唯一事实源。
  但**定点抽样截图会漏检**:14 板块的门户有几万像素高,几个固定滚动位置很容易
  全部落在纯文本/表格区,从而误判"图没渲染"(2026-08-16 真实踩过,白烧两轮修复)。

判据:
  架构图底板色 #111823 与页面背景 #0d1117 只差 4 个色阶,人眼几乎分不出,
  但数像素信噪比极高 —— 实测含图屏占比 5%–30%,纯文本屏恒为 ~85 像素(噪声)。
  ⚠️ 不要用 PNG 文件大小粗筛:密集表格边框比矢量图更难压缩,会完全误导。

用法:
  uv run --with playwright --with pillow --with numpy python verify_app_visual.py \
      "<App /view/ URL 的可辨识片段>" [--screens 14] [--step 850] [--out /tmp/appviz]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

CDP_URL = "http://127.0.0.1:9445"
# 架构图底板色 #111823;容差 4 足以区分页面背景 #0d1117(见模块 docstring)
BOARD_RGB = (17, 24, 35)
TOLERANCE = 4
# 低于此占比视为"该屏无图形",实测纯文本屏 ~85 像素 ≈ 0.001%
MIN_RATIO = 0.5


def capture(url_fragment: str, screens: int, step: int, out: Path) -> list[Path]:
    """滚动整页并逐屏截图。返回截图路径列表。"""
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    shots: list[Path] = []
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(CDP_URL)
        matches = [p for p in browser.contexts[0].pages if url_fragment in (p.url or "")]
        if not matches:
            raise SystemExit(
                f"没找到 URL 含 {url_fragment!r} 的标签页。"
                f"先用 CDP HTTP `PUT {CDP_URL}/json/new?<url>` 打开它。"
            )
        # 每次 publish-app 都会 `PUT /json/new` 开新页,同一 URL 常有多个陈旧标签。
        # 必须取【最后一个】(最近打开的);取第一个会验到早已过期的渲染结果 ——
        # 2026-08-16 踩过:陈旧标签测出 0.00%,误判成"图没渲染"。
        page = matches[-1]
        if len(matches) > 1:
            print(f"⚠️ {len(matches)} 个标签匹配 {url_fragment!r},取最后一个(最新)。", file=sys.stderr)
        page.bring_to_front()
        # reload 确保拿到当前已发布版本,而不是标签里缓存的旧渲染
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(9000)
        # 鼠标必须落在内容区,否则 wheel 事件滚不到 App 的滚动容器
        page.mouse.move(1000, 500)
        for i in range(screens):
            shot = out / f"screen{i:02d}.png"
            page.screenshot(path=str(shot))
            shots.append(shot)
            page.mouse.wheel(0, step)
            page.wait_for_timeout(900)
    return shots


def board_ratio(shot: Path) -> float:
    """返回该屏中架构图底板色像素的百分比占比。"""
    import numpy as np
    from PIL import Image

    a = np.array(Image.open(shot).convert("RGB")).astype(int)
    mask = (
        (abs(a[:, :, 0] - BOARD_RGB[0]) < TOLERANCE)
        & (abs(a[:, :, 1] - BOARD_RGB[1]) < TOLERANCE)
        & (abs(a[:, :, 2] - BOARD_RGB[2]) < TOLERANCE)
    )
    return 100.0 * mask.sum() / mask.size


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("url_fragment", help="目标标签页 URL 的可辨识片段,如 /view/<Customer>-360")
    ap.add_argument("--screens", type=int, default=14, help="截多少屏(默认 14)")
    ap.add_argument("--step", type=int, default=850, help="每屏滚动像素(默认 850)")
    ap.add_argument("--out", type=Path, default=Path("/tmp/appviz"), help="截图输出目录")
    args = ap.parse_args()

    shots = capture(args.url_fragment, args.screens, args.step, args.out)

    hits = []
    print(f"{'屏':>4}  {'底板色占比':>10}  判定")
    for i, shot in enumerate(shots):
        ratio = board_ratio(shot)
        has_graphic = ratio >= MIN_RATIO
        if has_graphic:
            hits.append((i, ratio, shot))
        print(f"{i:>4}  {ratio:>9.2f}%  {'◼ 含图形' if has_graphic else '· 纯文本'}")

    print(f"\n{len(hits)} / {len(shots)} 屏含图形。")
    if hits:
        print("含图屏截图(用 Read 逐张肉眼复核构图/标签重叠):")
        for i, ratio, shot in hits:
            print(f"  {shot}  ({ratio:.2f}%)")
        return 0

    print(
        "⚠️ 全部为纯文本 —— 图形可能真的没渲染,也可能是滚动范围没覆盖到。\n"
        "   先加大 --screens/--step 确认已滚到底,再去查渲染问题。"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
