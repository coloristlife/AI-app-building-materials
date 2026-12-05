

> 分析对象:`open-webui-main`。零臆造原则——每条结论标注 `[File: ...]`;第三方依赖或未在仓库中找到实现的部分,明确标注"外部依赖/未在代码中找到",不猜测其行为。本文档没有修改任何代码,纯代码走查。

---

## 1. Memory Input & Trigger(输入与触发)

### 什么样的数据能变成 Memory

**只有纯文本(`content: str`),没有结构化数据、图片、文件等其他类型。** `Memory` 表的核心字段就是一个 `content: Text` 列,外加 `type`(`'user'|'context'`)、`path`(可选分类路径)。`[File: backend/open_webui/models/memories.py -> class Memory, MemoryModel]`

### 系统怎么判断"这句话该不该记"

**没有独立的规则引擎或分类器做这个判断,完全交给 LLM 自己的语言理解能力去决定**,依据写死在提示词里的几条准则:

```
Save enduring information that can improve future chats.Save stable preferences, goals, projects, relationships, habits, and standing instructions.Do not save one-off activity, meals, routine daily events, temporary mood, or other short-lived detailsunless the user explicitly asks you to remember them.
```

`[File: backend/open_webui/tools/builtin.py -> add_memory() 的 docstring]`

后台复盘场景下用的是一份更详细的独立提示词,同样是纯文字规则,不是代码逻辑判断:

```
review_prompt = f"""Review the completed conversation turn and decide whether long-term memory should change.Memory types:- user: durable facts, preferences, or instructions about the user.- context: other durable context that may help future chats for this user account.Rules:- Save enduring details that can improve future conversations.- Do not save one-off activity, meals, temporary mood, routine daily events, or other short-lived details  unless the user explicitly asks to remember them.- Do not save secrets, credentials, transient task steps, or unsupported guesses...."""
```

`[File: backend/open_webui/utils/memory.py -> _generate_memory_operations()]`

### 是自动创建、用户手动创建,还是两者都有

**两者都有,共 4 条独立触发路径**,没有一条是"系统单方面强制"的——即便是"自动"的后台复盘,本质上也是让 LLM 自主判断,不是硬编码规则触发:

| 触发方式             | 谁发起              | 入口                                                                                                                         |
| ---------------- | ---------------- | -------------------------------------------------------------------------------------------------------------------------- |
| 用户在设置页手动增删改      | 用户               | `POST /memories/add`、`POST /memories/{id}/update`、`DELETE /memories/{id}` `[File: backend/open_webui/routers/memories.py]` |
| 模型在对话中主动调用单动作工具  | 模型(LLM自主决策)      | `add_memory`/`replace_memory_content`/`delete_memory` 工具 `[File: backend/open_webui/tools/builtin.py:921-1080]`            |
| 模型在对话中主动调用批量操作工具 | 模型(LLM自主决策)      | `update_memory` 工具 → `apply_memory_operations` `[File: backend/open_webui/tools/builtin.py:961-999]`                       |
| 后台自动复盘(默认关闭)     | 系统定时触发,但内容由LLM决定 | `review_memory_after_turn()` `[File: backend/open_webui/utils/memory.py:409-464]`                                          |
**补充说明：** 手动创建记忆的唯一入口是设置页里一个跟聊天记录完全脱钩的自由文本表单,用户需要自己主动打开这个表单、自己重新打字描述要记住的内容,系统不会帮你从某条具体消息里"抓取"内容进去。真正能做到"从对话内容里自动判断该记什么"的,只有前面文档第1节讲过的另外三条路径(模型主动调用工具、后台复盘),这些才是跟聊天消息内容直接挂钩的。
### 触发点具体在哪(从原始对话到"记忆候选"的完整流程)

```
用户发一条消息 / 完成一轮对话
        ↓
【前置检查阶段,middleware.py】
chat_completion_files_handler 之前:
  - features.memory 是否为真(前端UI开关传来的)
  - model.info.meta.capabilities.memory 是否允许(管理员按模型配置)
  - is_builtin_tool_enabled('memory')(管理员按模型配置的工具类别开关)
  - has_user_permission('memories')(用户权限)
        ↓
【模型主动路径】对话进行中,模型判断"这句话该记"→ 调用 add_memory/update_memory 等工具
   [File: backend/open_webui/utils/tools.py:653-666 — 工具注册的门槛判断]
        ↓  (或者)
【后台复盘路径】assistant回复生成完毕后
  review_memory_after_turn() 检查:
    - memories.background_review.enable 配置(默认False)
    - 用户消息轮次 % review_interval_turns == 0(默认每10轮)
  → 满足条件才异步触发 _review_memory()
   [File: backend/open_webui/utils/memory.py:409-464]
        ↓
_review_memory() 把"现有记忆清单(最多80条)+最近16轮对话"拼进提示词
喂给同一个对话模型做一次独立LLM调用,模型返回JSON格式的operations数组
   [File: backend/open_webui/utils/memory.py:467-560]
        ↓
这就是"记忆候选"——一个 {"action": "add"|"replace"|"move"|"remove", ...} 的操作列表
```

