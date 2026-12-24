# 界面功能清单

> 由 `tools/ui_inventory.py report` 从 `tests/ui_inventory*.json` 生成,不要手改。

## 桌面端

共 239 个控件:有命令 147,不做 92,待做 0。

### 桌面端:有对应命令

| 界面上的控件 | 命令 |
|---|---|
| <名字> actions | `area-menu` |
| Account | `settings` |
| Actions for <名字> | `area-menu` |
| Activity | `feed` |
| Add context | `attach` |
| Add folder | `add-folder-dialog` |
| Add to Local Folders | `add-folder-dialog` |
| Add to Spaces | `add-space` |
| Add to favorites | `favorite` |
| Add to-do | `todos` |
| Advanced | `settings` |
| Agent actions | `area-menu` |
| Agents | `nav` |
| Appearance and language | `settings` |
| Apps | `nav` |
| Archive | `chat-do` |
| Ask Quick about your feed | `feed` |
| Ask a question or type @ to mention an agent... | `send` |
| Balanced | `set-model` |
| Brand assets | `nav` |
| Brave | `set-browser` |
| CONNECTIONS | `connectors` |
| Calendar | `calendar` |
| Chat | `nav` |
| Chat with draft | `area-do` |
| Close | `connectors` |
| Connect to my browser | `setting` |
| Connectors | `nav` |
| Create | `create-space` |
| Customize | `nav` |
| Dark | `set-theme` |
| Default chat agent | `setting` |
| Delete | `todos` |
| Desktop notifications | `setting` |
| Dictation | `setting` |
| Discover | `nav` |
| Edit <名字> | `area-do` |
| Enter | `set-send-key` |
| Fast | `set-model` |
| Feed | `nav` |
| Firefox | `set-browser` |
| Flows | `nav` |
| General | `settings` |
| Google Chrome | `set-browser` |
| Install updates automatically | `setting` |
| Instructions | `set-response-pref` |
| Keep computer awake | `setting` |
| Knowledge | `nav` |
| Knowledge graph | `context-graph` |
| Library | `nav` |
| Light | `set-theme` |
| Manage data sources and connections | `connectors` |
| Mark as done | `feed-done` |
| Maximum parallel tasks | `setting` |
| Memories | `context-memory` |
| Microphone | `setting` |
| Microsoft Edge | `set-browser` |
| Mission control | `nav` |
| More | `nav` |
| More actions | `area-menu` |
| Parallel tasks count | `setting` |
| Personality | `setting` |
| Plugins | `nav` |
| Quick | `set-mode` |
| Recents | `open-chat` |
| Refresh connections | `refresh-connections` |
| Refresh graph | `refresh-graph` |
| Refresh memories | `refresh-graph` |
| Remove from favorites | `favorite` |
| Reply | `feed-reply` |
| Routines | `nav` |
| Run <名字> now | `run-routine` |
| Search agents | `area` |
| Search apps | `area` |
| Search brand assets | `area` |
| Search chats | `search-chats` |
| Search connectors | `area` |
| Search content | `area` |
| Search entities | `context-graph` |
| Search feed | `area` |
| Search flows | `area` |
| Search knowledge | `area` |
| Search memories | `context-memory` |
| Search plugins | `area` |
| Search routines | `area` |
| Search skills | `area` |
| Search spaces | `area` |
| Send message | `send` |
| Settings | `settings` |
| Sign in | `connect` |
| Skills | `nav` |
| Smart | `set-model` |
| Sort by … | `area` |
| Space actions | `area-menu` |
| Spaces | `nav` |
| System | `set-theme` |
| System default | `set-browser` |
| Timezone | `setting` |
| To-dos | `todos` |
| Toggle <名字> | `area-toggle` |
| Toggle status for <名字> | `area-toggle` |
| Turn off incognito | `incognito` |
| Turn on incognito | `incognito` |
| Use this space in chat | `area-do` |
| User menu | `settings` |
| Voice mode | `setting` |
| Voice mode language | `setting` |
| Voice mode sensitivity | `setting` |
| Voice mode voice | `setting` |
| apps actions | `area-menu` |
| markdown artifact actions | `area-menu` |
| ⌃ Enter | `set-send-key` |
| ⌘ Enter | `set-send-key` |
| 菜单:Add to favorites | `favorite` |
| 菜单:Add to space | `area-do` |
| 菜单:Archive | `chat-do` |
| 菜单:Chat | `area-do` |
| 菜单:Copy link | `area-do` |
| 菜单:Copy name | `chat-do` |
| 菜单:Delete | `area-do` |
| 菜单:Discard draft | `area-do` |
| 菜单:Download | `area-do` |
| 菜单:Duplicate | `area-do` |
| 菜单:Edit | `area-do` |
| 菜单:Export | `area-do` |
| 菜单:Feed settings | `area-do` |
| 菜单:Folder settings | `area-do` |
| 菜单:Manage routines | `area-do` |
| 菜单:Mark as read | `chat-do` |
| 菜单:Mark as unread | `chat-do` |
| 菜单:Open | `area-do` |
| 菜单:Open in new window | `chat-do` |
| 菜单:Open in web | `area-do` |
| 菜单:Organize | `area-do` |
| 菜单:Pin conversation | `chat-do` |
| 菜单:Publish | `area-do` |
| 菜单:Remove | `area-do` |
| 菜单:Remove from favorites | `favorite` |
| 菜单:Rename | `rename-chat` |
| 菜单:Run | `area-do` |
| 菜单:Save to to-dos | `area-do` |
| 菜单:Share | `area-do` |
| 菜单:Try it | `area-do` |
| 菜单:Unfavorite | `area-do` |
| 菜单:Uninstall | `area-do` |
| 菜单:Unpin conversation | `chat-do` |
| 菜单:View | `area-do` |

