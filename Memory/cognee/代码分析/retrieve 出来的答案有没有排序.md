## 二、retrieve 出来的答案有没有排序——**有,但不是"一套统一的排序算法"，是分散在不同层次、各自用不同方式排序**

这是我们这次对话深挖过多轮的话题,这里给出一个完整的分层总结：

### 层次 1——跨数据源之间（session/graph/tools/code）：**没有统一排序,纯拼接**

`recall()` 主循环 `merged.extend(part)`，最后 `return merged`——**不同来源的结果之间不会互相比较打分重排**，顺序只取决于 `sources` 列表本身的顺序。

### 层次 2——图谱检索内部（`GraphCompletionRetriever`）：**有，而且是一套明确的四因子数值公式**

```
最终得分(越小越好) = Σ(起点节点, 终点节点, 边) 各自的距离
每个元素的距离 = (2 - importance_weight) × 向量余弦距离，
                 再和 feedback_weight 做流式混合，
                 再乘以 personal_weight 做个性化缩放
```

用 `heapq.nsmallest(k, edges, key=score)` 取距离最小的 k 条——**这是唯一一处把"语义相似度""图上节点的重要性""历史反馈好评度""用户个性化偏好"四种完全不同来源的信号,真正融合进同一个可比较数值的地方**。

### 层次 3——`HybridRetriever` 内部：**每个维度各自排序,但维度之间不互相比较**

chunks（靠 importance/truth/personal 权重排序)、entities（向量 top-k + 图扩展边数限制)、facts（从实体关联的边里按配额筛选)——**三条车道各自排好自己的序**，最后渲染成三个独立的 Markdown 分栏（`## Relevant passages`/`## Relevant entities`/`## Related facts`），**不会被统一打分合并成一个排名**。

### 层次 4——会话/轨迹检索（`_search_session`/`_search_trace`）：**有,纯关键词重叠计数**

```python
hits = len(query_words & entry_words)
scored.sort(key=lambda x: x[0], reverse=True)
```

零向量、零 LLM，就是集合交集大小决定排名,这是我们前面深挖过、也批评过"没有利用已有向量索引"的那套最原始的排序方式。

### 层次 5——同一查询的"原始版"和"改写版"结果融合：`merge_ranked()`/`merge_hybrid_results()`

会话感知并发检索模式下，同一个检索器对"原始查询"和"结合对话历史改写的查询"分别产出两份结果,再按 `edge_identity` 去重、给改写版结果预留一个配额（`conversational_reserve`）合并成一份。