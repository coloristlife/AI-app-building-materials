# 深度解析：`get_memory_fragment()`——"要不要把整张图搬进内存"的决策枢纽

> 这是上一轮我们对比"全量加载模式 vs 流式模式"时提到的那个"全量加载"路径的真正入口。引用行号为 [brute_force_triplet_search.py:50-117]、[CogneeGraph.py:232-337]。

---

## 通俗比喻：一个"仓库调度员"，根据"你要找的是什么"决定搬多大的货架

把这个函数想象成仓库的**调度主管**。有人来问"帮我把和这几件货相关的东西都搬出来"，调度主管**不会无脑把整个仓库搬空**，他会先判断你到底是哪种需求：

- **"我知道具体要哪几件货（种子ID），帮我把它们周边 N 层货架上的关联货品也一起搬出来"**——调度主管会派人去**专门围着这几件货做局部搜索**（邻域投影),不会碰仓库其他角落。
- **"我没有具体目标,帮我把整个仓库（或者按类型/名字筛选过的一部分）搬出来"**——调度主管会组织**整仓搬运**（全量/ID过滤投影）。
- **"我说'只搬邻居',但没告诉你邻居是谁"**——调度主管直接**拒绝接单**，因为"邻域"这个概念离不开"围绕谁"这个前提，没有种子就没法定义邻域。

搬运过程中万一**这批货其实根本不存在**（比如找了个压根没有的仓位），调度主管也不会直接瘫痪整个仓库运作——他**耸耸肩,给你一个空货架,让后续流程照常进行**。

---

## 专业解析：逐步拆解 [brute_force_triplet_search.py:50-117]

### 第 1 步：决定"要搬哪些属性"——默认清单 + 条件性追加 [64-74]

```python
async def get_memory_fragment(
    properties_to_project=None, node_type=None, node_name=None, node_name_filter_operator="OR",
    relevant_ids_to_filter=None, memory_fragment_filter=None,
    triplet_distance_penalty=6.5, feedback_influence=get_base_config().default_feedback_influence,
    graph_engine=None, neighborhood_depth=None, neighborhood_seed_top_k=10,
) -> CogneeGraph:
    if properties_to_project is None:
        properties_to_project = ["id", "description", "name", "type", "text", "importance_weight"]

    node_properties_to_project = list(properties_to_project)
    edge_properties_to_project = ["relationship_name", "edge_text", "edge_object_id"]

    if feedback_influence > 0.0:
        if "feedback_weight" not in node_properties_to_project:
            node_properties_to_project.append("feedback_weight")
        if "feedback_weight" not in edge_properties_to_project:
            edge_properties_to_project.append("feedback_weight")
```

**默认要投影的节点属性是六个固定字段**——这正好对应我们前面审过的 `DataPoint`/`DocumentChunk`/`Entity` 等类共有的那套字段。**关键细节：`feedback_weight` 不是一直都投影的**——只有当 `feedback_influence > 0.0`（也就是调用方真的打算让反馈权重参与后续打分）时，才会把 `feedback_weight` 追加进节点和边各自要投影的属性列表。**这是一个按需取数的优化**——如果这次检索根本不启用反馈加权，就没必要从图数据库多拉一个字段,省一点数据搬运的开销。**边的属性清单是硬编码的,不受 `properties_to_project` 参数影响**（`relationship_name`/`edge_text`/`edge_object_id`，外加条件性的 `feedback_weight`)——节点的属性清单是调用方可定制的,边的属性清单是固定的,这是一个不对称的设计。

### 第 2 步：三条分支——决定具体怎么"搬" [78-111]

```python
memory_fragment = CogneeGraph()
try:
    if graph_engine is None:
        graph_engine = await get_graph_engine()

    if neighborhood_depth is not None and relevant_ids_to_filter:
        # 分支A：邻域模式——围绕种子节点做 k 跳扩展
        seed_ids = relevant_ids_to_filter[:neighborhood_seed_top_k]
        await memory_fragment.project_neighborhood_from_db(graph_engine, ..., seed_node_ids=seed_ids, depth=neighborhood_depth, ...)
    elif neighborhood_depth is not None and not relevant_ids_to_filter:
        # 分支B：参数矛盾——拒绝接单
        raise ValueError("neighborhood_depth requires seed node IDs from vector search (set wide_search_top_k to a positive integer)")
    else:
        # 分支C：全量/ID过滤模式
        await memory_fragment.project_graph_from_db(graph_engine, ..., node_type=node_type, node_name=node_name, node_name_filter_operator=node_name_filter_operator, relevant_ids_to_filter=relevant_ids_to_filter, memory_fragment_filter=memory_fragment_filter or [], ...)
except EntityNotFoundError:
    pass
except Exception as e:
    logger.error(f"Error during memory fragment creation: {str(e)}")
return memory_fragment
```

