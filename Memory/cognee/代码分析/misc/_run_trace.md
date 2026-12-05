# 深度解析：`_run_trace` 函数——翻 Agent "工作日志"而不是"聊天记录"的检索通道

> 引用行号为 [recall.py:220-288] 的实际代码（函数内部真名是 `_search_trace`，被 `_run_trace` 这个闭包包装后注册进 `runners` 字典）。它和 `_run_session` 骨架几乎一样,但**检索的"书架"和"翻的字段数量"完全不同**——下面把这些差异点逐一拆开。

---

## 通俗比喻：翻的不是"聊天记录本"，是"维修工的工单日志"

如果说 `_run_session` 是去档案室翻"顾客和客服的聊天记录"，`_run_trace` 翻的是**完全不同的一本账——维修工（Agent）每次出工的"工单"**。一张工单上记着：**做了哪个维修项目**（`origin_function`）、**用了什么零件和工具**（`method_params`，序列化成的 JSON）、**修完测出来什么结果**（`method_return_value`）、**这次修得顺不顺**（`status`/`session_feedback`）、**查了什么资料、翻了什么参考手册**（`memory_query`/`memory_context`）、**有没有出故障**（`error_message`）。

当有人问"上次是不是查过某个数据库连接的问题",管理员**翻的不是客服聊天记录,是维修工单**——因为"查数据库连接"这件事,是工人**干的活**,不是客服**说的话**。这两本账本记录的是同一场"服务"的两个完全不同的侧面。

---

## 专业解析：逐步拆解

### 第 1 步：身份解析——和 `_run_session` 完全共享同一套逻辑 [236-241]

```python
caller_user_id = await _resolve_user_id(user)
if not caller_user_id: return []
cache_user_id = await _resolve_session_cache_user_id(session_id, caller_user_id)
if not cache_user_id: return []
```

**这两行和 `_search_session()` 里的代码一字不差**——同样要处理"这个会话到底归谁名下"这个跨用户授权问题（我们前面深挖过的那套"owner 可能和 caller 不同"的解析逻辑）。这说明身份解析是一个和"查哪本账"无关的**通用前置步骤**，被两个函数各自复制了一份（不是共享同一个封装函数,而是分别内联实现了同样的逻辑——这是一个小的代码重复,但保证了两个函数各自独立、互不依赖）。

### 第 2 步：取数——同样是"全量拉取",但拉的是另一个数据源 [247]

```python
entries = await sm.get_agent_trace_session(user_id=cache_user_id, session_id=session_id)
```

对应的底层表是我们很早之前审过的 `cache_trace_entries`——和 `cache_qa_entries` 并列的另一张表,**同样没有 `last_n` 限制,全量拉取这个会话所有未过期的轨迹步骤**。这意味着 `_run_trace` 和 `_run_session` 共享同一个"扩展性瓶颈"——会话积累的轨迹步骤越多,这里要搬进应用层内存处理的数据量就越大。

### 第 3 步：分词范围——**比 `_run_session` 宽得多,一共拼了 8 个字段** [256-277]

```python
parts = [
    entry.origin_function, entry.status, entry.memory_query,
    entry.memory_context, entry.session_feedback, entry.error_message,
]
mp = entry.method_params
try:
    parts.append(json.dumps(mp, ensure_ascii=False))
except Exception:
    parts.append(str(mp))
mrv = entry.method_return_value
try:
    parts.append(json.dumps(mrv, ensure_ascii=False))
except Exception:
    parts.append(str(mrv))

entry_words = _tokenize(" ".join(parts))
```

`_run_session` 只拼了 3 个纯字符串字段（`question`/`context`/`answer`）；`_run_trace` 拼了**6 个直接字符串字段 + 2 个需要额外序列化的结构化字段**，一共 8 个。

**最值得拎出来讲的细节是 `method_params`/`method_return_value` 这两个字段的处理**——它们在 `SessionAgentTraceEntry` 模型里的类型是 `Dict[str, Any]` / `Any`（我们很早之前审过的字段定义），**可能是任意 Python 对象**（因为 Agent 调用的工具,参数和返回值可以是任何形状）。

```python
try:
    parts.append(json.dumps(mp, ensure_ascii=False))
except Exception:
    parts.append(str(mp))
```