## 2. Memory Extraction(抽取)

### 抽取逻辑:纯 LLM 驱动,没有规则引擎或专门的分类器模型

```
对话原文(最近16条消息 + 助手最终回复,每条超1600字符会截断成"头1000字+尾400字")
        ↓
喂给 generate_chat_completion(),用的是【当前这轮对话本身在用的同一个模型】,不是专门的抽取模型
        ↓
LLM 被要求"只返回JSON",格式:
{"operations":[
  {"action":"add","type":"user|context","path":"...","content":"..."},
  {"action":"replace","id":"...","type":"user|context","path":"...","content":"..."},
  {"action":"move","id":"...","path":"..."},
  {"action":"remove","id":"..."}
]}
        ↓
JSONCodec.loads() 解析(定位第一个"{"和最后一个"}"之间的内容),解析失败直接返回空列表,不报错、不重试
```

`[File: backend/open_webui/utils/memory.py -> _review_memory(), _generate_memory_operations()]`

**没有找到任何"embedding聚类"、"实体识别模型"、"专门训练的抽取分类器"——抽取完全是一次通用对话模型的自然语言指令跟随。**

### Memory schema(结构化字段)

```
class MemoryModel(BaseModel):
    id: str
    user_id: str
    type: Literal['user', 'context'] = 'context'
    path: str | None = None
    content: str
    meta: dict | None = None
    updated_at: int
    created_at: int
```

`[File: backend/open_webui/models/memories.py]`

- **type**:只有两个枚举值,`user`(关于用户本人的事实)/`context`(其他背景信息),由 LLM 在提示词规则指导下自己选,系统只做"非user即context"的兜底归一化(`normalize_memory_type`)。
- **path**:可选的层级分类字符串(如 `work/project_x`),同样由 LLM 自己决定要不要填、填什么。

>**需要注意：**
`type='user'` 时不需要指定 `path`,代码和UI都没有这个强制要求;但即使你给一条 `user` 类型记忆填了 `path`,这个字段在自动检索阶段也基本是"摆设"——因为按路径做检索/打分的那套逻辑(邻居记忆匹配)被设计成只服务于 `context` 类型,`user` 类型的记忆永远是"全量直接塞给模型",`path` 顶多影响一下它在展示列表里的排序位置,不影响它会不会被召回。


- **meta**:JSON字段,但**不是LLM能自由填写的扩展信息**——它是系统在写入时**强制注入**的溯源记录:`{'created_by': source, 'chat_id': ..., 'message_id': ..., 'model': ...}`,`source` 是 `'tool'`/`'background_review'`/`'manual'`。`[File: backend/open_webui/routers/memories.py -> update_memories()]`

>[[chat_id 和message_id]]


- **没有 `confidence`(置信度)字段**——`meta` 里没有任何置信度、可信度打分。
- **没有 `source`(数据来源引用,比如具体是哪句话触发的)结构化字段**——只有 `chat_id`/`message_id` 这种"哪次对话"的粗粒度溯源,没有精确到"原始触发文本片段"的记录。


## 3. Memory Storage & Indexing(存储与索引)—— 明确区分两者

### Storage(存储):关系型数据库,唯一权威数据源

```
class Memory(Base):
    __tablename__ = 'memory'
    id = Column(String, primary_key=True, unique=True)
    user_id = Column(String, index=True)
    type = Column(String, default='context', server_default='context', index=True)
    path = Column(Text, nullable=True)
    content = Column(Text)
    meta = Column(JSON, nullable=True)
    updated_at = Column(BigInteger)
    created_at = Column(BigInteger)
```

`[File: backend/open_webui/models/memories.py]`

具体是 SQLite 还是 PostgreSQL,取决于部署时的 `DATABASE_URL` 环境变量(整个 Open WebUI 共用同一套数据库配置,Memory 没有独立的数据库实例)。`[File: backend/open_webui/internal/db.py]`

