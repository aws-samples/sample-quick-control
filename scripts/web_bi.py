#!/usr/bin/env python3
"""web_bi.py — 网页版的控制面板与数据集,只读:有哪些工作表、上面写了什么、存成 PDF、数据集有哪些列。

由 chrome_as.py 分发。改控制面板 / 数据集走 quick_api.py(官方 API,有版本和冲突检查),不在界面上点。
"""
from __future__ import annotations

import json
import os
import re
import time

import area_engine as ae
from web_urls import WEB_BASE

EXPORT = "[data-automation-id=analysis_navbar_export]"
JS_SHEETS = """() => [...document.querySelectorAll('[data-automation-id=sheetTabsContainer] [role=tab]')].map(e => e.innerText.trim())"""
JS_SHEET_TEXT = """() => { const e = document.querySelector('[data-automation-id=sheetBody]'); return e ? e.innerText : '' }"""
JS_HREF = """n => { const r=document.querySelector(`[data-qc-row="${n}"]`); const a=r && (r.matches('a[href]') ? r : r.querySelector('a[href]')); return a ? a.href : null }"""


def tidy(text: str) -> list[str]:
    """工作表文字:去空行、去给读屏软件的提示、去紧挨着的重复(纯函数)。"""
    out: list[str] = []
    for x in (t.strip() for t in text.split("\n")):
        if x and not re.search(r"^自定义视觉对象内容|^Custom visual content|箭头键|arrow keys", x) and (not out or out[-1] != x):
            out.append(x)
    return out


def columns(text: str) -> list[tuple[str, str]]:
    """数据集「摘要」页的文字 → [(列名, 类型)]。列名和类型是紧挨着的两行(纯函数)。"""
    kinds = {"string", "integer", "decimal", "date", "datetime", "boolean", "json", "字符串", "整数", "小数", "日期", "布尔值"}
    xs = [t.strip() for t in text.split("\n") if t.strip()]
    return [(xs[i], xs[i + 1]) for i in range(len(xs) - 1) if xs[i + 1].lower() in kinds and xs[i].lower() not in kinds]


def _open(pg, area: str, name: str) -> None:
    """按完整名字进详情页。用链接地址跳转:列表是虚拟滚动的,行会重建,点击容易落空。"""
    pg.goto(WEB_BASE + area, wait_until="domcontentloaded")
    i = ae.locate(pg, name)
    href = pg.evaluate(JS_HREF, i)
    if not href:
        raise ae.AreaError(f"『{name}』这一行没有链接,进不去")
    pg.goto(href, wait_until="domcontentloaded")


def _open_dashboard(pg, name: str, sheet: str | None) -> list[str]:
    _open(pg, "dashboards", name)
    try:
        pg.locator(EXPORT).wait_for(state="visible", timeout=60000)
    except Exception as e:
        raise ae.AreaError(f"60 秒内控制面板没有打开({type(e).__name__})", 5) from e
    sheets = pg.evaluate(JS_SHEETS)
    if sheet:
        if sheets.count(sheet) != 1:
            raise ae.AreaError(f"没有唯一的工作表『{sheet}』;有:{' | '.join(sheets)}", 2)
        tab = pg.locator("[data-automation-id=sheetTabsContainer] [role=tab]").nth(sheets.index(sheet))
        tab.evaluate("e => e.click()")
        pg.wait_for_timeout(1500)
        if pg.evaluate("() => document.querySelector('[data-automation-id=selectedTab_sheet_name]')?.innerText.trim()") != sheet:
            raise ae.AreaError(f"点了『{sheet}』,没有切过去")
    return sheets


def _settled_text(pg) -> list[str]:
    """图表一个个画出来:内容连续 3 次不变才算齐。"""
    prev, calm = None, 0
    for _ in range(40):
        pg.wait_for_timeout(1500)
        now = tidy(pg.evaluate(JS_SHEET_TEXT))
        calm = calm + 1 if now and now == prev else 0
        prev = now
        if calm >= 3:
            return now
    raise ae.AreaError("60 秒内工作表内容没有稳定下来", 5)


def dashboard(pg, name: str, sheet: str | None, as_json: bool) -> None:
    sheets = _open_dashboard(pg, name, sheet)
    text = _settled_text(pg)
    if as_json:
        print(json.dumps({"name": name, "sheets": sheets, "sheet": sheet or (sheets[0] if sheets else None), "text": text}, ensure_ascii=False))
        return
    print("工作表:" + (" | ".join(sheets) or "(只有一张)"))
    print("\n".join(text))


