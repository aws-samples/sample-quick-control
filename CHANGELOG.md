# Changelog

本项目所有重要变更记录于此。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

## [3.4.0] - 2026-12-25

**灌 App 之前先看草稿;侧栏里看不见的对话也找得到;人工命令逐条验完。**

### Added
- **灌 App 前的草稿体检**(`app_preflight.py`,`app_fill` / `app_feed_parts` / `app_feed_svgs` 共用):读编辑器里的草稿,把本地板块对应到 App 里的真实 id;已有重复、或再发会重复,就一条都不发;草稿里压着没发布的改动会提醒。
- **`app_diff.py --draft`**:发布之前核对草稿。原文也可以直接给 `app_feed_parts` 的目录。
- **`status-all`**:所有对话的状态(等你 / 在写 / 排队 / 未读 / 空闲),给看板用;`status` 多了 `state`。**`open-chat --next | --prev`**、**`focus`**。想法来自 aws-samples PR #6(hydrant25)。
- **`create-routine`**;`run-routine --wait` 等跑完报结果;`feed-done --undo` 撤销;`unshare-app`;`share-app` 不给名字时列出已共享给谁。
- **命令手册网页**(中 / 英):155 条命令可搜索,标明只读 / 会操作 / 要确认,附架构图与流程图;在 GitHub Pages 的 `/commands/`。

### Fixed
- 🔴 **桌面端 `export` 之后几秒弹出「Save file」窗口,等人手动点**:桌面端把下载交给主进程,原来的拦截管不到 ⇒ 在那之前接住内容并取消,不再弹窗,误报的失败提示也一并关掉。
- 窗口被挡住时 `export` 点菜单要等满 30 秒再失败 ⇒ 改用页面内点击。
- 🔴 **侧栏只渲染看得见的几行,更早的对话被当成不存在**:真机 56 个对话只读到 19 个。`list-chats` / `open-chat` / `delete-chat` / `rename-chat` / 网页版 `chat-*` 现在从头滚到尾收齐,「标题唯一」的检查也才算数。
- 🔴 **编辑 App 时面板打开的是最早那个版本**:想点最后一张预览卡,实际点了第一张。真机上版本已到 17,读成 14 或 10 ⇒ 完成判定的起点偏低,可能提前算「落地」。
- 🔴 **`share-app` 没共享也退 0**;共享框里选中候选就立刻生效,没有第二步 ⇒ 不加 `--yes` 只列候选。
- **SVG 里的注释灌进 App 会变成看得见的字** ⇒ 发送前统一去掉。
- **上一条命令留在搜索框里的词把列表过滤空,报成「没有条目」** ⇒ 列之前先清掉。
- `run-routine` 按前缀认名字、点完不回读 ⇒ 只认完整名字,看到「Running … now」才算开始。刚建好的例程 Quick 常回「Couldn't run」⇒ 最多试 3 次,仍不行就把原话报出来。
- 网页版 `chat-delete` 不收 id,同名对话删不掉 ⇒ 标题和 id 都收,回读也按 id;还停在这个对话上的其他标签一并关掉。
- 🔴 **网页版 `chat-open` 之后马上 `chat-read`,可能读到空白欢迎页还退 0** ⇒ 读和导出前先等到消息,15 秒等不到退 5。
- `feed-done` / `add-folder-dialog` 点完不核对 ⇒ 都回读。
- 发布之后读不到草稿和版本号(面板停在已发布的视图)⇒ 关掉重开。
- 例程跑出来的对话(id 以 `scheduled-` 开头)不能按 id 打开;它没有 Delete,`delete-chat` 白等 30 秒 ⇒ 直接说明怎么从列表拿掉。
- `set-mode`:切到聊天页时按钮先显示旧名字,可能误报「已经是」⇒ 隔 0.8 秒读两次;回读上限 3 → 8 秒。压测 40 次全过,原先那次失败没有复现。

### Changed
- `app_fill replace` 不再必须给 `--map`。ruff 上限放宽到 `<0.18`,规则集写死(0.17 扩大了默认集)。变异 58 → 68 条。
- 架构图与流程图全部重画成 AWS 官方图标与分组;命令帮助补齐了 18 条原来没有的说明。
- 直接跑 `pytest` 不再碰真机(它会切走正在用的窗口);要跑真机加 `-m realmachine`。

## [3.3.0] - 2026-12-25

**搬进 App 的内容逐条核对,不再用字数比。**

### Added
- **`app_diff.py`:已发布 App 与本地原文逐条核对**。两边拆成标题 / 段落 / 单元格 / 图中文字一条条配对,列出缺、改、重、多;只差引号或全半角的单独计数;`--counts` 只打印条数。只读,一个门户约 15 秒。
- 实测三个已发布门户(只算发布后没再改过的板块):80 个板块 73 个一字不差,12,371 条里一致 12,120 条(98.0%)。
- 演示稿发到 GitHub Pages:<https://aws-samples.github.io/sample-quick-control/>。成品在 `docs/deck/index.html`,改动推到 main 后由 `.github/workflows/pages.yml` 自动发布。

### Changed
- 🔴 **停用「保真度 97.5%」这个说法**:它是字数比,一漏一重会抵消。实测一个字数 99.9%、图数 22/22 的门户,其实少了一张图、另一张放了两遍。README 与演示稿改用逐条结果。
- 变异 56 → 58 条。

## [3.2.2] - 2026-12-24

**Mission control 的按钮和筛选都是开关:先看状态再点。**

