python file

如果说你上一份发的代码（`RDFLibOntologyResolver`）[[RDFLibOntologyResolver]] 是**“OWL 词典管理员”**，那么这份代码就是下游的**“知识图谱质检与总装车间”**。

大模型（LLM）从普通文章里抽取出来的知识往往很“粗糙”（比如一会儿写成 `"VW Golf"`，一会儿写成 `"vw-golf"`，还可能抽出很多无关的杂音，而且缺乏完整的上下级分类）。

这段代码的**核心目的**，就是拿着 LLM 抽出来的“草稿图”（`extracted_graphs`），去找上一份代码的“管理员”对暗号，做完**“标准化改名 + 合并重复 + 严格安检 + 嫁接百科树”**四道工序，最后生成可以存进数据库的标准图谱数据。

---

### 全流程拆解（跟着最底部的入口函数 `construct_data_points_and_edges_with_ontology` 走一遍）

假设 LLM 读了两段话，抽出了一张草稿图，里面有 3 个粗糙节点：
* `节点1`：名字 `"VW Golf"`，类型 `"Sedan"`
* `节点2`：名字 `"vw-golf"`，类型 `"Car"`
* `节点3`：名字 `"Bob"`，类型 `"Person"`（你的汽车/科技 OWL 里压根没有人和人名）

下面看代码是怎么一步步处理它的：

---

#### 第 1 步：批量查词典 + 建备忘录（`_find_ontology_matches_for_extracted_graphs`）

程序遍历草稿图里的每一个节点，分别拿着它的**类型（`node.type`）**去查 OWL 的 `classes`，拿着它的**名字（`node.name`）**去查 OWL 的 `individuals`。

* **核心调用**：这里调用了你上一份代码里的 **`ontology_resolver.get_subgraph(...)`**（也就是用 BFS 顺藤摸瓜挖子图的方法）。
* **性能优化（缓存机制）**：代码建了一个叫 `ontology_match_lookup` 的字典当**备忘录**。只要遇到相同的 `(类别, 标准化名字)`，查过一次就存下来，下次在别的文档块里再遇到直接读缓存，不用重复跑 BFS。

---

#### 第 2 步：质检、整容与严格安检（`canonicalize_extracted_graphs`）

这是整份代码**最精妙**的部分，它在把草稿图变成正式数据库对象之前，先在原地做三件事（主要在 `_canonicalize_extracted_graph` 函数里实现）：

1. **防呆安检（`ensure_ontology_usable_in_strict_mode`）**：
   * 在开启 `strict`（严格模式）前，先检查词典管理员的 `lookup` 是不是空的。
   * **目的**：万一你把 OWL 文件路径写错了（管理员没加载到任何数据），严格模式会误以为“所有词都不合法”，从而**静默删光整张图谱**。这一步就是为了直接拦截报错（`EmptyOntologyInStrictModeError`）。
2. **统一改名 & 合并“分身”（Canonicalize & Collapse）**：
   * `"VW Golf"` 和 `"vw-golf"` 去 OWL 里对暗号后，都匹配到了标准名 `"vw_golf"`。
   * 于是代码把它们的名字统一改成规范名，并发现这俩人其实是同一个实体（`Entity.id_for` 算出同一个 ID）。
   * **合并技巧**：代码只保留第一个节点（幸存者），把第二个重复节点删掉，并记录下 `surviving_node_id_by_collapsed_node_id` 映射表。随后在遍历**连线（`edges`）**时，把原本连在被删节点上的线，**重新接回到幸存节点上**（改线不丢关系）。
