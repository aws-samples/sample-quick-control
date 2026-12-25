#!/usr/bin/env python3
"""App 与本地原文**逐条**核对:缺了哪条、改了哪条、重了哪条。只读,不发消息、不改 App。

  uv run --with playwright python app_diff.py <app_id> <原文.html | sections 目录> [--draft] [--counts] [--limit N] [--json 文件]

  原文:一个 HTML 文件,或 app_fill / app_feed_parts 用的目录(_ORDER.txt / _ORDER.json)
  --draft    核对编辑器里的草稿(还没发布的);不加 = 核对已发布页。灌完先核对草稿,对了再发布

  --counts   只打印条数,不打印内容(内容敏感时用;--json 文件里仍有全文)
  --limit N  每个板块每类最多列几条(默认 5)

为什么不用字数比(2026-12-25):以前的「保真度 97.5%」= 线上字数 ÷ 本地字数。它答不出缺的是哪一句;一处漏、一处重
会互相抵消(实测出现过 107%);两边取字的方法不同时,差值里还混着量法误差。⇒ 改成把两边都拆成「条」
(标题 / 段落 / 列表项 / 表格单元格 / 图里的文字)逐条配对,结果是一张清单,清单空了才叫一致。

两边的 HTML 由同一个解析器拆条,不经 innerText —— 折叠起来的内容也算,没有量法误差。
空白不计;标点、数字、大小写都计。

退出码:0 缺 / 改 / 重 / 多都是 0 · 1 有差异 · 2 用法错 · 3 读不到 App(≠ 有差异)
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

BLOCKS = {"address", "article", "aside", "blockquote", "caption", "dd", "details", "div", "dl", "dt", "figcaption", "figure",
          "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "li", "main", "nav", "ol", "p", "pre", "section",
          "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul", "text", "svg", "button", "title", "desc"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIP = {"script", "style", "template", "noscript"}
KINDS = {"td": "单元格", "th": "单元格", "text": "图中文字", **{f"h{i}": "标题" for i in range(1, 7)}}
CHANGED_RATIO = 0.6          # 剩下的两条相似到这个程度 = 同一条被改过;再低就算一缺一多
NO_ID = "-"
_QUOTES = str.maketrans("“”„‟‘’‚‛", "\"\"\"\"''''")


@dataclass(frozen=True)
class Item:
    kind: str
    text: str

    @property
    def key(self) -> str:
        """比对用:去掉全部空白与零宽字符,其余一个字都不放过。"""
        return re.sub(r"[\s\u200b-\u200d\ufeff]+", "", self.text)


@dataclass
class Section:
    id: str
    items: list[Item] = field(default_factory=list)
    tables: int = 0
    svgs: int = 0


class _Parser(HTMLParser):
    """把 HTML 拆成 [Section]。嵌套的 section 归到最外层那个;section 之外的(导航、页脚)不收。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[Section] = []
        self.stack: list[str] = []
        self.buf: list[str] = []

    @property
    def _inside(self) -> bool:
        return "section" in self.stack

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if not text or not self._inside:
            return
        near = next((t for t in reversed(self.stack) if t in KINDS), "")
        self.out[-1].items.append(Item(KINDS.get(near, "正文"), text))

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in BLOCKS:
            self._flush()
        if tag == "br":
            self.buf.append(" ")
        if tag == "section" and not self._inside:
            self.out.append(Section(dict(attrs).get("id") or NO_ID))
        if self._inside or tag == "section":
            self.out[-1].tables += tag == "table"
            self.out[-1].svgs += tag == "svg"
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.stack:
            return                                    # 多余的结束标签:浏览器也忽略
        if tag in BLOCKS:
            self._flush()
        while self.stack.pop() != tag:                # 省略了结束标签的(<li>、<td>)一并收掉
            pass

    def handle_data(self, data: str) -> None:
        if not SKIP & set(self.stack):
            self.buf.append(data)


def parse(html: str) -> list[Section]:
    p = _Parser()
    p.feed(html)
    p.close()
    p._flush()
    return p.out


def pair(src: list[Section], app: list[Section]) -> list[tuple[Section | None, list[Section]]]:
    """[(原文板块, App 里对应的板块们)]。先按 id;App 会自行改板块 id,剩下的按共同条目最多的配。

    同 id 出现两次 ⇒ 都配给同一个原文板块,第二份会整份显示为「重复」。配不上的 App 板块 ⇒ (None, [它])。
    """
    left = list(app)
    got: dict[int, list[Section]] = {}
    for i, s in enumerate(src):
        got[i] = [a for a in left if s.id != NO_ID and a.id == s.id]
        left = [a for a in left if not any(a is g for g in got[i])]
    for a in list(left):
        keys = Counter(x.key for x in a.items)
        scores = [(sum((keys & Counter(x.key for x in s.items)).values()), i) for i, s in enumerate(src)]
        best, i = max(scores, default=(0, -1))
        if best and best * 2 >= min(len(a.items), len(src[i].items)):
            got[i].append(a)
            left = [x for x in left if x is not a]
    return [(s, got[i]) for i, s in enumerate(src)] + [(None, [a]) for a in left]