### Fixed
- **`approvals` 在 Mission control 已打开时报「浮层没有打开」**:那个按钮是开关,已开着时再点就关了 ⇒ 先看状态再点。
- **`mission --filter "Needs input"` 有时打印完整列表**:筛选项也是开关,Quick 还会记住上次的选择,已选中时再点就变回 All ⇒ 只在没选中时点,点完回读;切不过去退 5。
- **`mission` 的输出被悄悄截到 1800 字**(真机上 All 有 3385 字)⇒ 全部打印。

### Changed
- `mission` 不带 `--filter` 时固定读 All(以前读的是上次留下的筛选);读完关掉浮层。筛选名写错退 2。
- 变异 55 → 56 条。

## [3.2.1] - 2026-12-24

**打开历史对话后,读到的一定是那个对话。**

### Fixed
- 🔴 **`chat-open` / `open-chat` 打开后紧接着读,可能读到上一个对话**:网页版只看地址里有没有对话 id(切换前本来就有旧的),桌面端固定等 1 秒 ⇒ 两端共用一个判据:选中行是目标、正文已换、连续两次相同;20 秒等不到退 5。真机两端来回切换 16 次,内容全部对得上。

### Added
- 同名对话可以按 id 打开:`list-chats --json` / `chat-list --json` 现在带 `id`,标题有重名时报错并列出各自的 id。

### Changed
- `list-chats --json` / `chat-list --json` 由标题数组改为 `[{"id","title"}]`。
- 变异 54 → 55 条。

## [3.2.0] - 2026-12-24

**第三条通道(官方 API)、网页版也有界面清单、对话细节补齐,以及一层防互相踩的护栏。**

### Added
- **官方 API 通道** `scripts/quick_api.py`:`doctor` `list` `get` `versions` `pull` `diff` `push` `create` `publish`(发旧版本 = 回滚)`refresh` `snapshot` `delete`。不带 `--yes` 只演练;写前备份;远端在拉取后变过就拒绝。在测试账号上走通建 → 改 → 发布 → 回滚 → 删。没有 IAM 权限时退 6。
- **网页版界面清单**:`ui_inventory.py scan web`,与桌面端合并成一份报告。
- **控制面板与数据集(网页版,只读)**:`dashboard` 读报表文字、`dashboard-pdf` 存 PDF、`dataset` 列出列。
- **桌面端对话细节**:`context-usage` `compact --yes` `recap` `sources` `session-tabs` `slash` `approvals`(只列不点);`msg-reply "<文本>"` 在线程里问并打印回答,`msg-edit "<文本>"` 改问重跑。
- 桌面端 `create-space`(1.2.5120 的 Spaces 页有了 Create 按钮,不再必须走网页版);桌面端 `rename` 由人工档改为自动验。
- 网页版 `chat-attach` `chat-export`;`--conversation <id>` 认准一个对话;区从 13 个增到 17 个(topics / stories / scenarios / automations)。
- `--json`:`send` `ask` `read` `list-chats` `area` `dashboard` `dataset` 与网页聊天。
- **共用护栏** `scripts/cli_guard.py`:每个端口同一时刻一条命令;失败自动存截图与控件清单;单条命令总时限 30 分钟(`QUICK_MAX_SECONDS`)。
- `tests_browser/`:页面内 JS 在真 Chromium 里对固定页面验证(CI 作业 `pytest browser`)。

### Fixed
- 🔴 **线程面板里的消息被当成主对话的最后一条回复**:`ask` / `read` 可能返回别处的内容 ⇒ 读消息时排除线程面板。
- 🔴 **没生成完也返回半截且退 0** ⇒ 只返回这一次的回复,没完成退 5。
- 🔴 **输入框里用户没发的草稿会被清掉** ⇒ 拒绝并退 2。
- `area data` / `area stories` 明明有内容却报「没有条目」:冷启动 20s 以上且没有加载提示 ⇒ 页面自己说空才快判,否则等满;出现「重试」先点一次,再失败退 5。
- 桌面端 `export` 每次留下一个系统存储框和临时文件 ⇒ 直接截内容,不触发下载。
- 网页版多标签时,后续命令可能落到另一个对话 ⇒ `--conversation`。
- `favorite` / `area-toggle` 点击已生效却报失败:服务端慢时 8s 还没翻过来 ⇒ 回读等到 25s,不补点(补点会翻回去)。
- 🔴 `area-do … Delete` 偶发找不到确认按钮,超时后确认框留在界面上,之后每条命令都被挡住 ⇒ 读框与点按钮用同一套判据一步完成,点不下去就取消;遗留的确认框由下一条命令先按 Esc 取消。
- 界面没按预期响应时只给一行说明,不再甩整屏堆栈(`QUICK_DEBUG=1` 看堆栈)。
- `rename-chat` 偶发「没找到输入框」:只固定等 0.9s ⇒ 轮询到 6s。

### Changed
- 退出码统一:0 成 · 1 失败 · 2 参数错 / 拒绝 · 3 等人 · 4 新版无入口 · 5 稍后再试 · 6 API 不可用。
- 变异 43 → 54 条。架构图重绘为三条通道。

### 查过但不做
- 从对话里直接下载生成的文件:Quick 自己的下载时好时坏,做成命令会给出假成功。
- 把个人账号包装成模型网关:与按人计价的服务条款相悖。

## [3.1.0] - 2026-12-24

**界面上的每个控件都有交代:有命令,或写明为什么不做;网页版能聊天、能一句话创建。**

