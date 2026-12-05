
```
if not issubclass(graph_model, KnowledgeGraph):
	for chunk_index, chunk_graph in enumerate(chunk_graphs):
		if chunk_attachment == "all" and isinstance(chunk_graph, DataPoint):
			# The field name supplies the "contains" relationship, and the shared
			# edge-text policy fills the label - no Edge wrapper needed here.
			data_chunks[chunk_index].contains = await collect_stored_data_points(chunk_graph)
		else:
			data_chunks[chunk_index].contains = chunk_graph

```
### 一、 先看结果对比：`"direct"` vs `"all"` 到底差在哪？

假设大模型读完一段介绍 Python 的文本块（`chunk`），抽出了这样一个**“俄罗斯套娃”结构**的数据：
> **`Python`**（编程语言）
> ├── 类型：`Programming Language`
> └── 应用领域（`used_in`）：
>     ├── **`数据分析`**（类型：`Field`）
>     ├── **`Web开发`**（类型：`Field`）
>     └── **`机器学习`**（类型：`Field`）

注意，这是一个**一层套一层**的嵌套结构。现在到了要把结果挂到文本块 `chunk.contains` 上时，两种模式的区别如下：

1. **默认模式（`"direct"` 或不传）：只认“最外层的老大”**
   * 代码直接写：`chunk.contains = chunk_graph`
   * 在图谱里的样子是：`文本块` ——(`contains`)——> `Python`
   * 至于里面嵌套的 `数据分析`、`Web开发`、`机器学习`、`Field`，**文本块跟它们没有直接连线**（你得先从文本块找到 `Python`，再顺着 `Python` 往下找两步才能摸到它们）。
   * *甚至如果最外层只是一个用来装列表的“纯包装袋”（代码里叫透明容器），直接挂最外层就只挂了个袋子。*

2. **全量模式（`chunk_attachment == "all"`）：把“套娃”拆开，全部摆成一排直连**
   * 代码调用 `collect_stored_data_points(chunk_graph)`，把套娃一层层剥开，把里面**每一个真正会被存进数据库的对象**全掏出来，放进一个**一维大列表**里：
     `[Python, Programming Language, 数据分析, Field, Web开发, 机器学习]`
   * 然后赋给 `chunk.contains`！
   * 这样一来，在图谱里：`文本块` 会同时向这 **6 个节点** 各自连上一条 `contains` 线。原本“一层套一层”的树状结构，对 `chunk.contains` 来说就被**“拍平（平铺）”**成了一排并列关系。

**这样做的目的很直接**：无论以后搜到的是 `Python` 还是深层的 `数据分析`、`机器学习`，系统都能**一步直接查出它出自哪一段原文**，不需要顺着关系链反推好几层。

---

### 二、 对照你贴的源码，看懂 3 个非常巧妙的实现细节

你贴出来的源码注释里其实藏了几个很关键的设计原因，翻译成大白话就是：

#### 1. 为什么不自己写个简单递归，非要“借用” `_walk_data_point`？（对应第一段英文注释）
> *Drives the real storage walk with throwaway accumulators, so this cannot drift from what `add_data_points` writes.*

* `_walk_data_point` [[_walk_data_point]] 是 Cognee **真正往图数据库存数据时用来拆解模型的函数**。
* 它里面有一套讲究的规矩，比如：
  * 遇到**透明容器（`is_transparent`）**时——这种对象只是代码里为了凑结构临时包的一层“塑料袋”，真正存库时塑料袋本身是**不存进数据库**的，只存里面装的东西；
  * 遇到同一个 ID 的节点时，要去重，不能存两份；
  * 只顺着真正的关系字段往里走。
* 如果为了 `chunk_attachment == "all"` 另外手写一套简单的递归收集函数，万一以后存库规则改了，或者不小心把“塑料袋”也收集进来了，就会导致“文本块连着一个数据库里根本不存在的节点”。
* 所以作者干脆**假装跑一遍真实的存库走路流程 `_walk_data_point`**，传进去几个用完就扔的空字典当临时记事本（`throwaway accumulators`），专门只为了把过程中经过的节点顺手记进 `stored` 列表。这样就能 **100% 保证：数据库里真正存了哪些节点，文本块就刚好挂上哪些节点，绝对不会对不上号。**

#### 2. 为什么 `_walk_data_point` 本身明明返回了 `nodes`，却不能直接用它？（对应代码里的 `stored_originals`）
> *See `_walk_data_point` for why the walk's own `nodes` output cannot be used in their place.*

你看 `_walk_data_point` 里面这几行就能明白：
```python
SimpleDataPointModel = _simple_model_for(type(data_point), excluded)
nodes.append(SimpleDataPointModel(**properties))
...
if state.stored_originals is not None:
    state.stored_originals.append(data_point)
```
* 函数自己收集返回的 `nodes`，装的是临时现造出来的 **`SimpleDataPointModel`（瘦身版假身）**——它把模型里的嵌套关系字段全剔除了，只留普通字段（比如只留 `name="Python"`），这是专门为了配合底层图数据库建点用的。
* 但 `chunk.contains` 上需要挂载的是**原汁原味的原始 `DataPoint` 对象**（带着原本的类定义和完整信息）。
* 所以程序才专门在 `_WalkState` 里多塞了一个 `stored`（即 `state.stored_originals`），走每一步时把**原始的 `data_point` 本尊**塞进 `stored` 里，而把 `_walk_data_point` 返回的那堆 `nodes` 和 `edges` 直接丢弃不用。

#### 3. 遇到重复节点或互相引用怎么办？
* 比如 `数据分析` 和 `Web开发` 的类型都指向同一个 `Field` 节点（它们的 ID 相同），或者节点之间存在环状引用（A 引用 B，B 又引用 A）。
* 代码里用 `state.added_nodes`（记录已经处理过的节点 ID）和 `state.visited_properties`（记录已经走过的关系连线）来打勾标记。
* 只要某个节点已经在 `state.added_nodes` 里记录过了，第二次遇到就直接 `if target_id in state.added_nodes: continue` 跳过——既不会陷入死循环，也保证了最后平铺塞进 `stored` 里的节点**没有重复**。