### Index(索引):向量数据库,派生的、可丢弃重建的语义索引

每个用户一个专属向量集合 `user-memory-{user_id}`,内容是 `{id, text, vector, metadata}`——**`text` 字段存的也是原文的拷贝**(`memory_vector_text(content, path)` = `"{path}\n{content}"`),不是只存向量数字。`[File: backend/open_webui/routers/memories.py -> reindex_memory_vectors_for_user(), add_memory()]`

具体是哪个向量库产品,由 `VECTOR_DB` 环境变量决定(默认 `chroma`),支持13种后端(Milvus/Qdrant/Chroma/Pinecone/Elasticsearch/OpenSearch/PGVector/Oracle23ai/S3Vector/Weaviate/OpenGauss/MariaDB-Vector/Valkey)。`[File: backend/open_webui/retrieval/vector/type.py, factory.py]`

### 存储 vs 索引的关系(明确区分)

```
Storage(SQL, memory表)  ──是权威原文,可以随时重建索引──→  Index(向量库, user-memory-{user_id}集合)
     ↑ 反过来不成立:向量库里的"向量数字"从未存进SQL,丢了只能重新调embedding模型现算
```

- SQL 里**没有**存向量数字本身,只存文字、类型、路径、时间戳这些"可以推导出向量"的原材料。
- 向量库出问题(比如换了embedding模型导致维度不匹配)时,系统的兜底方案是`reindex_memory_vectors_for_user()`——**整个删除向量集合,从SQL重新读取全部记忆,重新调用embedding模型生成新向量,再整批写回**,不是增量修复。`[File: backend/open_webui/routers/memories.py:128-168]`

### 索引/Embedding 细节

- Embedding 引擎/模型:`RAG_EMBEDDING_ENGINE`(空=本地`sentence-transformers`,默认模型`sentence-transformers/all-MiniLM-L6-v2`)或远程OpenAI/Azure/Ollama兼容接口——Memory复用的是RAG那套embedding抽象,**不是Memory专属的模型**。
- 写入用 `RAG_EMBEDDING_CONTENT_PREFIX` 前缀,查询用 `RAG_EMBEDDING_QUERY_PREFIX` 前缀——支持非对称embedding模型。
- **没有找到**任何Memory专属的图数据库(Graph DB)索引,没有实体关系图谱。

## 4. Memory Retrieval(检索)

对新问题检索相关记忆走的是"三路查找"(`add_memory_context`),在**每一轮对话开始前**自动跑一次:

```
用户最近发的消息(最多7条,截取最后4000字)
        ↓
【第一路】全部 type='user' 的记忆 —— 不做任何检索判断,直接全量拿出来
        ↓
【第二路】关键词字面匹配 + 路径关系打分(_path_rank六档) —— 属于"关键词+元数据"检索,不是语义检索
        ↓
【第三路】向量语义检索 —— 调用 query_memory()(embedding+向量库search,k=8)
        ↓
三路结果按 id 去重合并
        ↓
按 memories.user_char_limit / context_char_limit 截断字符数(各默认2000字符)
        ↓
拼进 <memory_context> 系统消息
```

`[File: backend/open_webui/utils/memory.py -> add_memory_context()]`

**逐项核实用户列出的检索方式,不假设存在**:

|方式|是否存在|证据|
|---|---|---|
|语义/向量检索|✅ 存在|第三路,`query_memory()` 调 `ASYNC_VECTOR_DB_CLIENT.search()`|
|关键词检索|✅ 存在|`_memory_matches_query()` 纯子字符串匹配(大小写不敏感),不是倒排索引/BM25|
|实体/图谱检索|❌ 未在代码中找到|无图数据库、无实体关系表|
|按元数据过滤|✅ 存在|`memory_type`(user/context)过滤、`path` 前缀/层级匹配|
|按最近时间|✅ 存在,但只用于排序,不是硬过滤|`sort_key` 里 `-(memory.updated_at or 0)` 作为次级排序键|
|重排序(Reranker)|❌ 未在代码中找到|三路查找里没有调用 `RerankCompressor` 或任何独立重排序模型;`relevance_threshold` 只是简单的阈值过滤,不是重排序|

另外,**模型自己主动调用的 `search_memories` 工具完全不含语义检索**——只做精确id匹配、路径六档打分、关键词子串匹配,这一点在本次对话前几轮已专门核实并强调过。语义检索能力**只存在于系统自动触发的三路查找里**,模型自己调用工具时拿不到语义搜索能力。`[File: backend/open_webui/tools/builtin.py -> search_memories()]`

