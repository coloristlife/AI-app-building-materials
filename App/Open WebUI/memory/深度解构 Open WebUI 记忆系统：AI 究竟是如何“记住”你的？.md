

Open WebUI 里的“记忆”功能，说白了就是给每个用户配了一个专属的“小本子”，AI 会把聊天中觉得该记住的信息记下来，下次聊天再翻出来看，让 AI 显得“记得你”。

但这个小本子到底是怎么工作的？背后用了什么数据库？AI 是怎么发现新旧记忆冲突的？今天我们就来扒一扒这套系统背后所有真实的技术细节、精妙设计，以及它真实存在的一些“脆弱点”。

## 一、这个“小本子”里到底记了什么？

这个小本子里的每一条记忆，主要分两类：
*   **user 类型**：关于你个人的事实，比如“用户是素食者”“用户在深圳工作”。
*   **context 类型**：其他有用的背景信息，不一定是关于你本人的。

每条记忆还可以挂一个“文件夹路径”（`path`），比如 `work/projects`，方便分类查找，就像给每条笔记打标签放进不同文件夹。

## 二、记忆存在哪里？（底层 Datastore 揭秘）

这套系统其实是“两层存储 + 一层可插拔后端”的结构，外加一层事件分发。

### 1. 关系型数据库：存“记忆原文”（唯一权威数据源）
一张叫 `memory` 的表，字段很简单——是谁的、什么类型、放在哪个路径、内容是什么、什么时候创建/更新的。这就是“标准答案”。
Memory 表是普通的 SQLAlchemy ORM 表[[ORM]]，跟 Open WebUI 其他所有表（用户、对话等）共用同一个数据库连接，没有单独开小灶。具体用哪种数据库完全由环境变量 `DATABASE_URL` 决定，代码里做了适配：
*   **SQLite**（默认，本地开发/单机部署）：URL 形如 `sqlite:///...`，内部自动改写成异步驱动 `sqlite+aiosqlite://`。甚至支持加密版 `sqlite+sqlcipher://`。`[Ref: backend/open_webui/internal/db.py:232-238, 277-283]`
*   **PostgreSQL**（生产环境常用）：URL 形如 `postgresql://...`，自动改写成 `postgresql+psycopg://`，还支持 SSL 参数、AWS RDS IAM Token 免密认证等企业级特性。`[Ref: backend/open_webui/internal/db.py:63-65, 147-196, 240-245]`

### 2. 向量数据库：存“语义索引”（专设的独立集合）
每个用户单独有一个专属的向量集合，命名规则是 `user-memory-用户ID`。每次写入记忆，系统会把文字内容“翻译”成一串数字（embedding）存进去，方便按“意思相近”搜索。
这部分由环境变量 `VECTOR_DB` 决定，默认是 `chroma`，但支持极其丰富的可插拔后端：
*   **Chroma**（默认）：轻量级内嵌式。
*   **Qdrant / Qdrant Multitenancy**：生产级，有多租户模式处理前缀隔离。
*   **Milvus / Milvus Multitenancy**：大规模场景常用。
*   **PGVector**：直接用 Postgres 向量扩展，可与关系型数据同库。
*   **Pinecone**：云端托管。
*   **Elasticsearch / OpenSearch**：搜索引擎自带向量能力。
*   其他还包括：Weaviate、S3Vector、Oracle23ai、OpenGauss、MariaDB Vector、Valkey。`[Ref: backend/open_webui/retrieval/vector/factory.py, type.py, config.py:501]`