### 桌面端:不做,以及为什么

| 界面上的控件 | 说明 |
|---|---|
| <日程> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| AWS Quick Home | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| About account region | 账户归属,只读信息 |
| About default chat agent | 账户归属,只读信息 |
| Action | 图谱与记忆的显示筛选,只影响画面 |
| Add <名字> | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Add coding agent | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Add connection | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| All | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| Anti-pattern | 图谱与记忆的显示筛选,只影响画面 |
| Browse all | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Browse apps | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| CODING AGENTS | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Card view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Channel | 图谱与记忆的显示筛选,只影响画面 |
| Check agent status | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Collapse navigation | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Comfortable view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Communities | 图谱与记忆的显示筛选,只影响画面 |
| Compact view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Copy | 读内容用 read / feed,不经过剪贴板 |
| Copy your user ID | 读内容用 read / feed,不经过剪贴板 |
| Create your own connector | 新建走一句话:send 里说清要什么;网页版有 create 命令 |
| Creative Work | 图谱与记忆的显示筛选,只影响画面 |
| Defined Term | 图谱与记忆的显示筛选,只影响画面 |
| Delete knowledge graph | ⛔ 清空知识图谱,不可恢复,永远不点 |
| Dismiss | 公告与提示条 |
| Dismiss routines announcement | 公告与提示条 |
| Event | 图谱与记忆的显示筛选,只影响画面 |
| Expand navigation | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Export logs | 给技术支持用的日志,含会话内容,由人决定导不导 |
| Filters | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| Focus — <时段> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| Go back | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Go forward | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Go to first page | 翻页;要找某一条用 area --search,比翻页准 |
| Go to last page | 翻页;要找某一条用 area --search,比翻页准 |
| Go to next page | 翻页;要找某一条用 area --search,比翻页准 |
| Go to page | 翻页;要找某一条用 area --search,比翻页准 |
| Go to page N | 翻页;要找某一条用 area --search,比翻页准 |
| Go to previous page | 翻页;要找某一条用 area --search,比翻页准 |
| Grid view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Install <名字> | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Language | 改界面语言会让所有按英文标签工作的命令失效 |
| List view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Manage skills | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Meeting — <时段> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| More feed actions | 刷新 / 清空信息流:刷新每次进页面自动做,清空不可恢复 |
| More filters | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| More reply options | 回复是对外动作;feed-reply 只填草稿,发不发由本人决定 |
| New folder | 新建走一句话:send 里说清要什么;网页版有 create 命令 |
| Node and edge limits | 图谱与记忆的显示筛选,只影响画面 |
| Not sorted | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Organization | 图谱与记忆的显示筛选,只影响画面 |
| Other… — <时段> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| Owned by you | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| Page | 翻页;要找某一条用 area --search,比翻页准 |
| Person | 图谱与记忆的显示筛选,只影响画面 |
| Personalize | 刷新 / 清空信息流:刷新每次进页面自动做,清空不可恢复 |
| Pinned | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Preference | 图谱与记忆的显示筛选,只影响画面 |
| Procedure | 图谱与记忆的显示筛选,只影响画面 |
| Product | 图谱与记忆的显示筛选,只影响画面 |
| Profile | 图谱与记忆的显示筛选,只影响画面 |
| Project | 图谱与记忆的显示筛选,只影响画面 |
| Recents menu | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Record | 系统级快捷键,要人按键录制 |
| Refresh | 刷新 / 清空信息流:刷新每次进页面自动做,清空不可恢复 |
| Reset to default | 系统级快捷键,要人按键录制 |
| SKILLS | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Shared with you | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| Show N more | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Show more | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Sorted ascending | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Sorted descending | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Start dictation (Ctrl+T) | 要对着麦克风说话,程序替不了 |
| Start voice mode (Preview) | 要对着麦克风说话,程序替不了 |
| Status | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| Task — <时段> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| Thumbs down | 给模型的反馈应当由人来打分 |
| Thumbs up | 给模型的反馈应当由人来打分 |
| Time range | 给技术支持用的日志,含会话内容,由人决定导不导 |
| Tool strategy | 图谱与记忆的显示筛选,只影响画面 |
| Top N connected | 图谱与记忆的显示筛选,只影响画面 |
| Try it | 公告与提示条 |
| Type | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
| US East (N. Virginia) | 账户归属,只读信息 |
| View more | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Voice mode speed | 要对着麦克风说话,程序替不了 |
| Website | 图谱与记忆的显示筛选,只影响画面 |
| 菜单:Cloud connector | 新建走一句话:send 里说清要什么;网页版有 create 命令 |
| 菜单:Local connector | 新建走一句话:send 里说清要什么;网页版有 create 命令 |