def compare(src: list[Item], app: list[Item]) -> dict[str, list]:
    """逐条配对(纯函数):{same, missing, changed, dup, extra}。same 是条数,其余是清单。

    先配一字不差的;剩下的里,相似的算「改动」,原文里有、只是多出来的算「重复」。
    """
    pool = Counter(x.key for x in app)
    miss = []
    for x in src:
        if pool[x.key]:
            pool[x.key] -= 1
        else:
            miss.append(x)
    rest = []
    for x in reversed(app):                           # 从后往前认领:重复的那份通常追加在后面
        if pool[x.key]:
            pool[x.key] -= 1
            rest.append(x)
    rest.reverse()
    known = {x.key for x in src}
    dup, extra = [x for x in rest if x.key in known], [x for x in rest if x.key not in known]
    # 文字一字不差、只是分条方式不同(一段拆成两段 / 两段并成一段):连续几条拼起来相等就算一致
    _regroup(miss, extra)
    _regroup(extra, miss)
    changed, missing = [], []
    for x in miss:
        best = max(extra, key=lambda y: _ratio(x.key, y.key), default=None)
        if best is not None and _ratio(x.key, best.key) >= CHANGED_RATIO:
            changed.append((x, best))
            extra = [y for y in extra if y is not best]
        else:
            missing.append(x)
    return {"same": len(src) - len(changed) - len(missing), "missing": missing, "changed": changed, "dup": dup, "extra": extra}


def only_punct(a: Item, b: Item) -> bool:
    """只差引号样式 / 全半角。真机上 Quick 会悄悄把弯引号写成直引号、半角括号写成全角(2026-12-25)。"""
    return a.key != b.key and unicodedata.normalize("NFKC", a.key.translate(_QUOTES)) == unicodedata.normalize("NFKC", b.key.translate(_QUOTES))


def _ratio(a: str, b: str) -> float:
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return m.ratio() if m.real_quick_ratio() >= CHANGED_RATIO and m.quick_ratio() >= CHANGED_RATIO else 0.0


def _regroup(whole: list[Item], bits: list[Item]) -> None:
    """whole 里的某条 == bits 里连续几条拼起来 ⇒ 两边都划掉(就地改)。"""
    for w in list(whole):
        for i in range(len(bits)):
            j, acc = i, ""
            while j < len(bits) and len(acc) < len(w.key):
                acc += bits[j].key
                j += 1
            if acc == w.key:
                del bits[i:j]
                whole.remove(w)
                break


def diff(src: list[Section], app: list[Section]) -> list[dict]:
    rows = []
    for s, found in pair(src, app):
        items = [x for a in found for x in a.items]
        r = compare(s.items if s else [], items)
        rows.append({"id": s.id if s else found[0].id, "in_source": s is not None, "copies": len(found),
                     "total": len(s.items) if s else 0, **r,
                     "tables": (s.tables if s else 0, sum(a.tables for a in found)),
                     "svgs": (s.svgs if s else 0, sum(a.svgs for a in found))})
    return rows


def totals(rows: list[dict]) -> dict[str, int]:
    n = {k: sum(len(r[k]) for r in rows) for k in ("missing", "changed", "dup", "extra")}
    n["punct"] = sum(only_punct(a, b) for r in rows for a, b in r["changed"])
    return {"total": sum(r["total"] for r in rows), "same": sum(r["same"] for r in rows), **n}


def is_clean(rows: list[dict]) -> bool:
    t = totals(rows)
    return not (t["missing"] or t["changed"] or t["dup"] or t["extra"]) and all(
        r["tables"][0] == r["tables"][1] and r["svgs"][0] == r["svgs"][1] for r in rows)


def join_parts(feed: Path) -> dict[str, str]:
    """app_feed_parts 的目录 → {板块 id: 拼回去的完整 HTML}。后续片段与图都接在该板块末尾。"""
    out: dict[str, str] = {}
    for p in json.loads((feed / "_ORDER.json").read_text(encoding="utf-8"))["parts"]:
        body = (feed / p["file"]).read_text(encoding="utf-8").strip()
        old = out.get(p["sid"])
        out[p["sid"]] = body if old is None else old.removesuffix("</section>") + body + "</section>"
    return out