**分支 A——邻域模式,有一个"截断安全阀"**：`seed_ids = relevant_ids_to_filter[:neighborhood_seed_top_k]`——**即便向量检索命中了成百上千个候选节点 ID，也只取前 `neighborhood_seed_top_k`（默认 10）个作为种子**，防止"种子数量×邻域深度"这个组合在节点连接度很高的图里引发组合爆炸。这些种子被传进 `project_neighborhood_from_db()`，内部真正调用的是 **`adapter.get_neighborhood(node_ids=seed_node_ids, depth=depth, edge_types=edge_types)`** [CogneeGraph.py:311-315]——**这是一次真正下推给图数据库执行的"k 跳邻域查询"**，不是"先拉全图再在内存里自己做广度优先搜索"。

**分支 B——一条纯粹的参数校验保护,专门防"配置自相矛盾"**：如果调用方要求"邻域模式"，却没有提供任何种子 ID（意味着向量检索阶段根本没开"宽筛选"，`wide_search_top_k` 没设成正整数），**直接抛 `ValueError`，错误信息直接告诉你该怎么修**——"邻域扩展需要向量检索给出种子节点 ID（把 `wide_search_top_k` 设成正整数)"。这不是一个"降级"的分支,是一个**明确拒绝执行、报错退出**的分支——因为"没有中心点的邻域"这个请求本身在语义上就是矛盾的，没有合理的默认行为可以降级。

**分支 C——默认分支,走的是我们更早之前深挖过的 `project_graph_from_db()`**：内部再按 `node_type`+`node_name` / `memory_fragment_filter` / `relevant_ids_to_filter` 三选一分派到 `_get_nodeset_subgraph()` / `_get_filtered_graph()` / `_get_full_or_id_filtered_graph()`——**这是我们上一轮核实"跨库 JOIN 到底发生在哪里"时追踪过的那条真正查询图数据库的路径**。

### 第 3 步：失败处理——**两种异常,两种截然不同的沉默方式**

```python
except EntityNotFoundError:
    pass
except Exception as e:
    logger.error(f"Error during memory fragment creation: {str(e)}")
```

**`EntityNotFoundError` 被完全静默吞掉,连日志都不打**——这对应"邻域投影时,查出来的邻域是空的"这种场景（`project_neighborhood_from_db` 内部如果 `not nodes_data` 会主动抛这个异常）,语义上等同于"没找到相关内容",是一种**预期内的正常空结果**，不值得当作错误记录。**其他任何异常会被打一条 `error` 级日志,但同样不会往外抛**——函数**无论如何都会返回一个 `CogneeGraph` 对象**（可能是空的,如果投影彻底失败），**调用方不需要包一层 try/except 去防御这个函数的调用，它自己内部已经把所有已知和未知的失败都兜住了**。这是我们这次对话反复见到的同一种设计哲学——**检索相关的辅助步骤,宁可返回"没查到"的空结果,也不要让异常往上传播打断整条回答生成链路**。

---

## 小结：这个函数本质上是"查询策略选择器 + 失败兜底"，真正的数据库查询发生在它调用的两个子方法里

|分支|触发条件|真正执行的底层调用|用途|
|---|---|---|---|
|A：邻域投影|`neighborhood_depth` 有值 且 有种子 ID|`project_neighborhood_from_db` → `adapter.get_neighborhood()`|围绕向量检索命中的种子节点做 k 跳扩展,规模可控|
|B：参数矛盾|`neighborhood_depth` 有值 但**没有**种子 ID|直接 `raise ValueError`，不查数据库|防御性校验,拒绝一个语义上无意义的请求|
|C：全量/过滤投影|默认分支（没开邻域模式）|`project_graph_from_db` → `_get_nodeset_subgraph`/`_get_filtered_graph`/`_get_full_or_id_filtered_graph`|按类型/名字/ID 过滤，或投影全图|

需要我继续深挖哪一块？比如 `_get_full_or_id_filtered_graph()` 具体怎么把一批 ID 转换成对图数据库的一次查询语句（是 `WHERE id IN (...)` 还是别的形式），或者去对比一下"分支 A 邻域模式"和"分支 C 全量模式"在同一个检索请求里分别会被用在什么场景（比如 `wide_search_top_k` 到底是哪个参数决定走哪条分支的）？