## 5. Memory → LLM(送入模型)

```
三路查找出来的三组文本(user/neighborhood/context)
        ↓
分别按标题聚合:[User Memory] / [Memory Neighborhood] / [Relevant Context]
        ↓
按字母顺序(casefold)排序后拼接
        ↓
分别截断到 memories.user_char_limit / memories.context_char_limit(默认各2000字符)
        ↓
包在 <memory_context>...</memory_context> 标签里
        ↓
add_or_update_system_message() 插入/追加进系统消息(append=True)
```

`[File: backend/open_webui/utils/memory.py -> add_memory_context() 结尾部分]`

- **是否与用户内容分离**:是,Memory内容被包在专门的 `<memory_context>` 标签里,和用户原始消息物理上分开,不是混在一起的纯文本拼接。
- **是否压缩/摘要**:**没有找到LLM摘要式压缩**——只有前面提到的硬字符数截断(`[:user_limit]`字符串切片),截断位置由"字母排序后的位置"决定,可能会把某条记忆从中间切断,这是本次分析中已确认的一个实际缺陷(不是设计上的智能压缩)。
- **token限制怎么处理**:**不是按token算的,是按字符数**(`len()`意义上的字符),不是精确的token预算控制。
- **旧的memory_context会不会累积**:不会,每次注入前先查找并删除上一次遗留的 `<memory_context>...</memory_context>` 块,再插入新的一份,不会无限累积。

## 6. Memory Lifecycle(生命周期)

|操作|是否实现|实现方式|
|---|---|---|
|**CREATE**|✅|`insert_new_memory()`(单条)/ `apply_memory_operations()`的`add`分支(批量)|
|**READ**|✅|`get_memories_by_user_id()`、`search_memory_rows()`(路径/关键词过滤)、`query_memory()`(语义搜索)|
|**UPDATE**|✅|`update_memory_by_id_and_user_id()`(单条)/ `apply_memory_operations()`的`replace`/`move`分支(批量)|
|**MERGE(合并)**|❌ 未在代码中找到|没有"把两条相似记忆合并成一条"的逻辑;`add` 动作的查重只做**完全精确匹配**(同user_id+content+type+path),内容稍有差异(比如"喜欢咖啡"vs"爱喝咖啡")会被当成两条不同的新记忆各自保留,不会触发合并|
|**DELETE**|✅|`delete_memory_by_id_and_user_id()`(单条)/`delete_memories_by_user_id()`(清空)/`apply_memory_operations()`的`remove`分支|
|**FORGET / EXPIRE(过期/遗忘)**|❌ 未在代码中找到|没有 TTL、没有基于时间的自动过期/遗忘机制,记忆一旦创建会一直存在,除非被显式 `remove`/`replace` 掉|

### 重复记忆(duplicate)

只在 `apply_memory_operations` 的 `add` 分支处理,靠**四字段完全精确匹配**(`user_id`+`content`+`type`+`path`)判重,匹配上就跳过不插入(`status: 'skipped', reason: 'duplicate'`)。**这不是语义去重**,一字之差就无法识别为重复。`[File: backend/open_webui/models/memories.py -> apply_memory_operations()]`

### 冲突记忆(conflicting,比如"住北京"vs"搬到上海了")

**没有独立的冲突检测算法**——完全靠后台复盘/工具调用时,LLM 自己"读"到现有记忆清单和最近对话,凭语言理解能力判断"这两条信息矛盾了,该用replace"。系统本身不做任何字符串比较、embedding相似度比较去主动发现冲突,详见第2节的抽取机制描述。

### 过时信息 / 版本历史

**没有版本历史表**——`replace` 动作是直接覆盖 `content` 字段,旧内容不会被归档保留,`updated_at` 时间戳会更新但不产生历史快照。**发现一个已确认的实现缺陷**:`replace` 动作对 `path` 字段的处理是"未提供就清空成None",而不是"未提供就保留原值"(因为上游 `validate_memory_operations` 无条件写入 `path` 键),这在此前的分析中已用代码证据确认。`[File: backend/open_webui/utils/memory.py -> validate_memory_operations(); backend/open_webui/models/memories.py -> apply_memory_operations()]`

### 删除

支持单条删除、按用户批量清空。**没有找到"软删除"机制**(没有`deleted_at`这类字段),都是SQL层面的物理`DELETE`。

