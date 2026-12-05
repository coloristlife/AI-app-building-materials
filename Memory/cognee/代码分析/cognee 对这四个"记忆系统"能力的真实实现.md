# 深度解析：cognee 对这四个"记忆系统"能力的真实实现——逐项映射,并指出哪些地方和你描述的通用模式不一样

> 这四个问题问的是一套"理想记忆系统"的标准能力清单（提取→更新→遗忘→注入）。我把每一项都去代码里找了真实对应的实现——**有些实现方式和你描述的（比如 mem0 风格的 ADD/UPDATE/DELETE）很接近，有些则明显更保守、更简化**。下面逐项拆开讲，有依据就引用代码，没有的就明确说"没有"。

---

## 一、写入与抽取 (Extraction & Write)——cognee 确实有一套"小型 LLM 管道提炼原子事实"，但它不是处理"整段对话"，而是处理"已经沉淀下来的会话指导"

### 通俗比喻

cognee 不是"一股脑把聊天记录扔给 LLM 让它总结"，而是设计了一个**两道质检关卡的小作坊**：

1. **第一道关（每轮对话实时跑）**——一个"速记员"（`analyze_turn_for_session_context`）**每轮对话后立刻瞄一眼**，看看有没有值得记下来的"经验教训"候选条目（不是整段话,是一句话的浓缩）。
2. **第二道关（攒了一批之后批量跑）**——一个"主编+审稿人"组合（蒸馏阶段的 curator + writer),把速记员攒的素材**重新提炼、去重、和已有记忆比对**，只有真正站得住的才会最终落进永久记忆。

### 专业解析——两条真实的抽取管线

**管线 A：逐轮的"候选条目"提取**（我们这次对话深挖过的 `analyze_turn_for_session_context()`）：每轮对话结束,LLM 被要求（在同一次调用里顺带）输出 `candidate_context_updates`——每条候选是 `{section, content, confidence}`,`section` 被限定成 `goals`/`rules`/`preferences`/`lessons_learned` 四类之一,`content` 被要求"**只放可复用的会话指导,不是完整用户消息,也不是一次性请求**"——**这正是"原子化事实"的体现**：不是"用户说了一大段话"，而是"从这段话里提炼出一句可复用的结论"。

**管线 B：批量蒸馏成"课程"** [session_distillation/distill.py]——我们更早几轮深挖过的 `curate_batch()`（策展人 LLM，把 QA+候选条目按时间顺序分批,提炼出"建议的课程陈述"）→ `write_or_reject()`（写手 LLM,结合"已有相似课程""实体词汇表",决定这条提案**接受还是拒绝**）。**这是比管线 A 更正式的一轮,专门为了避免"同一条经验被反复、零散地记录很多遍"**。

**和你描述的例子直接对应**：你举的例子"用户上周说喜欢 Python，今天说想用 FastAPI"→`[Language: Python]`/`[Framework Preference: FastAPI]`——这正好对应 `section="preferences"` 这个候选分类。cognee **确实不是把整段对话塞进去,而是先经过这一轮"提炼成一句话结论"的 LLM 处理**，这点和你描述的模式吻合。

---

## 二、演进与更新 (Update & Consolidation)——**这是和你描述差异最大的一项**：cognee 目前**只有 ADD 和"链接到已有重复项"，没有真正的 UPDATE 或自动 DELETE**

### 通俗比喻

你描述的理想模型是"仓库管理员看到新货,判断该'新增货架'还是'替换旧货'还是'扔掉过期货'"。**cognee 实际的管理员更保守**——他**只会做两件事**：如果新来的这句话和仓库里**已经有的一句话一字不差（归一化后完全相同）**，他就在旧货的标签上**多贴一张"又有人提到过"的小票**（证据来源追加）；如果不完全一样,**他直接在旁边摆一个新货架,从不动旧货架上的东西，也从不主动扔东西**。

### 专业解析——真实代码里的"演进逻辑"，文档字符串自己说明了边界

[session_context_builder.py:507-525]：

```python
async def apply_candidate_updates(...):
    """...either link to an exact duplicate (append source_id to its source list)
    or create a new entry. ... No LLM, no fuzzy matching, no auto-delete."""
```

