

## 一、什么情况下会传入 `session_id`

### 专业解析

`session_id` 在 `recall()` 的函数签名里是一个**纯可选的具名参数**，默认值 `None` [recall.py:358]：

```python
async def recall(
    query_text: str,
    query_type: SearchType | None = None,
    *,
    ...
    session_id: str | None = None,
    ...
)
```

它**不会被系统自动生成或推断**——必须由调用方显式传入。典型的两种调用场景：

1. **多轮对话场景**：一个 Agent/前端在同一次对话里连续调用 `recall()`，每次都带上同一个 `session_id`，让系统知道"这些问题属于同一场对话"，从而能把之前的问答历史、指导性偏好(guidance)也考虑进来。
2. **纯知识库查询场景**：调用方根本不传 `session_id`（保持默认 `None`），这时系统认为这是一次"无状态"的一次性查询，完全不涉及会话记忆，只会走图谱搜索。

一个容易被忽略的细节：**传了 `session_id` 不代表一定会去搜会话缓存**——真正决定"搜哪"的是紧接着的 `normalize_scope()` 逻辑，而这个逻辑还要看你**有没有同时传 `datasets`/`query_type`**。
[[normalize_scope]]

---

## 二、传入后如何被使用——三条独立的"用法"

原文摘要只讲了"确定搜索范围"这一条，但实际代码里 `session_id` 被**用了三次,分别服务三个不同目的**，容易被当成"只影响 scope 决策"而被忽略。下面逐一拆解。

### 用法 1：决定搜索范围（`normalize_scope`，[recall.py:465-479]）

#### 通俗比喻

把这里想象成一个**前台分诊台**。病人（查询请求）进门时，前台只问你两件事：**"你有会员卡号吗？"（有没有 `session_id`）**和**"你指定要去哪个科室吗？"（有没有传 `datasets` 或 `query_type`）**。根据这两个问题的答案，前台决定把你分流到"老病历窗口"（会话缓存）还是"专科门诊"（图谱搜索），或者两边都派人去查。

#### 专业解析

代码实际分三支 [recall.py:466-476]：

```python
if session_id and not has_dataset_scope and query_type is None:
    sources = ["session", "graph"]
    auto_fallthrough = True   # 会话命中就短路，图谱不用再搜
elif session_id and query_type is None:
    sources = ["session", "graph"]
    auto_fallthrough = False  # 两边都查，都算数
else:
    sources = ["graph"]
    auto_fallthrough = False  # 没给 session_id，图谱单打
```

注意第二分支——**只要你同时传了 `datasets` 或 `dataset_ids`（`has_dataset_scope=True`），即使也传了 `session_id`，`auto_fallthrough` 也会变成 `False`**。也就是说"会话命中后是否阻断图谱搜索"这件事，不只取决于有没有 `session_id`，还取决于**你是否明确指定了要搜的数据集**——这是原文摘要没提到的一个关键分支条件。代码注释里管这叫 "legacy auto scope"（历史兼容行为）[465-463]。

### 用法 2：真正执行会话内查询的"硬门槛"（`_run_session`/`_run_trace`/`_run_session_context`，[recall.py:568-602]）

#### 通俗比喻

就算分诊台把你分去了"老病历窗口"，窗口本身也会先核对你的会员卡号——**没卡号直接拒绝服务**，而不是报错，是悄悄返回"查无结果"。

#### 专业解析

三个会话相关的检索函数，第一行全都是同一句判断：

```python
async def _run_session() -> list[RecallResponse]:
    if not session_id:
        return []
    ...
```

[recall.py:568-570, 580-582, 592-594] 对 `_run_session`、`_run_trace`、`_run_session_context` 三个函数一字不差地重复了这个保护。这意味着**哪怕 `sources` 列表里写了 `"session"`（比如你手动传 `scope=["session","graph"]` 却忘了传 `session_id`），这条检索通道也会直接短路返回空列表**——不是报错，是静默"查无数据"，这是一个容易踩坑的点：显式指定 scope 不等于保证真正查了那个源,`session_id` 才是真正的通行证。
[[如何在session里查询]] 
[[如何在session里存储]]

### 用法 3：悄悄"溜"进图谱检索路径里（`authorized_search(session_id=session_id, ...)`，[recall.py:766-788]）

#### 通俗比喻

这是最容易被忽略、但最"硬核"的一层。即使你走的是"专科门诊"（图谱搜索），**医生依然会先翻一下你的会员卡历史病历**——不是为了决定"去不去图谱里查"，而是为了**在给你开处方（生成最终答案）的时候，参考你之前说过的话**。