### Added
- **界面功能清单** `tools/ui_inventory.py`(`scan` / `--check` / `report`):真机逐区扫出所有控件,对照 `tests/ui_inventory.json`,没登记的直接点名并退 1。命令覆盖度证明「写了的能用」,这张表证明「界面上有的都写了」。条目名、日程一律抹成 `<名字>` / `<日程>`。
- **任意区通用命令**(桌面与网页同一份 `scripts/area_engine.py`):`area` 列表 / 搜索 / 排序、`area-menu`、`area-do`、`area-toggle`、`favorite`、`rename`。菜单项默认拒绝:不在只读名单里的(含以后新增的)都要 `--yes`;只认完整名字,重名拒绝;删除要等到确认框写着这个名字才点,点完回读。菜单项中英文都认。
- **网页版聊天**:`chat-send` `chat-read` `chat-new` `chat-stop` `chat-list` `chat-open` `chat-delete`。
- **网页版一句话创建**:`create agent|skill|flow|routine|analysis|research "<描述>"`。
- 桌面端:`setting`(14 项:时区 / 默认 agent / 语音 / 通知 / 并行数 / 防睡眠…)、`incognito`、`rename-chat`、`chat-do`、`todos`、`calendar`、`feed-reply`(只填草稿,不发送)、`connect-all --yes`、`context-memory --search`。

### Fixed
- 🔴 **置顶或放进文件夹的对话找不到**:它们是另一种节点,`list-chats` / `open-chat` / `delete-chat` 一直漏掉。
- `create-space` 偶发「未找到命名框」:入口「创建」按包含匹配,最近对话里有「创建 Quick 应用程序」这类标题时点到的是那条对话 ⇒ 改为文字整个相等;没弹框就再点。
- `delete-space` 改用通用引擎认行、读菜单:旧实现菜单读得太早,偶发「没找到删除项」。
- `mission --filter "Needs input"` 在有待处理项时报「没有筛选项」:按钮文字带计数(「Needs input 3」)⇒ 允许后跟数字;读不到面板时报错,不再拿整页文字冒充。
- 信息流停在 To-dos 或 Calendar 标签时 `feed` / `feed-done` 读到空:Quick 会记住上次的标签 ⇒ 进区一律切回默认标签(资料库、空间同理)。
- 网页版 `click` / `open` 等的包含匹配不再落到历史对话标题上(标题里什么字都可能有),历史对话只接受完全相等。
- `publish-app` 在当前版本已发布时报「找不到菜单」:版本控件此时写作「版本 9 (已发布)」⇒ 认得它,并直说「没有要发布的改动」退 0。
- 刚建完空间就 `rename` 偶发找不到输入框(列表自己重画,把弹框冲掉)⇒ 重开一次;置顶 / 取消置顶改为等菜单翻面才报成功。
- `set-effort` 帮助不再写已经没有的 `Off` 档。

### Changed
- 变异 35 → 43 条。

## [3.0.0] - 2026-12-24

**连接器一条命令登录,黑色主题不再闪白,桌面命令在 Quick 1.2.5120 上重验 60/63。**

### Added
- **`connect "<连接器完整名>" [超时秒]`**:连接器 / MCP 登录。点 Sign in → 截下授权链接 → 开到有登录态的日常 Chrome → 连续两次读到已连接才退 0;已登录直接退 0;名字不完整退 2 并列出相近的;超时退 3(要人碰安全密钥或点同意)。真机两个连接器各约 23s 自动完成。
- **`scripts/auth_browser.py`**:把任意 https 授权链接开到指定 Chrome 配置(`show` / `open`;`QUICK_AUTH_USER_DATA_DIR` / `QUICK_AUTH_PROFILE`)。配置不存在就报错,不悄悄换账号;不读 cookie;不打印链接的查询串。
- `delete-chat --current --yes`:删当前打开的对话。同名对话有多个时,先打开看清内容再删。
- 13 页 HTML 演示稿:<https://decks.aws.xin/quick-control/>。
- 「连接器登录」流程图;架构图补上日常 Chrome。
- `cmd_coverage.py run --cli desktop|web`:只跑一个通道(另一个没登录时不会把好记录写成失败)。

### Fixed
- 🔴 **每条命令让 Quick 黑白闪一次**:Playwright 接入时默认把 `prefers-color-scheme` 强制成 light。改用 `no_defaults=True`;实测旧接法 3 次接入变色 6 次,新接法 0 次,黑色主题下跑完全部桌面命令变色 0 次。
- 🔴 **`delete-chat` / `open-chat` 可能点错行**:唯一性按完整标题核对,点行却用包含匹配,「X 续」排在「X」前面时会删错。改为只点标题整个相等的那一行。
- `settings-show` 在 Quick 1.2.5120 上等 30s 后崩溃(Smart 不再有 Off 档)⇒ 只读菜单里在场的档位;`set-effort` 要的档位不在场时退 2 并列出可选。
- `add-folder`:菜单项「Local folders」改名为「Folder access」,新旧名都认。
- 覆盖度对话档每轮留下一个探针对话(`run-agent` 之后的消息会另起一个对话)⇒ 两个都删,仍然先读到探针标记才删。

### Changed
- README 版本徽章由 `numbers.py` 从 pyproject 现算(此前停在 2.4.2)。
- 往返测试的主题切换改为 Dark ↔ System,不再切到白色。
- 变异 31 → 35 条(M32 配置静默切换、M33 链接不校验、M34 对话行包含匹配、M35 接入改深浅色)。

## [2.5.1] - 2026-12-17

**网页端能删 App 了:`create-app` 从人工档变成「建一个探针 App 随即删掉」的自动档,网页覆盖度 35/36。**