不管选哪个后端，记忆代码只认统一接口 `VectorDBBase`。这两份数据是同步维护的，删除也一起删。如果换了 embedding 模型导致维度对不上(具体做法参见：[[维度不匹配自动重建向量库,具体怎么做的?]] ），系统会自动重建向量库，不会报错崩掉。写数据库和调用外部 embedding 接口是分开的，因为 embedding 要等好几秒，特意不锁数据库连接，防连接池占满卡住别人。

````

写数据库指的是关系数据库(SQL),不是向量数据库。

回顾原文的完整语境(`/memories/add` 接口的三步):


① 写 SQL(Memories.insert_new_memory)——短连接,写完立刻还
② 调用外部 embedding 接口生成向量——慢,可能要等好几秒,这一步完全不占用SQL连接
③ 写向量库(ASYNC_VECTOR_DB_CLIENT.upsert)——这一步单独发起


"特意不锁数据库连接、防连接池占满"这句注释里说的"连接池",精确来说指的是 **SQLAlchemy 管理的关系型数据库连接池**(`backend/open_webui/routers/memories.py:183-194` 那段注释原文就是 "a connection is not held during the external embedding API call")。

为什么向量库这边不适用这个说法:向量库(`ASYNC_VECTOR_DB_CLIENT`)走的是完全独立的客户端连接(不管底层是 Qdrant/Milvus/Chroma 哪种,都是各自的 HTTP/gRPC 客户端),根本不共用 SQLAlchemy 那个连接池。所以整个"担心连接池被占满"的顾虑,**只针对第①步的 SQL 连接**——第③步向量库写入本身也可能是个不快的网络调用,但它不会占用 SQL 连接池的名额,所以代码注释里没有对它做类似的特殊处理。

一句话:"写数据库"= 写关系型数据库(SQL);向量库读写用的是另一套完全独立的连接机制,不在这句注释讨论的"连接池"范围内。
````



*(注：系统中的 `EVENTS.MEMORY_CREATED/UPDATED/DELETED/RESET` 是通过 `EVENT_SINKS` 分发给 WebSocket、Webhook、通知系统的，这只是为了通知前端刷新，不算在持久化数据存储内。)*

## 三、发消息前：AI 是怎么“想起”记忆的？（Inlet 机制）

在用户发消息后、大模型真正开始生成回复前（inlet），系统会偷偷做这几件事：

### 1. 门禁检查
看条件够不够：模型允许用吗？你有权限吗？管理员开了开关吗？满足才继续。

### 2. 拼一个“当前话题”
把你最近说的几句话（最多 7 条，截取最后 4000 字）拼起来，当作线索。如果为空直接跳过。

### 3. 三路查找与“路径打分机制”
同时从三个来源收集记忆，最后去重合并（`add_memory_context`）：
*   **第一路：User Memory（全量拿）**。`user` 类型记忆关于本人的稳定事实，全部拿出来，不管相不相关，不做筛选。
*   **第二路：Memory Neighborhood（邻居记忆）**。通过猜话题里的路径名，利用**路径打分机制（`_path_rank`）**找相关的 `context` 记忆（最多4条）。打分分6档：（[[打分、过滤、排序]]）
    *   **0档（完全相同）**：如 `work/project_x`。
    *   **1档（子文件夹）**：如 `work/project_x/deadline`（10月1日前交付）、`work/project_x/team`（队友 Alice 和 Bob）。
    *   **2档（父文件夹）**：如 `work`。
    *   **3档（兄弟）**：如 `work/project_y`（预算1万美金）。
    *   **4档（共同片段）**：如 `archive/work/notes`。
    *   **5档（结尾同名）**：路径最后一段碰巧一样。
    *   **无（不相关排除）**：如 `personal/hobbies`（喜欢徒步）。
    `search_memory_rows` 按 id、类型、路径相关性、关键词过滤，再按相关性排序，截取 limit（最多100条）。
*   **第三路：语义搜索**。将当前话题转向量去查最相关的 8 条。哪怕措辞不一样（如问“安静的咖啡馆”，搜出“讨厌吵闹环境”），纯关键词匹配不到，语义能对上。

### 4. 组装与隐患（硬截断缺陷）
三路找完后，塞进 `<memory_context>...</memory_context>` 标签，替换掉系统提示里上一轮的旧标签，不会越攒越多。
**但这里存在一个真实的隐患：** 代码里 `user` 类型是全量拿的，完全没 `limit`（`[Ref: backend/open_webui/utils/memory.py:320-325]`，DB 查询也没有 LIMIT）。兜底防止爆炸的是最后按字符数硬切断：
```python
user_limit = max(250, int(config.get('memories.user_char_limit') or 2000))
rendered = '\n\n'.join([
    '\n\n'.join(user_parts)[:user_limit],       # 直接按字符数切一刀
    ...
```
这导致两个缺陷：
1. **硬切字符串**：如果第 2000 个字符正好切在半句话，就会保留半句，而不是按条舍弃。
2. **按字母顺序排序**：取数时按 `(path, updated_at, id)` 排，但渲染前用 `ordered = sorted(sections[key], key=lambda memory: (memory.casefold(), memory))` 重新按内容字母排序 `[Ref: backend/open_webui/utils/memory.py:369]`。如果你记忆超标，**谁被切掉取决于开头字母在字母表的位置**。以 "Z" 开头的重要记忆可能被切，以 "A" 开头的无关紧要记忆反被保留！同时，按字符数也不是精确的 token 控制。
还要特别注意：发给模型看的这段记忆文字里，**是不带记忆 ID 的**（包括 user 和 语义召回结果，ID 仅用于内部去重）。

## 四、AI 主动调用的 5 个记忆工具（聊天过程中）

聊天中，AI 能像用笔一样自己主动记笔记。这需要 **4个开关同时打开**：
1. `is_builtin_tool_enabled('memory')`：模型设置页勾了“记忆”选项。
2. `features.get('memory')`：本次对话打开了记忆开关。
3. `get_model_capability('memory')`：模型 meta 能力允许（总闸门，关了的话被动注入和主动工具一起失效）。
4. `has_user_permission('memories')`：用户有权限。

条件满足后，这 5 个工具（函数的 docstring 作为使用说明书发给 AI）会给到大模型，**调不调完全由当前对话的模型临场判断**：

**主动查（只读）：**
1. `list_memory_paths(query, count, type)`：在写入或移动前，看看已有哪些分组。返回路径目录和 count/children。
2. `read_memory_path(path, count, include_children)`：读取某路径及附近父级子级完整记录（如主动去查 `work/project_x`）。
3. `search_memories(query, count, type, path, memory_id)`：按词/路径/精确ID搜。

**主动写：**
4. `add_memory(content, type, path)`：新增（说明书强调：存偏好/目标/项目/习惯，不存一次性/临时情绪/琐事，除非明确要求）。
5. `update_memory(operations)`：批量传新增/替换/移动/删除（说明书强调：优先用 `list_memory_paths` 里已有的路径）。

## 五、后台定时自动复盘（Outlet 机制）

这是一个默认关闭的“后台记忆复盘”开关（`_review_memory`）。
在回复用户**之后**（不卡用户），如果触发了节流条件——必须是“复盘间隔”的整数倍（默认10轮），系统会起一个异步任务（失败只记日志不报错）。

### 核心真相：没有 diff 算法，全靠大模型阅读理解
它不是去找“相关”记忆，而是粗暴地直接给 AI 看全貌！具体拼接方式如下：
```text
回顾这轮对话，判断长期记忆需不需要变化。
既有记忆：{existing_lines}  # 最多80条，如 "- id=xxx type=user path=personal/location content=用户住在北京"
本轮对话：{transcript}      # 最近16条消息+助理回复，如 "user: 我上个月搬到上海了"
```
它把这两段文字扔给一次**独立的大模型调用**。代码里没有任何字符串相似度比较，完全依赖大模型自己读出矛盾（“住在北京”和“搬到上海”矛盾了），由 AI 严格按 JSON 格式输出 `{"action": "replace", "id": "xxx", "content": "用户住在上海"}`。`[Ref: backend/open_webui/utils/memory.py:467-560]`

**规则明确要求：**
- 保存改善对话的持久细节，不要存密码/临时猜测/日常琐事。
- **能用 replace/move/remove 就别再 add 一条重复的。**
- 别自己发明字段。

### 严重局限：80 条盲区与依赖“自觉”
1. **只看前 80 条且顺序随意**：`get_memories_by_user_id(user.id)` 查询根本没带 `order_by`，直接切片 `[:80]`。如果你攒了超 80 条，排在外面的在复盘时彻底“隐身”。哪怕对话明确提到了要更新，AI 也看不到，只能眼睁睁新建一条重复记忆。`[Ref: backend/open_webui/models/memories.py:117-124]`
2. **工具调用依赖自觉**：在工具调用路径下，系统期望模型“先查目录（`search_memories`/`list_memory_paths`） → 再决定怎么改”。但如果模型懒得查，直接调 `add_memory`，它根本不知道旧记忆的存在，就会增加重复记忆。代码不会拦截。

## 六、落库执行：代码只做最笨的事

不论是主动调用工具，还是后台复盘，最终四种操作（`add/replace/move/remove`）都会交给 `update_memories`（底层调 `apply_memory_operations`）统一处理。`[Ref: backend/open_webui/routers/memories.py:234]`

核心结论是：**每个 replace/move/remove 必须且只精确命中“一条”记录，靠主键 ID，绝不模糊匹配或批量联动。**

### 怎么拿到 ID 的？
* **后台复盘**：喂进去的 `existing_lines` 里已经带了 `id=xxx`，AI 直接抄。
* **工具调用**：因为发消息前的注入内容不带 ID，AI 必须主动调用 `search_memories` 查出 ID。[[Memory ID 如何查询]]
如果你在前端手动修改，走的是另一个带 ID 的接口 `/memories/{id}`。

### 如果 AI 抄错 ID 会怎样？
后端拿到 ID 直接去主键查：
```python
memory = await db.get(Memory, memory_id)
if not memory or memory.user_id != user_id:
    raise ValueError(...)
```
如果不匹配或不是你的，直接报错。在工具调用里，这个 `ValueError('Memory not found: xxx')` 会被捕获，变成 `{"error": "Memory not found: xxx"}` 直接返回给大模型看（而不是走 HTTP 404）。

### 会批量处理相关记录吗？
**绝对不会。** `operations` 数组里如果需要删 3 条相关的，AI 必须分别写 3 个对象：
```json
{"operations":[
  {"action":"remove","id":"aaa"},
  {"action":"remove","id":"bbb"},
  {"action":"replace","id":"ccc","content":"..."}
]}
```
代码是逐条循环执行的（`for operation in operations:`），互不影响。代码校验函数 `validate_memory_operations` `[Ref: backend/open_webui/utils/memory.py:250-282]` 只检查结构（如 content 是否非空），完全不检查语义层面的对错！

**唯一算法级的比对在 `add` 操作：**
为了防止插入一模一样的内容，`add` 前会校验 `(user_id, content, type, path)` 四个字段。必须一字不差的完全一样，才会跳过。但这防不住语义冲突（如北京和上海）。`[Ref: backend/open_webui/models/memories.py:181-198]`

*(补充推测：虽然后台复盘主要是对着最近聊天更新，看似 `move` 很少见，但代码里 `move` 是和 `add/replace/remove` 并列在 JSON 示例里的 `[Ref: backend/open_webui/utils/memory.py:546-552]`。模型如果觉得该归类，复盘路径同样允许输出 `move`。)*

## 总结

Open WebUI 的记忆系统巧妙地结合了路径打分、向量搜索与大模型的纯语言理解能力。
三路查找服务于“当轮对话该看到什么”，后台复盘服务于“记忆库本身怎么维护”，它们各自独立，前者靠算法截断，后者靠粗暴给 LLM 看 80 条带 ID 的清单让其寻找矛盾。系统在最底层只执行绝对死板的 ID 精确修改，绝无自作聪明的联动。
了解这些机制（特别是字符数截断排序漏洞、80条上限盲区），你就能更精准地掌控这位 AI 的大脑了。