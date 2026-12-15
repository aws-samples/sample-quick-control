#!/usr/bin/env python3
"""往指定 Quick Space 上传文件,并【轮询校验文件真的出现在列表里】。

为什么不能只调 set_input_files:
  2026-08-16 实测,`set_input_files` 返回成功 ≠ 文件上传成功。曾出现连续两个文件
  都打印 OK、但 Space 列表里根本没有的情况(静默失败);批量传 3 个也只成功 1 个。
  所以本脚本每传一个都轮询列表直到出现该文件名,超时即报失败——绝不假设成功。

三个坑(都踩过):
  1. 页面上有 **3 个** input[type=file],必须用 id 精确取
     `#qbiz-space-knowledge-browse-file-input`(知识库文件);另两个是文件夹输入
     和聊天附件输入,传错了不会报错、只是没反应。
  2. **一次只传一个**。多文件一起传会静默丢文件。
  3. 上传前要先点 Add → 上传文件,让隐藏 input 挂载。

用法:
  uv run --with playwright python space_upload.py <space_id> <file> [file2 ...]
  # 逐个上传并校验;任一失败以非零码退出
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

CDP_URL = "http://127.0.0.1:9445"
FILE_INPUT_ID = "#qbiz-space-knowledge-browse-file-input"
from web_urls import SPACES_BASE as BASE  # noqa: E402  URL 约定的唯一来源
# ~1MB 的 HTML 实测需 >120s 才出现在列表(两次假阴性的直接原因)
VERIFY_TIMEOUT_S = 300


def _present(listing, name: str) -> bool:
    """文件是否已在列表里。`listing` 可以是名字集合(_listed 的返回)或整页文本。

    ⚠️ 2026-09-06 连踩三次,依次是:
    1. `name in listing` 精确匹配 → 964KB 文件上传成功却判失败。
       **真因不是匹配方式,是 VERIFY_TIMEOUT_S=120 太短** —— ~1MB 的 HTML
       需要 >120s 才出现在列表(那份后来自己出现了)。已改 300s。
    2. 改成「前缀 in 全页 and 后缀 in 全页」→ **假阳性**:前缀命中同目录旧文件
       `Acme_360Portal.html`,后缀命中页面别处,不存在也报存在。
    3. 忘了 `_listed()` 返回 **set** 而非 str → `.splitlines()` AttributeError。
    ⇒ 现版:两种输入都接受;逐条比对;省略号只在**同一条**上还原。
    """
    if isinstance(listing, str):
        items = [l.strip() for l in listing.splitlines() if l.strip()]
    else:
        items = [str(x).strip() for x in listing if str(x).strip()]
    for line in items:
        if line == name:
            return True
        parts = re.split(r"\.{3}|\u2026", line, maxsplit=1)
        if len(parts) == 2:
            head, tail = parts
            if head and tail and name.startswith(head) and name.endswith(tail):
                return True
    return False


def _listed(page) -> set[str]:
    """当前 Space 列表里已渲染的文件名集合。"""
    return set(
        page.evaluate(
            """() => [...document.querySelectorAll('tr')]
                 .map(r => (r.innerText || '').split('\\t')[0].trim())
                 .filter(n => /\\.[a-z0-9]{2,5}$/i.test(n))"""
        )
    )


def upload_one(page, path: Path) -> bool:
    """传一个文件并轮询校验。返回是否确认落地。"""
    before = _listed(page)
    if _present(before, path.name):
        print(f"  ⚠️  {path.name} 已存在,跳过(要替换请先删除)")
        return True

    page.get_by_role("button", name="Add", exact=False).first.click(timeout=10000)
    page.wait_for_timeout(1200)
    page.get_by_text("上传文件", exact=False).first.click(timeout=5000)
    page.wait_for_timeout(1500)

    page.locator(FILE_INPUT_ID).set_input_files(str(path), timeout=30000)

    deadline = time.time() + VERIFY_TIMEOUT_S
    while time.time() < deadline:
        page.wait_for_timeout(4000)
        if _present(_listed(page), path.name):
            print(f"  ✓ {path.name} 已确认出现在列表")
            return True
    print(f"  ✗ {path.name} 上传后 {VERIFY_TIMEOUT_S}s 内未出现在列表 —— 判定失败")
    return False


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    space_id, files = sys.argv[1], [Path(a) for a in sys.argv[2:]]
    missing = [f for f in files if not f.is_file()]
    if missing:
        print("以下文件不存在:", *(str(m) for m in missing), sep="\n  ")
        return 2

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(CDP_URL)
        pages = [p for p in browser.contexts[0].pages if "quicksight" in (p.url or "")]
        if not pages:
            print("没有 quicksight 标签页")
            return 1
        page = pages[-1]
        if f"/spaces/{space_id}" not in (page.url or ""):
            page.goto(BASE + space_id, wait_until="domcontentloaded")
        else:
            # 已在该 Space 页时也必须 reload —— 否则读到的是过期 DOM,
            # 刚删掉的文件仍会被判成"已存在"而跳过上传(2026-08-17 踩过)
            page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(12000)
        page.bring_to_front()

        ok = True
        for f in files:                      # 逐个,不批量
            print(f"上传 {f.name} ({f.stat().st_size:,} B)")
            if not upload_one(page, f):
                ok = False
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
