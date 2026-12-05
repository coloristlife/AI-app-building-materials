# 深度解析：`_run_code` 函数——代码图谱检索的专用通道

> 引用行号为 [recall.py:865-927] 的实际代码，以及 `code_retriever.py`、`normalize_search_payload.py` 的配套实现。

---

## 通俗比喻：代码科的专科门诊,挂号系统共用,但有自己独特的"查无此人"处理方式

把 `recall()` 的五条数据源想象成医院的五个科室。`_run_code` 是**"代码科"**——它**没有自己单独建一套挂号系统**，走的是和"图谱内科"（`_run_graph`）**完全同一套挂号台**（`authorized_search()`），只是挂号单上的"科室"栏填的是 `CODE`。但代码科有一条**其他科室没有的特殊规矩**：如果你要查的"病灶"（代码里的某个符号/函数/模块）压根在病历库里**不存在**,代码科**不会报错说"你挂错号了"**，而是淡定地说"这次检查没查出异常"——**这是五个科室里唯一一个对"查无结果"做了精细化区分的**（区分"你问的东西不存在"和"你传的参数本身就是错的"）。

---

## 专业解析：逐步拆解

### 第 1 步：身份兜底 [866, 874-885]

```python
async def _run_code() -> list[RecallResponse]:
    nonlocal user
    ...
    if user is None:
        try:
            user = await get_default_user()
        except (DatabaseNotCreatedError, UserNotFoundError) as error:
            raise CogneeValidationError(
                message="Recall prerequisites not met: no database/default user found. ...",
                name="RecallPreconditionError",
            ) from error
```

**`nonlocal user`** 这个关键字值得单独注意——它意味着 `_run_code` 不是一个完全独立的函数,而是**嵌套定义在 `recall()` 函数体内部的闭包**，直接读写外层 `recall()` 作用域里的 `user` 变量。这带来一个微妙的副作用：**如果 `_run_code` 先把 `user` 解析出来并赋值,后续其他 runner（比如排在它后面的）复用的就是这个已经解析好的 `user`，不用重复查一次默认用户**——这是我们之前确认过的"主循环是顺序执行"这个事实的一个自然延伸：既然是顺序跑,共享闭包变量、互相"捡漏"前面已经算好的结果，是合理的优化。

**失败时的报错信息很"友好"**——不是一句干巴巴的"NotFound"，而是**直接把修复步骤写进异常信息里**："Initialize Cognee before recalling by: running `await cognee.add(...)` followed by `await cognee.cognify()`"——这是面向开发者的错误信息设计,减少排查成本。

### 第 2 步：数据集 ID 解析，和 `_run_graph` 走的是同一套优先级规则 [887-897]

```python
search_dataset_ids = dataset_ids or None
if search_dataset_ids is None and datasets is not None:
    search_dataset_ids = [dataset.id for dataset in await get_authorized_existing_datasets(datasets, "read", user)]
    if not search_dataset_ids:
        raise DatasetNotFoundError(message="No datasets found.")
```

注释直接点明了这一点（[887]）："Dataset UUIDs take precedence over names, matching the graph lane"——**`dataset_ids` 优先于 `datasets` 名字**，这和图谱检索路径的规则完全一致,不是代码科自己另搞一套。**这里有个值得注意的差异**：如果按名字查数据集但一个都查不到权限,**这里直接抛 `DatasetNotFoundError`**，不是像其他一些地方那样静默返回空——说明"你指定的数据集压根不存在/没权限"被当作一个**调用方配置错误**，而不是"查无结果"这种正常的业务场景。

### 第 3 步：真正的检索——复用 `authorized_search`，但锚定 `query_type=CODE` [899-907]

```python
try:
    code_results = await authorized_search(
        query_text=query_text,
        query_type=SearchType.CODE,
        user=user,
        dataset_ids=search_dataset_ids,
        top_k=top_k,
        retriever_specific_config=code_query,
    )
except CodeSeedNotFoundError:
    return []
```

