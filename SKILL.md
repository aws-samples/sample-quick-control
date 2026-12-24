---
name: amazon-quick-control
description: 程序化控制本机 macOS 上的 Amazon Quick——桌面端（Electron，CDP :9333）发消息/收回复、开新对话、切历史、切模型/思考强度、上传文件、@agent、看 Activity feed、Mission Control、连接器、生成交付物；网页版（Chrome CDP :9445，quicksight.aws.amazon.com）13 区导航/搜索/筛选/建删空间/建发布共享 App；内容流水线：大 HTML 门户→ Space 知识库 → 逐板块灌进 App → 发布 → 校验保真度。凡 Quick 界面能点的都能自动化。触发词：控制 Amazon Quick、操纵 Quick、自动化 Quick、让 Quick 做、在 Quick 里、Quick desktop 自动化、quick_ctl、Quick 网页版、quicksight 网页自动化、Quick Spaces、建空间、上传 Space 文件、发布 Quick App、灌 App、App 保真度、共享 App、Chat agent 指令。当用户要用 AI 自动驱动本机 Amazon Quick 桌面客户端或其网页版执行任何操作时使用。
---

# Amazon Quick 控制 skill

**这是「演员」层**:驱动 Quick 点 / 填 / 读 / 等。具体演示剧本、客户内容(门户 HTML、`_ORDER.json`、交付门禁)住在各自的仓库,用 `subprocess` 调本 skill。

通过 **CDP** 控制本机 Amazon Quick 的两个目标,协议统一,差异只在进程与端口:

| 目标 | 进程 | 端口 | 脚本 |
|---|---|---|---|
| 桌面端 | Amazon Quick.app(Electron) | `:9333` | `quick_ctl.py` |
| 网页版 | Chrome 持久 profile `~/.chrome-cdp-profile` → `quicksight.aws.amazon.com` | `:9445` | `web_ensure.py` + `chrome_as.py` + 内容流水线 |

`:9222` 是**与 DevTools 无关的其他服务,永不连接**(v1.x 曾误判它为「被策略掐死的 DevTools」,实为那个端口上就没有 DevTools)。

## 前提

- 以软链接安装:`~/.claude/skills/amazon-quick-control` → 仓库 clone 处;改代码即时生效。见 [README](./README.zh-CN.md)。
- 本机已装 `/Applications/Amazon Quick.app` 且已登录;一律 `uv run --with playwright`。
- 新机器首次:`uv run --with playwright python -m playwright install chromium`。
- 网页版首次:`export QUICK_WEB_ACCOUNT=<你的 Quick 账户名>`(或 `QUICK_WEB_REGION` / 整体覆盖 `QUICK_WEB_BASE`,唯一来源 `scripts/web_urls.py`)→ `uv run python web_ensure.py ensure`(起 CDP 实例,幂等)→ `login`(**在弹出窗口里人工登录**)。之后会话持久,日常只需 `ensure`。未登录页特征可用 `QUICK_UNAUTH_MARKERS` 覆盖。

## 快速开始

```bash
cd ~/.claude/skills/amazon-quick-control/scripts
Q="uv run --with playwright python quick_ctl.py"
$Q ensure                      # 桌面端带调试端口运行(未开会重启)
$Q ask "帮我分析这份收入数据的异常"
$Q screenshot /tmp/q.png
C="uv run --with playwright python chrome_as.py"
uv run python web_ensure.py ensure && $C goto spaces && $C dump quicksight
make doctor APP=<app_id>       # 网页通道 + 流水线只读体检(Quick 改版后、拿不准时先跑)
```

## 核心铁律(改脚本必读)