def dashboard_pdf(pg, name: str, path: str | None, sheet: str | None) -> None:
    """点「生成 PDF」,听页面自己轮询的导出任务,好了就取文件。默认存当前工作表。"""
    slug = re.sub(r"[^\w.-]+", "-", name)[:60]
    path = os.path.expanduser(path or f"~/Downloads/{slug}-{time.strftime('%Y%m%d-%H%M%S')}.pdf")
    if os.path.exists(path):
        raise ae.AreaError(f"{path} 已存在,不覆盖", 2)
    jobs: list[str] = []

    def hear(r) -> None:
        if "/snapshot-jobs" in r.url and r.request.method == "GET":
            try:
                jobs.append(str(r.json().get("JobStatus") or ""))
            except Exception as e:   # 应答体可能已被浏览器回收:留痕,等下一次轮询
                jobs.append(f"unreadable:{type(e).__name__}")

    _open_dashboard(pg, name, sheet)
    _settled_text(pg)
    pg.on("response", hear)
    pg.locator(EXPORT).evaluate("e => e.click()")
    item = pg.locator("[data-automation-id=analysis_navbar_export_download_pdf]")
    item.wait_for(state="attached", timeout=8000)
    item.evaluate("e => e.click()")
    ready = pg.locator("[data-automation-id=export_to_pdf_toast_download_now_button]")
    for _ in range(120):
        pg.wait_for_timeout(1500)
        if job_failed(jobs[-1] if jobs else ""):
            raise ae.AreaError(f"Quick 导出失败:{jobs[-1]}")
        if ready.count():
            break
    else:
        raise ae.AreaError(f"180 秒内没有导出完(最后状态:{jobs[-1] if jobs else '没有应答'})", 5)
    # 「下载」会用新窗口打开一次性地址:接住地址自己取,不留下载栏和弹窗
    pg.evaluate("() => { window.__qco = window.open; window.__qcu = null; window.open = u => { window.__qcu = String(u); return null } }")
    try:
        ready.first.evaluate("e => (e.closest('button') || e).click()")
        url = None
        for _ in range(40):
            pg.wait_for_timeout(500)
            url = pg.evaluate("() => window.__qcu")
            if url:
                break
    finally:
        pg.evaluate("() => { window.open = window.__qco; delete window.__qco; delete window.__qcu }")
    if not url or not url.startswith("https://"):
        raise ae.AreaError("导出好了,但点「下载」后没拿到文件地址")
    body = pg.context.request.get(url).body()
    if not body.startswith(b"%PDF"):
        raise ae.AreaError("拿到的文件不是 PDF")
    with open(path, "wb") as fh:
        fh.write(body)
    print(f"✓ {name} → {path}({len(body) // 1024} KB)")


def job_failed(status: str) -> bool:
    return status.upper() in ("FAILED", "ERROR", "CANCELLED")


def dataset(pg, name: str, as_json: bool) -> None:
    _open(pg, "data", name)
    prev = None
    for _ in range(40):
        pg.wait_for_timeout(1000)
        got = columns(pg.evaluate("() => (document.querySelector('main')||document.body).innerText"))
        if got and got == prev:
            break
        prev = got
    else:
        raise ae.AreaError("40 秒内没读到列(可能没有查看权限)")
    more = re.search(r"(?:列|Columns)\s*\((\d+)\)", pg.evaluate("() => (document.querySelector('main')||document.body).innerText"))
    total = int(more[1]) if more else len(got)
    if as_json:
        print(json.dumps({"name": name, "columns": [{"name": n, "type": t} for n, t in got], "total": total}, ensure_ascii=False))
        return
    print("\n".join(f"{n}\t{t}" for n, t in got))
    if total > len(got):
        print(f"(共 {total} 列,本页显示 {len(got)})")


def dispatch(pg, c: str, a: list[str]) -> None:
    def val(flag: str) -> str | None:
        return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else None
    sheet = val("--sheet")
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--sheet")]
    if not pos:
        raise ae.AreaError(f'用法: {c} "<完整名字>"', 2)
    if c == "dashboard":
        dashboard(pg, pos[0], sheet, "--json" in a)
    elif c == "dashboard-pdf":
        dashboard_pdf(pg, pos[0], pos[1] if len(pos) > 1 else None, sheet)
    elif c == "dataset":
        dataset(pg, pos[0], "--json" in a)
