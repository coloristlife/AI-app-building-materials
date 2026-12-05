

在 Open WebUI 的记忆系统中，底层到底是如何运作的？这是这套系统里“分层协作”最典型的例子。今天，我们将把这部分逻辑彻底拆解，讲清楚关系型数据库（SQL）与向量数据库之间是如何配合的。

## 核心分工：SQL 是“权威原文”，向量库是“完整副本”

很多系统的常见做法是：向量库里只存一个 `id` + 向量，搜索命中拿到 `id` 后，再回过头去 SQL 表里捞出完整的文本内容。**但这套代码绝不是这么设计的！**

在 Open WebUI 中，向量库里存的是**一份完整的、独立的拷贝**，不仅包含了文本内容，还包含了部分的元数据（Metadata）：

```python
await ASYNC_VECTOR_DB_CLIENT.upsert(
    collection_name=collection_name,
    items=[
        {
            'id': memory.id,
            'text': memory_vector_text(memory.content, memory.path),   # 完整文本,不是只存id
            'vector': vectors[idx],
            'metadata': _memory_metadata(memory),                       # created_at/updated_at/type/path
        }
        for idx, memory in enumerate(memories)
    ],
)
```
`[Ref: backend/open_webui/routers/memories.py:156-167]`

其中，`_memory_metadata` 专门拷贝了 `created_at`、`updated_at`、`type` 和 `path` 这四个重要字段：

```python
def _memory_metadata(memory: MemoryModel) -> dict:
    return {'created_at': memory.created_at, 'updated_at': memory.updated_at, 'type': memory.type, 'path': memory.path}
```
`[Ref: backend/open_webui/routers/memories.py:119-125]`

这种设计带来的直接结果是：**当语义搜索命中之后，系统完全不需要再回 SQL 表查一次补全数据**。直接从向量库返回的 `documents` 和 `metadatas` 里，就能拿到完整可用的内容。
系统中的 `query_memory` 接口就是这么运作的，拿到结果直接原样返回，没有任何“再查一次 SQL 补全”的额外步骤。`[Ref: backend/open_webui/routers/memories.py:349-353]`

## 写入逻辑：两边“绑定更新”，但刻意避开同一事务

以新增记忆（`add_memory`）为例，系统的标准写入流程分为三步：

1. 先写 SQL，拿到带有主键 `id` 的记忆行：`memory = await Memories.insert_new_memory(...)`。
2. 再拿这条记忆的内容，去调用外部的 `EMBEDDING_FUNCTION` 接口生成向量（这一步通常需要等 1-5 秒，属于较慢的外部 API 调用）。
3. 最后把生成的向量连同文本、元数据一起，`upsert` 进 `user-memory-{user_id}` 这个用户专属集合里。

`[Ref: backend/open_webui/routers/memories.py:183-231]`

**这里有一个极度关键的细节：这两步并没有放在同一个数据库事务里！** 
SQL 写入使用的是短生命周期的 session（`insert_new_memory` 内部自己负责开关 session），而向量写入是之后单独发起的 HTTP/RPC 调用。

代码中专门写了注释解释为什么故意这么拆分：如果把 SQL 连接一直攥在手里，直到耗时几秒的 embedding 调用完成才释放，在并发场景下极其容易把数据库连接池占满，导致整个系统卡死。`[Ref: backend/open_webui/routers/memories.py:189-194]`

当然，妥协带来的代价是**理论上存在“SQL 写成功但向量写失败”的窗口期**。比如向量库那次调用超时或宕机，这时候 SQL 里已经存了这条记忆，但向量库里却没有。在这种情况下，依靠向量库的语义搜索（如 `query_memory` 或发消息前的三路查找）会漏掉这条记忆；但依靠纯 SQL 的结构化搜索（如 `search_memories`、`list_memory_paths` 按路径或关键词查）则不受影响。
代码层面并没有做“两边写失败自动回滚另一边”的复杂补偿机制，唯一的兜底手段是手动或自动触发的全量 `reindex`（重建索引）。

## 删除与更新：SQL 动了，向量库跟着动

删除和更新的逻辑与写入同理：当 SQL 里的记录被删改时，向量库会紧随其后执行对应操作。

```python
result = await Memories.delete_memory_by_id_and_user_id(memory_id, user.id, db=db)
if result:
    await ASYNC_VECTOR_DB_CLIENT.delete(collection_name=f'user-memory-{user.id}', ids=[memory_id])
```
`[Ref: backend/open_webui/routers/memories.py:618-621]`

对于批量操作（`apply_memory_operations` 路径），模式也是一样的。系统会把“哪些要重新生成 embedding、哪些要直接删”攒成一批，等处理完 SQL 的变更之后，统一调用一次向量库：
*   状态为 `created` 或 `updated` 的，重新生成向量并 `upsert`。
*   状态为 `deleted` 的，直接批量调用 `delete`。
`[Ref: backend/open_webui/routers/memories.py:262-289]`

