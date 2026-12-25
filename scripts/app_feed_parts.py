#!/usr/bin/env python3
"""按 `_ORDER.json` 把【已切分的】板块片段逐条灌进 Quick App;附带 `split` 子命令切超长板块。

与 `app_fill.py` 的区别:app_fill 一条消息 = 一个完整 section;本脚本允许**一个 section 拆成多条**
(正文分段 + 每张图单独一条),因为实测:
  - 单条消息上限约 **24–30K 字符**:成功落地的最大 23,755;32,515 字符连 900s 都不涨版本号。
  - 按 `<h3>` 边界切成 14.6K + 17.9K 两段后,各 280–360s 顺利落地(2026-08-18)。
  - 图不能切(切了 SVG 就坏),所以图必须独立成条。

## `_ORDER.json`(由内容仓生成;本 skill 只消费)

    {"version": "2026-09-06_01",
     "parts": [{"sid": "sec-x", "file": "sec-x__text.html", "kind": "text", "chars": 14847},
               {"sid": "sec-x", "file": "sec-x__fig1.html", "kind": "fig",  "chars": 7302}, ...]}

  同一 sid 的第一条 text = 建板块(或替换);后续 text = 续写到末尾;fig = 追加到该板块已有内容之后。

## 用法

    # 灌入
    uv run --with playwright python app_feed_parts.py feed <app_id> <feed_dir> [--start N] [--polls N] [--replace-first | --prepend] [--no-preflight]
    # 切一个超长板块(纯本地,不连浏览器):写出 <out_dir>/<sid>__text<k>.html 并打印 parts 片段
    uv run python app_feed_parts.py split <section.html> <out_dir> [--max 24000]
    # 校验 _ORDER.json(文件在不在、有没有超长条)
    uv run python app_feed_parts.py check <feed_dir>

  --replace-first:已存在的 App,每个板块的首条 text 用「有则整块替换,无则追加」。
      发之前会先读草稿,把本地 id 换成 App 里的真实 id(App 会自己改名);对不上号就新增。
  --prepend:插到页面最前(版本横幅用)。
  --no-preflight:不读草稿直接发(只在草稿读不出来、又确认没有重复时用)。

  灌完先核对草稿、再发布:app_diff.py <app_id> <feed_dir> --draft
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MAX_CHARS = 24000        # 单条消息安全上限(实测成功最大 23,755)
SPLIT_POLLS = 30         # 30×20s = 10 分钟/条;分段条体量大,比默认放宽

HARD_RULES = """

硬要求:
1. **逐字复制,一个字都不要改、不要精简、不要摘要、不要补充。** 这是已定稿内容。
2. 表格必须是真正的 `<table>` 元素,**不能降级成文字列表或段落**。
3. inline style 全部保留(深色主题)。section 的 id 保留原样。
4. 凡「两套口径并列」「待核实」「素材未覆盖」「不可写成」「已废」「⚠️」等**限定语必须原样保留** —— 删掉它们会让读者误读。
5. 只处理这一条,**不要动其他板块**。
6. 完成后只回答:写入了多少字符、多少个 `<table>`、多少个 `<svg>`。

HTML 如下:

