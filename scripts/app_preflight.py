"""灌 App 之前的体检:先读**编辑器里的草稿**,再决定每个板块发给谁。app_fill / app_feed_parts / app_feed_svgs 共用。

为什么(2026-12-25,修两个线上 App 时踩到):
  - App 会自行改板块 id(本地 `exec-summary` → App `judgment`)。按本地 id 说「替换」,Quick 找不到,就在页尾再加一份。
  - 编辑器里可能压着很久以前没发布的改动;这次一发布,它们会一起上线。
  - `/view` 只有已发布的内容,看不到这两件事 ⇒ 必须读草稿。
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import app_diff
import app_editor as ed


@dataclass
class Plan:
    ids: dict[str, str] = field(default_factory=dict)   # 本地 id → App 里的真实 id
    new: list[str] = field(default_factory=list)        # 草稿里还没有的
    have: list[str] = field(default_factory=list)       # 草稿里现有的板块 id
    stop: list[str] = field(default_factory=list)       # 不能发的理由;非空 = 一条都不发


def _shared(a: app_diff.Section, b: app_diff.Section) -> int:
    return sum((Counter(x.key for x in a.items) & Counter(x.key for x in b.items)).values())


def plan(local: list[app_diff.Section], draft: list[app_diff.Section], mode: str, resumed: frozenset = frozenset()) -> Plan:
    """纯函数,有单测。mode:add = 只许新增 · replace = 有就替换、没有就新增。
    resumed = 续跑时前几条已经建好的板块:它本来就该在草稿里,不算重复。"""
    have = [s.id for s in draft if s.id != app_diff.NO_ID]
    out = Plan(have=have)
    for sec in sorted({x for x in have if have.count(x) > 1}):
        out.stop.append(f"草稿里已经有重复的板块 `{sec}`,先删掉多余的那份")
    taken = {s.id for s in local} & set(have)              # id 直接对上的,不拿去配别的板块
    for src in local:
        score = {a.id: _shared(src, a) for a in draft if a.id == src.id or a.id not in taken}
        best = max(score.values(), default=0)
        found = [src.id] if src.id in have else []
        same = [i for i, n in score.items() if n and n == best and n * 2 >= len(src.items) and i not in found]
        if len(found) + len(same) > 1:
            out.stop.append(f"`{src.id}` 在草稿里有 {len(found) + len(same)} 个一样像的板块,分不清该动哪个:{' | '.join(found + same)}")
            continue
        real = (found + same or [None])[0]
        if real is None:
            out.new.append(src.id)
        elif mode == "add" and src.id not in resumed:
            out.stop.append(f"`{src.id}` 已在草稿里(叫 `{real}`),再追加会重复;要更新就用替换模式")
        elif real in out.ids.values():
            out.stop.append(f"`{src.id}` 和另一个板块都对到了草稿里的 `{real}`")
        else:
            out.ids[src.id] = real
    return out


def rename_section(body: str, sid: str) -> str:
    """片段以 `<section` 开头时,把它的 id 换成 App 里的真实 id。指令说一个 id、正文写另一个 id 时,Quick 会新建一份。纯函数。"""
    return re.sub(r'^(\s*<section\b[^>]*?\bid=)(["\'])[^"\']*\2', lambda m: f"{m[1]}{m[2]}{sid}{m[2]}", body, count=1)


def check(page, app_id: str, local: list[app_diff.Section], mode: str,
          resumed: frozenset = frozenset()) -> Plan | None:
    """读草稿、打印对应关系。返回 None = 不要继续(原因已打印)。"""
    d = ed.read_draft(page, app_id)
    if d is None:
        print("✗ 读不到编辑器里的草稿 —— 没有体检就不发。确认要跳过时加 --no-preflight", flush=True)
        return None
    if not d["published"]:
        print("⚠️ 草稿里有还没发布的改动,这次发布会把它们一起带上线。想看是哪些:app_diff.py <app_id> <原文> --draft", flush=True)
    p = plan(local, app_diff.parse(d["html"]), mode, resumed)
    print(f"体检:草稿 {len(d['sections'])} 个板块 · 对上 {len(p.ids)} 个 · 新增 {len(p.new)} 个", flush=True)
    for a, b in p.ids.items():
        if a != b:
            print(f"    {a} → App 里叫 {b}(已按这个 id 发)", flush=True)
    for why in p.stop:
        print(f"✗ {why}", flush=True)
    return None if p.stop else p


def next_step(app_id: str, src: Path) -> None:
    print(f"下一步(发布前先核对草稿):uv run --with playwright python app_diff.py {app_id} {src} --draft", flush=True)