## 7. Architecture & Extensibility(架构与可扩展性)

### 逐层核实是否存在抽象接口

|抽象层|是否存在|证据|
|---|---|---|
|Memory 存储接口(能不能换成别的存储引擎而不改上层代码)|❌ 不存在|`MemoriesTable` 是一个**具体类**,不继承任何ABC/Protocol,`Memories = MemoriesTable()` 是一个具体单例,`routers/memories.py`/`tools/builtin.py` 直接调用它的具体方法名,没有中间的接口层 `[File: backend/open_webui/models/memories.py -> class MemoriesTable, 无ABC继承]`|
|向量存储接口|✅ 存在(但是RAG整体的抽象,不是Memory专属设计的)|`VectorDBBase(ABC)`,13个后端都继承它,Memory通过 `ASYNC_VECTOR_DB_CLIENT` 复用这套抽象 `[File: backend/open_webui/retrieval/vector/main.py]`|
|Embedding 抽象|✅ 存在(同样是RAG整体共用,非Memory专属)|`get_embedding_function()` 按配置分发本地/OpenAI/Azure/Ollama,Memory直接复用 `request.app.state.EMBEDDING_FUNCTION`|
|Retriever(检索器)抽象|❌ 不存在|三路查找的检索逻辑(`search_memory_rows`/`memory_path_hints`)是内联在`utils/memory.py`里的具体函数,不是可插拔的策略对象,想换一种检索算法需要直接改这些函数内部代码|
|Provider/Adapter 模式|❌ 不存在|没有找到任何 `MemoryProvider`/`MemoryAdapter` 类或类似命名的抽象|
|插件架构|❌ 不存在|Memory功能是硬编码在核心代码里的固定功能模块,不是通过插件系统加载的|

### 能不能在不改应用代码的前提下替换底层Memory实现

**结论:向量索引这一层可以(通过配置切换13种向量库后端之一),但SQL存储层和检索算法完全不能,是紧耦合的。**

- 想换向量库:改 `VECTOR_DB` 环境变量即可,`VectorDBBase` 接口保证上层代码不用动——这一层是模块化的。
- 想换成别的记忆存储方案(比如换成一个完全不同的数据库/引擎、或者接入像Cognee这样的第三方记忆框架):**必须直接修改 `models/memories.py`、`utils/memory.py`、`routers/memories.py`、`tools/builtin.py` 里的具体调用代码**,因为这些模块之间是通过具体类和具体函数名直接耦合的,没有中间接口层可以做依赖注入或适配器切换。

## 8. Final Architecture Summary

### 架构图

```
Input(用户消息 / AI主动决策)
  ↓
Memory Detection(纯LLM提示词判断"该不该记",无规则引擎/分类器)
  ↓
Extraction(同一对话模型生成JSON格式的operations,JSONCodec解析)
  ↓
Storage + Indexing(SQL memory表=权威存储；user-memory-{user_id}向量集合=派生语义索引)
  ↓
Retrieval(三路:全量user记忆 + 路径/关键词匹配 + 向量语义搜索,无重排序无图谱)
  ↓
Context(拼<memory_context>标签,按字符数截断,插入系统消息)
  ↓
LLM(生成回复)
  ↓
Update / Delete(apply_memory_operations精确id操作；无MERGE、无EXPIRE、无版本历史)
```

### A. Key Components

| Component                     | File                                                  | Responsibility                |
| ----------------------------- | ----------------------------------------------------- | ----------------------------- |
| `Memory` / `MemoryModel`      | `backend/open_webui/models/memories.py`               | SQL数据模型定义                     |
| `MemoriesTable`(单例`Memories`) | `backend/open_webui/models/memories.py`               | 所有SQL层增删改查逻辑,具体类无接口抽象         |
| `utils/memory.py` 全部函数        | `backend/open_webui/utils/memory.py`                  | 路径匹配算法、三路检索组装、提示词构建、后台复盘LLM调用 |
| `routers/memories.py`         | `backend/open_webui/routers/memories.py`              | HTTP API、向量库读写编排、事件发布         |
| `tools/builtin.py` 记忆相关8个函数   | `backend/open_webui/tools/builtin.py`                 | LLM可调用的原生工具封装                 |
| `utils/middleware.py` 两处挂载点   | `backend/open_webui/utils/middleware.py`              | 聊天管道里的前置注入/后置复盘触发点            |
| `ASYNC_VECTOR_DB_CLIENT`      | `backend/open_webui/retrieval/vector/async_client.py` | 向量存储抽象(RAG共用)                 |

