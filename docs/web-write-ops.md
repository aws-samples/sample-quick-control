# 网页版的其余写操作(App 共享 / 权限矩阵 / Space 文件删除 / Chat agent 指令 / 连接器授权)

> 从 `SKILL.md` 原样移出(2026-12-16):这些是**用到才需要读**的操作细节,不该每次触发 skill 都占入口预算。
> 内容流水线的现行规程仍在 `SKILL.md`。全部真机实测;写操作 = 生产资产,只在用户明确要求时做。

**App 共享**(CDP 下全自动,2026-07-28 验证):在 `/view/` 或 `/edit` 点「共享此应用程序」→ `fill quicksight "搜索姓名、别名或电子邮件" "<alias>"` → 等 5–7s,候选是 **dialog 内、文本为真实姓名的叶子节点**(不在 `[role=option]`——那里只有「版本 1/2/3」)→ 点它 → 点 dialog 内「共享」。alias 要先查准,别猜。

**权限 / 共享能力矩阵**(2026-08-16 逐项实测):

| 资产 | 角色 | 共享给「组」 | 账户级开放 | 改创建者 |
|---|---|:---:|:---:|:---:|
| Space | `Can view` / `Can manage` | ✅(候选在 dialog 外 `[role=option]`,显示 alias) | ❌ | ❌ |
| App | 所有者 / **共同所有者** / 查看器 | ❌ 仅人 | ✅ 访问=`账户`(⚠️ 数据暴露决策,先问用户) | ❌ |
| Chat agent | 行菜单 `共享` / `嵌入` | 未复验 | 未复验 | 未复验 |

`Can manage` / `共同所有者` 运营上等价共管。App 内容烘焙进代码,账户级开放**不连带暴露 Space 素材**。

**Space 文件删除**:行 `[aria-label="More actions"]` → `Delete` → 确认框点中文 **「删除」**(不需输入确认词)。菜单偶发不渲染,重试。

**Chat agent 指令编辑**:`agents` 区 → 行内 `[aria-label="操作"]` → `编辑聊天座席` → 指令是 **TipTap/ProseMirror contenteditable**(`fill()` 无效):`click()` → `Meta+a` → `Backspace` → `keyboard.insert_text()`。行首 `1.` 会被吃成有序列表,编号用 `①②③`。
- 🔴 **改已发布 agent**:点「更新预览」→ 等 40s → **`reload()` 复核字符数** → 才点「启动聊天座席」→ 再 reload 复核。构建未完就启动会**静默回退到已发布版本**。新建 agent 可连点;从 `/start/agents` 列表页直接点「空白」。
- 🔴 **一个 Space 只放一个主体的资料**(「对照组」「参考」也不要放别家的):实测 Agent 会把 Space 里出现的另一家当成同一实体,并把对方的数据当答案——语气与正确答案无异。Agent 指令加**身份锚定**:唯一标识 + 「结果里的主体名对不上一律判未查到,并说明实际查到的是谁」+「严禁用其他主体的数据类比/补全」。

**连接器返回 `auth_required`**(UI 却显示 `Connected`):① Settings → Capabilities → 该连接器 **`Sign in`**;② **重启 Quick 桌面端**(token 缓存在进程内)。逐工具权限在 `⋮` → `Manage permissions`:写操作**没有** Always allow 选项。