**`retriever_specific_config=code_query`** 这个参数,对应的就是 CLAUDE.md 里提到的 `code_query` 字典——比如 `{"operation": "impact_analysis", "seeds": ["UserService"]}`。实际代码里确认了默认值（[code_retriever.py:816]）：

```python
operation = str(combined.get("operation") or "explore").lower()
```

**如果 `code_query` 没传或者没写 `operation` 键,默认跑的是 `"explore"` 操作**，以 `query_text` 本身作为探索的"种子"（seed）——这和图谱检索默认用 `HYBRID_COMPLETION` 的设计思路是一致的：**都有一个"没特别指定就给个合理默认值"的兜底**。

### 第 4 步：第一层容错——`CodeSeedNotFoundError`，"查无此人"不算错误 [871, 908-913]

```python
from cognee.modules.retrieval.code_retriever import CodeSeedNotFoundError
...
except CodeSeedNotFoundError:
    return []
```

`CodeSeedNotFoundError` 的定义确认是 `CodeSearchValidationError` 的子类 [code_retriever.py:145]，在代码图谱检索器内部**多处**被抛出（[500, 502, 520, 532]），典型场景是"你指定的 `seeds` 列表里的某个符号名/ID，在这个代码图谱里根本找不到对应的节点"。**这是"种子解析失败"这个特定错误被单独区分出来、单独捕获、转成空结果**，而不是走通用的异常处理——注释说得很明确（[908-912]）："A seed the code graph cannot resolve means 'no code facts for this prompt', not an error — the lane contributes nothing, like an empty session lane. Invalid operations or arguments still raise: those are caller bugs."

**这句注释划出了一条精确的责任边界**：

- **"你问的东西在代码库里不存在"** → 不是错误,是"这个检索通道这次没查到东西",和会话检索通道返回空列表是**同一个语义层级**。
- **"你传的 `operation` 名字拼错了，或者参数格式不对"** → 这**是**调用方的 bug,**必须让它继续抛出去**，不能被这个 `except CodeSeedNotFoundError` 吞掉（因为这只捕获了这一种特定的异常类型,其他异常类型会原样向外传播）。

### 第 5 步：第二层容错——多数据集场景下,单个数据集的"种子未命中"要单独过滤掉 [915-922]

```python
tagged: list[RecallResponse] = []
for payload in code_results:
    completion = getattr(payload, "completion", None)
    if isinstance(completion, dict) and completion.get("seed_not_found"):
        continue
    items: list[SearchResultItem] = normalize_search_payload(payload)
    tagged.extend(ResponseCodeEntry(**item.model_dump(), source="code") for item in items)
return tagged
```

这一步解决的是一个**第 4 步覆盖不到的场景**：如果 `dataset_ids` 指定了**好几个**数据集一起搜，`authorized_search` 内部的实现是**对每个数据集分别跑一次检索,再把结果汇总成一个列表返回**——这意味着**某一个数据集里种子解析失败,不会让整次调用直接抛 `CodeSeedNotFoundError`**（那样会导致"只要有一个数据集没查到,所有数据集的结果都被扔掉"这种过度惩罚）,而是**那个数据集单独返回一个带 `completion.seed_not_found=True` 标记的占位结果**，混在 `code_results` 列表里和其他数据集的正常结果放在一起。**第 5 步这个 `for` 循环就是负责把这些占位结果单独挑出来丢弃**，只保留真正有内容的那些——这是"单数据集失败"和"多数据集部分失败"两种场景各自对应的两层不同的容错逻辑,设计得相当精细。

### 第 6 步：结果规整和打标签，和 `_run_graph` 共用同一个归一化函数

```python
items: list[SearchResultItem] = normalize_search_payload(payload)
tagged.extend(ResponseCodeEntry(**item.model_dump(), source="code") for item in items)
```