### Added
- **`delete-app <完整名字> --confirm`**(高危,无 `--confirm` 退 2):应用程序区行触发器「<名> 的操作」→「删除…」→ 确认框「删除」。三处回读 —— 同名触发器恰好一个;确认框点名(`将对所有人永久删除“<名>”`)与传入名字**整名相等**,否则按 Escape 不删;删后列表里该触发器消失。`app_delete_target` 是纯函数,单测钉住「QC Sandbox」不会认成「QC Sandbox 2」。
- 覆盖度资产档增加探针 App:`create-app` 建 `QCPROBE-app-<时间>` → `delete-app` 无 `--confirm` 被拒 → 带 `--confirm` 删除并回读。真机 2026-12-17 一轮通过,列表回读无残留。
- README 的网页命令数、回归测试的「逐个契约护栏」数改由 `numbers.py` 现算(原为手写 35)。

### Changed
- `--confirm` 把关测试改成**按命令分支**检查(`delete-space` / `delete-app` 各一条):旧判据只要全文件任意一个 `if` 同时含 `--confirm` 与 `exit` 就过,新增删除命令忘了把关时照样绿。
- 变异 29 → 31 条(M30 确认框只看包含、M31 delete-app 丢把关),各自手动验证变红。

## [2.5.0] - 2026-12-17

**97 条命令逐条真机复核:覆盖度变成可核对的登记表,92 条在当前 Quick 版本上验过,其余 5 条写明为什么只能人工。**

### Added
- **`tools/cmd_coverage.py` + `tests/coverage.json` + `docs/coverage.md`**:两个 CLI 的命令清单用 AST 现算,与登记表多一条少一条都红;每条命令必须出现在帮助文字里;每条记最近一次真机验证的日期、Quick 版本、结果、方式。`run --tier read,moved,roundtrip,chat,asset` 真机跑并记账;`--strict` 要求每条在当前 Quick 版本上验过(人工档除外,单列原因)。登记表只存日期 / 版本 / 结果,**不存命令输出**,失败备注也只记子命令名与退出码。
- 往返档会改设置:结束时 `settings-show` 必须与开始时逐项相同;对话档在一个探针对话里跑完 15 条命令后删掉它 —— 只删内容里确有探针标记的那个;资产档建删一个探针空间,并对沙盒 App 小改 + 发布。
- `status` 增加 `chat_title`;`settings-show` 增加 `effort`(有了它 `set-effort` 才能自动复原);`make coverage` / `make coverage-strict`;README 的命令数与覆盖度由 `numbers.py` 现算。

### Fixed —— 桌面端(新版界面上失效或「失败也退 0」)
- `task-list` / `session-tabs` 崩溃、`msg-more` 菜单已无、`remove-folder` 入口未定位 ⇒ 统一退 4(不猜)。
- `status` 的模型永远读成「Quick」;`wait-done` 超时仍退 0,且等启动不受总超时约束(`wait-done 10` 跑了 46s)。
- `read` / `feed` / `agents` / `artifacts` / `connectors` / `list-folders` / `context-*` 打印整页 body(侧栏冒充正文)⇒ 只读 `<main>` 或消息气泡,并核对区名;`connectors` / `list-folders` 改读右侧「All data and apps」面板,读完关回去。面板里的「Delete knowledge graph」登记为永不点。
- `list-chats` 被残留搜索词过滤;`search-chats` 只在已处于搜索态时能用;`open-chat` 子串乱匹配;`delete-chat` 子串匹配 + 不回读 ⇒ 只认完整标题、删后回读。
- `regenerate` 点的是不存在的按钮 ⇒ 编辑最后一条用户消息原样 Rerun;`set-mode` 模式下拉已无 ⇒ 切 agent 并回读;`stop` 抢在 Stop 按钮出现前判「没在生成」。
- `msg-*` 找不到也退 0;「Reply in thread」改在用户消息上;`add-folder` 指向已改名的菜单项;Local folders / Spaces 是对话框不是子菜单,且 Escape 关不掉(挡住后续命令)⇒ 点它自己的 Close 并回读;Web search 是就地开关。
- `feed-done` 忽略关键词、永远点第一张卡 ⇒ 只点恰好一张含关键词的卡。
- `context-memory` 没切到 Memories 标签;`settings-show` 偶发读到 null(单选组异步渲染)。

### Fixed —— 网页端
- 🔴 **`NOTFOUND` / 未命中 / `TIMEOUT` 一律退 0** ⇒ `_say` 统一退 1。
- 🔴 候选表是字符串时被逐字迭代:`filter mine` 实际点了「创建」,`user-menu` 点了「浏览应用」(未建出任何资产)⇒ `_first_click` 只收多字候选列表,类型不对直接抛错。
- `_click_on` 会点不可见元素、子串优先 ⇒ 只看可见元素,完全相等优先。
- 壳层按钮(新对话 / 搜索 / 更多 / 用户菜单)都进了「Open navigation」浮层;`help` 已无 ⇒ 退 4;分页按钮改成中文 aria-label;`open-menu` 忽略名字、点的是页面上第一个「…的操作」。
- `create-space` 入口改名、提交点到页面上的同名按钮(`_click_exact` 改为对话框内优先)、中止仍退 0;`delete-space` 行菜单、菜单项、确认框三处都换了样子。
- `app-edit` 输入框提示又改了一次(「键入」→「输入」);`publish-app` 留下的「已发布」框盖住下一次 `app-edit` ⇒ 发布以该框出现为回读,随后点「完成」;编辑器解除遮挡时也认它。

### 真机验证(2026-12-17,Quick 1.2.4760)
桌面端 62 条:53 pass + 6 退 4 + 3 人工(`feed-done` 会改真实 feed、`run-routine` 会真实执行、`add-folder-dialog` 弹系统选择器)。网页 35 条:32 pass + 1 退 4 + 2 人工(`create-app` 每跑多一个真实 App、`share-app` 要人工选人)。往返档结束时设置与开始时逐项相同;探针对话与探针空间均已删除并回读。变异 29 条全红。

## [2.4.2] - 2026-12-16