**先尝试用 `json.dumps()` 转成 JSON 字符串**（`ensure_ascii=False` 保留非 ASCII 字符原样,不转义成 `\uXXXX`，对中文内容友好）——**如果这个对象压根不能被 JSON 序列化**（比如里面混了 `datetime`、自定义类实例、`set` 这类 JSON 不支持的类型）,`json.dumps()` 会抛 `TypeError`，这里用一个**兜底的 `except Exception: parts.append(str(mp))`** 接住,退化成**任意对象的默认字符串表示**——**这保证了哪怕存进轨迹记录的参数/返回值是什么奇怪的对象,分词这一步永远不会因为序列化失败而崩溃**，只是退化成一个可能没那么规整、但至少不会报错的字符串。

### 第 4 步：打分、排序、截断——和 `_run_session` 完全一样的机制 [278-286]

```python
hits = len(query_words & entry_words)
if hits > 0:
    scored.append((hits, entry))
scored.sort(key=lambda x: x[0], reverse=True)
results = [ResponseAgentTraceEntry(**entry.model_dump(), source="trace") for _, entry in scored[:top_k]]
```

**集合交集计数、`hits>0` 才进候选、按分数降序、截断 `top_k`**——这套算法和 `_run_session` 是**完全同一套实现**,唯一区别只是"拿哪些字段去分词"。最后打的标签是 `source="trace"`，包装成 `ResponseAgentTraceEntry` 而不是 `ResponseQAEntry`。

---

## 和 `_run_session` 的对照——哪些一样，哪些不一样

|维度|`_run_session`|`_run_trace`|
|---|---|---|
|身份解析逻辑|`_resolve_user_id` + `_resolve_session_cache_user_id`|**完全相同的两行代码**|
|底层数据源|`sm.get_session(...)` → `cache_qa_entries`|`sm.get_agent_trace_session(...)` → `cache_trace_entries`|
|是否全量拉取|是（无 `last_n`）|是（无 `last_n`）|
|参与分词的字段数|3 个（question/context/answer，均为纯字符串）|**8 个**（6 个字符串字段 + 2 个需要 JSON 序列化、带失败兜底的结构化字段）|
|打分算法|集合交集计数|**完全相同**|
|零结果门槛|`hits>0`|**完全相同**|
|最终标签|`source="session"`|`source="trace"`|

**一句话总结两者的关系**：`_run_trace` 不是 `_run_session` 的简单复制——**它共享了后者的"骨架"（身份解析、关键词打分、排序截断），但因为要检索的内容（Agent 的工具调用记录）天然比纯文本问答更"结构化"，所以多了一层专门处理"参数/返回值可能是任意对象"这个现实问题的防御性代码**。这恰好也呼应了我们之前批评 `_run_session` 时提到的那个遗憾——**这套检索骨架本身被复用了,但"没有利用已有向量索引"这个局限,`_run_trace` 同样一并继承了下来**（它和 `_run_session` 一样，纯关键词匹配,零 LLM、零向量检索）。

需要我继续深挖哪一块？比如 `SessionAgentTraceEntry.method_params`/`method_return_value` 在写入时（`append_agent_trace_step`）是不是已经做过一次脱敏/截断处理（避免把超大的返回值原样存进缓存），或者去确认这条轨迹数据有没有像 `SessionQAVector` 那样也存在一份被遗忘的向量索引？

----
# 深度解析：Agent 轨迹日志——怎么存、什么时候翻、怎么维护

> 续着"维修工工单"这个比喻——下面把这本"工单日志"从**写入**、**翻阅**、**保养**三个维度完整拆开讲。引用行号为 [session_manager.py:200-263]、[SqlCacheAdapter.py:744-819] 的实际代码。

---

## 一、怎么存储——"开工单"是一套四步流程，而且先算评语再落笔

### 通俗比喻

维修工做完一项活儿,不是直接把工单扔进档案柜——**他要先给自己这次干的活打一个评语（可能是请一位质检员现场看一眼,也可能是自己照模板随手填一句），评语写好了,才把"干了什么+评语"一起装订成一张完整工单塞进柜子**。塞进柜子这一步本身也不是随手一扔,而是：**先占住这个柜子的抽屉（上锁）,顺手把抽屉里过期的旧工单清一清,再把新工单放进去,最后把这个抽屉的"保留期"标签往后拨一拨**。

### 专业解析——`SessionManager.add_agent_trace_step()` 完整链路 [200-263]

**第 1 步：先算评语，评语有两种来源** [226-238]

```python
if generate_feedback_with_llm:
    session_feedback = await generate_agent_trace_feedback(origin_function=origin_function, status=status, method_return_value=method_return_value, error_message=error_message)
else:
    session_feedback = fallback_agent_trace_feedback(origin_function=origin_function, status=status, error_message=error_message)
```