1. **调试端口**:`ensure` 直接跑 `.../MacOS/Amazon Quick --remote-debugging-port=9333`(`open --args` 对 Electron 不可靠)。端口可用 `QUICK_CDP_PORT` / `QUICK_WEB_CDP_PORT` 改。
2. **连对窗口**:桌面端按 `title=="Amazon Quick"` 选主渲染窗口,不要 `pages[0]`;网页版按 URL 精确选标签(见铁律 9)。
3. **桌面端点击一律走 `_click()`**:先真实点击 3s,不行退 DOM click 并在 stderr 留痕。2026-12 实测:对话框关闭后遮罩卡在 `data-ending-style`(窗口在后台,过渡动画不结束)吃掉整页指针 —— 检测到就直接 DOM click。改版后**没找到入口的命令退 4**(`EXIT_MOVED`),不猜着点。
4. **等生成结束**用判据,不用固定 sleep:桌面对话 `_wait_idle()`;**看板类 artifact 有长静默期**(跑 Python 时不吐字),要用 `wait-done`(Stop 按钮消失)+ 固定缓冲。可靠 >> 快。
5. **输入框**:placeholder 含 "Ask a question" 的 textarea;输入前 `Meta+A`→`Backspace`。
6. **含 `$` 的文本传参用 `"$(cat 文件)"`** —— `$6,644,960` 会被 shell 吃成 `,644,960`。
7. **单实例、不并发**:桌面端与网页端各只有一个控制通道。并发会抢输入框/导航;要并行只能并行「分析已 dump 的数据」。
8. **网页版只读优先**:写操作(建/删/发布/共享)= 生产资产,只在用户明确要求时跑。
9. **多标签共存时按 id 精确匹配**:`[-1]` 曾取到另一个客户的 App 页,对错页轮询了 18 分钟。每次 `publish-app` 都开新页,`/view/<App>` 常有 3+ 个陈旧标签。
10. **点按钮同时锁「文本精确匹配」和「作用域」**:子串 `/allow|deny/i` 把 Deny 也点了;不限 dialog 拿到工具栏同名「发布」→ 无限循环。

## 🎯 判据铁律:观测量必须与被观测对象隔离

最容易犯的错不是选择器写错,而是**判据测错了对象**。全部实测踩过:

| 错误判据 | 为什么骗人 | 代价 |
|---|---|---|
| 页面文本连续两轮不变 = 构建完成 | 输入框**回显我刚发的消息** | 连发 4 个板块只落地 1 个 |
| body 上跑 `版本\s*(\d+)` | 匹配到**灌进去的内容**里的「版本 2026-08-18_01」 | 读出 2026,一路超时 |
| 页面含「已发布」= 发布成功 | **上一次发布**留下的字样 | `/view/` 里 SVG 仍是 0 |
| rect 有宽高 + visible = 能点 | 元素在**视口之外**(x=1957 > 1920) | 11 个操作全部超时 |
| `set_input_files` 成功 = 上传成功 | 处理有**分钟级延迟**(~1MB 要 >120s) | 误删重传在路上的文件 |
| 前缀 in 全页 and 后缀 in 全页 = 文件存在 | 前缀命中同目录**旧文件** | 不存在也报存在 |
| UI 显示 `Connected` = 已授权 | 后端仍 `auth_required` | 白查一轮 |
| 版本号 +1 = 指令生效 | App **接受了改动但没改对** | 改外壳 4 次全「接受」,页面一字未变 |

**对策(按优先级)**:
1. 🥇 **用直接回答问题的原生查询**。「能点吗」= `document.elementFromPoint(中心点) === 元素`,一次回答存在/可见/在视口内/没被遮挡。
2. 🥈 **用对方维护、我无法影响的计数器**:App 工具栏 `版本 N`,**只匹配单个按钮的完整文字**(`app_editor.parse_version`)。
3. 🥉 **判据语义与问题对齐**:版本号回答「有没有改动」≠「内容到位没」。超时后**先读已发布页的实际内容**再决定重试。
4. **相对定位 + 重试 = 覆盖风险**:prompt 写「追加到已有 figure 之后 / 已存在则不动」,不要写「放在 h2 下方」。
5. **权限变更后用一次真实操作验证**,不信 UI 状态标签。

## 桌面端命令(`quick_ctl.py`,无参数看完整帮助)

