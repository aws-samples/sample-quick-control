"""Quick 网页版的 URL 约定 —— 全部脚本的唯一来源(stdlib only,任何脚本都能无依赖 import)。

为什么单独成文件(2026-12-15):账户段原先在 chrome_as / app_editor / pipeline_doctor / space_upload /
space_delete_files / web_ensure 各写死一份(6 处),换账户、换区域要改 6 个文件且必漏;
公开版 sample 也只需替换这一处默认值。

环境变量(都可不设):
  QUICK_WEB_REGION    区域,默认 us-east-1
  QUICK_WEB_ACCOUNT   Quick 账户名(URL 里 /sn/account/<账户>/ 那一段)
  QUICK_WEB_BASE      整体覆盖 `.../start/` 前缀(设了就忽略上面两项)
"""
from __future__ import annotations

import os

DEFAULT_ACCOUNT = "your-quick-account"    # 占位符:用 QUICK_WEB_ACCOUNT 设成你自己的 Quick 账户名

REGION = os.environ.get("QUICK_WEB_REGION", "us-east-1")
ACCOUNT = os.environ.get("QUICK_WEB_ACCOUNT", DEFAULT_ACCOUNT)

# `.../sn/account/<账户>/start/` —— 左栏各区(goto 拼 slug)。结尾必须是 /,调用方直接拼接。
WEB_BASE = os.environ.get(
    "QUICK_WEB_BASE",
    f"https://{REGION}.quicksight.aws.amazon.com/sn/account/{ACCOUNT}/start/",
).rstrip("/") + "/"
# `.../sn/account/<账户>/` —— apps/<id>/edit、spaces/<id> 这类不在 start/ 下的页面
ACCOUNT_ROOT = WEB_BASE[: -len("start/")] if WEB_BASE.endswith("start/") else WEB_BASE

APPS_BASE = ACCOUNT_ROOT + "apps"          # + /<id>/edit · /<id>/view
APPS_LIST = WEB_BASE + "apps"
SPACES_BASE = ACCOUNT_ROOT + "spaces/"     # + <space_id>
START_URL = WEB_BASE + "spaces"


def rel(url: str) -> str:
    """URL 去掉账户前缀,只留 `start/feed`、`apps/<id>/edit` 这类相对段 —— 打印用,不泄露账户名。"""
    u = url or ""
    return u[len(ACCOUNT_ROOT):] if u.startswith(ACCOUNT_ROOT) else u