这是我们很早之前深挖过的那两个函数——`generate_agent_trace_feedback()` 会尝试喊一次 LLM 给这次工具调用生成一句自然语言点评,但**如果 `method_return_value` 本身是 `None`,会直接跳过 LLM 走纯字符串模板的 `fallback_agent_trace_feedback()`**（"{origin} succeeded."这种）；`generate_feedback_with_llm=True` 是默认值,**调用方可以显式传 `False` 彻底关掉这次的 LLM 评语**，直接走确定性模板——这是一个性能/成本开关,留给调用方自己决定"这次工单要不要花一次 LLM 调用去写评语"。

**第 2 步：真正落盘——`append_agent_trace_step()`，四步流水线和 QA 记录完全同款** [775-819]

```python
async with self.sessionmaker() as session, session.begin():
    await self._lock_session_writes(session, cache_trace_entries, user_id, session_id)      # ①抢锁
    await self._purge_session_expired(session, cache_trace_entries, user_id, session_id)     # ②清过期
    await session.execute(insert(cache_trace_entries).values(user_id=..., session_id=..., payload=trace_entry, expires_at=self._session_expiry()))  # ③插入
    await self._refresh_session_ttl(session, cache_trace_entries, user_id, session_id)        # ④续期
...
await self._maybe_purge_expired()   # ⑤顺手检查是否该做一次全局清扫
```

**这四步和我们很早之前深挖的 `create_qa_entry()` 一模一样的骨架**——同一套"抢锁+清过期+插入+续期"的事务模板,只是换了张表（`cache_trace_entries`）。**唯一的结构性区别**：`cache_trace_entries` 这张表**没有唯一约束**（我们前面审表结构时确认过——`cache_qa_entries` 有 `UniqueConstraint("user_id","session_id","qa_id")`，而 `cache_trace_entries` 没有任何 unique 约束），**每次 `append` 永远是一条全新的 `INSERT`，不存在"同一个 `trace_id` 再写一次就变成 UPDATE"这种情况**——这是真正意义上的"纯追加写"。

**第 3 步：记一笔活跃心跳,且带上"这次是不是出错了"的标记** [252-254]

```python
await record_session_activity(user_id, session_id, dataset_id=self.dataset_id, errored=status == "error")
```

和 QA 写入时调用的 `record_session_activity` 相比,**这里多传了一个 `errored` 参数**——如果这次工具调用的 `status` 是 `"error"`,会在会话的生命周期心跳记录里顺带标记"这个会话出过错"。

**第 4 步：顺手触发"上下文提炼"检查（我们很早之前深挖过的那个环节）** [255-262]

```python
await self._maybe_extract_agent_context(user_id=..., session_id=..., trace_id=trace_id, origin_function=..., status=..., error_message=...)
```

这一步只在 `is_auto_feedback_enabled()` 为真时才真正干活,负责把这条刚写入的轨迹**顺手**喂给 `extract_live_agent_context`/`extract_pending_agent_context`，为后续的 `_distill_sessions` 蒸馏做准备材料。

---

## 二、什么情况下需要翻这本日志——四种场景,各自服务不同的消费者

### 场景 1：调用方主动查询 —— `recall(scope=["trace"])`

就是我们刚深挖完的 `_run_trace()`——**人（或某个监控脚本）明确想知道"这个会话里 Agent 到底做了哪些操作"**,用关键词匹配去翻这本工单日志,典型场景比如"帮我查一下这个会话有没有调用过数据库连接相关的工具"。

### 场景 2：永久归档 —— `improve()` 的 `_persist_session_traces` 阶段

我们很早之前深挖 `improve()` 时见过（[improve.py:205-211]）：

```python
await _persist_session_traces(dataset=write_dataset_ref, session_ids=session_ids, user=user, run_in_background=run_in_background)
```

注释原话："没有这一步,Agent 的工具调用活动永远不会进永久记忆,只有纯问答会进"——**这是日志从"临时缓存"升级成"永久图谱记录"的唯一通道**，对应图谱里的 `agent_trace_feedbacks` 这个 `node_set`。

### 场景 3：喂给"上下文提炼"，为蒸馏做准备——`_maybe_extract_agent_context`

就是上面第 1 步的第 4 步——**每条新工单一写入,如果 `AUTO_FEEDBACK` 开着,立刻被拿去尝试提炼成"这个会话应该记住的指导性结论"的候选素材**，这是蒸馏阶段（`_distill_sessions`）的间接上游。

### 场景 4：开发者/运维的人工排障（隐含场景,未必走 `recall()`）