| 组 | 命令 | 说明 |
|---|---|---|
| 连接 | `ensure` `status` `screenshot` `map` | map = dump 当前屏所有可点元素 |
| 对话 | `send` `ask` `type` `clear-input` `read [--full]` `stop` `new-chat` `regenerate` `wait-done` | `type` 只输入不发(现场演示用) |
| 历史 | `list-chats` `open-chat` `delete-chat <完整标题>\|--current --yes` `search-chats` `export` | 删除只认完整标题、删后回读;`regenerate` = 编辑最后一条用户消息原样 Rerun |
| 模型 | `set-model <Fast\|Balanced\|Smart>` `set-effort <Low\|Medium\|High>` `set-mode "<agent 名>"` | 模型菜单 → Thinking 子菜单,档位随模型变,不在场的退 2 并列出可选;右侧 Feed 面板开着时模型按钮被收起,命令会先关面板;`set-mode` 新版 = 切换输入框左上的 agent |
| 上下文 | `attach <文件>` `add-folder` `add-space` `web-search-toggle` | Web search 是就地开关(回读勾选);Folder access / Spaces 点了弹对话框 |
| 导航 | `nav <Chat\|Feed\|Library\|Customize\|Routines\|Apps\|Spaces\|Mission control>` `settings <Settings\|My context\|Capabilities\|My computer>` | 旧名自动映射(`NAV_ALIAS`);Settings / My context 在用户菜单,Capabilities = 「Manage data sources and connections」 |
| 功能区 | `feed [--ask]` `feed-done` `agents [--search]` `run-agent <名>` `mission [--filter All\|Needs input]` `routines [--search]` `run-routine <名> --yes` `connectors [--search]` `artifacts` | Mission control 是开关面板(已开不再点);Schedules → `routines` |
| 消息操作 | `msg-copy` `msg-reply` `msg-edit` `msg-react` | 回复上 = Copy / Add reaction / Speak message;用户消息上 = Copy / Reply in thread / Edit message。找不到退 1 |
| 登录连接器 | `connect "<完整名>" [超时秒]` | 截下授权链接,开到**日常 Chrome**(有登录态),等面板变成已连接;已登录直接退 0,超时退 3。换浏览器:`QUICK_AUTH_USER_DATA_DIR` / `QUICK_AUTH_PROFILE`;单独开链接:`auth_browser.py open <https>` |
| 数据面板 | `connectors` `list-folders` `refresh-connections` `add-folder-dialog` | 右侧「All data and apps」面板,读完关回去;🔴 面板里的「Delete knowledge graph」永不点(`PANE_NEVER_CLICK`) |
| **任意区** | `area <区> [--search][--sort]` `area-menu` `area-do <区> "<名>" "<菜单项>" [--yes]` `area-toggle` `favorite` `rename` | 区 = library routines apps spaces feed agents skills flows plugins connectors knowledge brand;网页版同名命令(同一份 `area_engine.py`)。只认完整名字;改动 / 对外的菜单项要 `--yes`,除删除外弹窗不替你确认;菜单项中英文都认 |
| 零散 | `incognito on\|off` `rename-chat` `chat-do` `todos [add\|done\|delete]` `calendar` `feed-reply` `connect-all --yes` `setting ["<名>" [<值>]]` | `feed-reply` 只填草稿**不发送**;`connect-all` 是真实授权;`setting` = 语音 / 通知 / 时区 / 并行数等 14 项 |
| 已退役(退 4) | `task-list` `session-tabs` `msg-more` `remove-folder` `set-feed-interval` `clear-all-data` | 新版无入口,不猜 |
| 记忆 | `context-graph [--search]` `context-memory [--search]` `refresh-graph` | My context 两个标签每次显式选(状态跨命令保留) |
| 个性化 | `settings-show`(只读 JSON) `set-theme <Light\|Dark\|System>` `set-send-key <Enter\|Cmd+Enter\|Ctrl+Enter>` `set-browser <名>` `set-response-pref "<文本>"` `feed-sources`(只读) `toggle-feed-source <名> [on\|off]` | Settings 子页 Appearance / General / Chat + Feed「More feed actions → Feed settings」。已是目标值不点,改完回读;选项按「完全相等 → 唯一前缀」对,对不上退 2。`set-feed-interval` / `clear-all-data` 新版已无 ⇒ 退 4 |
| 逃生舱 | `click "<文字>"` `click-role "<label>"` `eval "<js>"` `wait-idle` | |

地址判断用 `location.href`,不用 `pg.url`(SPA 内跳转后会滞后)。界面元素采集:`map_screen.py` / `crawl_all.py` → `/tmp/quickmap/*.json`。全能力自检:`verify_all.py`。**接入 `:9333` 一律 `no_defaults=True`**(否则 Playwright 强制浅色,闪白)。**界面上有没有漏做的**:`docs/ui-inventory.md`(`tools/ui_inventory.py scan`,新按钮会被点名)。**逐条覆盖度**:`docs/coverage.md`(`tools/cmd_coverage.py`;CI 核对命令清单 / 帮助 / 登记表一致,`--strict` 要求每条在当前 Quick 版本上验过)。