## 兜底机制：遇到“两边对不上”时，直接整集合重建

如果系统检测到[[ 维度不匹配自动重建向量库,具体怎么做的? | 向量维度不匹配]]（最典型的情况是管理员在后台更换了 embedding 模型，导致新旧向量维度不一致，触发 upsert 报错），系统绝不会尝试去逐条修复。

它的做法极其果断：**把该用户的整个向量集合全部删掉重建！** 而重建时唯一依赖的数据源，就是 **SQL 表**。这再次印证了向量库始终是从 SQL 反向生成的派生数据。

```python
async def reindex_memory_vectors_for_user(request, user_id, memories=None, user=None):
    await ASYNC_VECTOR_DB_CLIENT.delete_collection(collection_name)   # 先整个删掉旧集合
    memories = memories if memories is not None else await Memories.get_memories_by_user_id(user_id)  # 从SQL重新拉全量
    vectors = await asyncio.gather(*[request.app.state.EMBEDDING_FUNCTION(...) for memory in memories])
    await ASYNC_VECTOR_DB_CLIENT.upsert(collection_name=collection_name, items=[...])
```
`[Ref: backend/open_webui/routers/memories.py:128-168]`

这个霸气的重建函数，会在以下三个地方被调用：
1. `upsert_memory_vectors_or_reindex`：代码检测到维度报错时自动触发。`[Ref: backend/open_webui/routers/memories.py:171-180]`
2. `/memories/reset` 接口：用户在前端手动点击“重置向量”时触发。`[Ref: backend/open_webui/routers/memories.py:482-507]`
3. `/memories/reindex` 接口：管理员在后台对**全站所有用户**进行批量重建时触发。`[Ref: backend/open_webui/routers/memories.py:448-479]`

这明确传递了一个架构思想：**SQL 是唯一权威的真相数据源。向量库任何时候都可以被“清空重建”且不会丢失任何核心信息，因为向量库本质上只是一份可丢弃、可重新生成的语义索引。**

## 智能分流：查询时该查谁？互不干扰

在查询时，系统会根据业务是需要“模糊语义匹配”还是“结构化精确匹配”，智能分流到不同的数据库。

| 接口 / 触发场景 | 查询目标数据库 | 设计原因 |
| :--- | :--- | :--- |
| **`search_memories`**<br>（按关键词/ID/类型精确过滤） | 只查 **SQL**<br>（并在内存中用 `search_memory_rows` 做路径排序） | 结构化过滤（如路径包含关系、类型筛选）本身就是 SQL 和内存逻辑擅长的事，根本不需要语义理解。 |
| **`list_memory_paths` / `read_memory_path`**<br>（按目录浏览） | 只查 **SQL** | 这纯粹是“文件夹树”式的分组统计操作，和语句含义（语义）毫无关系。 |
| **`query_memory`**<br>（语义搜索） | 只查 **向量库**<br>（调用 `ASYNC_VECTOR_DB_CLIENT.search`） | 需要根据“意思相近”而非“字面匹配”来找结果，这正是向量库存在的意义。 |
| **`add_memory_context`**<br>（发消息前的三路查找注入） | **两边都查，混合使用** | `user` 类型全量和路径邻居这两路，直接查 SQL (`get_memories_by_user_id`)；而语义召回那一路则调用 `query_memory` 查向量库。最后三路结果汇总按 ID 去重后合并。`[Ref: backend/open_webui/utils/memory.py:309-360]` |

**一个极其精妙的代码细节：**
在 `query_memory`（纯向量库查询）接口本身，有一个非常聪明的设计。在真正调用向量搜索前，它会先悄悄查一次 SQL：`memories = await Memories.get_memories_by_user_id(user.id)`。
但这次查出来的结果**根本没有被用来做任何搜索比对**！它存在的唯一目的，是用来做“存在性检查”——判断这个用户是不是压根就没存过任何记忆。如果没有，系统就直接抛出 404 返回，以此**省下了一次昂贵的外部 embedding API 开销和向量库搜索白跑一趟的资源浪费**。这是两个库在代码层面精妙配合的一个缩影。`[Ref: backend/open_webui/routers/memories.py:343-347]`

## 一句话总结

**SQL 负责守护“真相”和处理“结构化访问”（路径浏览、精确过滤、权限归属判断）；向量库则专攻“语义相似度检索”，并且向量库内部存储的是一份包含全文的派生副本，绝非单纯的索引指针。**
写入和删除时两者尽量同步，可一旦发现不一致（例如向量维度发生变化），系统会毫不犹豫地以 SQL 作为唯一可信源，将向量库整个摧毁并重新构建。