**下载 zip 也能跑通全部测试:卫生测试不再依赖 git。**

### Fixed
- `tests/test_public_hygiene.py` 原先用 `git ls-files` 列文件 —— 没有 `.git` 的目录(下载的 zip)或没装 git 的 CI 镜像里会直接报错。改为直接遍历目录(跳过 `.git` / `.venv` / 缓存),并加一条「扫描确实覆盖到仓库文件」的断言,防止扫描空转假绿。

## [2.4.1] - 2026-12-16

**入口文档瘦身:用到才需要读的操作细节移出 `SKILL.md`。**

### Changed
- **`SKILL.md` 21,780 → 19,791 字节**:「App / Space / Agent 的其余写操作」整节原样移到 `docs/web-write-ops.md`,入口只留一张路由表(要做什么 → 那里有什么)。入口每次触发 skill 都会整份读入,预算 22,000 字节有测试钉住;余量从 1% 回到 10%。

### 真机验证(2026-12-16)
`make doctor APP=<app_id>` 19/19(13 区路由 + 已发布页);真机测试层 9/9。

## [2.4.0] - 2026-12-16

**桌面端的主题、发送键、默认浏览器、回复偏好、模型与思考强度,在新版 Quick 里重新能用了 —— 改完会回读确认。**

### Added
- **`settings-show`**(只读):JSON 打印颜色模式 / 发送键 / 默认浏览器 / 回复偏好字数 / 当前模型;任何一项读不到退 1 —— Quick 再改版时它先红。
- **`feed-sources`**(只读):列出 feed 来源与开关状态。
- 真机测试 `test_quick_ctl_settings_show`;变异 M20–M24(24/24 变红)。

### Changed
- **个性化命令按新入口重写**(旧 Customization 页已拆散):`set-theme`(Light / Dark / System,Settings ▸ Appearance)、`set-send-key`(Enter / Cmd+Enter / Ctrl+Enter)与 `set-browser`(Settings ▸ General)、`set-response-pref`(Settings ▸ Chat 的 Instructions,≤4000 字,失焦即存)、`toggle-feed-source <名> [on|off]`(Feed ▸ More feed actions ▸ Feed settings)。**已是目标值不点;改完回读**,回读不符退 1。
- **`set-model` / `set-effort` 重写**:模型菜单项是 `menuitemcheckbox`,思考强度在 Thinking 子菜单(Off / Low / Medium / High,旧写法 `Med` 仍可用);右侧 Feed 面板开着时模型按钮被收起,命令先关面板。
- **选项对齐规则**:忽略大小写的完全相等 → 唯一前缀;子串与有歧义的前缀都退 2 并列出可选项(不猜)。
- `set-feed-interval` / `clear-all-data`:新版已无对应设置,明确退 4(Feed 菜单里的 Clear feed 是另一回事,不替代)。

### Fixed
- **`nav Feed` 在有未读时超时 30s**:左栏按钮的可访问名变成「Feed 1 1 unread」,精确匹配落空。现在认「名字 + 未读徽标」,并限定在左栏 `<nav>` 里找。
- **Settings 子页偶发「点了没到」**:`page.url` 在应用内跳转后滞后(3/14 次);改问页面 `location.href`。上次停在同一子页时再进 Settings 地址不带 `tab`、点当前子页链接是空操作 —— 先绕到另一子页再点回来。
- **feed 来源名取成了分组名**:单来源分组里「只含一个开关的最大祖先」会爬到分组标题;改取开关上方第一个有文字的祖先。

### 真机验证(2026-12-16)
读:`settings-show` / `feed-sources` / 幂等 set 共 24/24。写:浏览器、模型、思考强度、回复偏好各改一次并改回,最终状态与开始时逐项一致。`toggle-feed-source` 的翻转与 `set-theme` / `set-send-key` 的切换未在真机实改(与已验证项同一代码路径)。

## [2.3.0] - 2026-12-15

**从「两条控制通道」到「一条可验证的内容流水线」。** 本版同步内部版本 2.1 → 2.3 的全部能力：新增 HTML 门户 → Space → App 的内容流水线、适配 2026-12 的 Quick 新界面（桌面端新左栏 + 网页版新写路径），并把「判据是活的」做成 CI 门禁（自带变异执行器）。

### Breaking
- **App 写命令必须显式 `--app <uuid>`**（`approve-prompts` / `app-edit` / `publish-app` / `share-app`）。旧行为「作用于第一个 App 标签」在多标签共存时会改错 App（真机上曾对错页轮询 18 分钟）。id 用 `fullmatch` 校验 UUID，缺失或非法退 **2**。
- **入口已不存在的桌面命令退 4**（`EXIT_MOVED`），不再猜着点。个性化类命令（`set-theme` 等）在新版界面下暂未定位入口，会退 4。