### 桌面 vs 网页:谁能做什么

- ✅ **桌面自然语言能触发**:Research(深度研究)、Application(会话内 App)、Flows/定时任务、Chat agents(写操作弹权限框需点 Allow)。
- ⚠️ **必须走网页版**:**Space 的创建**(桌面无 `create_space`)、**原生 Dashboard 创建/发布**、**App 发布到库并共享**(桌面「生成」的 App 只是会话产物,团队访问不到)。

## 网页版命令(`chrome_as.py`,底层 CDP)

```bash
uv run python web_ensure.py ensure|status|doctor|login|restart
C="uv run --with playwright python chrome_as.py"
# 通用原语
$C tabs | state quicksight | buttons quicksight | click quicksight "库" | fill quicksight "名称" "值"
$C eval quicksight "<js>" | evalf quicksight <jsfile> | screenshot [路径]
# 读(零副作用)
$C goto spaces            # 13 区(`chrome_as.AREAS`):feed/mystuff/spaces/research/agents/apps/flows/analyses/dashboards/data/personal/shared/routines(支持中文别名);等区标题或表头渲染出来才返回
                          # 2026-12 改版:mystuff → 资料库 library;agents / flows → 自定义 customize?tab=…
$C wait-text "创建空间" 15 | dump quicksight | list quicksight
$C view card | filter mine | search "财务" | sort "名称" | page next | tab "库"
$C open "<资产名>" | open-menu "<资产名>"
$C area <区> [--search 词] | area-menu / area-do / area-toggle / favorite / rename   # 同桌面端
$C chat-list | chat-open "<标题>" | chat-read | chat-new | chat-stop
$C help | user-menu | toggle-nav | open-chat | chat-search | more-menu | dismiss-banner
# 写(⚠️ 生产资产)
$C create-space "<名>" | delete-space "<名>" --confirm | delete-app "<完整名字>" --confirm
$C chat-send "<文本>" [--no-wait] | chat-delete "<完整标题>" --confirm
$C create <agent|skill|flow|routine|analysis|research> "<描述>"   # 一句话创建;反问就 chat-send 接着答
$C create-app "<描述>"                 # 新开标签走「创建」会话,打印 app_id=…(沙盒实测 49s)
$C approve-prompts --app <id> | app-edit "<修改指令>" --app <id> | publish-app --app <id> | share-app "<alias>" --app <id>
                                      # App 写命令一律 --app:按 id 精确找编辑会话,不再作用于「第一个标签」
```

**playwright over CDP 四坑**:禁用 `b.new_page()`(报 `Browser context management is not supported`)→ 开新标签走 `PUT /json/new?<url>`,**用 `context.expect_page()` 接住新 page**(`app_editor.open_tab`)——按 URL 找回会撞重定向或命中同名旧标签,`time.sleep` 轮询 `pages` 则因阻塞事件循环永远等不到;复用 `b.contexts[0]` 里的 page;现代 JS 在 `evaluate` 里正常。

**写操作要点**:
- **删除确认的 i18n bug**:删空间弹窗提示键入 **Delete**,实际校验中文 **「删除」**。
- `locator.fill()` 直接写 MUI 输入框;但 **Space 共享框 `fill()` 不触发搜索**,必须 `press_sequentially()`。
- **SPA 时序**:文本出现 ≠ 可交互,点击用自重试轮询。

## 🔴 内容流水线:大 HTML 门户 → Space → App(现行规程)

**App 编辑器读不到附件、也读不到 Space 文件**(它会说 `cannot faithfully reproduce it 1:1`)⇒ 内容只能**粘进对话框**,而粘的粒度决定成败:

| 做法 | 结果 |
|---|---|
| 附件挂 669KB HTML 让它复刻 | ❌ 只建了空框架 |
| 分 15 批、每批 ~33K 字符(多板块) | ❌ 被摘要成空壳,保真 **27%** |
| **一条消息一个板块**(≤24K 字符) | ✅ 三个真实门户 **97–99.9%** |

**步骤**(每步的判据都在脚本里):