`_apply_single_candidate()` 的真实逐条判断链路 [402-462]：**校验 section 合法 → 内容非空且不超长 → `confidence >= 0.75` 门槛 → 归一化内容 → 在"同一个 (profile, section) 范围内找完全相同归一化内容的旧条目"**。

- **找到了**——只是在这条旧条目的"证据来源列表"（`source_feedback_ids`/`source_trace_ids`）里**追加一个新来源**，内容本身**不改**。这算是一种"NOOP，但记一笔"。
- **没找到**——创建一条全新条目。这是"ADD"。

**明确没有的东西**（注释原话"no fuzzy matching, no auto-delete"）：

- **没有 UPDATE**——如果用户换了工作、偏好变了（你举的那个例子），新的说法在归一化后和旧的不完全一样,系统**不会去修改或替换旧的那条记录,只会在旁边再加一条新记录**。旧偏好和新偏好**会同时并存在同一个 `preferences` 分区里**。
- **没有自动 DELETE**——系统从不会因为"这条记忆过时了"就主动删掉它。

**那矛盾/过时信息怎么办？** 靠的是**另一套完全独立的机制**——我们更早讲过的 `detect_contradictions()`（contradiction detection）：发现两条事实互相矛盾时，**只添加一条 `contradicts` 边把两者关联起来并标注原因,从不删除或覆盖任何一条**。所以**整体上 cognee 的"演进"策略是"只增不改不删,矛盾靠额外的标注边来提示,而不是靠覆盖旧记录"**——这是一个**刻意更保守**的设计（宁可让旧偏好和新偏好都留着、外加一条"这两者冲突"的提示,也不冒风险"猜哪个是对的然后删掉另一个"）。

---

## 三、遗忘与衰减 (Forgetting & Decay)——cognee **没有一个统一的"时间衰减公式"**，而是用"TTL 硬过期 + 排序时的 recency 加分 + 反馈计数"三套**不互相打通**的机制拼起来

### 通俗比喻

你描述的理想模型是"一套统一的温度计，不常用的记忆自动变冷、最后被扔掉"。**cognee 实际上是三个互不知道对方存在的小机制**：

1. **保质期标签**（TTL）——到期直接整批扔掉,和"重不重要"完全无关,纯粹看时间。
2. **排队插队证**（recency 加分）——每次要决定"这次该把哪几条指导展示给用户"时,**越新的排得稍微靠前一点**，但这只影响"这次排不排得上队",从不会导致旧的被删除。
3. **口碑计数器**（`helpful_count`/`harmful_count`）——每条指导被验证"有用"还是"有害"都会被计数,**口碑差的在排序时会被压低,但也不会被自动删除**。

### 专业解析

**1. TTL——唯一真正"会删除数据"的衰减机制**：我们前面深挖过的 `session_ttl_seconds`（默认 7 天）,配合惰性清理+全局节流扫描,**这是硬性的、和内容价值无关的过期删除**——到期就没了,不管这条记忆有多"重要"。

**2. 排序时的 recency 加分——不是删除,是"这次排队靠后一点"** [session_context_builder.py:91-146]：

```python
class DeterministicRanker:
    """... net helpfulness (helpful_count - harmful_count), recency (newer sorts slightly higher) ..."""
    W_NET_HELP = 2.0
    W_RECENCY = 0.5
    def score(self, entry, query):
        net_help = max(-3, min(3, entry.helpful_count - entry.harmful_count))
        return (self.W_SECTION * section_priority + self.W_CONFIDENCE * confidence
                + self.W_OVERLAP * relevance + self.W_NET_HELP * net_help
                + self.W_PRIORITY * entry.priority + self.W_RECENCY * self._recency(entry))
```

**这是真正意义上最接近你说的"重要性评分"的代码**——六个因素加权求和：**分区优先级**（`rules` 权重最高,`preferences`/`lessons_learned` 最低)、**置信度**、**和当前查询的关键词重叠度**、**净口碑**（`helpful_count - harmful_count`，封顶 ±3）、**显式优先级**、**新鲜度**（`last_served_at`/`created_at` 转成一个很小的浮点数做"同分时微调"）。**但这只决定"这次该展示谁"，低分的条目依然原样留在存储里,不会被这个排序逻辑删除或降级存储**。

**3. 频率权重——真正意义上"访问越频繁、权重越高"的机制,但作用在图谱节点上,不是会话指导** [apply_frequency_weights.py:17]：

