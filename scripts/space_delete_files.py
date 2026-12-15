#!/usr/bin/env python3
"""按文件名删除 Quick Space 里的知识库文件 —— **替换同名文件的前置步骤**。

为什么需要:`space_upload.py` 遇到同名文件会**跳过而不是覆盖**,所以「更新 Space 里的某个文件」
必须先删旧再传新。

两个实测坑:
  1. **行内菜单偶发不渲染** —— 2026-08-18 实测两个文件都是**第 2 次尝试**才删掉。本脚本内置 3 次重试。
  2. **删除确认框点中文「删除」即可**,不需要输入确认词(与删整个 Space 不同)。

⚠️ 这是**破坏性操作**。本脚本:① 只删命令行显式点名的文件名 ② 删前打印完整列表
③ 每次删完 reload 核对 ④ 结束时打印「被删掉的」清单。用前请确认本地有原件。

用法:
  uv run --with playwright python space_delete_files.py <space_id> <filename> [filename2 ...]
"""

import sys
from playwright.sync_api import sync_playwright
SPACE=sys.argv[1]; TARGETS=sys.argv[2:]
from web_urls import SPACES_BASE as BASE  # noqa: E402  URL 约定的唯一来源
def listing(pg):
    return pg.evaluate("""()=>[...document.querySelectorAll('tr')]
        .map(r=>(r.innerText||'').split('\\t')[0].trim())
        .filter(n=>/\\.[a-z0-9]{2,5}$/i.test(n))""")
with sync_playwright() as pw:
    b=pw.chromium.connect_over_cdp("http://127.0.0.1:9445")
    pgs=[p for p in b.contexts[0].pages if SPACE in (p.url or "")]
    pg=pgs[-1] if pgs else b.contexts[0].new_page()
    if not pgs: pg.goto(BASE+SPACE, wait_until="domcontentloaded", timeout=90000)
    else: pg.reload(wait_until="domcontentloaded")
    pg.bring_to_front(); pg.wait_for_timeout(16000)
    before=listing(pg)
    print(f"删除前 Space 内 {len(before)} 个文件", flush=True)
    for t in TARGETS:
        if t not in before:
            print(f"  ⚠️ {t} 不在列表,跳过删除", flush=True); continue
        ok=False
        for attempt in range(3):
            r=pg.evaluate("""(name)=>{
                const row=[...document.querySelectorAll('tr')].find(r=>(r.innerText||'').includes(name));
                if(!row) return 'no-row';
                const btn=row.querySelector('[aria-label="More actions"],[aria-label="更多操作"]');
                if(!btn) return 'no-menu-btn';
                btn.click(); return 'menu-opened';}""", t)
            pg.wait_for_timeout(2500)
            r2=pg.evaluate("""()=>{const d=[...document.querySelectorAll('[role=menuitem],li,button')]
                .find(x=>/^(Delete|删除)$/.test((x.innerText||'').trim()));
                if(!d) return 'no-delete'; d.click(); return 'delete-clicked';}""")
            pg.wait_for_timeout(3000)
            r3=pg.evaluate("""()=>{for(const d of document.querySelectorAll('[role=dialog]')){
                const b=[...d.querySelectorAll('button')].find(x=>/^(删除|Delete)$/.test((x.innerText||'').trim()));
                if(b){b.click(); return 'confirmed';}} return 'no-confirm';}""")
            print(f"  {t}: {r} / {r2} / {r3}", flush=True)
            pg.wait_for_timeout(8000)
            pg.reload(wait_until="domcontentloaded"); pg.wait_for_timeout(14000)
            if t not in listing(pg): print(f"  ✓ {t} 已删除", flush=True); ok=True; break
            print(f"  ⚠️ 第 {attempt+1} 次未删掉,重试", flush=True)
        if not ok: print(f"  ✗ {t} 删除失败", flush=True)
    after=listing(pg)
    print(f"\n删除后 Space 内 {len(after)} 个文件")
    print("被删掉的:", sorted(set(before)-set(after)))
