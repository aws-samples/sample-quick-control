# 命令覆盖度

> 由 `tools/cmd_coverage.py report` 从 `tests/coverage.json` 生成,不要手改;`--check` 核对两者一致。

| 通道 | 命令 | pass | moved(新版无入口,退 4) | fail | 未验 |
|---|---|---|---|---|---|
| desktop | 87 | 82 | 5 | 0 | 0 |
| web | 56 | 53 | 1 | 0 | 2 |

档位:`read` 只读,自动探针随时可跑;`moved` 新版已无入口,自动探针验证它退 4;`roundtrip` 会改设置,探针改完回读再复原(run --tier roundtrip);`chat` 在一个探针对话里跑,最后删掉该对话;`asset` 在沙盒资产上跑(探针空间 / 沙盒 App),跑完复原或删除;`manual` 不可自动:要人工(系统选择器、选人)或会改真实数据,只能人工记账

## desktop

| 命令 | 档位 | 结果 | 日期 | 版本 | 方式 | 备注 |
|---|---|---|---|---|---|---|
| `add-folder` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `add-folder-dialog` | manual | pass | 2026-12-25 | 1.2.5120 | manual | 系统文件夹窗口弹出并读回,随后取消 |
| `add-space` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `agents` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `approvals` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `area` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `area-do` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `area-menu` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `area-toggle` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `artifacts` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `attach` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `calendar` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `chat-do` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `clear-all-data` | moved | moved | 2026-12-25 | 1.2.5120 | auto:moved |  |
| `clear-input` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `click` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `click-role` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `compact` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `connect` | manual | pass | 2026-12-24 | 1.2.5120 | manual | 真机授权 2 个连接器,各约 23s,待登录数 8→7 |
| `connect-all` | manual | pass | 2026-12-25 | 1.2.5120 | manual | 真实授权是 2026-12-24 跑的;12-25 只列清单 |
| `connectors` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `context-graph` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `context-memory` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `context-usage` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `create-routine` | asset | pass | 2026-12-25 | 1.2.5120 | auto:asset |  |
| `create-space` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `delete-chat` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `ensure` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `eval` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `export` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `favorite` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `feed` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `feed-done` | manual | pass | 2026-12-25 | 1.2.5120 | manual | 插件更新卡标为完成后用 --undo 撤销,卡片回到原位 |
| `feed-reply` | manual | pass | 2026-12-25 | 1.2.5120 | manual | 写进自动通知邮件卡的回复框后丢弃,未发送 |
| `feed-sources` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `focus` | manual | pass | 2026-12-25 | 1.2.5120 | manual | 窗口已到前台 |
| `incognito` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `list-chats` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `list-folders` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `map` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `mission` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `msg-copy` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `msg-edit` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `msg-more` | moved | moved | 2026-12-25 | 1.2.5120 | auto:moved |  |
| `msg-react` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `msg-reply` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `nav` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `new-chat` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `open-chat` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `read` | read | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `recap` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `refresh-connections` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `refresh-graph` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `regenerate` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `remove-folder` | moved | moved | 2026-12-25 | 1.2.5120 | auto:moved |  |
| `rename` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `rename-chat` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `routines` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `run-agent` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `run-routine` | asset | pass | 2026-12-25 | 1.2.5120 | auto:asset |  |
| `screenshot` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `search-chats` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `send` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `session-tabs` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `set-browser` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-effort` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-feed-interval` | moved | moved | 2026-12-25 | 1.2.5120 | auto:moved |  |
| `set-mode` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-model` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-response-pref` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-send-key` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `set-theme` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `setting` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `settings` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `settings-show` | read | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `slash` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `sources` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `status` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `status-all` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `stop` | chat | pass | 2026-12-25 | 1.2.5120 | auto:chat |  |
| `task-list` | moved | moved | 2026-12-25 | 1.2.5120 | auto:moved |  |
| `todos` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `toggle-feed-source` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `type` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |
| `wait-done` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `wait-idle` | read | pass | 2026-12-25 | 1.2.5120 | auto:read |  |
| `web-search-toggle` | roundtrip | pass | 2026-12-25 | 1.2.5120 | auto:roundtrip |  |

## web

| 命令 | 档位 | 结果 | 日期 | 版本 | 方式 | 备注 |
|---|---|---|---|---|---|---|
| `app-edit` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `approve-prompts` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `area` | read | pass | 2026-12-25 | web | auto:read |  |
| `area-do` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `area-menu` | read | pass | 2026-12-25 | web | auto:read |  |
| `area-toggle` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `buttons` | read | pass | 2026-12-25 | web | auto:read |  |
| `chat-attach` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-delete` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-export` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-list` | read | pass | 2026-12-25 | web | auto:asset |  |
| `chat-new` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-open` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-read` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-search` | read | pass | 2026-12-25 | web | auto:read |  |
| `chat-send` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `chat-stop` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `click` | read | pass | 2026-12-25 | web | auto:read |  |
| `create` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `create-app` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `create-space` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `dashboard` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `dashboard-pdf` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `dataset` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `delete-app` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `delete-space` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `dismiss-banner` | read | pass | 2026-12-25 | web | auto:read |  |
| `dump` | read | pass | 2026-12-25 | web | auto:read |  |
| `eval` | read | pass | 2026-12-25 | web | auto:read |  |
| `evalf` | read | pass | 2026-12-25 | web | auto:read |  |
| `favorite` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `fill` | read | pass | 2026-12-25 | web | auto:read |  |
| `filter` | read | pass | 2026-12-25 | web | auto:read |  |
| `find` | read | pass | 2026-12-25 | web | auto:read |  |
| `goto` | read | pass | 2026-12-25 | web | auto:read |  |
| `help` | moved | moved | 2026-12-25 | web | auto:moved |  |
| `list` | read | pass | 2026-12-25 | web | auto:read |  |
| `more-menu` | read | pass | 2026-12-25 | web | auto:read |  |
| `open` | read | pass | 2026-12-25 | web | auto:read |  |
| `open-chat` | read | pass | 2026-12-25 | web | auto:read |  |
| `open-menu` | read | pass | 2026-12-25 | web | auto:read |  |
| `page` | read | pass | 2026-12-25 | web | auto:read |  |
| `publish-app` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `rename` | asset | pass | 2026-12-25 | web | auto:asset |  |
| `screenshot` | read | pass | 2026-12-25 | web | auto:read |  |
| `search` | read | pass | 2026-12-25 | web | auto:read |  |
| `share-app` | manual | — | — | — | — | 选中候选就立刻共享给真人 / 真群组,不能每次发版都共享一回 |
| `sort` | read | pass | 2026-12-25 | web | auto:read |  |
| `state` | read | pass | 2026-12-25 | web | auto:read |  |
| `tab` | read | pass | 2026-12-25 | web | auto:read |  |
| `tabs` | read | pass | 2026-12-25 | web | auto:read |  |
| `toggle-nav` | read | pass | 2026-12-25 | web | auto:read |  |
| `unshare-app` | manual | — | — | — | — | 要先有一个共享出去的对象 |
| `user-menu` | read | pass | 2026-12-25 | web | auto:read |  |
| `view` | read | pass | 2026-12-25 | web | auto:read |  |
| `wait-text` | read | pass | 2026-12-25 | web | auto:read |  |
