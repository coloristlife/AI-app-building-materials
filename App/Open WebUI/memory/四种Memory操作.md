核心结论先说:**每个 replace / move / remove 操作只精确命中"一条"记录,靠的是数据库主键 id,不是靠内容搜索或模糊匹配,更不会"举一反三"批量处理所有相关记录。**下面拆开讲。

## 四种操作什么时候触发

这四种操作(`add` / `replace` / `move` / `remove`)只在两个场景下会被"提议"出来,由 AI 自己决定用哪个:

1. **AI 主动调用记忆工具**(聊天过程中,你没直接编辑设置)
2. **后台复盘**(每隔 N 轮自动跑一次,把最近对话喂给 AI,让它判断要不要更新记忆)

无论哪种场景,AI 最终提交的都是同一种格式:一个操作列表 `{"operations":[{"action": "add/replace/move/remove", ...}]}`,交给 `/memories/update` 接口统一处理。`[Ref: backend/open_webui/routers/memories.py:234]`

后台复盘那段提示词里明确写了触发逻辑(`[Ref: backend/open_webui/utils/memory.py:532-553]`):

- **该用 `add`**:发现一个全新的、之前完全没记录过的持久事实。
- **该用 `replace`**:某条已有记忆的内容"过时了/说法变了",需要用新内容整个覆盖旧内容——提示词原话是"能用 replace/move/remove 就别再 add 一条重复的"。
- **该用 `move`**:内容没变,只是想换个分类路径(比如从 `未分类` 挪到 `work/projects`)。
- **该用 `remove`**:这条记忆已经不成立了,该删掉。
- 规则里还特别强调:别记一次性小事、别记密码、别瞎编字段。

⚠️ 注意:这套"AI 自主决策"只在**后台复盘**和**AI 主动调用工具**这两条路径上生效。如果是你自己在设置页面手动编辑/删除一条记忆,走的是另一个更简单的接口 `/memories/{id}/update` 或 `/memories/{id}`,前端本来就知道你点的是哪一行的 id,直接传过去,不涉及"AI 判断该 replace 谁"的问题。`[Ref: backend/open_webui/routers/memories.py:547-601, 609-630]`

## 关键细节:怎么"找到"要 replace / remove 的那条记录

答案是:**不查找,靠 AI 自己把 id 抄对**。具体流程:

1. 后台复盘时,系统会先把这个用户"现有的最多 80 条记忆"列出来,格式是这样一行行文字喂给 AI:
    
    ```
    - id=xxxx-xxxx type=user path=work content=在深圳工作- id=yyyy-yyyy type=context path=food content=不吃辣
    ```
    
    `[Ref: backend/open_webui/utils/memory.py:477-481]`
2. AI 看着这份清单,判断"这条 id=xxxx-xxxx 的记忆需要更新",于是在返回的 JSON 里写 `{"action":"replace","id":"xxxx-xxxx","content":"新内容"}`。
3. 后端拿到这个 id 后,直接用主键去数据库查这一行:
    
    ```python
    memory = await db.get(Memory, memory_id)   # 精确按主键取,不是搜索if not memory or memory.user_id != user_id:    raise ValueError(...)                  # 不是你的/不存在,直接报错memory.content = content                    # 整条覆盖
    ```
    
    `[Ref: backend/open_webui/models/memories.py:216-234]`(replace)、`236-249`(move,只改 path)、`251-258`(remove,直接删除)

也就是说,**如果 AI 抄错了 id,或者压根编了一个不存在的 id,系统不会去"猜"你想改哪条**——它会直接抛 `ValueError('Memory not found: xxx')`,最终变成 HTTP 404,这次操作直接失败,不会误伤别的记录。`[Ref: backend/open_webui/routers/memories.py:254-257]`

如果 AI 是通过"工具调用"(而不是后台复盘)来做这件事,同样得先调用 `list_memories`/`search_memories` 工具查出 id,再拿这个 id 去调用 `replace_memory_content` / `delete_memory`,原理完全一样——工具设计上就不允许"按内容模糊删除",必须先查到确切的 id。`[Ref: backend/open_webui/tools/builtin.py:866-916, 1002-1080]`

## 会不会一次性 replace/remove 所有"相关"记录?

**不会。** 每个 operation 对象里只有一个 `id` 字段,天然只能指向一条记录。这意味着:

- 如果现实中有 3 条记忆都跟同一件事相关、都需要更新或删除,AI 必须在 `operations` 数组里**分别列出 3 个独立的操作**,每个带上各自的 id,比如:
    
    ```json
    {"operations":[  {"action":"remove","id":"aaa"},  {"action":"remove","id":"bbb"},  {"action":"replace","id":"ccc","content":"..."}]}
    ```
    
- 后端处理这批操作是**逐条循环**执行的(`for operation in operations:`),互不影响、互不批量匹配。`[Ref: backend/open_webui/models/memories.py:168-265]`
- 唯一一个"自动去重/合并"的逻辑,只出现在 `add` 这一种操作里:新增前会检查是否已经存在**完全相同**的 `(用户, 内容, 类型, 路径)` 组合,如果四个字段一字不差地重复,就跳过不插入,标记 `status: skipped, reason: duplicate`。这是防止意外插入一模一样的重复行,和"批量 replace 相关记录"是两回事。`[Ref: backend/open_webui/models/memories.py:181-198]`

一句话总结:**这套设计把"判断哪些记忆相关、需要合并/清理"的智能完全交给 AI 在生成 operations 列表那一步去做;一旦进了执行层,系统只做最笨、最安全的事——按精确 id 一条条改、一条条删,绝不做模糊匹配或批量联动。**