def load_source(path: Path) -> list[Section]:
    """一个 HTML 文件,或 app_fill 用的 sections 目录(有 `_ORDER.txt`)。"""
    if path.is_file():
        return parse(path.read_text(encoding="utf-8"))
    if (path / "_ORDER.json").is_file():
        return parse("\n".join(join_parts(path).values()))
    order = path / "_ORDER.txt"
    if not order.is_file():
        raise ValueError(f"{path} 既不是 HTML 文件,也不是带 _ORDER.txt / _ORDER.json 的目录")
    out = []
    for sid in (x.strip() for x in order.read_text(encoding="utf-8").splitlines()):
        if sid:
            out += parse((path / f"{sid}.html").read_text(encoding="utf-8"))
    return out


def report(rows: list[dict], counts: bool = False, limit: int = 5) -> str:
    out = []
    for r in rows:
        n = {k: len(r[k]) for k in ("missing", "changed", "dup", "extra")}
        tab, svg = r["tables"], r["svgs"]
        if not any(n.values()) and tab[0] == tab[1] and svg[0] == svg[1]:
            continue
        head = f"✗ {r['id']}  原文 {r['total']} 条 · 缺 {n['missing']} · 改 {n['changed']} · 重 {n['dup']} · 多 {n['extra']}"
        head += f" · 表 {tab[0]}→{tab[1]}" if tab[0] != tab[1] else ""
        head += f" · 图 {svg[0]}→{svg[1]}" if svg[0] != svg[1] else ""
        head += "" if r["in_source"] else "(原文没有这个板块)"
        head += "(App 里没有这个板块)" if r["in_source"] and not r["copies"] else ""
        head += f"(出现 {r['copies']} 次)" if r["copies"] > 1 else ""
        out.append(head)
        if counts:
            continue
        for k, mark in (("missing", "缺"), ("dup", "重"), ("extra", "多")):
            out += [f"    {mark} [{x.kind}] {x.text[:120]}" for x in r[k][:limit]]
            out += [f"    {mark} …还有 {n[k] - limit} 条"] if n[k] > limit else []
        for a, b in sorted(r["changed"], key=lambda c: only_punct(*c))[:limit]:   # 改了字的排在前面
            out += [f"    改 [{a.kind}] {a.text[:120]}", f"       → {b.text[:120]}"]
        out += [f"    改 …还有 {n['changed'] - limit} 条"] if n["changed"] > limit else []
    t = totals(rows)
    out.append(f"{'✓ 逐条一致' if is_clean(rows) else '✗ 有差异'}:原文 {len([r for r in rows if r['in_source']])} 个板块 {t['total']} 条,"
               f"一字不差 {t['same']} · 缺 {t['missing']} · 改 {t['changed']}(其中 {t['punct']} 条只差标点样式)· 重 {t['dup']} · 多 {t['extra']}")
    return "\n".join(out)


def _jsonable(rows: list[dict]) -> list[dict]:
    one = lambda x: {"kind": x.kind, "text": x.text}  # noqa: E731
    return [{**r, "missing": [one(x) for x in r["missing"]], "dup": [one(x) for x in r["dup"]], "extra": [one(x) for x in r["extra"]],
             "changed": [{"from": one(a), "to": one(b)} for a, b in r["changed"]]} for r in rows]


def main(argv: list[str]) -> int:
    args = list(argv)
    opt = {}
    for name in ("--json", "--limit"):
        if name in args:
            i = args.index(name)
            if i + 1 >= len(args):
                print(f"✗ {name} 后面要有值", file=sys.stderr); return 2
            opt[name] = args[i + 1]
            del args[i:i + 2]
    counts, draft = "--counts" in args, "--draft" in args
    args = [x for x in args if x not in ("--counts", "--draft")]
    if len(args) != 2 or args[0].startswith("-") or not opt.get("--limit", "5").isdigit():
        print(__doc__); return 2
    try:
        src = load_source(Path(args[1]))
    except (OSError, ValueError) as e:
        print(f"✗ 读不了原文:{e}", file=sys.stderr); return 2
    if not any(s.items for s in src):
        print("✗ 原文里没有 <section>,没法按板块核对", file=sys.stderr); return 2

    import app_editor as ed
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.connect_over_cdp(ed.CDP, no_defaults=True)
        if draft:
            r = ed.read_draft(ed.editor_page(b, args[0]), args[0])
        else:
            view = ed.open_tab(b, ed.APPS_LIST)
            try:
                r = ed.read_view(view, args[0], with_html=True)
            finally:
                view.close()
    if r is None:
        print(f"✗ 读不到{'草稿' if draft else '已发布页'}(没发布、没权限,或 app_id 不对)—— 没有核对,不代表有差异", file=sys.stderr); return 3
    rows = diff(src, parse(r["html"]))
    print(report(rows, counts, int(opt.get("--limit", "5"))))
    if "--json" in opt:
        Path(opt["--json"]).write_text(json.dumps(_jsonable(rows), ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if is_clean(rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
