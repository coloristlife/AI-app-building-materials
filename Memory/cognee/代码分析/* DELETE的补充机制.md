# 核实结果：**有，但不是你以为的那种"因为过时/没用就自动删"——是两套完全不同用途的补充机制**

这次专门去搜了"还有没有别的地方会删"，找到了两个之前没覆盖到的真实机制。结论是：**物理删除确实存在，但触发原因是"上游数据被删了，下游必须连带清理"，不是"这条记忆太旧/太没用了，自动清掉"**；另外还有一个"软性排除"机制，接近你最初设想的那种"低价值记忆被边缘化"，但它只在两个特定场景下生效,不是全局通用的。

---

## 补充机制 1：`invalidate_sessions.py`——真正的自动物理删除，但触发条件是"上游 `forget()` 删了图谱事实"

### 通俗比喻

想象会话缓存里的每一条"经验教训"都像一份**引用了某份官方文件的会议纪要**。如果后来这份**官方文件被正式撤销**（用户调用 `forget()` 删除了某个文档/数据集),**所有引用过这份文件的会议纪要都变成了"空口无凭"**——系统不会放任这些纪要继续存在、继续被当作真话使用,而是**顺着"是谁引用了谁"这条链,把受污染的记录一路连带删除**。

### 专业解析 [invalidate_sessions.py:1-26]

```python
"""Session-memory invalidation on document/dataset deletion (COG-5947).
Deleting a document scrubs the graph and vector stores, but session memory —
cached Q&A turns, distilled session-context lessons, and their vector index —
kept quoting the deleted content, so completions asserted facts that no longer
exist (COG-5835). This module removes the contaminated session state..."""
```

**这是一个明确标注了内部 bug 编号（COG-5947 修复 COG-5835）的真实补丁**——问题场景是：**图谱里的文档被删了,但会话缓存里早就存着"引用过这份文档内容"的问答记录和蒸馏出的经验教训,这些记录不会跟着自动消失,导致 AI 继续拿着已经不存在的"事实"去回答问题**。

**两种触发场景**：

- **`invalidate_sessions_for_dataset()`**——整个数据集被删（`forget(dataset=...)`/`empty_dataset`）时,**把归属这个数据集的所有会话整个删掉**，这是最粗暴的那种。
- **`invalidate_sessions_for_deleted_data()`**——**单个文档**被删时,**精确地只清理真正受影响的那部分**，具体路径是一条"污染传播链"：
    1. 先找出哪些历史问答（`used_graph_element_ids`）引用过被删掉的具体节点/边。
    2. **顺着依赖链往下传播污染**：被污染的问答 → 对这些问答打过分的反馈记录 → 从这些反馈提炼出的"经验教训"条目 → 后续又引用过这些教训的更晚问答——**反复扫描直到不再发现新的污染,才停止**（`while changed: ...`）。
    3. **真正执行删除**：污染的问答用 `delete_qa()` 删，污染的反馈/教训条目用 `delete_session_context_entry()` 删。

### 关键定性：**这不是"遗忘机制"意义上的自动清理，是"数据一致性维护"**

文档字符串自己讲得很清楚——这是为了防止"**已经不存在的事实继续被当作真话使用**"，触发条件是**上游的 `forget()` 操作**（用户主动删文档/数据集），**不是**"这条记忆太久没用了"或"这条记忆评价太差了"。**如果用户从来没删过任何文档,这套机制永远不会触发**——它和你最初问的"时间衰减/低价值清理"是两个完全不同维度的问题。

**它自己也诚实地列出了已知局限**（[20-25]）："Agent 轨迹条目携带的是纯文本上下文,没有记录具体的元素 ID,所以匹配不到它们（也就清理不到）；Tapes 缓存后端是纯追加写,从来看不到任何删除动作；早于'数据集归属'功能上线之前创建的会话,只能靠命名规律去找"——**这意味着这套清理机制本身也不是百分百覆盖的,是"尽力而为"（best-effort）性质**（文档字符串原话："Both are best-effort by contract: they must never fail the delete that triggered them"）。

---

## 补充机制 2：`is_context_entry_usable()`——一个"一旦被判定有害就永久排除"的软性门槛,但**只在两个特定场景生效**

### 通俗比喻

这更像是"黑名单"而不是"删除"——一条经验教训一旦**被明确打上过一次"这是有害的"标签**，系统**不会把它从柜子里拿出来扔掉**，但会在它身上贴一张"禁止再被引用"的封条——**这张封条只对两类特定的后续工作生效**：一是"要不要把这条经验正式写进永久记忆"（蒸馏),二是"要不要用这条经验去调整用户的个性化偏好权重"——**除了这两类工作,这条记录在别的地方（比如日常对话时要不要展示给 LLM 参考）依然可能被看到,只是排名会因为"净口碑"分数较低而被压低**。

### 专业解析 [session_context_models.py:486-493]

```python
def is_context_entry_usable(entry: SessionContextEntry) -> bool:
    """Shared downstream gate: never rated harmful and confidence clears the threshold.
    Both session distillation and preference personalization consume stored guidance
    through this one check, so the two features can never drift apart on what counts
    as a usable entry."""
    return entry.harmful_count == 0 and entry.confidence >= MIN_GATE_CONFIDENCE
```

**这是一个二元硬性门槛**——**`harmful_count` 必须严格等于 0**（哪怕只被打过一次"有害"标签,也永久不再满足这个条件,**不会随时间恢复**，因为没有任何代码会把 `harmful_count` 减回去）,**加上置信度必须达到最低门槛**。

**真实调用点只有两处**（确认过,没有第三处）：

1. `cognee/modules/session_distillation/distill.py:145`——蒸馏阶段加载"可蒸馏的输入"时,**先用这个门槛过滤一遍**，被判定不可用的条目**根本不会被纳入"策展-写手"那套 LLM 蒸馏流程**，永远没有机会被正式提炼成永久记忆。
2. `cognee/modules/user_preferences/update.py:198`——更新用户个性化偏好权重时,**同样先过滤一遍**，被排除的条目不会参与"这个用户到底喜欢什么"这个权重计算。

**这个门槛没有被用在**（确认过,没有找到第三个调用点）：`DeterministicRanker.score()`（我们上一轮讲的那套排序打分逻辑）——**那里用的是更宽松的"净口碑"连续分数（`helpful_count - harmful_count`,封顶 ±3）去压低排名,不是这个二元硬性排除门槛**。也就是说：**一条被评价过"有害"的记录,在"日常对话要不要展示给用户参考"这个场景里,依然可能出现（只是排名靠后)；但在"要不要把它正式写进永久记忆""要不要用它调整个性化权重"这两个更严肃的场景里,它被彻底排除,没有讨价还价的空间**。

---

## 更新后的完整结论

|机制|触发条件|效果|和"经典遗忘机制"的关系|
|---|---|---|---|
|TTL 过期|纯时间（默认 7 天）|物理删除|最接近"时间衰减"，但是硬截断,不是渐进衰减|
|`invalidate_sessions.py`|上游 `forget()` 删除了图谱里的文档/数据集|物理删除（含级联传播）|**不是遗忘机制，是数据一致性维护**——和"记忆太旧/太没用"无关|
|`is_context_entry_usable()`|`harmful_count > 0` 或置信度不达标|**永久排除**出"蒸馏"和"个性化权重更新"这两个场景,但物理记录仍保留、仍可能在别处被展示|最接近"低价值记忆被边缘化"，但范围很窄,只管两个特定下游|
|`DeterministicRanker` 的净口碑/新鲜度加权|任何排序场景|仅影响"这次排第几"，不影响存储|纯粹的排序调权,不是遗忘|

**所以你最初的结论"没有自动 DELETE"需要修正成**："**没有'因为内容陈旧或低价值而主动清理永久记忆'这种经典意义上的遗忘机制，但存在一套由数据一致性驱动的级联删除（`invalidate_sessions.py`），外加一个把'已被证实有害'的条目从两个关键下游场景（蒸馏、个性化）里永久排除、但不物理删除的软性门槛（`is_context_entry_usable`）**"。

需要我继续深挖哪一块？比如 `session_persist_watermark`（那段"水位线"清零逻辑）具体是干什么用的,或者去确认 `invalidate_sessions_for_deleted_data()` 的"污染传播链"扫描在极端情况下（比如一个巨大的会话）有没有性能上的担忧（那个 `while changed` 循环理论上是 O(n²) 级别的重复扫描)？