## 网页版

共 225 个控件:有命令 160,不做 65,待做 0。

### 网页版:有对应命令

| 界面上的控件 | 命令 |
|---|---|
| <名字>  的操作 | `area-menu` |
| <名字> 的操作 | `area-menu` |
| AWS Quick 主页 | `goto` |
| Actions | `area` |
| All groups | `filter` |
| Browse | `tab` |
| Created by | `area` |
| Dismiss | `dismiss-banner` |
| Go to first page | `page` |
| Go to last page | `page` |
| Go to next page | `page` |
| Go to page N | `page` |
| Go to previous page | `page` |
| Group | `area` |
| Groups | `tab` |
| Last modified | `area` |
| Last modified by | `area` |
| Monitor | `tab` |
| More options | `area-menu` |
| Name | `area` |
| Owned by you | `filter` |
| Page | `page` |
| Projects | `tab` |
| Search automations | `area` |
| Select automation status | `tab` |
| Sort by … | `sort` |
| Status | `area` |
| Tasks | `tab` |
| User menu | `user-menu` |
| apps 操作 | `area-menu` |
| markdown 制品操作 | `area-menu` |
| page N | `page` |
| 上一页 | `page` |
| 上次修改 | `area` |
| 上次修改时间 | `area` |
| 上次更新 | `area` |
| 上次更新时间 | `area` |
| 下一页 | `page` |
| 与您共享的 | `filter` |
| 主题 | `goto` |
| 主题操作 | `area-menu` |
| 从收藏夹移除 | `favorite` |
| 例程 | `goto` |
| 信息流 | `goto` |
| 全部 | `filter` |
| 关闭 | `dismiss-banner` |
| 关闭例程公告 | `dismiss-banner` |
| 关闭同步状态 | `dismiss-banner` |
| 关闭横幅 | `dismiss-banner` |
| 切换 <名字> | `area-toggle` |
| 切换 <名字> 的状态 | `area-toggle` |
| 切换研究项目条目菜单 | `area-menu` |
| 创建 | `create` |
| 发现 | `goto` |
| 发送消息 | `chat-send` |
| 名称 | `area` |
| 品牌资产 | `goto` |
| 复制 | `chat-read` |
| 应用程序 | `goto` |
| 待办事项 | `tab` |
| 所有数据集 | `filter` |
| 所有者 | `area` |
| 技能 | `goto` |
| 拥有者 | `area` |
| 按 … 排序 | `sort` |
| 按名称搜索数据来源 | `area` |
| 按名称搜索数据集 | `area` |
| 控制面板 | `goto` |
| 控制面板:创建 | `create` |
| 控制面板:导出 | `dashboard-pdf` |
| 控制面板:查看数据 | `dataset` |
| 提问或输入 @ 以提及智能代理... | `chat-send` |
| 提问题... | `chat-send` |
| 插件 | `goto` |
| 搜索 | `chat-list` |
| 搜索 插件 | `area` |
| 搜索 智能代理 | `area` |
| 搜索主题 | `area` |
| 搜索例程 | `area` |
| 搜索信息流… | `area` |
| 搜索内容 | `area` |
| 搜索品牌资产 | `area` |
| 搜索场景... | `area` |
| 搜索应用 | `area` |
| 搜索技能 | `area` |
| 搜索故事... | `area` |
| 搜索流程 | `area` |
| 搜索知识 | `area` |
| 搜索研究... | `area` |
| 搜索空间 | `area` |
| 搜索聊天 | `chat-list` |
| 搜索连接器 | `area` |
| 操作 | `area` |
| 数据源 | `goto` |
| 数据集 | `goto` |
| 新对话 | `chat-new` |
| 新研究 | `create` |
| 日历 | `tab` |
| 智能代理 | `goto` |
| 智能代理操作 | `area-menu` |
| 更多 | `goto` |
| 更多动作 | `area-menu` |
| 更多操作 | `area-menu` |
| 更多筛选条件 | `tab` |
| 更多选项 | `area-menu` |
| 构件 | `area` |
| 每页项目数 | `page` |
| 活动 | `goto` |
| 流程 | `goto` |
| 浏览应用 | `area` |
| 添加上下文 | `chat-attach` |
| 添加到收藏夹 | `favorite` |
| 源 | `area` |
| 状态 | `area` |
| 生成分析 | `create` |
| 知识 | `goto` |
| 空间 | `goto` |
| 空间操作 | `area-menu` |
| 筛选条件 | `tab` |
| 类型 | `area` |
| 自定义 | `goto` |
| 菜单:Organize | `area-do` |
| 菜单:下载 | `area-do` |
| 菜单:保存副本 | `area-do` |
| 菜单:共享 | `area-do` |
| 菜单:共享… | `area-do` |
| 菜单:共享空间 | `area-do` |
| 菜单:创建分析 | `area-do` |
| 菜单:删除 | `area-do` |
| 菜单:删除… | `area-do` |
| 菜单:删除空间 | `area-do` |
| 菜单:卸载 | `area-do` |
| 菜单:发布 | `area-do` |
| 菜单:在新的数据集中使用 | `area-do` |
| 菜单:在聊天中打开 | `area-do` |
| 菜单:复制 | `area-do` |
| 菜单:复制链接 | `area-do` |
| 菜单:导出 | `area-do` |
| 菜单:打开 | `area-do` |
| 菜单:文件夹设置 | `area-do` |
| 菜单:查看 | `area-do` |
| 菜单:查看最近的快照 | `area-do` |
| 菜单:查看研究 | `area-do` |
| 菜单:添加到收藏夹 | `area-do` |
| 菜单:添加到文件夹 | `area-do` |
| 菜单:添加到空间 | `area-do` |
| 菜单:管理例程 | `area-do` |
| 菜单:编辑 | `area-do` |
| 菜单:编辑主题 | `area-do` |
| 菜单:聊天 | `area-do` |
| 菜单:试用 | `area-do` |
| 菜单:重命名空间 | `rename` |
| 表格视图 | `view` |
| 资料库 | `goto` |
| 转到上一页 | `page` |
| 转到下一页 | `page` |
| 转到最后一页 | `page` |
| 转到第一页 | `page` |
| 转到集成 | `goto` |
| 连接器 | `goto` |