"""

_NAV = "(**必须是 `<a>` + `href`,不要用 div 或 button**)"


def instruction(sid: str, kind: str, first_text: bool, mode: str) -> str:
    """一条片段的指令文字。mode ∈ append | replace | prepend。纯函数,有单测。"""
    if kind == "fig":
        return (f"把下面这个 `<figure>`(内含一张原生 SVG)**逐字原样**插入到 id 为 `{sid}` 的 section 内、"
                f"**紧跟在该 section 已有内容之后**。SVG 里每一个元素、每一条 `<animate>`、"
                f"每一段 `<text>` 都必须一字不改 —— 图脱离正文被单独引用时,丢掉的限定语没人补得回来。")
    if not first_text:
        return (f"把下面的 HTML **逐字原样续写**到 id 为 `{sid}` 的 section **末尾**(这是该板块的后续片段,"
                f"上一条已经建好该 section)。**不要新建 section、不要重复已有内容、不要动其他板块**。")
    if mode == "replace":
        # 整块替换同时清掉旧图 —— 让终态确定,后续 fig 条再插新图
        return (f"如果应用程序里**已存在** id 为 `{sid}` 的 section,就把它**整块替换**成下面的 HTML"
                f"(**连同该 section 内原有的 figure / SVG 一起替换掉**,旧图不要保留);"
                f"如果不存在,就在**末尾追加**一个新 section,id 用 `{sid}`。"
                f"两种情况都要确保左侧导航有对应的 `<a href=\"#{sid}\">` 锚点条目{_NAV},没有就加上。"
                f"⚠️ 页面里最终只能有**一个** id 为 `{sid}` 的 section。")
    if mode == "prepend":
        return (f"在应用程序**最前面**插入一个新的 section(放在当前第一个 section 之前、标题区之后),"
                f"id 用 `{sid}`,内容为下面的 HTML **逐字原样**,"
                f"并在左侧导航**最顶部**加一个 `<a href=\"#{sid}\">` 锚点条目{_NAV}。"
                f"⚠️ 如果已存在 id 为 `{sid}` 的 section,就把它整块替换掉,不要产生第二个。")
    return (f"在应用程序**末尾追加**一个新的 section,id 用 `{sid}`,内容为下面的 HTML **逐字原样**,"
            f"并在左侧导航加一个 `<a href=\"#{sid}\">` 锚点条目{_NAV}。")


def message(part: dict, body: str, ver: str, i: int, n: int, first_text: bool, mode: str) -> str:
    head = f"【逐字写入 · 第 {i}/{n} 条 · 严禁摘要】版本 {ver}\n\n"
    return head + instruction(part["sid"], part["kind"], first_text, mode) + HARD_RULES + body


def split_at_h3(html: str, max_chars: int = MAX_CHARS) -> list[str]:
    """把一个 `<section …>…</section>` 按 `<h3` 边界切成每段 ≤ max_chars 的片段。纯函数,有单测。

    规则(来自 2026-08-18 实测):按小节边界切,**绝不按字符硬切**(会切断表格);
    每次取最接近中点的 h3 二分,递归到都不超限。首段保留 `<section …>` 开标签并补 `</section>`
    使其自成完整片段;后续段是**要续写进该 section 的内容**,不带 section 标签。
    某段内已无 h3 可切而仍超限 → 原样返回并由调用方告警(不硬切)。
    """
    body = html.strip()
    m_open = re.match(r"<section\b[^>]*>", body)
    if not m_open or not body.endswith("</section>"):
        raise ValueError("split_at_h3: 输入必须是一个完整的 <section …>…</section>")
    open_tag, inner = m_open.group(0), body[m_open.end():-len("</section>")]

    def bisect(chunk: str) -> list[str]:
        if len(chunk) <= max_chars:
            return [chunk]
        cuts = [m.start() for m in re.finditer(r"<h3\b", chunk) if m.start() > 0]
        if not cuts:
            return [chunk]
        mid = len(chunk) // 2
        c = min(cuts, key=lambda x: abs(x - mid))
        return bisect(chunk[:c]) + bisect(chunk[c:])

    pieces = bisect(inner)
    out = [open_tag + pieces[0] + "</section>"]
    out += [p.strip("\n") for p in pieces[1:]]
    return out


def cmd_split(src: Path, out: Path, max_chars: int) -> int:
    html = src.read_text(encoding="utf-8")
    sid_m = re.match(r'\s*<section\b[^>]*\bid="([^"]+)"', html)
    sid = sid_m.group(1) if sid_m else src.stem
    pieces = split_at_h3(html, max_chars)
    out.mkdir(parents=True, exist_ok=True)
    parts = []
    for k, p in enumerate(pieces, 1):
        name = f"{sid}__text{k}.html"
        (out / name).write_text(p, encoding="utf-8")
        parts.append({"sid": sid, "file": name, "kind": "text", "chars": len(p)})
        flag = "  ⚠️ 仍超限(段内无 <h3> 可切,需手工处理)" if len(p) > max_chars else ""
        print(f"  {name:40s} {len(p):7,d} 字符{flag}")
    print(json.dumps(parts, ensure_ascii=False, indent=1))
    return 0 if all(len(p) <= max_chars for p in pieces) else 3


def load_order(feed: Path) -> tuple[str, list[dict]]:
    meta = json.loads((feed / "_ORDER.json").read_text(encoding="utf-8"))
    return meta["version"], meta["parts"]


def cmd_check(feed: Path) -> int:
    ver, parts = load_order(feed)
    bad = 0
    for p in parts:
        f = feed / p["file"]
        if not f.is_file():
            print(f"  🔴 缺文件 {p['file']}"); bad += 1; continue
        n = len(f.read_text(encoding="utf-8"))
        if n > MAX_CHARS:
            print(f"  ⚠️ {p['file']} {n:,} 字符 > {MAX_CHARS:,}(先 split)"); bad += 1
    print(f"版本 {ver} · {len(parts)} 条 · {'✅ 通过' if not bad else f'🔴 {bad} 处问题'}")
    return 0 if not bad else 1


def cmd_feed(app_id: str, feed: Path, start: int, polls: int, mode: str, preflight: bool = True) -> int:
    import app_diff
    import app_editor as ed
    import app_preflight as pf
    ver, parts = load_order(feed)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(ed.CDP)
        pg = ed.editor_page(b, app_id)
        if pg is None:
            print(f"✗ 找不到 app_id={app_id} 的编辑器标签"); return 1
        print(f"\n共 {len(parts)} 条,从第 {start} 条开始 · 版本 {ver} · 模式 {mode}\n", flush=True)
        ids: dict[str, str] = {}
        if preflight:
            before = frozenset(p["sid"] for p in parts[:start - 1])      # 续跑时已经建好的板块
            got = pf.check(pg, app_id, app_diff.load_source(feed), "add" if mode == "append" else "replace", before)
            if got is None:
                return 1
            ids = got.ids
        seen: set[str] = set()
        ok = 0
        pending: list[str] = []
        for i, part in enumerate(parts, 1):
            first = part["kind"] == "text" and part["sid"] not in seen
            if part["kind"] == "text":
                seen.add(part["sid"])     # 跳过的条也要登记,否则 --start 续跑会把续写段当首段
            if i < start:
                continue
            sid = ids.get(part["sid"], part["sid"])
            body = pf.rename_section((feed / part["file"]).read_text(encoding="utf-8"), sid)
            part = {**part, "sid": sid}
            print(f"[{i}/{len(parts)}] {part['file']} ({len(body):,} 字符 · {part['kind']})", flush=True)
            r = ed.send_change(pg, message(part, body, ver, i, len(parts), first, mode), part["file"], polls)
            if r is None:
                print("✗ 不能继续(原因见上一行),中止(用 --start 续跑)", flush=True); return 1
            if r:
                ok += 1
            else:
                pending.append(part["file"])
        print(f"\n✓ 落地 {ok} 条,未确认 {len(pending)} 条", flush=True)
        if pending:
            print("⚠️ 版本未递增(publish 后读 /view/ 复查再决定重发):", ", ".join(pending), flush=True)
        pf.next_step(app_id, feed)
    return 0 if not pending else 3


def _flag(name: str) -> str | None:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def main() -> int:
    a = sys.argv[1:]
    if not a:
        print(__doc__); return 2
    if a[0] == "split" and len(a) >= 3:
        return cmd_split(Path(a[1]), Path(a[2]), int(_flag("--max") or MAX_CHARS))
    if a[0] == "check" and len(a) >= 2:
        return cmd_check(Path(a[1]))
    if a[0] == "feed" and len(a) >= 3:
        if "--replace-first" in a and "--prepend" in a:
            print("✗ --replace-first 与 --prepend 互斥"); return 2
        mode = "replace" if "--replace-first" in a else "prepend" if "--prepend" in a else "append"
        return cmd_feed(a[1], Path(a[2]), int(_flag("--start") or 1), int(_flag("--polls") or SPLIT_POLLS), mode,
                        preflight="--no-preflight" not in a)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
