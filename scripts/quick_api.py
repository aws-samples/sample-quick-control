#!/usr/bin/env python3
"""quick_api.py — 第三条通道:官方 QuickSight API(经 aws CLI)。管资产、改仪表板 / 分析 / 数据集。

  uv run python scripts/quick_api.py <命令> [--profile P] [--region R]

━━━ 只读 ━━━
  doctor                                  凭证 / 订阅 / 每类资产的权限,逐项列出
  list <类型> [--json]                    列出资产:dashboard analysis dataset datasource space agent flow topic kb theme folder app
  get <类型> <id> [-o 文件]               完整描述(dashboard / analysis 含 definition)
  versions <dashboard id>                 仪表板的版本与当前发布的是哪一版
━━━ 编辑(改 JSON,不点画布) ━━━
  pull <dashboard|analysis|dataset> <id> -o 目录      导出;之后改目录里的 definition.json
  diff 目录                               本地改了什么
  push 目录 [--yes]                       不带 --yes 只演练。远端在 pull 之后被别人改过 ⇒ 拒绝;先备份再写,写完回读比对
  create <dashboard|analysis> 目录 --id 新id --name "名字" [--yes]    用目录里的 definition 新建
  publish <dashboard id> <版本号> [--yes]    push 只产生新版本,看过再发布;发布旧版本号 = 回滚
  refresh <dataset id> [--yes]            立即刷新 SPICE 并等结果
  snapshot <dashboard id> -o 文件.pdf     按当前发布版导出 PDF
  delete <dashboard|analysis|dataset> <id> --name "完整名字" --yes    删除;编号和名字都要对得上

它替代不了界面:不能聊天、不能运行 Flow、不能改 App 内容、不能往 Space 传文件(官方接口没有这些操作)。
它看到的是**整个账号**的资产,界面看到的是「我能看到的」,两边数目不同是正常的;不会互相顶替。

退出码:0 成功 · 1 失败 · 2 参数错 · 5 暂时不行,稍后重试 · 6 这条通道用不了(没凭证 / 没权限 / 没开通)
凭证:只由 aws CLI 处理,本脚本不读不打印。profile 取 --profile > QUICK_API_PROFILE > AWS_PROFILE,都没有就列出名字让你选。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

EXIT_RETRY, EXIT_UNAVAILABLE = 5, 6
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,512}")
RETRY_CODES = {"ThrottlingException", "ConflictException", "ConcurrentUpdatingException", "InternalFailureException"}
UNAVAILABLE = {"AccessDeniedException": "有凭证,没有权限", "AccessDenied": "有凭证,没有权限", "UnauthorizedException": "有凭证,没有权限",
               "ExpiredTokenException": "凭证过期", "ExpiredToken": "凭证过期", "UnrecognizedClientException": "凭证无效",
               "InvalidClientTokenId": "凭证无效", "OptInRequired": "账号没有开通", "UnsupportedUserEditionException": "当前版本不支持",
               "PreconditionNotMetException": "这个账号没有开通 Quick"}
# 类型 → (list 操作, 列表键, id 键, describe 操作, describe 的 id 参数)
KINDS = {
    "dashboard": ("list-dashboards", "DashboardSummaryList", "DashboardId", "describe-dashboard-definition", "--dashboard-id"),
    "analysis": ("list-analyses", "AnalysisSummaryList", "AnalysisId", "describe-analysis-definition", "--analysis-id"),
    "dataset": ("list-data-sets", "DataSetSummaries", "DataSetId", "describe-data-set", "--data-set-id"),
    "datasource": ("list-data-sources", "DataSources", "DataSourceId", "describe-data-source", "--data-source-id"),
    "space": ("list-spaces", "SpaceSummaries", "SpaceId", "describe-space", "--space-id"),
    "agent": ("list-agents", "AgentSummaries", "AgentId", "describe-agent", "--agent-id"),
    "flow": ("list-flows", "FlowSummaryList", "FlowId", "describe-flow", "--flow-id"),
    "topic": ("list-topics", "TopicsSummaries", "TopicId", "describe-topic", "--topic-id"),
    "kb": ("list-knowledge-bases", "KnowledgeBaseSummaries", "KnowledgeBaseId", "describe-knowledge-base", "--knowledge-base-id"),
    "theme": ("list-themes", "ThemeSummaryList", "ThemeId", "describe-theme", "--theme-id"),
    "folder": ("list-folders", "FolderSummaryList", "FolderId", "describe-folder", "--folder-id"),
    "app": ("list-apps", "AppSummaries", "AppId", "describe-app", "--app-id"),
}
EDITABLE = ("dashboard", "analysis", "dataset")
# describe-data-set 会返回、update-data-set 不收的字段。不在这里也不在更新参数里的 ⇒ 报错,不悄悄丢掉(行列级权限丢了等于放开数据)
DATASET_READONLY = {"Arn", "CreatedTime", "LastUpdatedTime", "OutputColumns", "ConsumedSpiceCapacityInBytes"}


class ApiError(Exception):
    def __init__(self, msg: str, code: int = 1, kind: str = "failed"):
        super().__init__(msg)
        self.code, self.kind = code, kind


def classify(stderr: str) -> ApiError:
    """aws CLI 的报错 → 退出码。按错误名分,不按 HTTP 状态(官方两处文档写的状态不一致)。纯函数,有单测。"""
    text = re.sub(r"\b(\d{8})(\d{4})\b", r"…\2", " ".join(stderr.split())[-400:])      # 账号只留后 4 位
    m = re.search(r"An error occurred \((\w+)\)", text)
    name = m[1] if m else ""
    if name in UNAVAILABLE:
        need = re.search(r"perform: ([\w:-]+)", text)
        return ApiError(f"{UNAVAILABLE[name]}({name}{',缺 ' + need[1] if need else ''})", EXIT_UNAVAILABLE, "unavailable")
    if name in RETRY_CODES:
        return ApiError(f"暂时不行:{text}", EXIT_RETRY, "retry")
    if re.search(r"Unable to locate credentials|could not be found|SSO|Token has expired|Error when retrieving", text):
        return ApiError("没有可用凭证(先用你平时的方式登录这个 profile)", EXIT_UNAVAILABLE, "no_credentials")
    if re.search(r"[Ii]nvalid choice|argument operation|Unknown options", text):
        return ApiError("本机 aws CLI 太旧,没有这个操作;升级后再试", EXIT_UNAVAILABLE, "unsupported_cli")
    return ApiError(text or "aws CLI 失败,没有给出原因")


class Aws:
    """带着 profile / 区域 / 账号调 aws CLI。大参数走临时文件,不进命令行。"""

    def __init__(self, profile: str, region: str):
        self.base = ["--profile", profile, "--region", region, "--output", "json", "--no-cli-pager"]
        self._account = ""

    def raw(self, *args: str) -> dict:
        r = subprocess.run(["aws", *args, *self.base], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise classify(r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    @property
    def account(self) -> str:
        if not self._account:
            self._account = self.raw("sts", "get-caller-identity")["Account"]
        return self._account

    def qs(self, op: str, *args: str, body: dict | None = None) -> dict:
        if body is None:
            return self.raw("quicksight", op, "--aws-account-id", self.account, *args)
        fd, path = tempfile.mkstemp(suffix=".json")       # mkstemp 建出来就是 0600
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"AwsAccountId": self.account, **body}, fh, ensure_ascii=False)
            return self.raw("quicksight", op, "--cli-input-json", f"file://{path}")
        finally:
            os.unlink(path)


def need_id(x: str) -> str:
    if not ID_RE.fullmatch(x or ""):
        raise ApiError(f"id 只能是字母、数字、- 和 _:{x!r}", 2)
    return x


def need_kind(k: str, allowed=tuple(KINDS)) -> str:
    if k not in allowed:
        raise ApiError(f"不认识的类型 {k!r};可选:{' | '.join(allowed)}", 2)
    return k


def json_diff(a, b, path: str = "") -> list[str]:
    """两份 JSON 的差异,一行一处。纯函数,有单测。"""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            p = f"{path}.{k}" if path else k
            out += [f"+ {p}"] if k not in a else [f"- {p}"] if k not in b else json_diff(a[k], b[k], p)
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in json_diff(x, y, f"{path}[{i}]")]
    if a == b:
        return []
    short = lambda v: json.dumps(v, ensure_ascii=False)[:60]     # noqa: E731
    return [f"~ {path}: {short(a)} → {short(b)}"]


def lost(sent, got, path: str = "") -> list[str]:
    """提交了、回读却没有或变了的部分。服务端自己补的默认值不算。纯函数,有单测。"""
    if isinstance(sent, dict) and isinstance(got, dict):
        return [x for k, v in sent.items() for x in ([f"{path}.{k}"] if k not in got and v not in (None, [], {}) else
                                                     lost(v, got.get(k), f"{path}.{k}") if k in got else [])]
    if isinstance(sent, list) and isinstance(got, list) and len(sent) == len(got):
        return [x for i, (s, g) in enumerate(zip(sent, got)) for x in lost(s, g, f"{path}[{i}]")]
    return [] if sent == got else [path]


def dataset_body(desc: dict, accepted: set) -> dict:
    """describe 的结果 → update 能收的字段。遇到两边都不认识的字段就停。纯函数,有单测。"""
    unknown = set(desc) - accepted - DATASET_READONLY
    if unknown:
        raise ApiError(f"数据集里有这个版本的 aws CLI 不认识的字段 {sorted(unknown)},写回去会丢;升级 aws CLI 后再改")
    return {k: v for k, v in desc.items() if k in accepted}


# ───────── 读取 ─────────

def fetch(aws: Aws, kind: str, rid: str, version: int | None = None) -> dict:
    """统一成 {name, stamp, definition, extra}。stamp 用来判断远端有没有被别人改过。"""
    if kind == "dataset":
        d = aws.qs("describe-data-set", "--data-set-id", rid)["DataSet"]
        return {"name": d["Name"], "stamp": str(d.get("LastUpdatedTime")), "definition": d, "extra": {}}
    flag = KINDS[kind][4]
    v = ["--version-number", str(version)] if version else []
    d = aws.qs(KINDS[kind][3], flag, rid, *v)
    if kind == "dashboard":
        vs = aws.qs("list-dashboard-versions", "--dashboard-id", rid)["DashboardVersionSummaryList"]
        stamp = str(max(x["VersionNumber"] for x in vs))
    else:
        stamp = str(aws.qs("describe-analysis", flag, rid)["Analysis"].get("LastUpdatedTime"))
    extra = {k: d[k] for k in ("ThemeArn", "DashboardPublishOptions") if d.get(k)}
    return {"name": d["Name"], "stamp": stamp, "definition": d["Definition"], "extra": extra,
            "status": d.get("ResourceStatus"), "errors": d.get("Errors") or []}


def rows(aws: Aws, kind: str) -> list[dict]:
    op, key, idk, *_ = KINDS[kind]
    out, items, more = [], [], []
    while True:                                   # 老操作 CLI 自己翻页,新操作(space / agent / flow)要自己翻
        d = aws.qs(op, *more)
        items += d.get(key, [])
        if not d.get("NextToken"):
            break
        more = ["--next-token", d["NextToken"]]
    for r in items:
        name = r.get("Name") or r.get("DisplayName") or r.get("SpaceName") or r.get("AgentName") or "?"
        out.append({"id": r.get(idk) or r.get("Id") or r.get("Arn", "").rsplit("/", 1)[-1], "name": name,
                    "updated": str(r.get("LastUpdatedTime") or r.get("UpdatedAt") or "")[:19]})
    return out


def doctor(aws: Aws) -> int:
    acct = aws.account
    print(f"✓ 凭证有效,账号 …{acct[-4:]}")
    sub = aws.qs("describe-account-subscription").get("AccountInfo", {})
    print(f"✓ Quick 账号『{sub.get('AccountName')}』{sub.get('Edition')} {sub.get('AccountSubscriptionStatus')}")
    bad = 0
    for k in KINDS:
        try:
            print(f"  ✓ {k:<11}{len(rows(aws, k))} 个")
        except ApiError as e:
            bad += 1
            print(f"  ✗ {k:<11}{e}")
    print("(这是整个账号的资产;核对一下账号名,别看成别的账号)")
    return EXIT_UNAVAILABLE if bad == len(KINDS) else 0


# ───────── 编辑 ─────────

def _dump(path: str, obj) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, default=str)


def _load(folder: str, name: str):
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise ApiError(f"{folder} 里没有 {name}(先 pull)", 2) from None
    except json.JSONDecodeError as e:
        raise ApiError(f"{name} 不是合法 JSON:第 {e.lineno} 行 {e.msg}", 2) from None


def pull(aws: Aws, kind: str, rid: str, folder: str) -> None:
    if os.path.exists(os.path.join(folder, "definition.json")):
        raise ApiError(f"{folder} 里已经有 definition.json,不覆盖你改过的东西", 2)
    cur = fetch(aws, kind, rid)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    _dump(os.path.join(folder, "base.json"), cur["definition"])
    _dump(os.path.join(folder, "definition.json"), cur["definition"])
    _dump(os.path.join(folder, "meta.json"), {"kind": kind, "id": rid, "name": cur["name"], "stamp": cur["stamp"], "extra": cur["extra"]})
    print(f"✓ 『{cur['name']}』→ {folder}/definition.json(改它;base.json 和 meta.json 别动)")


def wait_ready(aws: Aws, kind: str, rid: str, version: int | None = None) -> dict:
    for _ in range(60):
        cur = fetch(aws, kind, rid, version)
        st = cur.get("status") or "OK"
        if st.endswith("FAILED"):
            raise ApiError(f"{st}:" + ";".join(f"{e.get('Type')} {e.get('Message', '')[:120]}" for e in cur["errors"][:5]))
        if not st.endswith("IN_PROGRESS"):
            return cur
        time.sleep(2)
    raise ApiError("120s 内没有处理完,稍后用 get 看状态", EXIT_RETRY, "retry")


def _version(resp: dict) -> int | None:
    m = re.search(r"/version/(\d+)$", resp.get("VersionArn", ""))
    return int(m[1]) if m else None


def push(aws: Aws, folder: str, yes: bool) -> None:
    meta, base, new = (_load(folder, f) for f in ("meta.json", "base.json", "definition.json"))
    kind, rid = need_kind(meta["kind"], EDITABLE), need_id(meta["id"])
    changes = json_diff(base, new)
    if not changes:
        print("✓ 没有改动,不用推送")
        return
    print("\n".join(changes[:40]) + (f"\n… 共 {len(changes)} 处" if len(changes) > 40 else ""))
    cur = fetch(aws, kind, rid)
    if cur["stamp"] != meta["stamp"]:
        raise ApiError(f"远端在你 pull 之后被改过({meta['stamp']} → {cur['stamp']}),没有推送。重新 pull 到新目录再改")
    if kind == "dataset":
        keys = set(json.loads(subprocess.run(["aws", "quicksight", "update-data-set", "--generate-cli-skeleton"],
                                             capture_output=True, text=True, check=True).stdout))
        body, op = dataset_body(new, keys), "update-data-set"
    else:
        body = {f"{kind.capitalize()}Id": rid, "Name": meta["name"], "Definition": new,
                "ValidationStrategy": {"Mode": "STRICT"}, **meta["extra"]}
        op = f"update-{kind}"
    rehearse = not yes
    if rehearse:
        print(f"(演练:以上 {len(changes)} 处会写进『{cur['name']}』;确认后加 --yes)")
        return
    os.makedirs(os.path.join(folder, "backups"), exist_ok=True)
    backup = os.path.join(folder, "backups", f"{dt.datetime.now():%Y%m%d-%H%M%S}.json")
    _dump(backup, cur["definition"])
    ver = _version(aws.qs(op, body=body))
    try:
        got = wait_ready(aws, kind, rid, ver)
    except ApiError:
        if ver:      # 没通过校验的版本也占一个版本号;记下来,否则下次 push 会把它当成「别人改过」
            _dump(os.path.join(folder, "meta.json"), {**meta, "stamp": str(ver)})
        raise
    miss = lost(body if kind == "dataset" else new, got["definition"])
    if miss:
        raise ApiError(f"写进去了,但回读有 {len(miss)} 处和提交的不同:{', '.join(miss[:5])}。写之前的内容在 {backup}")
    _dump(os.path.join(folder, "base.json"), got["definition"])
    _dump(os.path.join(folder, "definition.json"), got["definition"])
    _dump(os.path.join(folder, "meta.json"), {**meta, "stamp": got["stamp"]})
    tail = f";新版本 {ver},还没发布 ⇒ publish {rid} {ver} --yes" if ver else "(立即生效)"
    print(f"✓ 已写入并回读一致{tail}\n  备份 {backup}")


def create(aws: Aws, kind: str, folder: str, rid: str, name: str, yes: bool) -> None:
    body = {f"{kind.capitalize()}Id": need_id(rid), "Name": name, "Definition": _load(folder, "definition.json"),
            "ValidationStrategy": {"Mode": "STRICT"}}
    me = aws.raw("quicksight", "list-users", "--aws-account-id", aws.account, "--namespace", "default").get("UserList", [])
    admins = [u["Arn"] for u in me if u.get("Role", "").startswith("ADMIN") and u.get("Active", True)]
    if not yes:
        print(f"(演练:会新建 {kind}『{name}』id={rid},授权给账号里 {len(admins)} 个管理员 —— 不授权的话界面里谁也看不到;加 --yes 执行)")
        return
    acts = json.loads(json.dumps(OWNER_ACTIONS[kind]))
    if admins:
        body["Permissions"] = [{"Principal": a, "Actions": acts} for a in admins]
    aws.qs(f"create-{kind}", body=body)
    wait_ready(aws, kind, rid)
    print(f"✓ 已新建 {kind}『{name}』 id={rid}")


OWNER_ACTIONS = {
    "dashboard": [f"quicksight:{x}" for x in ("DescribeDashboard", "ListDashboardVersions", "UpdateDashboardPermissions", "QueryDashboard",
                                              "UpdateDashboard", "DeleteDashboard", "DescribeDashboardPermissions", "UpdateDashboardPublishedVersion")],
    "analysis": [f"quicksight:{x}" for x in ("RestoreAnalysis", "UpdateAnalysisPermissions", "DeleteAnalysis", "DescribeAnalysisPermissions",
                                             "QueryAnalysis", "DescribeAnalysis", "UpdateAnalysis")],
}


def versions(aws: Aws, rid: str) -> None:
    live = aws.qs("describe-dashboard", "--dashboard-id", rid)["Dashboard"]["Version"]["VersionNumber"]
    for v in sorted(aws.qs("list-dashboard-versions", "--dashboard-id", rid)["DashboardVersionSummaryList"], key=lambda x: x["VersionNumber"]):
        print(f"{'▶' if v['VersionNumber'] == live else ' '} {v['VersionNumber']}  {str(v.get('CreatedTime'))[:19]}  {v.get('Status')}")


def publish(aws: Aws, rid: str, ver: str, yes: bool) -> None:
    if not ver.isdigit():
        raise ApiError(f"版本号要是数字:{ver!r}", 2)
    wait_ready(aws, "dashboard", rid, int(ver))      # 有错的版本不发布
    if not yes:
        print(f"(演练:会把版本 {ver} 设为所有查看者看到的版本;加 --yes 执行)")
        return
    aws.qs("update-dashboard-published-version", "--dashboard-id", rid, "--version-number", ver)
    now = aws.qs("describe-dashboard", "--dashboard-id", rid)["Dashboard"]["Version"]["VersionNumber"]
    if now != int(ver):
        raise ApiError(f"发布后回读是版本 {now},不是 {ver}")
    print(f"✓ 已发布版本 {ver}")


def refresh(aws: Aws, rid: str, yes: bool) -> None:
    if not yes:
        print("(演练:会立即刷新 SPICE;企业版每个数据集 24 小时内限 32 次;加 --yes 执行)")
        return
    ing = f"qc-{int(time.time())}"
    aws.qs("create-ingestion", "--data-set-id", rid, "--ingestion-id", ing)
    for _ in range(100):
        d = aws.qs("describe-ingestion", "--data-set-id", rid, "--ingestion-id", ing)["Ingestion"]
        if d["IngestionStatus"] in ("COMPLETED", "FAILED", "CANCELLED"):
            if d["IngestionStatus"] != "COMPLETED":
                raise ApiError(f"刷新 {d['IngestionStatus']}:{d.get('ErrorInfo', {}).get('Message', '')[:200]}")
            print(f"✓ 刷新完成,{d.get('RowInfo', {}).get('RowsIngested')} 行")
            return
        time.sleep(3)
    raise ApiError("300s 内没有刷新完", EXIT_RETRY, "retry")


def snapshot(aws: Aws, rid: str, out: str) -> None:
    if not out.lower().endswith(".pdf"):
        raise ApiError("目前只导出 PDF(CSV / Excel 要付费的 Pixel Perfect 附加项)", 2)
    if os.path.exists(out):
        raise ApiError(f"{out} 已存在,不覆盖", 2)
    sheets = [s["SheetId"] for s in fetch(aws, "dashboard", rid)["definition"]["Sheets"]]
    job = f"qc-{int(time.time())}"
    aws.qs("start-dashboard-snapshot-job", body={
        "DashboardId": rid, "SnapshotJobId": job, "UserConfiguration": {"AnonymousUsers": [{}]},
        "SnapshotConfiguration": {"FileGroups": [{"Files": [
            {"SheetSelections": [{"SheetId": s, "SelectionScope": "ALL_VISUALS"} for s in sheets[:1]], "FormatType": "PDF"}]}]}})
    for _ in range(60):
        st = aws.qs("describe-dashboard-snapshot-job", "--dashboard-id", rid, "--snapshot-job-id", job)["JobStatus"]
        if st in ("COMPLETED", "FAILED"):
            break
        time.sleep(3)
    r = aws.qs("describe-dashboard-snapshot-job-result", "--dashboard-id", rid, "--snapshot-job-id", job)
    if r.get("JobStatus") != "COMPLETED":
        raise ApiError(f"快照 {r.get('JobStatus')}:{json.dumps(r.get('ErrorInfo'), ensure_ascii=False)[:300]}")
    uris = re.findall(r'"(https://[^"]+)"', json.dumps(r))
    if not uris:
        raise ApiError("快照完成了,但没有返回下载地址")
    with urllib.request.urlopen(uris[0], timeout=60) as resp, open(out, "wb") as fh:
        fh.write(resp.read())
    print(f"✓ {out} {os.path.getsize(out):,} 字节")


def delete(aws: Aws, kind: str, rid: str, name: str, yes: bool) -> None:
    real = fetch(aws, kind, rid)["name"]
    if real != name:
        raise ApiError(f"这个 id 的名字是『{real}』,和 --name 不同,没有删", 2)
    if not yes:
        raise ApiError(f"会删除 {kind}『{real}』;确认后加 --yes", 2)
    aws.qs({"dataset": "delete-data-set"}.get(kind, f"delete-{kind}"), KINDS[kind][4], rid)
    if any(r["id"] == rid for r in rows(aws, kind)) and kind != "analysis":     # 分析删除后 30 天内仍列出,状态为 DELETED
        raise ApiError("删除后仍在列表里")
    print(f"✓ 已删除 {kind}『{real}』" + ("(30 天内可在界面恢复)" if kind == "analysis" else ""))


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0 if argv else 2
    a, opt = list(argv), {}
    for f in ("--profile", "--region", "-o", "--name", "--id"):
        if f in a:
            i = a.index(f)
            if i + 1 >= len(a):
                raise ApiError(f"{f} 后面要跟值", 2)
            opt[f] = a[i + 1]
            del a[i:i + 2]
    yes, as_json = "--yes" in a, "--json" in a
    a = [x for x in a if x not in ("--yes", "--json")]
    c, p = a[0], a[1:]
    want = {"doctor": 0, "list": 1, "get": 2, "versions": 1, "pull": 2, "diff": 1, "push": 1, "create": 2, "publish": 2,
            "refresh": 1, "snapshot": 1, "delete": 2}
    if c not in want:
        raise ApiError(f"未知命令 {c!r};可选:{' | '.join(want)}", 2)
    if len(p) != want[c]:
        raise ApiError(f"{c} 要 {want[c]} 个参数,收到 {len(p)} 个", 2)
    for f, cs in {"-o": ("pull", "snapshot"), "--name": ("create", "delete"), "--id": ("create",)}.items():
        if c in cs and f not in opt:
            raise ApiError(f"{c} 要带 {f}", 2)
    if c == "diff":
        print("\n".join(json_diff(_load(p[0], "base.json"), _load(p[0], "definition.json"))) or "(没有改动)")
        return 0
    profile = opt.get("--profile") or os.environ.get("QUICK_API_PROFILE") or os.environ.get("AWS_PROFILE")
    if not profile:
        names = subprocess.run(["aws", "configure", "list-profiles"], capture_output=True, text=True).stdout.split("\n")
        raise ApiError("没有指定 profile;用 --profile 或 QUICK_API_PROFILE。本机有:" + " | ".join(x for x in names if x), EXIT_UNAVAILABLE)
    aws = Aws(profile, opt.get("--region") or os.environ.get("QUICK_API_REGION", "us-east-1"))
    if c == "doctor":
        return doctor(aws)
    if c == "list":
        rs = rows(aws, need_kind(p[0]))
        print(json.dumps(rs, ensure_ascii=False) if as_json else
              "\n".join(f"{r['id']}  {r['updated']}  {r['name']}" for r in rs) or "(查过了,一个都没有)")
    elif c == "get":
        kind = need_kind(p[0])
        d = aws.qs(KINDS[kind][3], KINDS[kind][4], need_id(p[1]))
        if "-o" in opt:
            _dump(opt["-o"], d)
            print(f"✓ {opt['-o']}")
        else:
            print(json.dumps(d, ensure_ascii=False, indent=1, default=str))
    elif c == "versions":
        versions(aws, need_id(p[0]))
    elif c == "pull":
        pull(aws, need_kind(p[0], EDITABLE), need_id(p[1]), opt["-o"])
    elif c == "push":
        push(aws, p[0], yes)
    elif c == "create":
        create(aws, need_kind(p[0], ("dashboard", "analysis")), p[1], opt["--id"], opt["--name"], yes)
    elif c == "publish":
        publish(aws, need_id(p[0]), p[1], yes)
    elif c == "refresh":
        refresh(aws, need_id(p[0]), yes)
    elif c == "snapshot":
        snapshot(aws, need_id(p[0]), opt["-o"])
    elif c == "delete":
        delete(aws, need_kind(p[0], EDITABLE), need_id(p[1]), opt["--name"], yes)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ApiError as e:
        print(f"✗ {e}", file=sys.stderr)
        sys.exit(e.code)