```python
FREQUENCY_WEIGHT_INCREMENT = 1.0
```

每次一个图节点/边被某次会话问答**实际用到过**（记录在 `used_graph_element_ids` 里），这个任务会给对应节点的"频率权重"**累加 1.0**——这是一个**纯粹递增、从不衰减**的计数器（本次没有找到任何"随时间自动衰减这个计数"的反向逻辑）。

**所以准确的结论是**：**cognee 有"过期删除"（TTL）、有"排序时考虑新鲜度和口碑"（recency+net_help）、有"访问频率计数"（frequency_weight），但这三者是三套独立机制,不存在你描述的那种"统一的时间衰减因子,把低价值记忆自动降权并清理"的单一算法**。真正会被物理删除的,只有"过期的会话缓存记录"——进了永久图谱、带着反馈权重/频率权重的内容,目前没有找到自动清理机制。

---

## 四、注入与呈现 (Injection)——这一项**和你描述的模式高度吻合**,cognee 确实做了"分区块展示"

### 通俗比喻

确实是"分栏简报"——我们前面深挖 `HybridRetriever.get_context_from_objects` 时见过的那套输出格式,正好就是你说的"[User Profile]、[Recent Task Context]"这种设计思路的具体落地。

### 专业解析——两套真实的"分区块"机制

**检索结果分区块**（[hybrid/context.py:8-27]，我们深挖过的）：

```python
sections = []
if global_context: sections.append(global_context)
if passages: sections.append(format_passages(...))      # "## Relevant passages"
if entities: sections.append(format_entities(...))        # "## Relevant entities"
if facts: sections.append(format_facts(...))              # "## Related facts"
return "\n\n".join(sections)
```

**每个维度（原文片段/实体档案/关系事实）各自有 Markdown 二级标题,没内容的维度直接跳过,不留空白段落**——这正是"避免注意力污染"的具体实践：不是把所有碎片一股脑堆成一段话,而是**分门别类、清晰打上标签**，让 LLM 能明确区分"这段是原文证据"还是"这段是提炼出的事实"。

**会话指导+历史分区块**（[session_turn.py, compose_session_prompt]，我们前面深挖过的）：

```python
prompt = conversation_history
if active_context_block:
    prompt = active_context_block + "\n\n" + prompt
```

**`active_context_block`（持久指导/偏好块）和 `conversation_history`（对话历史）是两个独立构建、再拼接的区块**，而这个拼好的整体又被塞进 system_prompt（通过 `conversation_history + "\nTASK:" + system_prompt` 这个前缀拼接）——**和你说的"[User Profile]/[Recent Task Context]"这种设计思路一致，只是 cognee 的具体分区命名方式是 goals/rules/preferences/lessons_learned 这四类,不是你举例的那两个名字**。

---

## 总结对照表

|你描述的能力|cognee 的真实实现|吻合程度|
|---|---|---|
|① 小型 LLM 管道提炼原子事实|`analyze_turn_for_session_context`（逐轮候选）+ `curate_batch`/`write_or_reject`（批量蒸馏成课程）|✅ 基本吻合，分类标签是 goals/rules/preferences/lessons_learned|
|② ADD/UPDATE/DELETE/NOOP|**只有 ADD（新建）和"精确重复→追加证据来源"（类 NOOP）**，矛盾靠独立的 `contradicts` 边标注，**没有 UPDATE,没有自动 DELETE**|⚠️ 明显更保守,缺两个操作类型|
|③ 时间衰减+访问频率+重要性评分|TTL 硬过期（和内容无关）+ 排序时的 recency/口碑加权（`DeterministicRanker`）+ 频率计数器（只增不减）|⚠️ 三套独立机制拼起来,没有统一衰减公式|
|④ 分区块注入 System Prompt|`format_hybrid_context`（## 标题分段）+ `compose_session_prompt`（指导块+历史分别拼接）|✅ 高度吻合|

需要我继续深挖哪一块？比如去确认"没有自动 DELETE"这个结论是否在别的模块（比如 `improve()`的其他阶段）里有补充机制,或者具体看一下 `net_help` 的 `helpful_count`/`harmful_count` 具体在哪个环节被递增（是不是也和 `served_context_ratings` 这个我们之前审过的字段相关)？