`get_agent_trace_session`/`get_agent_trace_feedback`/`get_agent_trace_count` 这几个底层读接口本身是通用的——**一个开发者在排查"为什么这个 Agent 这次表现不对"时,最直接的做法就是直接翻这张表看这个会话到底调用了哪些工具、参数是什么、返回了什么**——这是比 `recall()` 更底层、更直接的"看原始日志"场景，不需要经过关键词匹配这层包装。

---

## 三、怎么管理和维护——核心特点是"只追加、不修改、整体删除"

### 通俗比喻

这本工单日志的管理哲学很像"病历本"——**医生只能往后面续写新的一页,不能回头涂改已经写好的那一页**。要销毁的话,**不能单独撕掉某一页**,只能**把整本病历本一次性作废**（对应"删整个会话"），或者医院大扫除时**把所有病历本一起清空**（对应"全局 prune"）。

### 专业解析

**没有单条记录的"改"或"删"方法**——对比 `SqlCacheAdapter` 的方法清单，`cache_qa_entries` 有 `update_qa_entry()`/`delete_feedback()`/`delete_qa_entry()`这些针对单条记录的操作；而 `cache_trace_entries` **只有 `append_agent_trace_step()`（写）和 `get_agent_trace_session()`/`get_agent_trace_feedback()`/`get_agent_trace_count()`（读）**，**没有任何针对单条轨迹记录的 update/delete 方法**——这从接口设计层面就确认了"工单写完就定死,不能再改"这条规则。

**唯一的"删除"方式是整会话清空,且和另外两张表绑在一起、有固定加锁顺序防死锁** [744-765]

```python
async def delete_session(self, user_id, session_id):
    for table in (cache_qa_entries, cache_trace_entries, cache_session_context):
        await self._lock_session_writes(session, table, user_id, session_id)
    for table in (cache_qa_entries, cache_trace_entries, cache_session_context):
        await self._purge_session_expired(session, table, user_id, session_id)
        result = await session.execute(delete(table).where(self._session_filter(table, user_id, session_id)))
        deleted_rows += result.rowcount
```

注释专门点出了这个**固定加锁顺序**的用意（[753-755]）："Fixed acquisition order (matching the tuple below) so this multi-table writer can never cycle with single-table writers"——**删除一个会话要同时锁住三张表,如果不固定加锁顺序,这个"多表写者"和别的"单表写者"（比如正在往 `cache_trace_entries` 单独写一条新记录的 `append_agent_trace_step`）可能互相以相反顺序抢锁造成死锁**——这是我们之前审 `_lock_session_writes()` 时理解的那套"防止相反顺序加锁死锁"的设计原则,在跨表场景下的延伸应用。

**日常保养——TTL 到期自动清理,没有专门的"日志轮转"机制**：和 QA 表共用同一套 `session_ttl_seconds`（默认 7 天）+ 写入时惰性清理（`_purge_session_expired`）+ 全局节流扫描（`_maybe_purge_expired`，每次 `append` 后都会检查一次是否到了该扫描的时间间隔）。**没有看到任何"按大小滚动归档""超过多少条自动截断"之类的日志轮转策略**——维护手段纯粹依赖时间维度的 TTL,不依赖数量维度。

**全局清空**：`prune()` 会把 `cache_trace_entries` 和其余四张表一起清空——这是最粗暴的"整本烧掉"场景,通常只在做完整系统重置/测试环境清理时使用。

---

## 小结

|维度|具体机制|
|---|---|
|写入|先算评语（LLM 或模板二选一）→ 抢锁→清过期→插入→续期 四步事务 → 记心跳（带 errored 标记）→ 触发上下文提炼|
|翻阅场景|① `recall(scope=["trace"])` 主动查询 ② `improve()` 永久归档进图谱 ③ 自动提炼上下文素材 ④ 人工排障直接读底层接口|
|修改|**不支持**——接口层面没有针对单条记录的 update/delete|
|删除|只能整会话删（`delete_session`，和 QA/会话上下文表联动,固定加锁顺序防死锁）或全局 `prune()`|
|过期机制|和 QA 表共用同一套 TTL（默认 7 天）+ 惰性清理 + 节流全局扫描,无按量轮转|

需要我继续深挖哪一块？比如 `get_agent_trace_feedback()` 具体怎么从轨迹记录里单独抽出"评语"这一个维度的数据（而不是整条记录），或者去确认 `_maybe_purge_expired()` 的节流窗口（`purge_interval_seconds` 默认 900 秒）是全局共享的,还是每张表各自独立计时？