1. **Space 上传素材**:`space_upload.py <space_id> <file>…` —— 一次一个、300s 轮询列表确认。替换同名文件先 `space_delete_files.py`。**SVG 不能传进 Space**。
2. **建 App**:`chrome_as.py create-app "<强约束描述>"`(打印 `app_id=`)→ 必要时 `approve-prompts --app <id>`。描述太泛会被做成「markdown 阅读器」——明说「严格以 `<file>.html` 为唯一样板 1:1 复刻,不要自己设计布局」。
3. **灌板块**:
   - 每板块 ≤24K:`app_fill.py <app_id> <sections_dir> seed`(`_ORDER.txt` + `<id>.html`)。
   - 有超长板块或图文分条:`app_feed_parts.py split` 按 `<h3>` 切 → 内容仓生成 `_ORDER.json` → `app_feed_parts.py check` → `feed`。
   - 图单独喂:`app_feed_svgs.py`(组装时插入的 SVG 不在 section 文件里,不单独喂就是 0/N)。
4. **发布**:`publish-app --app <id>`(新版在会话面板「<App> 的操作」菜单里;点**对话框内**的「发布」)。
5. **补空壳**:`app_fill.py … topup` 读**已发布** `/view/`、只重发 <600 字符的板块并报重复 id。实测要多轮(27%→49%→…→97%)。**未发布就 topup 会把补好的当空壳重发。**
6. **校验**:`make doctor APP=<id>`(只读,含重复/空壳/版本号/输入框);文本/结构读 `/view/`(`app_editor.read_view`,~12s);图形用 `verify_app_visual.py "/view/<App名>"`(数 `#111823` 像素占比)。交付门禁(标题/版本横幅/重复板块)住在内容仓。
7. **门户改了**:`app_fill.py … replace --map map.json`(App 会自行重命名 section id,先读 `/view/` 拿真实 id)。

**灌入的硬事实**:
- 🔴 **2026-12 Quick 大改版**(真机,沙盒 App 全流程已验证:建 49s → 追加 30–45s/条 → 发布 → 读页 12s → 体检 23 项):编辑 App 是**主聊天里的会话**;`/edit` 默认预览,点「编辑」后**同一标签跳到 `/start/chat?conversationId=…`**(`find_editor` 按 DOM 里的 app_id 认领);「版本 N」只在右侧**会话面板**里(关着就读不到,`read_base_version` 会点「在会话标签页中打开」卡片展开),发布后变成「版本 4 (已发布)」;发布 / 共享在面板「<App> 的操作」菜单。
- 🔴 **Quick 会用选择题反问**(`fieldset` + `decision-option`,版本号不涨):`wait_settled` 连续 10s 看到**发送后新出现**的未答题就中止并打印题干与选项(实测 20s,原来白等 520s)—— 不替人选。新开编辑会话时 Quick 先发一道开场题,那道不算。
- 🔴 **不要 `bring_to_front` 编辑器**:它把 Chrome 抢到系统前台,用户此刻的键入 / 听写会落进 Quick 输入框(真机 2 次,草稿保护拦住了)。编辑器原语全走 CDP 事件;只有 `read_view`(iframe 惰性挂载)和 `composer` 的最后一招才切前台。输入框里有不是本次要发的文字时 `send_change` **拒绝清空**并中止(`QUICK_CLEAR_DRAFT=1` 放行);发送前 60s 内读不到基准版本号**不发**(否则无法判定落地)。
- **单条消息上限 ~24–30K 字符**:最大成功 23,755;32,515 连 900s 都不涨版本号。切分按 `<h3>` 边界,**绝不按字符硬切**(会切断表格)。
- **追加 100% 可靠,改外壳不可靠**:61 条板块 + 6 条横幅一次成功;而 18 条改 H1/左栏/旧版本号的精确指令,版本号涨了、页面一字未变 ⇒ 版本号/标题这类信息放进**追加的横幅 section**,不要指望改外壳。
- **「有则整块替换」会退化成追加** → 重复板块(实测 App 35 个 vs 本地 31 个)。replace 后必须查 dupIds。
- **工具栏异常态**:版本/发布/共享三按钮同时消失 → `reload` + 等 26s 自愈,已落地内容不丢(`wait_settled` 已内置)。
- 指令必须写「逐字、严禁摘要、表格保持 `<table>`、**限定语原样保留**」——限定语(待核实/旧口径/⚠️)丢了就是把存疑值说成实测值。