### Added
- **内容流水线**：`app_editor.py`（判据唯一实现的共享原语库）、`app_fill.py`（`seed` / `topup` / `replace`）、`app_feed_parts.py`（按 `<h3>` 切分 / 校验 `_ORDER.json` / 图文分条）、`app_feed_svgs.py`、`space_upload.py`（逐个 + 300s 轮询校验）、`space_delete_files.py`、`verify_app_visual.py`（底板色像素判据）。
- **`pipeline_doctor.py` + `make doctor APP=<id>`**：单会话只读体检 —— CDP、登录、13 区路由（渲染耗时 + 标题）、已发布页结构、编辑器版本号与输入框、未发送草稿；JSON + 退出码。没有编辑标签时记为跳过，不替你开编辑会话。
- **新版网页写路径**（2026-12-15 真机打通）：`create-app` 在「创建 Quick 应用程序」会话里发需求并轮询新 app id（49s）；`publish-app` 走会话面板「<App> 的操作」菜单；版本号只在右侧会话面板，可带 `(已发布)` 后缀。
- **选择题反问检测**：Quick 用 `fieldset` + `role=radiogroup` 发选择题时，只认**发送后新出现且未作答**的题，连续 2 次探到即停下、退 **3**，由人作答。
- **网页版新区**：信息流（`feed`）与例程（`routines`），共 13 区；`AREAS` 成为唯一来源。
- **桌面端新命令**：`routines [--search]`、`run-routine <名> --yes`；`mission` 幂等（面板已开不再点）、`--filter All|Needs input`。
- **`web_urls.py`**：网页版 URL 约定的唯一来源（`QUICK_WEB_REGION` / `QUICK_WEB_ACCOUNT` / `QUICK_WEB_BASE`），`web_ensure.py` / `chrome_as.py` / Space 脚本都从这里取，不再各抄一份。
- **变异测试**：`tests/mutations.ini` 登记 19 条变异（每条还原一次真机缺陷）；新增自带的 `tools/mutate.py` 执行器与 `make mutate`；GitHub CI 新增 `mutate` 作业（2 片）。执行器拒绝 `expect` 收集不到 / 基线已红的情况，超时不算变红，逐字节还原源码 —— 这四条各有测试（`tests/test_mutate_runner.py`），且做过对执行器自身的变异验证。
- **`tools/numbers.py`**：中英两份 README 里的测试数 / 变异数一律现算，`make numbers` 在不一致时退 1。
- **`Makefile`**：`check` / `lint` / `test` / `numbers` / `mutate` / `doctor` / `prepush`。
- **`tests/test_public_hygiene.py`**：本地 `make check` 用 CI 的同一份词表扫工作树，并拒绝词表文件之外的「遮字写法」。
- **架构图 / 流程图改为 AWS 风格**（arcflow `theme: aws`，中英 × 浅深共 12 张，README 用 `<picture>` 随系统深浅切换）：架构图、网页通道就绪流程、内容流水线流程（含「反问即停」分支）。规格在 `docs/diagrams/*.json`，可重渲。
- **新 Logo**（`icon.svg`）：AWS 配色，两个目标窗口汇入同一个控制节点。

### Changed
- **桌面端适配 2026-12 改版**：新左栏 Chat / Feed / Library / Create / Customize / Routines / Apps / Spaces / Mission control；旧导航名自动映射（`NAV_ALIAS`）；Settings / My context 移到用户菜单；Capabilities = 「Manage data sources and connections」。
- **桌面端点击统一走 `_click()`**：先真实点击 3s，不行退 DOM click 并在 stderr 留痕；检测到对话框遮罩卡在 `data-ending-style`（后台窗口过渡动画不结束、吞掉整页指针）时直接 DOM click。
- **不再把浏览器提到前台**：`find_editor` 与 `app_fill` 去掉 `bring_to_front()`（会把用户接下来的打字 / 口述送进 Quick 输入框；真机发生两次，均被草稿保护拦下）。只有 `read_view` 保留，因为后台标签不渲染。
- `SKILL.md` 重写为现行规程（入口 ≤22,000 字节，有测试钉住）。
- README 中英两版同步更新：新增「内容流水线」一节、脚本表、四层测试、变异测试、11 条踩坑。

### Fixed
- **基线版本读不到时仍发送**：面板未展开或没认出 `(已发布)` 后缀时基线为 None，之后每个板块都被报「没落地」（实际已落地，白等 17.5 分钟）。现在先展开面板读基线，读不到就拒绝发送。
- **会话面板开关把已开的面板关掉**：先找「在会话标签页中打开」卡片（取最内层元素），找不到才用工具栏开关。
- **已发布页阈值按大 App 定**：小 App（1,141 字）永远读不出 → 正文 >300 字且至少一个板块，并连续两次探测一致。
- **编辑会话标签认领**：新版编辑会话 URL 不再带 app id，改为在 `/start/chat?conversationId=…` 标签的内容里认 app id；空 id 不再匹配一切。
- **重复点「编辑」**：点击后等 URL 跳到会话页。

### Removed
- `crawl_web_deep.py`、`probe_web_areas.py`（早期 AppleScript 实现，从未迁到 CDP；13 区巡检由 `pipeline_doctor.py` 取代）。

### 早于 2.3.0、未单独发版的改动
#### Changed
- **README 改为英文为主入口，中文页保留可点击跳转**：原中文 README 整体移到 `README.zh-CN.md`（`git mv`，保留 blame），新的 `README.md` 是完整英文版（不是摘要，章节 1:1 对应）。两页顶部互相链接。本项目是公开 AWS sample，默认读者是国际读者。
- **架构图与流程图出英文版**：新增 `docs/architecture.en.svg`、`docs/control-flow.en.svg`，英文 README 引用它们；中文页继续用原中文图。英文标签比中文标签像素更宽，所有背景 pill 的 `width` 与图例横向坐标据实测渲染重排，无溢出、无遮挡。

#### Added
- README 显式声明**脚本 stdout 的人读消息目前是中文**（命令名 / flag / 退出码 / JSON 契约是英文且稳定）。上层剧本应分支于退出码与 JSON 字段，不要匹配消息文本。

#### Fixed
- `docs/architecture.svg` 里 `quick_ctl.py · 27+ 能力` 是 v1.x 遗留计数，实际 dispatch 表为 **59** 个命令（README 正文一直写的 59 才是对的）。中英两版图均已改为 59。

## [2.0.0] - 2026-07-27