### B. Memory Data Model(实际schema)

```
# SQL(权威存储)
class Memory(Base):
    id: str            # UUID4主键
    user_id: str        # 无外键约束的普通字符串
    type: str           # 'user' | 'context',默认'context'
    path: str | None    # 可选层级路径
    content: str        # 记忆正文,唯一的实质内容字段
    meta: dict | None   # 系统注入的溯源信息:{created_by, chat_id, message_id, model}
    updated_at: int      # epoch秒
    created_at: int      # epoch秒

# 向量库(派生索引)
{
  "id": memory.id,                              # 与SQL主键相同,保证upsert原地覆盖
  "text": f"{path}\n{content}" if path else content,
  "vector": [...],                              # embedding数组
  "metadata": {created_at, updated_at, type, path}
}
```

### C. Important Implementation Patterns(最值得复用的实现模式,5-10条)

1. **SQL为权威源、向量索引为可丢弃重建的派生数据**——出问题直接整体重建而非修补,极大简化了一致性维护的复杂度。
2. **精确id驱动的操作原语(add/replace/move/remove)**——把"决定要不要改"的智能完全交给LLM,系统执行层只做最笨、最安全的按id精确操作,不做任何模糊匹配,天然避免误改。
3. **归属检查内建在每个写操作里**(`memory.user_id != user_id` 检查),不依赖上层过滤,即使调用方传错id也不会跨用户越权。
4. **三重开关级联控制某功能是否对模型开放**(功能全局开关 × 模型能力声明 × 用户权限),这是一个可复用的"多层防线"权限设计模式。
5. **connection-pool友好的写入模式**——DB写入和外部embedding API调用故意拆成两个独立的短连接操作,避免慢调用占用宝贵的数据库连接。
6. **`<memory_context>`标记包裹+每次先删旧块再插新块**,避免上下文随对话轮次无限膨胀。
7. **异步后台任务+失败静默降级**(`asyncio.create_task`+`add_done_callback`只记日志),保证增值功能(记忆复盘)不会拖慢或搞崩核心聊天体验。

### D. Challenges / Trade-offs(技术挑战与设计取舍)

- **完全依赖LLM判断"该不该记、是否冲突"**,没有任何算法兜底,准确率上限就是模型的语言理解能力,下限受"记忆清单截断到80条且顺序随意"和"模型不一定会先查再写"这两个漏洞拖累(前几轮已详细讨论)。
- **精确匹配去重 vs 语义去重的取舍**——牺牲了"识别近义重复"的能力,换取了实现简单、不会误删语义相近但确实不同的两条记忆。
- **字符数截断而非token预算**——实现简单但不精确,且截断顺序按字母排序而非相关性/时间,存在已确认的设计缺陷。
- **检索能力对用户主动调用工具和系统自动注入是割裂的**(语义检索只在自动注入路径可用),这是一个真实的能力不对称。
- **没有MERGE/EXPIRE**——设计上选择了"简单枚举四种操作"而不是构建一套更复杂的记忆生命周期状态机,降低了实现复杂度,但也意味着记忆会无限累积、无法自动老化。

### E. Reusable Knowledge(可迁移到其他AI Chat/Agent平台的经验)

明确区分下面每一条的落实状态:

- **✅ Implemented(已实现,可直接借鉴)**:SQL+向量双层存储架构、精确id操作原语设计、多层权限开关级联、connection-pool友好的写入拆分模式、`<context>`标记包裹式注入。
- **⚠️ Partially implemented(部分实现,借鉴时需要补强)**:检索(有语义+关键词+路径匹配,但无重排序、无跨检索方式融合算法如RRF)、抽取(有LLM驱动的结构化输出,但无置信度评分、无来源片段精确追溯)。
- **❌ Not implemented(未实现,复用时必须自己设计)**:记忆合并(MERGE)、基于时间的过期/遗忘机制、版本历史/审计轨迹、冲突检测算法、可插拔的存储/检索抽象接口(Provider模式)。
- **❓ Cannot be determined from the source code(本次分析范围内无法确定)**:各13个向量库后端各自的相似度算法细节(仅核实了默认Chroma用余弦距离)、大规模(百万级记忆)下的性能表现、`rank_bm25`第三方包的具体打分实现(注:该细节其实与Memory本身无直接关系,是RAG检索管道共用的依赖,已在本次分析中明确划为外部依赖边界)。