**读已发布 `/view/` 的四个坑**(`app_editor.read_view` 已固化):① 标签必须在前台(iframe 惰性挂载);② **先回应用列表页再进 `/apps/<id>/view`**(标签停在 `/view/<slug>` 时直接 goto 原地不动);③ 正文可能在 srcdoc frame,**也可能在顶层文档**——遍历全部 scope,不预设 `frames[2]`;④ frame 可能 +50s 才挂载,轮询而非固定等。**找文本用 frame 求值,找图形用像素,不要用滚动截图找板块、不要用 PNG 体积粗筛。**

**SVG 要求**(Quick 能在 App 内**原生生成**动效 SVG——给足绘制规范 `.md` 放进 Space 即可,实测 4/4):必须写 `xmlns` + `viewBox`;底板色**写死 `#111823`**(用页面同色会融进背景,且是像素判据);不要让 App 替你诊断渲染问题,判定权在客观测量。

## App / Space / Agent 的其余写操作

用到再读 → [`docs/web-write-ops.md`](docs/web-write-ops.md)(真机实测的逐步做法,不在入口里重复):

| 要做的事 | 那里有什么 |
|---|---|
| 把 App 共享给人 / 账户级开放 | 候选项在哪个节点、等多久;开放前先问用户 |
| Space / App / Agent 能共享给谁 | 角色与「组 / 账户级 / 改创建者」能力矩阵 |
| 删 Space 文件 | 行菜单路径与确认按钮(i18n) |
| 改 Chat agent 指令 | 富文本框的写法;改已发布 agent 的「更新预览 → 复核 → 启动」顺序 |
| 连接器显示 Connected 却报 `auth_required` | 两步修复 |

## 📦 脚本清单(`scripts/`)

| 脚本 | 用途 |
|---|---|
| `quick_ctl.py` | 桌面端全量驱动 |
| `web_ensure.py` | 网页版 CDP Chrome 就绪层(ensure/status/doctor/login/restart) |
| `chrome_as.py` | 网页版导航/读/建删空间/建发布共享 App |
| `area_engine.py` / `quick_more.py` / `web_chat.py` | 任意区通用引擎(两通道共用)/ 桌面零散动作 / 网页聊天与创建 |
| `app_editor.py` | **App 编辑器共享原语**(版本号判据、可点判据、自动确认、等落地、读已发布页)——灌内容类脚本的唯一实现 |
| `app_fill.py` | 板块灌进 App:`seed` / `topup` / `replace`;未全部确认时退出码 3 |
| `app_feed_parts.py` | `split`(按 h3 切超长板块)/ `check`(校验 `_ORDER.json`)/ `feed`(图文分条灌) |
| `app_feed_svgs.py` | SVG 逐张喂进 App |
| `space_upload.py` / `space_delete_files.py` | Space 知识库文件增删 |
| `verify_app_visual.py` | 逐屏截图 + `#111823` 像素判据 |
| `verify_all.py` | 桌面端单会话跑遍所有能力出 PASS/FAIL |
| `pipeline_doctor.py` | **网页通道 + 流水线只读体检**:CDP / 登录 / 13 区路由 / 已发布页 / 编辑器原语,JSON + 退出码。Quick 改版后先跑它 |
| `map_screen.py` / `crawl_all.py` / `probe_settings.py` | 桌面端界面结构采集与探测 |

判据的纯函数有单测(`tests/test_pipeline.py`)与变异登记表(`tests/mutations.ini`,每条还原一次真机缺陷,必须变红)。

## 被剧本调用

调用方式:剧本侧用 `subprocess` 调 `scripts/quick_ctl.py` / `chrome_as.py`,命令行参数即接口;退出码 0 成功 · 1 失败 · 2 参数错 · 3 Quick 反问需人工作答 · 4 入口已改版。

> ⚠️ 本文件与仓库**不写真实客户名 / Space 名 / 同事姓名与 alias**,一律 `<Customer>` / `<Space>` / `<alias>` 占位。CI 对全历史跑 denylist(`.github/internal-terms.txt`)。

版本演进 → `CHANGELOG.md`;后续计划 → `docs/ROADMAP.md`。