`normalize_search_payload()` [cognee/modules/recall/methods/normalize_search_payload.py:161] 是 `_run_graph` 和 `_run_code` **共享的同一个归一化工具**——把底层检索器返回的原始 `SearchResultPayload` 转换成统一形状的 `SearchResultItem` 列表。`ResponseCodeEntry` 确认是 `SearchResultItem` 的子类 [RecallResponse.py:27]——这和 `ResponseGraphEntry`/`ResponseToolEntry` 等其他几个 `Response*Entry` 类是同一种设计模式：**都在通用的 `SearchResultItem` 基础上,仅仅多加一个固定的 `source` 字段**，这是五个 runner 最终产出统一数据契约（可以放进同一个 `merged` 列表）的关键保证。

---

## 小结：`_run_code` 相比其他 runner 的独特之处

|特点|`_run_code`|对比其他 runner|
|---|---|---|
|底层检索函数|和 `_run_graph` **共用** `authorized_search()`|`_run_session`/`_run_trace` 完全不碰它,各走自己的 SQL/Python 路径|
|失败分类精细度|**两层**：整体种子失败（`CodeSeedNotFoundError`）vs 单数据集种子失败（`completion.seed_not_found`标记）|`_run_tools` 只有一层（授权失败抛异常 vs 执行失败降级成 `success=False` 条目），`_run_session`/`_run_trace` 完全没有"部分失败"的概念（它们本身只查一个来源）|
|默认行为|`code_query` 不传时默认 `operation="explore"`,以查询文本本身作种子|对应 `_run_graph` 里 `query_type` 不传时默认 `HYBRID_COMPLETION`|
|结果归一化|复用 `normalize_search_payload()`|和 `_run_graph` 一致，`_run_session`/`_run_trace`/`_run_tools` 各自手写自己的打包逻辑|

需要我继续深挖哪一块？比如 `code_query` 里其他几种 `operation`（`impact_analysis`/`find_path`/`architecture`等）具体怎么把 `seeds` 转换成图遍历起点，或者去看 `authorized_search` 对多数据集场景具体怎么并发/顺序地跑这些单数据集子检索,再汇总成一个结果列表？


----

# 这里的 `code`**就是字面意思——用户自己项目里的源代码**，不是什么隐喻或别的指代

## 一、"code" 具体指什么——证据链