**架构收敛：双目标 · 单协议。** 网页版通道底层从 AppleScript 换成 CDP，两条通道（桌面端 Electron `:9333` / 网页版 Chrome `:9445`）从此说同一种协议。触发这次迁移的不是新需求，而是**发现 v1.x 把网页通道锁在 AppleScript 上的那条技术结论是误判**（见 Fixed）。

### Breaking
- **网页版通道底层由 AppleScript 改为 CDP/playwright**：`chrome_as.py` 不再走 macOS Apple Events + `execute javascript`，而是连持久 profile Chrome（`~/.chrome-cdp-profile`，`--remote-debugging-port=9445`）。脚本名保留是刻意的——**CLI 契约完全未变**：35 个命令名、stdout 逐字格式、退出码语义（`0` 成功/软失败 · `1` 硬错 · `2` 用法错）一字不改。**既有剧本（PPT repo 的 `demo/demo.py`）用 `subprocess` 调用并解析 stdout，无需改动一行。**
- **新增前置步骤 `web_ensure.py`**：v1.x 借用你已登录的主 Chrome，无前置；CDP 通道跑在自己的 profile 里，**首次必须** `uv run python web_ensure.py ensure`（起实例）+ `login`（在打开的窗口里人工完成登录）。之后登录态**持久**在该 profile 目录里，重启该 CDP 实例无需重新认证，日常只需 `ensure`（幂等）。这是把"能不能连上"从每次调用的隐式赌注，变成一次显式、可体检的准备动作。

### Added
- **`web_ensure.py`** —— 网页通道的就绪层：`ensure`（幂等起带 CDP 的持久 profile Chrome）/ `status`（JSON 吐 `cdp_ok`/`signed_in`/`url`/`tabs`）/ `login`（打开网页版等人工登录，不自动登录、不代填凭证）/ `doctor`（逐项体检 + 人类可读修复建议）/ `restart`。
- **登录判据与起始 URL 全部可配置**：未登录页特征走 `QUICK_UNAUTH_MARKERS`（逗号分隔，默认 `signin,login,authorize,oauth,sso`），起始 URL 走 `QUICK_WEB_REGION`/`QUICK_WEB_ACCOUNT`（或 `QUICK_WEB_BASE` 整体覆盖）。代码里不内置任何具体账户名或身份提供方域名。
- **`chrome_as.py screenshot [路径]`** —— CDP 原生截图。v1.x 做不到：AppleScript 通道要靠 `screencapture`，而终端进程没有屏幕录制权限，现场只能靠肉眼确认。现在截图走浏览器自己，**不需要任何系统权限，也不需要窗口在前台**。
- **测试 25 → 82 项**（单元 19 + E2E 9 + 回归 54）。核心是回归层的 **35 个命令逐个契约护栏**：用 AST 解析 dispatch 收集命令字面量，**不绑死 `if/elif` 写法**，重构 dispatch 结构不会假红、少一个命令一定报红。护栏本身做过**突变测试验证**：删掉一个命令分支 → 对应契约项精确报红；把 `run_osa` 加回去 → AppleScript 回归项报红；两次突变后 `diff` 确认逐字还原。

### Changed
- **`chrome_as.py` 底层实现重写**（约 1400 行 diff），命令层与 UI 映射沿用 v1.x 真机验证结果——**已验证过的 UI 知识是资产，不因换协议重新探测一遍**。
- **`tests/conftest.py` 的通道探测改为验发现层真响应**（请求 `/json/version`）而非只探端口 LISTEN，且端口从 `QUICK_WEB_CDP_PORT`/`QUICK_CDP_PORT` 读、与被测脚本同源。理由直接来自本次纠错：`:9222` 端口开着但上面**不是** DevTools，只探 LISTEN 正是 v1.x 那个误判的成因；端口写死则改端口就假红。
- **文档架构表改为「双目标 · 单协议（CDP）」**，并显式登记端口分工：`:9333` Quick Electron · `:9445` CDP Chrome · **`:9222` 与 DevTools 无关的其他服务，勿连**。把踩过的坑写进架构表，比写进 troubleshooting 更难被忽略。

### Fixed
- **v1.x「CDP 走不通」是归因错误，不是新发现。** 必须如实记账：v0.3.0 写下的"CDP-主 profile ❌：主 Chrome 带 `:9222` 但 `/json/*` 全 404，DevTools 发现层被策略掐死"——**现象对、归因全错**。主 Chrome **根本没带** `--remote-debugging-port`，`:9222` 上监听的是与 DevTools 无关的另一个服务，所以 `/json/*` 返回 404 完全正常，playwright 那句 `This does not look like a DevTools server` 是**字面为真**的正确报错。一个可修的本地配置缺失，被写成了不可逾越的红线，并据此把整条网页通道锁在 AppleScript 上将近一个版本周期。
  - **真正的教训：先验证目标进程的启动参数，再谈环境限制。** 端口监听 ≠ 该端口是你要的服务。v1.x 跳过了第一步，直接跳到最不可证伪的解释（"就是被策略封了"）——这类解释一旦写进文档就没人再挑战它。
- **同时纠正 v1.x「CDP-独立 profile 起不来」的结论。** 独立 `--user-data-dir` + `--remote-debugging-port` 的组合实测可用，当年遇到的是本机 profile 层面的一处配置缺失，不是协议或平台的硬限制。现在这条就是默认通道：`web_ensure.py ensure` 幂等起实例，登录态持久化在该 profile 目录里。
  - **边界（不可含糊）**：本项目**不自动化身份认证**——`login` 只打开页面并等你在那个窗口里亲手登录，工具不代填凭证、不代过 MFA，无人值守拿不到会话。它拿到的权限就是你自己登录出来的会话权限，不提权、不绕过任何访问控制。