### 网页版:不做,以及为什么

| 界面上的控件 | 说明 |
|---|---|
| Not sorted | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Open navigation | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Quick | 桌面端有对应命令(set-model / incognito / set-mode / connectors),网页版按需再补 |
| Sorted descending | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Start building | 旧功能(场景 / 故事 / 自动化)只列不建;Quick 正在把它们并进研究 / 流程 / 例程 |
| 个性化 | 反馈与个性化,由本人决定,不自动点 |
| 了解更多 | 打开的是帮助文章或介绍视频 |
| 了解详情 | 打开的是帮助文章或介绍视频 |
| 任务控制 | 提示性入口,内容在桌面端 mission / approvals 里能列 |
| 任务控制：需要输入 N | 提示性入口,内容在桌面端 mission / approvals 里能列 |
| 关闭  选项卡 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 关闭侧边栏 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 列操作 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 列表视图 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 创建主题 | 官方 API 能建能改(quick_api.py),界面向导步骤多、易变,不自动走 |
| 创建分析 | 空分析没有意义,用 create analysis 按描述生成 |
| 创建场景 | 旧功能(场景 / 故事 / 自动化)只列不建;Quick 正在把它们并进研究 / 流程 / 例程 |
| 创建您自己的连接器 | 填凭证,必须本人操作 |
| 创建故事 | 旧功能(场景 / 故事 / 自动化)只列不建;Quick 正在把它们并进研究 / 流程 / 例程 |
| 创建数据源 | 官方 API 能建能改(quick_api.py),界面向导步骤多、易变,不自动走 |
| 创建数据集 | 官方 API 能建能改(quick_api.py),界面向导步骤多、易变,不自动走 |
| 创建文件夹 | 分组整理,本人按习惯来 |
| 刷新 | 只刷新列表;每次 goto / area 都会重新载入 |
| 卡片视图 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 同步完成 | 提示性入口,内容在桌面端 mission / approvals 里能列 |
| 向 Quick 询问您的信息流 | 改的是你自己的信息流;桌面端 feed-done / feed-reply 做同一件事 |
| 在信息流中查看更多内容 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 大拇指朝上 | 反馈与个性化,由本人决定,不自动点 |
| 大拇指朝下 | 反馈与个性化,由本人决定,不自动点 |
| 存档 | 归档对话;chat-delete 是删除,归档按需用桌面端 chat-do Archive |
| 展开面板 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 开启无痕模式 | 桌面端有对应命令(set-model / incognito / set-mode / connectors),网页版按需再补 |
| 控制面板:共享 | 改权限,对外动作,本人操作 |
| 控制面板:另存为 | 会新建分析;用 quick_api.py create 或 create analysis |
| 控制面板:撤消 | 只影响本次查看,不保存 |
| 控制面板:日程安排 | 定时把报表邮件发给别人,对外动作,本人设置 |
| 控制面板:更新布局视图 | 只是换一种看法 |
| 控制面板:查看书签 | 个人书签,只影响本次查看 |
| 控制面板:查看提醒 | 阈值提醒发邮件给本人,本人设置 |
| 控制面板:此工作表中没有自定义视觉对象 | 状态提示 |
| 控制面板:重做 | 只影响本次查看,不保存 |
| 控制面板:重置为原始 | 只影响本次查看,不保存 |
| 播放视频 | 打开的是帮助文章或介绍视频 |
| 收起导航 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 新文件夹 | 分组整理,本人按习惯来 |
| 显示：正在进行的研究 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 智能 | 桌面端有对应命令(set-model / incognito / set-mode / connectors),网页版按需再补 |
| 更多信息流操作 | 改的是你自己的信息流;桌面端 feed-done / feed-reply 做同一件事 |
| 最近使用 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 最近使用的菜单 | 分组整理,本人按习惯来 |
| 未排序 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 标签页操作 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 标记为已完成 | 改的是你自己的信息流;桌面端 feed-done / feed-reply 做同一件事 |
| 浏览全部 | 从模板装,先看内容再决定 |
| 添加 <名字> | 从模板装,先看内容再决定 |
| 版本 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 立即运行 <名字> | 真实执行,副作用由例程内容决定;桌面端 run-routine --yes 可做 |
| 管理数据源和连接 | 桌面端有对应命令(set-model / incognito / set-mode / connectors),网页版按需再补 |
| 网格视图 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 聊天 | 只是换一种看法(网格 / 列表 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| 自动化 | 旧功能(场景 / 故事 / 自动化)只列不建;Quick 正在把它们并进研究 / 流程 / 例程 |
| 设置 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
| 试用 | 从模板装,先看内容再决定 |
| 重试 | 只刷新列表;每次 goto / area 都会重新载入 |
| 预览 | App 会话面板的外壳;版本、发布、共享由 app-edit / publish-app / share-app 处理 |