#### 专业解析

`_run_graph()` 最终调用 `authorized_search()` 时，**把 `session_id` 原样传了进去** [recall.py:778]：

```python
graph_results = await authorized_search(
    query_text=query_text,
    query_type=local_query_type,
    ...
    session_id=session_id,
    ...
)
```

结合之前我们审过的 [session_turn.py / session_aware_completion.py] 内容可以串起来：这个 `session_id` 会一路传到 `GraphCompletionRetriever`/`HybridRetriever` 内部，驱动的是**对话历史的混合检索**（最近 N 轮 + 语义相似的历史轮次合并）、以及**把"会话指导偏好块"拼进 system prompt**——这和"搜不搜会话缓存"是完全独立的两件事：**哪怕 `scope=["graph"]`（压根没把 `"session"` 放进搜索源列表），只要传了 `session_id`，图谱检索本身依然会利用这个 ID 去拉对话历史来影响最终 LLM 答案的生成**。这是原文摘要完全没覆盖、但影响实际行为很大的一条隐藏通路。
[[深度解析：对话历史存在哪里、怎么存]]

### 旁证用法：可观测性标记（不影响检索逻辑）

`session_id` 还被写入遥测事件 [recall.py:511]、OTel span 属性 `COGNEE_SESSION_ID` [522-523]，以及 `record_operation(..., session_id=session_id)` 的审计作用域 [565]。这三处**纯粹是记录"这次调用属于哪场会话"，不参与任何检索路由决策**，属于可观测性/审计层面，容易和"决定搜索范围"的那个 `session_id` 判断混在一起，值得单独区分开。

---

## 三、`auto_fallthrough` 真正生效的那一行（[recall.py:1013-1019]）

### 通俗比喻

这是"前台分诊"决策落地执行的地方：排队窗口按顺序一个个叫号——先去"老病历窗口"，如果那边已经有收获（`merged` 非空），轮到"专科门诊"（图谱）这一号时，直接**广播一声"不用去了，已经有答案了"**，省下这一趟。

### 专业解析

```python
for src in sources:
    runner = runners.get(src)
    ...
    if auto_fallthrough and src == "graph" and merged:
        break
    ...
    part = await runner()
    merged.extend(part)
```

[recall.py:1013-1024]

三个条件必须**同时成立**才会跳过图谱搜索：① `auto_fallthrough=True`（即前面用法1里，纯 `session_id`、不带 `datasets`/`query_type` 的那个分支），② 当前正轮到 `"graph"` 这个 source，③ `merged` 列表**已经非空**（即 `"session"` 这一轮确实搜到了东西）。三者缺一，图谱搜索照常执行——**哪怕命中了 `auto_fallthrough=True` 这个模式，只要会话缓存里啥也没搜到，图谱这一步依然不会被跳过**,这也是原文摘要里"完美答案就阻断"这个说法需要精确化的地方：代码判断的不是"答案完不完美"，只是"`_run_session` 返回的列表是否为空"，是一个纯粹的"有/无结果"判断，没有任何质量评估。

---

## 小结对照表

|用法|发生位置|`session_id` 的作用|缺失时的行为|
|---|---|---|---|
|决定搜索范围|`normalize_scope` 分支 [466-476]|配合 `datasets`/`query_type` 决定 `sources` 列表和 `auto_fallthrough`|直接退化为纯图谱搜索|
|会话检索硬门槛|`_run_session`/`_run_trace`/`_run_session_context` [568,580,592]|作为能否执行的前提条件|静默返回空列表,不报错|
|图谱内部历史注入|`authorized_search(session_id=...)` [778]|驱动对话历史混合检索 + 系统提示词拼接,与是否搜会话缓存无关|图谱答案失去多轮对话上下文|
|短路跳过图谱|主循环 [1018]|`auto_fallthrough=True` 且会话已有结果时跳过图谱|图谱正常执行,不受影响|
|可观测性标记|遥测/OTel span/审计作用域 [511,522,565]|纯记录,不影响检索逻辑|日志里缺这一维度|

需要我继续往下挖哪一条？比如用法 3 里 `authorized_search` 怎么把 `session_id` 一路传进 `GraphCompletionRetriever`,具体在哪个函数把它变成"历史轮次"和"guidance 块"拼进 prompt 的；或者 `_search_session` 内部关键词匹配的具体打分逻辑。