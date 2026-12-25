# 网页版的其余写操作(App 共享 / 权限矩阵 / Space 文件删除 / Chat agent 指令 / 连接器授权)

> 从 `SKILL.md` 原样移出(2026-12-16):这些是**用到才需要读**的操作细节,不该每次触发 skill 都占入口预算。
> 内容流水线的现行规程仍在 `SKILL.md`。全部真机实测;写操作 = 生产资产,只在用户明确要求时做。

**App 共享**(2026-12-25 真机):用 `share-app "<完整用户名|邮箱|群组>" --app <id> --yes`,撤掉用 `unshare-app`,不给名字就列出已共享给谁。
- 🔴 **在候选里点一下 = 立刻共享**(查看者),没有第二步确认,关框、点「取消」都撤不回来;要撤只能在名单里把角色改成「移除」。
- 候选只对逐键输入有反应(`press_sequentially`),在输入框 `aria-controls` 指向的 `[role=option]` 里;已在名单里的人不会再出现。名字要先查准,别猜。

**权限 / 共享能力矩阵**(2026-08-16 逐项实测):

| 资产 | 角色 | 共享给「组」 | 账户级开放 | 改创建者 |
|---|---|:---:|:---:|:---:|
| Space | `Can view` / `Can manage` | ✅(候选在 dialog 外 `[role=option]`,显示 alias) | ❌ | ❌ |
| App | 所有者 / 查看者 | ✅(2026-12-25 起候选里有群组) | ✅ 访问=`账户`(⚠️ 数据暴露决策,先问用户) | ❌ |
| Chat agent | 行菜单 `共享` / `嵌入` | 未复验 | 未复验 | 未复验 |

App 内容烘焙进代码,账户级开放**不连带暴露 Space 素材**。

**Space 文件删除**:行 `[aria-label="More actions"]` → `Delete` → 确认框点中文 **「删除」**(不需输入确认词)。菜单偶发不渲染,重试。

**Chat agent 指令编辑**:`agents` 区 → 行内 `[aria-label="操作"]` → `编辑聊天座席` → 指令是 **TipTap/ProseMirror contenteditable**(`fill()` 无效):`click()` → `Meta+a` → `Backspace` → `keyboard.insert_text()`。行首 `1.` 会被吃成有序列表,编号用 `①②③`。
- 🔴 **改已发布 agent**:点「更新预览」→ 等 40s → **`reload()` 复核字符数** → 才点「启动聊天座席」→ 再 reload 复核。构建未完就启动会**静默回退到已发布版本**。新建 agent 可连点;从 `/start/agents` 列表页直接点「空白」。
- 🔴 **一个 Space 只放一个主体的资料**(「对照组」「参考」也不要放别家的):实测 Agent 会把 Space 里出现的另一家当成同一实体,并把对方的数据当答案——语气与正确答案无异。Agent 指令加**身份锚定**:唯一标识 + 「结果里的主体名对不上一律判未查到,并说明实际查到的是谁」+「严禁用其他主体的数据类比/补全」。

**连接器返回 `auth_required`**(UI 却显示 `Connected`):① Settings → Capabilities → 该连接器 **`Sign in`**;② **重启 Quick 桌面端**(token 缓存在进程内)。逐工具权限在 `⋮` → `Manage permissions`:写操作**没有** Always allow 选项。
