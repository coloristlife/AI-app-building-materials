

## 通俗比喻

如果把 `session` 缓存想象成一个员工的**工作台抽屉**,那"对话历史"（QA 记录）只是抽屉里**最大的那一格**。但这个抽屉其实分了五个格子,分别装着完全不同性质的东西——有的是"聊了什么"，有的是"干了什么活"，有的是"这人喜欢什么、讨厌什么"，有的纯粹是"用了多少流量的账单"，还有一个是"什么都能塞"的杂物格。

## 专业解析——五个格子分别是什么

### 1. 对话历史（QA 记录）—— `cache_qa_entries` / `SessionQAEntry`

这是我们前面反复深挖的那部分——**问题+上下文+答案**，一轮一条。这是"session 处理历史对话"这个印象的来源,但它只是五格之一。

### 2. Agent 行为轨迹（不是对话,是"工具调用记录"）—— `cache_trace_entries` / `SessionAgentTraceEntry`

对应 `SessionManager.add_agent_trace_step()`。存的字段是 `origin_function`（调用了哪个方法）、`method_params`/`method_return_value`（传了什么参数、返回了什么）、`status`（成功/失败）、`session_feedback`（这一步调用好不好的自动评价）。**这和"用户说了什么、AI 答了什么"完全是两件事**——它记的是 Agent 在后台**执行了哪些具体操作**（比如调用了哪个工具、查了哪个数据库），`improve.py` 里专门有一个独立阶段 `_persist_session_traces()` 把这类记录桥接进图谱,注释里写得很直白："没有这一步,Agent 的工具调用活动永远不会进永久记忆,只有纯问答会进"——说明设计者自己也把这两类数据当成**并列的、同等重要**的东西,不是从属关系。

### 3. 会话上下文/指导/反馈（不是历史,是"提炼出的行为准则"）—— `cache_session_context` / `SessionContextEntry` + `SessionFeedbackEntry`

对应我们审过的 `analyze_turn_for_session_context()` 产出的 `candidate_context_updates`，以及蒸馏阶段消费的"gated guidance"。`SessionContextEntry` 的字段是 `content`（一条具体的指导性结论,截断 280 字符）、`confidence`、`helpful_count`/`harmful_count`（这条指导被验证有用/有害的次数）、`priority`——**这是从对话里"提炼"出来的元信息,不是对话原文本身**，更接近"这个用户/这场会话总结出的使用偏好和注意事项"。

### 4. 用量日志 —— `cache_usage_logs`

对应 `SessionManager`/`CacheConfig` 里反复出现的 `log_usage()`/`get_usage_logs()`——纯粹的**token 消耗统计**，和对话内容无关,是计费/监控用的流水账。

### 5. 通用键值存储 —— `cache_kv`

对应 `get_value`/`set_value`/`delete_value` 这几个方法——一个**任意用途的键值对存储**,我们之前审 `delete_session()` 时见过它被用来存一个叫 `graph_knowledge:{user}:{session}` 的遗留 key。这是最"杂物格"性质的一类,不特指任何业务含义,谁需要临时存点什么都可以往这里塞。
[[通用键值存储 `cache_kv`]]
### 特别说明：技能执行记录不在这五格里

值得一提的是 `SkillRunEntry`（我们很早审 `remember()` 的入口分发时见过）——它的文件注释特意强调"graph-backed rather than session-cache-backed"，**即技能运行记录不走 session 缓存，直接进图谱**，这是一个刻意绕开这整套 session 缓存系统的例外。

---

## 一句话总结

|类别|存的是什么|和"对话历史"的关系|
|---|---|---|
|QA 记录|问答原文|就是你说的"历史对话"|
|Agent 轨迹|工具调用的参数/结果/成败|并列，记"做了什么"而非"说了什么"|
|会话上下文/反馈|提炼出的指导性结论|从历史对话里"蒸馏"出来的衍生物|
|用量日志|token 消耗统计|完全无关，纯计费数据|
|通用 KV|任意零散数据|无业务语义的杂物格|

**所以准确的说法是：`session` 缓存是一个"围绕一场会话的多维度状态存储"，对话历史只是其中信息量最大、我们之前讨论最多的一类，但远不是全部。**

需要我继续深挖哪一块？比如 Agent 轨迹里 `session_feedback` 那个自动评价具体是怎么生成的（我们之前审过 `generate_agent_trace_feedback`，可以串起来看它和轨迹存储的完整关系），或者 `SessionContextEntry` 的 `helpful_count`/`harmful_count` 具体在哪个环节被递增？