### Removed
- **三层转义（shell → AppleScript → JS）**。v1.x 每个命令都要穿三层引号，加个选择器就得数反斜杠；CDP 直接传 Python 字符串。
- **JS 强制 ES5**。AppleScript 注入的 JS 受宿主限制不能用箭头函数/模板串/`const`；CDP 下用 playwright locator API，多数场景连 JS 都不用写。
- **写输入框的 `pbcopy` + 提标签到前台 + `Cmd+V` 粘贴 hack**（v1.0.0 为绕 MUI/Vega 反自动化引入）。CDP 下 `locator.fill()` 直接生效，**写操作变成静默后台执行**——不再抢用户焦点、不再劫持剪贴板，现场演示时你可以同时用别的窗口。

## [1.1.0] - 2026-07-24

**架构分层：演员与剧本分离。** skill 回归纯通用能力，具体演示剧本归位到各 PPT repo。

### Changed
- **`demo.py` 剧本调度器迁出本 skill** → 到各自的演示 repo 的 `demo/` 目录。理由：`demo.py` 含场景专用 prompt/暗号/埋点，是"这一场的剧本"，不该焊死在通用能力 skill 里（机制 vs 策略分层）。换场景 → 新演示 repo 写自己的剧本，复用本 skill。
- README / SKILL.md 的"现场演示"章节改为"被剧本调用"，示例指向演示 repo 的 `demo/demo.py`。

### Removed
- `scripts/demo.py`、`docs/signals.md`（暗号协议详解，随剧本迁到 PPT repo）。
- 测试中的剧本断言（暗号 dispatch / flow1 三关 / prep 真机）随之迁到 PPT repo 的 `tests/test_demo.py`。

### Kept
- 通用能力全保留：`quick_ctl.py`（桌面 CDP）、`chrome_as.py`（网页 AppleScript，v2.0.0 起改为 CDP）及其全部命令与测试（25 项）。

## [1.0.0] - 2026-07-23

首个稳定版：桌面端 + 网页版双通道全打通，暗号驱动现场演示系统成型。

### Added
- **暗号调度器 `demo.py`**：11 个暗号（`prep`/`open`/`r1`/`c1`/`c2`/`app1`/`flow1`/`rs1`/`rs2`/`stop`/`shot`），一个词驱动 Quick 完成一整套现场演示动作。
- **`flow1` 半自动闯三关**：创建定时任务时自动应答「数据来源选择 → 权限确认框(Always allow) → 收尾追问」，全自动建成 Flow。
- **网页版写命令**：`create-space` / `delete-space --confirm`，真机验证可复现闭环。
- **测试三件套**：单元（纯函数，无真机）+ E2E（真机，Quick 未跑自动 skip）+ 回归（暗号系统完整性），共 33 项。
- **动态架构图** `docs/architecture.svg`（SMIL 动画：marching-ants 流动线 + 请求点）。

### Changed
- 路径自包含：`demo.py` 的 `quick_ctl.py` 改为相对自身路径，可 clone 到任意机器运行。
- 总控台文件名通用化（去客户名）。

### Fixed
- **生成 artifact 的完成检测**：Quick 生成看板有长静默期（跑 Python 时 UI 不吐字），`_wait_idle` 的「文字稳定」会提前误判完成。改为 `wait-done`（看 Stop 按钮消失）+ 固定缓冲（收入 22s / 成本 30s），原则「可靠 >> 快」。
- **删除确认 i18n bug**：删除空间弹窗提示「键入 Delete」，但实际校验中文「删除」——纯 JS 注入被 MUI/Vega 反自动化挡，改用剪贴板 `pbcopy` + 提前台 + `Cmd+V` 真实粘贴。
- **SPA 时序**：所有点击/行定位改自重试轮询，不用固定 sleep。

### Removed
- 删除废方案 `quick_web.py`（CDP + 独立 profile，当时判定起不来的死代码；该判定后在 v2.0.0 被纠正）。

---

## [0.4.0] - 2026-07-22

### Added
- 网页版读命令层：`goto`（11 区导航）/ `list` / `view` / `filter` / `sort` / `page` / `search` / `wait-text` / `dump`，跨区复用。
- workflow 深度审计网页版 11 区共 122 个操作（100 读 + 22 写），产出完整能力矩阵。

### Fixed
- 结论：除 apps「附加文件」触发的原生系统文件选择器（浏览器沙箱边界）外，其余 121 操作原理上都能被 AppleScript 驱动。

## [0.3.0] - 2026-07-22

### Added
- **AppleScript 通道 `chrome_as.py`**：走 macOS Apple Events 遥控主 Chrome，复用主浏览器现成的登录态，不碰调试端口、不需重启。原语：`tabs`/`state`/`buttons`/`click`/`fill`/`eval`/`evalf`。

### Fixed
- **网页版三方案实测终局**：CDP-独立 profile ❌（起不来）；CDP-主 profile ❌（主 Chrome 带 :9222 但 `/json/*` 全 404，判为 DevTools 发现层被策略掐死）；**AppleScript ✅ 唯一可行**（零重启零打扰）。
  > ⚠️ **此条结论后被 v2.0.0 推翻**：前两条一个是本机配置缺失、一个是纯归因错误，见 v2.0.0 的 Fixed。保留原文是为了让这次误判有迹可查。

## [0.2.0] - 2026-07-22

### Added
- 桌面端穷尽 skill 化：消息操作 / 顶栏 / My computer / Capabilities / My context / Customization 全覆盖，实测 Research / Application / Flows / Chat agents 自然语言触发。

## [0.1.0] - 2026-07-22

### Added
- 桌面端 CDP 控制 `quick_ctl.py`（`--remote-debugging-port=9333`）：send/ask/read/new-chat/set-model/attach/nav 等，27 项能力真机验证。