这不是我的推测，是 [CLAUDE.md](https://claude.ai/epitaxy/CLAUDE.md) 项目文档里专门有一整节"Code Files (cognify CODE route)"讲的东西,加上我们前面读过的 `cognee/tasks/code_graph/models.py` 里那些类名——`CodeRepository`、`CodeSymbol`、`CodeModule`、`ApiEndpoint`、`CodeTestReference`——**全部是真实编程语言构件的建模**：

- **代码怎么进到 cognee 里**：当你 `add()` 或 `remember()` 一个**真实的代码文件**（`.py`/`.go`/`.ts`/`.java`/`.rs` 等,由 `code_loader` 识别）或者一整个**代码仓库目录/GitHub URL**，cognee 会走一条和"普通文本"完全不同的路线——**不经过 LLM 抽取**,而是跑一个叫 **enola** 的确定性静态分析工具,生成结构化的 `CodeSymbol`/`CodeModule` 等图节点,边是 `calls`/`imports`/`has_method` 这类**代码结构关系**,而不是 LLM 自己"理解"出来的语义关系。
- **这是整个 cognee 里唯一一条"不靠 LLM 建图"的路线**——我们之前深挖过的 `extract_content_graph()`（每个文本块喊一次 LLM）**完全不适用于代码**；代码走的是 enola 的静态分析管线,结果是**精确、可复现、零幻觉**的结构事实（比如"函数 A 确实调用了函数 B"，不是 LLM 猜的）。

所以 `_run_code` 里的 `query_type=SearchType.CODE`，查的就是**这批由真实源代码解析出来的结构化图**——**前提是这个数据集里真的 `add()` 过代码文件或代码仓库**。如果你的数据集里只有普通文档/聊天记录,从来没摄入过任何代码,这个检索通道会因为图里压根没有 `CodeSymbol` 这类节点而查不到任何东西（不会报错,就是空结果）。

---

## 二、作为一个"memory library"，什么场景下会真正用到 `_run_code`

### 通俗理解：这不是"聊天记忆"场景，是"代码结构记忆"场景

我们前面聊的 `_search_session`、`select_session_history`、`SessionQAVector` 这些,都是服务**"记住用户说过什么话"**这个场景。但 `_run_code` 服务的是一个**完全不同的使用者**——**一个正在和某个真实代码仓库打交道的 AI 编程助手**（比如 IDE 插件、一个像我现在这样的 coding agent,或者一个自动化代码审查工具）。它要解决的问题不是"用户上次说了什么",而是**"这个代码库的结构到底是什么样的"**——这类问题恰恰是 LLM 每次都重新读文件、重新理解代码上下文**最烧 token、最容易出错**的地方,而把代码结构**预先建成一张确定性图谱**，查询时直接做图遍历,既快又准,不需要 LLM 参与。

### 具体会用到的场景，对应我们之前读过的几种 `code_query` 操作：

1. **"这个函数被谁调用了，改了它会影响哪些地方？"**——对应 `impact_analysis` 操作（CLAUDE.md 例子：`{"operation": "impact_analysis", "seeds": ["UserService"]}`）。一个编程助手在**给用户建议修改某个接口之前**，想知道"改这个会不会牵连到其他模块"——这种问题靠 LLM 读代码猜测容易出错,靠图遍历（顺着 `calls`/`has_method` 边走）则是精确答案。
2. **"帮我画一张这个项目的架构图"**——对应 `architecture` 操作,CLAUDE.md 提到它会自动生成 Mermaid/DOT 格式的架构图,模块级汇总（符号级的边被汇总成模块间的计数边）。这是一个编程助手**向用户展示代码库全局结构**时会用到的功能。
3. **"从 A 函数到 B 函数之间有没有调用路径？"**——对应 `find_path` 操作,回答"这两个看似无关的模块之间到底有没有耦合"这类结构性问题。
4. **"这个仓库自上次快照以来改了什么？"**——对应 `delta` 操作,利用 enola 快照的 provenance 信息对比两次分析结果。这种场景出现在**持续集成/代码审查场景**，一个自动化工具想知道"这次 PR 具体改动了代码图谱的哪部分"。
5. **默认的 `explore` 操作**——当调用方没有明确指定要做哪种图操作,只给了一句自然语言（比如用户问"这个项目里和权限验证相关的代码在哪"），系统会把这句话当作探索的"种子"，在代码图里找语义上最接近的符号作为起点展开。

### 为什么这个功能"默认不会被触发"——这是刻意的工程决策

我们之前审过 `normalize_scope()` 时提到的那条规则值得在这里重新强调一次：**`"code"` 和 `"tools"` 都被明确排除在 `"auto"`/`"all"` 的自动展开范围之外**（[memory/entries.py:147-150]）：

> "`code` is likewise opt-in only: it runs a deterministic code-graph query whose seed is the raw query text, which is only useful when the caller knows the prompt names a code identifier — `'auto'`/`'all'` must not pay its snapshot cost (or add noise) on ordinary conversational recalls."

翻译：**只有当调用方明确知道"这次问的是代码相关的东西"时,才应该主动传 `scope=["code"]` 或 `scope=["graph","code"]`**。日常的"记住我们聊过什么""帮我找点相关资料"这类普通对话式查询,**系统不会自己猜你想不想查代码图**——因为代码图检索有自己的开销（遍历图结构、可能生成图表），对一个普通聊天场景来说是**不必要的噪音和成本**。

### 一句话总结

**`code` 是真实的源代码**，`_run_code` 服务的不是"记住对话历史"这个常见的 memory 场景，而是**"把一个真实代码仓库的结构变成可查询的确定性图谱,供 AI 编程助手在回答结构性问题（调用关系/影响面/架构概览/变更对比）时直接查图而不是重新读代码猜测"**这个更专业、更垂直的子场景——而且这个功能被设计成**必须显式开启**,绝不会在普通对话场景里被意外触发。