3. **严格模式淘汰赛（`strict=True` 时生效）**：
   * 看看淘汰规则是什么（代码注释里写得很清楚，非常值得注意）：
     * **放行条件**：只要节点的 **名字匹配上了 OWL 个体**，**或者** **类型匹配上了 OWL 分类**，哪怕两者只中了一个，就**保留**！（*比如新出的 `"小米SU7"` 不在 OWL 里，但 LLM 给它标的类型 `"ElectricCar"` 在 OWL 里，它就能活下来*）。
     * **淘汰条件**：如果名字和类型**都没匹配上**（比如 `"Bob"` 和 `"Person"`），就会被扔进 `dropped_node_ids`，连带跟它相连的所有边（`edges`）一起被踢出图谱。
     * *（注：严格模式只管“点”的准入，不会去校验“边”的动词名称合不合法，也不会做复杂逻辑推理；同时原文文本块 chunk 还在，只是图数据库里的视图被剪枝了。）*
   * 最后通过 `_StrictModeDropCounts` 统计一共删了多少节点和边，如果删太多会打一条警告日志提醒你“是不是 OWL 词典太小了”。

---

#### 第 3 步：走常规流水线构建基础图对象（`construct_data_points_and_edges`）

经过第 2 步清洗、改名、合并、剪枝之后，调用 Cognee 通用的图构建函数 `construct_data_points_and_edges`，把干净的草稿图转换成准备入库的底层数据对象：
* `data_points_by_id`：存放 `Entity`（具体实体）和 `EntityType`（实体类型）的字典。
* `edges_by_identity`：存放所有 `Edge`（关系边）的字典（用 `EdgeIdentity` 防止建出重复的边）。

---

#### 第 4 步：嫁接 OWL 百科树 & 贴“官方认证”标签（`add_ontology_data_points_and_edges`）

虽然第 3 步已经建好了文档里抽出来的图，但文档里没写全的“背景常识”还没加进去呢！所以最后一步负责**“图谱增强（Enrich）”**：

1. **避免重复嫁接**：用 `added_ontology_root_keys` 记账，同一个 OWL 概念的子图只嫁接一次。
2. **贴“官方认证”标签（`_mark_existing_ontology_data_point`）**：
   * 如果这个实体或分类刚才第 3 步已经建好了，就找到它，给它盖两个章：`ontology_valid = True`（已通过本体校验），并填上它的官方身份证 `ontology_uri`（比如 `http://example.org/ontology#VW_Golf`）。
3. **把 BFS 挖出来的“亲戚节点”补进数据库（`_add_ontology_data_points`）**：
   * 遍历第 1 步用 BFS 挖出来的 `ontology_nodes`（比如 `Sedan`、`Car`、`Volkswagen`）。如果数据库字典里还没有它们，就当场新建 `EntityType` 或 `Entity` 塞进去，并贴上 `ontology_valid = True`。
   * **🌟 呼应上一份代码的小彩蛋**：还记得你上一份代码里，`owl:Class` 和 `owl:NamedIndividual` 在 `_get_category` 里被归类成了 `"unknown"` 吗？在这一步里，`_get_data_point_class_for_ontology_category("unknown")` 会返回 **`None`**，于是直接 `continue` 跳过！**这正好把 OWL 自身的语法标签完美过滤掉了，不会污染业务数据库。**
4. **把 BFS 挖出来的“亲戚连线”补进数据库（`_add_ontology_edges`）**：
   * 遍历 `ontology_edges`（比如 `("vw_golf", "is_a", "sedan")`、`("sedan", "is_a", "car")`），查出起点和终点的 ID 后，通过 `edges_by_identity.setdefault(...)` 稳稳地把这些权威关系线接进最终的图里。

---

### 一句话总结这两份代码的配合

* **上一份代码（`RDFLibOntologyResolver`）**：负责**读 OWL 文件 + 建索引 + 用 BFS 挖出某个词的上下级子图**（工具层）。
* **这一份代码**：负责**在构建知识图谱时调用上面的工具**——把 LLM 抽出来的乱七八糟的词**统一改名、去重合并、按需剪枝**，然后再把 BFS 挖出来的**权威百科子图嫁接进去**，最终产出高质量的图数据库节点和边（业务流水线层）。