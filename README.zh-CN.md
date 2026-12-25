<div align="center">

<img src="./icon.svg" width="128" height="128" alt="sample-quick-control"/>

# 🎛️ sample-quick-control

**程序化控制 macOS 上的 Amazon Quick —— 桌面端 + 网页版 + 官方 API**

[![CI](https://github.com/aws-samples/sample-quick-control/actions/workflows/ci.yml/badge.svg)](https://github.com/aws-samples/sample-quick-control/actions/workflows/ci.yml)
[![License: MIT-0](https://img.shields.io/badge/License-MIT--0-yellow.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org)
[![uv](https://img.shields.io/badge/pkg-uv-de5fe9.svg)](https://github.com/astral-sh/uv)
![platform](https://img.shields.io/badge/platform-macOS-lightgrey.svg)
[![tests](https://img.shields.io/badge/tests-360%20(351%2B9%20real--machine)-brightgreen.svg)](./tests)
[![mutations](https://img.shields.io/badge/mutations-68%20registered-orange.svg)](./tests/mutations.ini)
[![version](https://img.shields.io/badge/version-3.4.0-232F3E.svg)](./CHANGELOG.md)

[English](./README.md) · **简体中文**

**▶ [13 页演示稿](https://aws-samples.github.io/sample-quick-control/)**（GitHub Pages，← → 翻页，S 键看讲稿） —— 怎么控制、怎么搬门户、怎么证明它能用、怎么上手

**▶ [命令手册](https://aws-samples.github.io/sample-quick-control/commands/zh.html)**（[English](https://aws-samples.github.io/sample-quick-control/commands/)） —— 155 条命令可搜索，写明哪些只读、哪些要确认，附架构图与流程图

凡 Amazon Quick 界面能点的，都能程序化自动化：发消息 / 收回复 / 生成看板 / 建 App / 建 Flow / 深度研究 / 管理 Spaces —— 还能把整个本地 HTML 门户逐板块搬进 Space 与已发布的 App，每一步都以 Quick 自己维护的状态为判据。

</div>

> [!WARNING]
> **示例代码，不适用于生产环境（not for production）。**
> 本仓库是用于演示与学习的 AWS 示例代码，按「原样」提供，不含 SLA、不含向后兼容承诺。
> 它通过 **Chrome DevTools Protocol 驱动你本机上真实的、已登录的应用**，因此：
> - 自动化动作会**真实生效**（建空间、删空间、发布 App 都是真的），请先在一次性/测试账户里跑。
> - 打开 CDP 调试端口意味着**任何能访问该端口的本机进程都能控制那个浏览器实例**。本项目只绑定回环地址 `127.0.0.1`，请勿改成 `0.0.0.0` 或对外暴露。
> - UI 自动化天生依赖界面结构，Amazon Quick 前端改版后选择器可能失效，需要重新探测。
> - 用于生产前请自行完成安全评审、权限最小化与错误处理加固。

---

## 🏗️ Architecture 架构：三条通道

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/architecture.dark.svg">
  <img src="./docs/architecture.svg" alt="架构图：quick_ctl 经 CDP 控桌面端，chrome_as 经 CDP 控网页版，quick_api 经 aws CLI 调官方 API">
</picture>

编排方（Claude Code、你自己的 Python 脚本、CI 任务）有三条通道：界面操作走 Chrome DevTools Protocol（桌面端、网页版各一个端口），改仪表板 / 数据集走 QuickSight 官方 API：

| 目标 | 进程 | 机制 | 脚本 |
|---|---|---|---|
| 🟢 **桌面端** | Amazon Quick Desktop（Electron） | CDP，调试端口 `:9333` | `quick_ctl.py` |
| 🟢 **网页版** | Google Chrome → Amazon Quick 网页版 | CDP，独立持久 profile `~/.chrome-cdp-profile`，调试端口 `:9445` | `chrome_as.py` + `web_ensure.py` |
| 🟢 **官方 API** | 本机 `aws` CLI | 用你自己的 AWS profile；要有 Quick 订阅和 IAM 权限，先跑 `quick_api.py doctor` | `quick_api.py` |

**端口分工**（别连错）：

| 端口 | 是什么 | 用途 |
|---|---|---|
| `:9333` | Quick Electron 的 CDP | 桌面端通道（`QUICK_CDP_PORT` 可改） |
| `:9445` | 独立持久 profile Chrome 的 CDP | 网页版通道（`QUICK_WEB_CDP_PORT` 可改） |
| 其他端口 | **与 DevTools 无关的本机服务** | **不要连** —— 端口 LISTEN ≠ 是 DevTools，判据见下方踩坑录第 2 条 |

网页版通道从零到可驱动的完整流程（含**人工介入点**：首次登录）见控制流程图：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/control-flow.dark.svg">
  <img src="./docs/control-flow.svg" alt="网页通道就绪流程">
</picture>

**为什么网页版要用一个独立的持久 profile**：CDP 需要 `--remote-debugging-port`，而日常主浏览器通常不开这个端口，也不该为自动化去重启它。独立 `--user-data-dir` 让调试实例与你的主浏览器互不干扰，同时把登录 cookie 持久化在该目录里 —— **只需首次人工登录一次**，之后 `ensure` 都是幂等的。

---

## ✨ 能干什么

- ✅ **命令覆盖度:桌面端 87/87 · 网页 54/56** 在真机上验过(pass 或「新版无入口、按约定退 4」),逐条日期与 Quick 版本见 [docs/coverage.md](docs/coverage.md)
- 🖥️ **桌面端 87 个命令**：对话 / 历史 / 附件 / 模型与思考强度 / Feed / Routines / Customize / Mission control / 设置与个性化 / 消息操作 —— 按 2026-12 改版后的新界面复验；旧命令名自动映射，每条 `set-*` 命令改完都回读确认，入口已不存在的命令退 **4**，不猜着点
- 🧭 **任意区通用命令**：`area` / `area-menu` / `area-do` / `area-toggle` / `favorite` / `rename`，桌面 12 个区与网页版共用一份实现；只认完整名字，会改动或对外的菜单项（含 Quick 以后新增的）都要 `--yes`
- 💬 **网页版也能聊天和创建**：`chat-send` 发消息等回复；`create agent|skill|flow|routine|analysis|research "<一句话>"` 直接建
- 🧵 **对话细节**：线程追问、改问重跑、上下文用量与压缩、回顾、来源、斜杠命令、待批准清单（只列不点）；`ask` / `read` 加 `--json` 给程序用
- 📊 **控制面板与数据集**：网页版读报表文字、存 PDF、列数据集的列；`quick_api.py` 把仪表板定义拉成 JSON，看差异、推回去、按版本回滚（要自己的 AWS 账号）
- 🚦 **一次问清所有对话的状态**：`status-all` 用 JSON 给出等你 / 在写 / 排队 / 未读 / 空闲，给看板或硬件控制器用；配套 `open-chat --next | --prev`、`focus`
- 🔒 **不会互相踩**：每个端口同一时刻只跑一条命令；失败自动留截图和控件清单；单条命令有总时限
- 🗺️ **界面功能清单**：桌面端与网页版每个按钮、开关、菜单项都登记为「有命令」或「不做 + 原因」，Quick 以后多出来的会被点名 → [docs/ui-inventory.md](docs/ui-inventory.md)
- 🔑 **连接器一条命令登录**：`connect "<名称>"` 把授权页开到你已登录的 Chrome，等到 Quick 显示已连接；真机两个连接器各约 23s
- 🔁 **例程从建到跑**：`create-routine` 建每天跑的例程，`run-routine --wait` 立即跑一次并等结果；`feed-done --undo` 撤销标记
- 🤝 **App 共享看得清**：`share-app` 不给名字就列出已共享给谁，不加 `--yes` 只列候选；`unshare-app` 撤掉
- 📄 **对话导出不弹窗**：`export` / `chat-export` 存成 Markdown，桌面端不再出现要手动点的「Save file」窗口
- 🗣️ **自然语言触发**：Research 深度研究、一句话生成 App、Flows 定时任务、Chat agents
- 🌐 **网页版 17 区**：信息流 / 例程 / Spaces / Dashboards / Research / Agents / Flows / Analyses / Topics / Stories / Scenarios… 导航、搜索、筛选、排序、分页、创建、删除
- 🧱 **内容流水线**：HTML 门户 → Space → App，新版界面下真机全流程打通（建 App 49s · 追加 30–45s/板块 · Quick 用选择题反问时 20s 内识别并停下等人）
- 🩺 **只读体检**：`make doctor APP=<app_id>` 单会话查 CDP / 登录 / 逐区路由 / 已发布页 / 编辑器 —— Quick 改版后先跑它
- 📟 **可被上层脚本调用**：每个脚本都是自包含 CLI；退出码即接口（0 成功 · 1 失败 · 2 参数错 · 3 等人处理 · 4 新版无入口 · 5 没生成完，稍后再试 · 6 API 不可用）

---

## 🔑 连接器登录

连接器（MCP）需要登录时，Quick 把授权页交给系统默认浏览器；同时开着多个 Chrome 实例时，可能落到没登录的那个。`connect` 截下链接，自己开到你指定的配置：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/connect-flow.dark.svg">
  <img src="./docs/connect-flow.svg" alt="连接器登录流程" width="420">
</picture>

```bash
cd scripts
Q="uv run --with playwright python quick_ctl.py"
$Q connectors                      # 哪些还需要登录
$Q connect "<连接器完整名>"          # 0 = 已连接 · 2 = 没有这个名字 · 3 = 在等你（点同意、碰安全密钥）
uv run python auth_browser.py show # 会用哪个 Chrome 配置
```

授权是真的，只登录用得到的连接器。不读 cookie 与密码，只收 `https` 链接，不打印一次性参数；配置不存在就报错，不悄悄换账号。

---

## ✅ Prerequisites 必备条件

| 条件 | 说明 |
|---|---|
| **macOS** | 依赖 `/Applications/Amazon Quick.app` 与 `/Applications/Google Chrome.app` 的固定路径，以及在本机直接拉起进程加调试端口 |
| **Amazon Quick** | 桌面端已装于 `/Applications/`；网页版需要一个你有权访问的 Quick 账户 |
| **`uv`** | Python 包管理（[安装](https://github.com/astral-sh/uv)）；本项目一律 `uv run`，不裸用 `pip` / `python` |
| **playwright** | `uv run --with playwright python -m playwright install chromium`。两条通道都连**本机已在跑的实例**（Electron / 真 Chrome），不需要下载的 Chromium，但包要在 |
| **Python ≥ 3.10** | `pyproject.toml` 的 `requires-python`；CI 在 3.10 与 3.13 双版本上跑 |
| **一个可登录的账户** | 首次跑 `web_ensure.py login` 时，在弹出的 Chrome 窗口里**手动登录**一次即可。本项目不代你登录、不接触也不存储任何凭证 |

### 环境变量（全部可选，均有默认值）

| 变量 | 默认值 | 作用 |
|---|---|---|
| `QUICK_CDP_PORT` | `9333` | 桌面端 Quick 的 CDP 端口 |
| `QUICK_WEB_CDP_PORT` | `9445` | 网页版 Chrome 的 CDP 端口 |
| `QUICK_WEB_PROFILE` | `~/.chrome-cdp-profile` | 网页版专用的持久 profile 目录（登录态存这里） |
| `QUICK_WEB_REGION` | `us-east-1` | Quick 网页版所在区域 |
| `QUICK_WEB_ACCOUNT` | `your-quick-account`（占位符） | **你的 Quick 账户名**。代码里不内置任何真实账户，跑网页版前必须设置 |
| `QUICK_WEB_BASE` | 由上面两项拼出 | 整体覆盖起始 URL 前缀（设了它就忽略 region/account 两项） |
| `QUICK_AUTH_USER_DATA_DIR` | 你日常的 Chrome | 用哪个 Chrome 数据目录打开连接器授权页 |
| `QUICK_AUTH_PROFILE` | 最近使用的配置 | 其中的配置目录名（`Default` / `Profile 1` …） |
| `QUICK_UNAUTH_MARKERS` | `signin,login,authorize,oauth,sso` | 「未登录页」的 URL 特征，逗号分隔；命中任一即判为未登录。不同组织的身份提供方域名不同，用它按需覆盖 |

```bash
# 典型配置：指定你自己的账户与区域
export QUICK_WEB_REGION=us-east-1
export QUICK_WEB_ACCOUNT=my-quick-account

# 或者直接整体覆盖起始 URL（结尾斜杠有无都行，代码会补齐）
export QUICK_WEB_BASE=https://us-east-1.quicksight.aws.amazon.com/sn/account/my-quick-account/start

# 若你的登录跳转域名不在默认特征里，补上自己的关键词
export QUICK_UNAUTH_MARKERS=signin,login,authorize,oauth,sso,my-idp
```

> 空值或纯空白的 `QUICK_UNAUTH_MARKERS` 会**回退到默认值**，而不是悄悄关掉登录态检查。

---

## 🚀 快速开始

```bash
git clone https://github.com/aws-samples/sample-quick-control.git
cd sample-quick-control/scripts

# ── 桌面端：确保带调试端口运行 → 发问题 → 截图 ──
uv run --with playwright python quick_ctl.py ensure
uv run --with playwright python quick_ctl.py ask "帮我分析这份收入数据的异常"
uv run --with playwright python quick_ctl.py screenshot /tmp/q.png

# ── 网页版：一条命令起持久 profile 实例 ──
export QUICK_WEB_ACCOUNT=my-quick-account       # 必须先设成你自己的账户
uv run python web_ensure.py ensure              # 幂等：已在跑就直接返回
uv run python web_ensure.py login               # 首次：在弹出的窗口里手动登录
uv run python web_ensure.py doctor              # 两项体检：CDP 端口 / 登录态
uv run python web_ensure.py status              # JSON: cdp_ok / signed_in / url / tabs / port / profile

# ── 驱动网页版（登录态持久，重启该实例无需重新登录）──
uv run --with playwright python chrome_as.py goto spaces
uv run --with playwright python chrome_as.py list
uv run --with playwright python chrome_as.py search "quarterly revenue"
uv run --with playwright python chrome_as.py screenshot /tmp/web.png
```

`web_ensure.py` 五个命令：`ensure`（幂等确保通道就绪）/ `status`（JSON 状态）/ `login`（等你手动登录）/ `doctor`（体检 + 修复建议）/ `restart`（改端口或清状态后重启该实例）。

> **写操作有护栏**：破坏性命令必须显式确认，例如 `chrome_as.py delete-space` 不带 `--confirm` 会以 exit code 2 拒绝执行。

---

## 🧱 内容流水线：HTML 门户 → Space → App

把一个大型本地 HTML 门户搬进 Quick：**Space** 存素材，**App** 是阅读层。权威的分步规程见 `SKILL.md`「内容流水线」节。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/pipeline-flow.dark.svg">
  <img src="./docs/pipeline-flow.svg" alt="内容流水线流程图">
</picture>

```bash
cd scripts
C="uv run --with playwright python chrome_as.py"
$C create-app "用 <Space> 里的文件做一个 App"                # 打印 app_id=<uuid>；Quick 反问则退 3
uv run --with playwright python app_fill.py <app_id> <sections_dir> seed    # 一条消息一个板块
$C publish-app --app <app_id>                                # 操作菜单 → 发布 → 确认
uv run --with playwright python app_fill.py <app_id> <sections_dir> topup   # 只重发空壳板块
cd .. && make doctor APP=<app_id>                            # 只读体检
```

**四条硬约束（每条都是一次真机翻车换来的）：**

1. **一条消息只喂一个板块，且 ≤24K 字符。** 批量喂会被摘要成空壳（保真 27%）；32K 单条等 900s 也不落地。
2. **完成判据 = 会话面板里的版本号涨了** —— 只读单个按钮的完整文字（`版本 N`，可带 `(已发布)`），不读页面正文：正文里有你刚灌进去的内容（如日期 `2026-08-18`）。读不到基线版本就拒绝发送。
3. **超时 ≠ 失败，版本 +1 ≠ 改对。** 先发布，再读已发布的 `/view/` 页决定重发什么。
4. **Quick 用选择题反问就停下。** 只认**发送后新出现且未作答**的题（旧题留在会话里）；流水线退 3，由人作答，绝不替人选。

**搬得准不准，用 `app_diff.py` 逐条核对**（标题 / 段落 / 单元格 / 图中文字一条条配对）。2026-12-25 对三个已发布门户实测（只算发布后没再改过的板块）：80 个板块里 73 个一字不差；12,371 条里一致 12,120 条（98.0%）、缺 241、改 10、重 20。缺的几乎都是整块内容：三张图、一个板块的约三分之二。

早期只比字数：批量 27% → 一板块一条 79.1% → 加版本号判据 + 位置规则 + 切分 97.5%。这个比值答不出缺了哪句，一漏一重还会抵消，已停用。

> ⚠️ 这里的每个写操作（建 / 追加 / 发布 / 共享）都会改真实资产。先在一个可丢弃的 App 上试；不要对不属于你的 App 跑写命令。App 写命令必须显式 `--app <uuid>`，没有「取第一个标签」的兜底。

---

## 📦 可选：作为 Claude Code Skill 安装

本项目有**双重身份**：既是独立可用的 CLI 工具集，也是一个 Claude Code Skill（靠 `SKILL.md` 的 frontmatter 声明触发词）。安装 = **把仓库软链接进 `~/.claude/skills/`**：

```bash
# 1. clone 到你放代码的地方（路径任意）
git clone https://github.com/aws-samples/sample-quick-control.git ~/Code/sample-quick-control

# 2. 软链接进 skills 目录
#    ⚠️ 目录名必须与 SKILL.md frontmatter 里的 name 一致（当前为 amazon-quick-control）
ln -s ~/Code/sample-quick-control ~/.claude/skills/amazon-quick-control

# 3. 核验
ls -la ~/.claude/skills/amazon-quick-control
```

- **为什么用软链接而不是复制**：改仓库里的代码，skill **即时生效**，不必重新安装或维护两份。
- **什么时候生效**：`SKILL.md` 正文每次调用现读，改完立即生效；但 **frontmatter 的 `name` / `description` 是启动时加载的** —— 改了触发词需重启 Claude Code 才认。
- **只想当普通 CLI 用**：跳过第 2 步。`scripts/*.py` 都是自包含的，直接 `uv run` 跑。

---

## 📂 脚本一览

| 脚本 | 作用 |
|---|---|
| `quick_ctl.py` | 桌面端 CDP 控制，**87 个命令**，端口 `:9333`。`settings-show` / `feed-sources` 只读；`set-theme` / `set-send-key` / `set-browser` / `set-response-pref` / `set-model` / `set-effort` 已是目标值不点，否则改完回读。点击走 `_click()`：检测到卡住的对话框遮罩就退 DOM click 并在 stderr 留痕；入口已不存在的命令退 **4** |
| `chrome_as.py` | 网页版 CDP 控制，**56 个命令**（导航 / 感知 / 点击 / 填表 / 读列表 / 截图 / Space / App），端口 `:9445`。App 写命令须 `--app <uuid>`（`fullmatch` 校验） |
| `web_urls.py` | 网页版 URL 约定的**唯一来源**（`QUICK_WEB_REGION` / `QUICK_WEB_ACCOUNT` / `QUICK_WEB_BASE`） |
| `web_ensure.py` | 网页通道启动与自愈：`ensure` / `status` / `login` / `doctor` / `restart` |
| `pipeline_doctor.py` | 网页通道 + 内容流水线只读体检；单会话，JSON + 退出码 |
| `area_engine.py` / `chat_dom.py` / `cli_guard.py` | 两条界面通道共用：任意区引擎 / 读对话与导出 / 端口锁、时限、失败留现场 |
| `quick_watch.py` | 所有对话的状态（`status-all`）、前后切换对话、例程、Feed 卡片完成与撤销 |
| `quick_more.py` / `quick_chat.py` / `web_chat.py` / `web_bi.py` | 桌面零散动作（设置、待办、建空间、只填不发的回信草稿）/ 对话细节 / 网页聊天与一句话创建 / 控制面板与数据集（只读） |
| `quick_api.py` | 官方 API：拉取、差异、推送、发布与回滚、刷新、快照、删除；不带 `--yes` 只演练，写前备份，别人在你拉取后改过就拒绝 |
| `../tools/ui_inventory.py` | 界面功能清单：`scan` 真机扫控件并点名没登记的；`--check` 不碰真机 |
| `auth_browser.py` | 把 `https` 授权链接开到指定的 Chrome 配置（`show` / `open`）；`connect` 用它 |
| `app_editor.py` | **共享原语库** —— 所有判据的唯一实现：版本号、会话面板展开、选择题反问检测、编辑会话标签认领、`elementFromPoint` 可点判据、确认按钮精确匹配、读已发布页 |
| `app_fill.py` | `seed`（逐板块追加）/ `topup`（补空壳、报重复）/ `replace`（门户改了同步进 App） |
| `app_feed_parts.py` | `split`（按 `<h3>` 切超长板块，纯函数）/ `check`（校验 `_ORDER.json`）/ `feed`（正文分段 + 每张图一条） |
| `app_preflight.py` | 灌之前先读编辑器草稿：把本地板块对应到 App 里的真实 id，会产生重复就一条不发 |
| `app_diff.py` | App（加 `--draft` 核对还没发布的草稿）与本地原文逐条核对：缺 / 改 / 重 / 多各列清单；只读，有差异退 1，读不到退 3 |
| `app_feed_svgs.py` | SVG 逐张喂进 App；位置规则「追加而非替换 / 已存在则不动」 |
| `space_upload.py`、`space_delete_files.py` | 逐个上传 Space 文件 + 300s 轮询列表（~1MB 文件 >120s 才出现）/ 按文件名删除 |
| `verify_app_visual.py` | 密集逐屏截图 + 底板色像素判据 |
| `map_screen.py`、`crawl_all.py`、`probe_settings.py`、`verify_all.py` | 桌面端界面采集到 `/tmp/quickmap/*.json`、设置页探测、单会话 PASS/FAIL 全检 |

---

## 🧪 测试

```bash
make check                 # lint + 无真机测试 + README 数字核对（推前必跑）
make browser               # 页面里的 JS：真 Chromium 对固定 HTML
make mutate                # 变异验证：每条登记的变异都必须让对应测试变红
make doctor APP=<app_id>   # 网页通道 + 内容流水线只读真机体检
```

直接跑 `pytest` 不碰真机；要跑真机层加 `-m realmachine`（别和其他命令同时跑）。

四层，共 **360 项**（351 无真机 + 9 真机）；通道未就绪的真机测试自动 skip。

- **单元**（`test_unit.py`、`test_web_ensure.py`）：17 区别名、视图 / 筛选 / 分页映射、`web_urls` 单一来源、桌面端新旧导航名映射与「没入口不猜」、`--app` UUID 校验、CDP 只连回环、`status` JSON 契约、未登录判据及其覆盖
- **区域与清单**（`test_areas.py`）：会改动的菜单项要 `--yes`、行整名匹配、「还在加载」报错而不是当空表、清单不留条目名
- **共用层与官方 API**（`test_core.py`、`test_quick_api.py`）：端口锁、时限、只认这一次的回复、加载失败不当空表、API 写操作默认演练与冲突拒绝
- **页面 JS**（`tests_browser/`，`make browser` 单独跑，不计入上面的项数）：读消息、排除线程面板、导出不触发下载
- **登录与接入**（`test_connect.py`）：Chrome 配置不静默切换、只收 `https`、连接器与对话整名匹配、接入不改深浅色
- **E2E**（`test_e2e.py`）：桌面端 `status` / 端口 / `read`，网页版 `status` / 已登录 / `goto`+`list` / 截图 / 软失败 / `delete-space` 缺 `--confirm` 退 2 —— **全部只读，不建资产**
- **内容流水线判据**（`test_pipeline.py`）：版本号只认单个按钮（含 `(已发布)` 后缀）、确认按钮精确匹配、空壳与重复判定、Space 上传文件名比对、按 `<h3>` 切分不切断表格、只认**新出现且未作答**的选择题、编辑会话标签认领、小 App 已发布页可读
- **灌前体检与对话状态**（`test_app_preflight.py`、`test_watch.py`）：会重复就一条不发、同名对话必须给 id、空白页不当内容读走
- **回归**（`test_regression.py`、`test_mutate_runner.py`）：全部脚本按 `requires-python` 最低版本解析、56 个网页命令逐个契约护栏（AST 检查）、`--confirm` 真把关、`SKILL.md` 字节预算、CI 词表对工作树的本地扫描 —— 以及变异执行器自身的测试

**变异测试**：`tests/mutations.ini` 68 条变异，每条都是代码退回一次真机上真实出现过的缺陷。仓库自带的 `tools/mutate.py`（约 150 行）逐条打入、只跑对应的 `expect` 测试、要求它变红；`expect` 收集不到或基线本来就红时拒绝运行，超时只算「没证明」不算变红，源码逐字节还原 —— 四种会让变异测试假绿的方式，各有一条测试守着。

> 真机测试靠 `tests/conftest.py` 探通道决定 skip。**关键**：探测必须**验发现层真响应**（`/json/version`），而不是只看端口在 LISTEN。登录判据与 `web_ensure.unauth_markers()` **同源**，不另抄一份。

### CI（GitHub Actions，`.github/workflows/ci.yml`）

runner 上既没有 Quick 桌面端也没有 CDP Chrome，所以 pytest **拆成两步跑**，各自断言不同的事：

| 步骤 | 命令要点 | 期望 |
|---|---|---|
| 无真机层 | `-m "not realmachine"` | **351 passed / 0 skipped** —— 出现 skip 即说明护栏被静默 |
| 真机层 | `-m realmachine` | **9 skipped / exit 0** —— 这一步本身就是对 conftest skip 逻辑的回归测试 |
| 变异测试 | `tools/mutate.py tests/mutations.ini`（2 片） | **每条都变红** —— 有一条存活即说明某个判据失活 |

- workflow 里写死 `QUICK_CDP_PORT=59333` / `QUICK_WEB_CDP_PORT=59445`（不存在的端口），防止 runner 上偶然有服务占用 9333/9445 把真机测试"唤醒"后失败。
- 另有两个 lint 作业：`ruff check .`（版本钉在 `ruff>=0.12,<0.18`，与 `pyproject.toml` 同源，避免规则漂移）与 `ruff --isolated --target-version py310 --select E9` 语法门（`--isolated` 绕过 pyproject 的 ignore，保证有人调 ignore 列表也绕不过）。
- pytest matrix 测 **3.10 与 3.13**：3.10 是 `requires-python` 声明的最低版本，f-string 反斜杠一类不兼容**只在 3.10 才暴露**。
- ⚠️ pytest 步骤必须带 `--with 'ruff>=0.12,<0.18'` —— `test_min_python_syntax_gate` 用 `shutil.which("ruff")` 做 skipif，PATH 上没 ruff 时它会**静默跳过**，CI 就变成假绿。
- 另有 hygiene 作业：凭证形状字符串扫描 + `pyproject.toml` 版本与 `CHANGELOG.md` 顶部版本一致性。

---

## ⚠️ 踩坑录（血泪固化）

<details>
<summary><b>展开 18 条实战踩坑</b></summary>

1. **调试端口只在启动时开**：运行中的 Chrome / Electron 无法热加调试端口，必须带 `--remote-debugging-port` 重启。桌面端由 `quick_ctl.py ensure` 处理；网页端用持久 profile + `--remote-debugging-port=9445` 起。
2. **端口 LISTEN ≠ 是 DevTools**：本机某端口有服务在听，不等于它是 DevTools 端点。曾把「进程没带调试参数 + 端口被无关服务占用」误读成「企业策略封锁了 DevTools」，据此把整条网页通道锁在一个绕远的方案上近一个版本周期。**正确排查顺序：先确认目标进程的启动参数，再谈外部封锁**；判据用 `GET /json/version` 是否返回浏览器信息，不用 `lsof`。
3. **单会话纪律**：真机只有一个浏览器实例、单会话。**不要并发驱动**，只读优先，一次一个动作；要并行只能并行"分析已 dump 的数据"。
4. **删除确认的 i18n 陷阱**：删除空间弹窗提示键入 `Delete`，但实际校验的是本地化后的词（中文界面下是「删除」）。删除类确认词要跟界面语言一致，别照抄英文提示。
5. **生成 artifact 有长静默期**：Quick 生成看板跑代码时 UI 不吐字，「文字稳定」判据会提前误判完成。用 `wait-done`（看 Stop 按钮消失）+ 固定缓冲。**可靠 >> 快**。
6. **SPA 时序**：文本出现 ≠ 元素可交互（表格行 / 按钮后挂载）。所有点击与行定位用自重试轮询，不用固定 `sleep`。
7. **系统截图权限**：终端无「屏幕录制」权限时 `screencapture` 报 `could not create image from display`。CDP 下更直接：`page.screenshot()` **不依赖屏幕录制权限**。
8. **playwright over CDP 三坑**：不要 `b.new_page()`（报 `Browser context management is not supported`）；要复用 `b.contexts[0]` 里 URL 命中目标站点的 page；开新标签走 CDP HTTP `PUT /json/new?<url>`。
9. **运行中绝不把浏览器提到前台**：`page.bring_to_front()` 会把 Chrome 变成系统前台窗口，你接下来打的字 / 口述就落进 Quick 的输入框。真机上发生过两次，都被草稿保护拦下（输入框里有不是自己写的文字就拒绝清空）。只有 `read_view` 仍会提前台 —— 后台标签不渲染。
10. **选择题不是回复**：新的编辑会话常以一道选择题开场（`fieldset` + `role=radiogroup`）。只把**发送后新出现且仍未作答**的题当成待处理 —— 否则一道旧题会挡住之后每一条消息。
11. **发送前先读基线版本**：基线读不到（面板没展开，或没认出 `(已发布)` 后缀）时，之后每个板块都会被报「没落地」，尽管它们其实落地了。现在流水线先展开面板，读不到基线就拒绝发送。
12. **`page.url` 在应用内跳转后会滞后**：客户端路由切换后它可能停在旧值（14 次里 3 次），于是「点了没到」其实是误报。改问页面自己：`page.evaluate("location.href")`。
13. **可访问名会带徽标**：有未读时左栏按钮叫 `Feed 1 1 unread`，精确匹配 `Feed` 会等满 30s 超时。匹配「名字 + 可选徽标」，并把查找限定在左栏 `<nav>` 里 —— 信息流卡片上也有叫 `Chat` 的按钮。
14. **Playwright 接入会改深浅色**：`connect_over_cdp` 默认强制浅色，断开再还原，深色的 Quick 每条命令闪白一次（3 次接入变色 6 次）。桌面端一律 `no_defaults=True`，变色 0 次。
15. **桌面端请求不一定经过网络层**：1.2.5120 起走 Electron IPC，`page.route` 与响应事件都看不见。要截返回值，在页面里包 `Response.prototype.json`，两种传输都经过它。
16. **桌面端的下载由主进程弹「Save file」窗口**，自动化关不掉，页面里也拦不住。导出在 `URL.createObjectURL` 里截下内容再抛 `AbortError`，下载就不会发起；Quick 随后误报的「下载失败」一并关掉。
17. **桌面端页面不要 `reload()`**：会报 `ERR_FILE_NOT_FOUND` 并停止渲染，只能重启 Quick，而重启可能要重新登录。
18. **侧栏只渲染看得见的几行**：56 个对话直接读只有 19 个，要从头滚到尾收齐，「标题唯一」才算数。

**早期 AppleScript 实现的历史约束 —— 迁到 CDP 后已消除**（保留备查）：

- **JS 绝不在 shell heredoc 里手拼**：shell / AppleScript / JS **三层转义地狱**，箭头函数 `=>`、spread `...`、`<`、`\s`、中文引号任一层错位就 `syntax error`；当年 JS 一律被迫写 ES5。
  → CDP 下 `page.evaluate` 直传函数对象，没有转义层，现代 JS 实测正常，ES5 约束作废。
- **富前端组件反自动化 → 剪贴板 hack**：确认框是受控输入组件，纯 JS 注入（`nativeSetter` / `_valueTracker` / 合成事件链）**全部无效**，当年唯一解 = `pbcopy` + 把标签提到前台 + `Cmd+A`/`Cmd+V`。
  → CDP 下 playwright 原生 `locator.fill()` **实测直接写入**，剪贴板 hack 与"必须提前台"一并退役。

</details>

---

## 🧹 Cleanup 清理

本项目不创建任何云端资源，清理只涉及本机：

```bash
# 1. 关掉调试用的 Chrome 实例（只杀这个独立 profile 的实例，不动你的主浏览器）
pkill -f "user-data-dir=$HOME/.chrome-cdp-profile"

# 2. 删掉持久 profile 目录（含登录 cookie —— 删了下次要重新登录）
rm -rf ~/.chrome-cdp-profile

# 3. 采集脚本的 dump 产物
rm -rf /tmp/quickmap

# 4. 若装成了 Claude Code Skill，移除软链接（不会删你的 clone）
rm ~/.claude/skills/amazon-quick-control

# 5. 删掉 clone 本身
rm -rf ~/Code/sample-quick-control
```

> 桌面端 Quick 是你自己的应用，按平常方式退出即可；本项目不改它的任何持久化设置（除了你显式调用 `set-*` 命令时）。

---

## 🔐 Security 安全

- **不接触凭证**：本项目不读、不存、不传输任何用户名 / 密码 / token / cookie。登录完全由你在弹出的浏览器窗口里手动完成，会话由该 profile 目录自行持久化。
- **只绑回环**：所有 CDP 连接都走 `127.0.0.1`，有单元测试守着（`test_cdp_endpoint_uses_loopback`）。**不要**把调试端口绑到 `0.0.0.0` 或转发到公网 —— 那等于把浏览器控制权交出去。
- **持久 profile 目录含登录态**：`~/.chrome-cdp-profile` 里有会话 cookie，请按敏感数据对待（勿备份进公共仓库、勿拷给他人），不用时按上面的 Cleanup 删掉。
- **破坏性操作需显式确认**：删除类命令必须带 `--confirm`，否则拒绝执行。
- **不要在 `QUICK_WEB_*` 里放机密**：这些变量只是区域 / 账户名 / URL 前缀，会出现在进程列表与日志里。
- 发现安全问题请按 [SECURITY.md](./SECURITY.md) 报告（**勿**开公开 issue）。

---

## 🤝 Contributing

欢迎贡献，请先读 [CONTRIBUTING.md](./CONTRIBUTING.md)；参与本项目需遵守 [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)。

---

## 📜 License

本项目采用 **MIT-0** 许可 —— 见 [LICENSE](./LICENSE)。变更记录见 [CHANGELOG](./CHANGELOG.md)。
</content>
