# 界面功能清单(桌面端)

> 由 `tools/ui_inventory.py report` 从 `tests/ui_inventory.json` 生成,不要手改。

共 234 个控件:有命令 145,不做 89,待做 0。

## 有对应命令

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

## 不做,以及为什么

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
| Create | 新建走一句话:send 里说清要什么;网页版有 create 命令 |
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
| Go to previous page | 翻页;要找某一条用 area --search,比翻页准 |
| Grid view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Install <名字> | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Language | 改界面语言会让所有按英文标签工作的命令失效 |
| List view | 只是换一种看法(网格 / 列表 / 疏密 / 展开收起 / 排序箭头),area 命令直接给出条目 |
| Manage skills | 装第三方内容要人先看过来源;装好后的开关 / 登录有命令 |
| Meeting — <时段> | 日历上的内容与空档建议;往日历写东西走 Outlook |
| More feed actions | 刷新 / 清空信息流:刷新每次进页面自动做,清空不可恢复 |
| More filters | 按类型 / 归属缩小列表;area --search 按名字找已够用 |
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
