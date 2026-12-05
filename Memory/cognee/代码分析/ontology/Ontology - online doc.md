https://docs.cognee.ai/core-concepts/further-concepts/ontologies#exporting-the-memory-graph-to-rdf

这段英文文档主要介绍了 **Cognee**（一个用于构建知识图谱的工具）是如何结合 **本体（Ontology，即 RDF/OWL 文件）** 来规范和丰富图谱的。



---

### 1. 什么是本体（Ontology）？Cognee 怎么用它？
* **Cognee 自己不能编辑本体**：你必须用专业的工具（比如 Protégé）建好本体文件（支持 `.owl`, `.rdf`, `.ttl` 等格式），然后交给 Cognee 使用。
* **文件要精简**：本体文件不要太大、太泛，里面只保留和你的数据集相关的类（Classes）、属性（Properties）和个体（Individuals）。

### 2. 本体和图谱是什么关系？（它是如何工作的？）
本体**不会**替换大模型（LLM）从文本中提取出来的图谱，而是在它的基础上**进行规范和扩充**。具体流程如下：

1. **大模型先提取**：LLM 先从文本片段中提取出实体和关系。
2. **“对齐”与合并（Grounded/Canonicalize）**：
   * Cognee 会拿提取出的名字去本体库里查。
   * **如果匹配上了**：把名字和类型统一改成本体里的标准名。如果多个不同的叫法指向同一个本体个体，它们会被合并成同一个节点，原本连在它们身上的边（关系）也会自动转移到这个“幸存”的节点上。
   * **如果没匹配上（默认模式下）**：节点会保留原样（`ontology_valid = False`），不会被丢弃。但如果开启了严格模式（`ONTOLOGY_MODE=strict`），没匹配上的节点会被直接删除。
3. **借光扩充（邻域扩展）**：
   * 匹配成功后，Cognee 会顺便把本体文件中这个词周边的“亲戚”（比如它的父类、相关个体）也拉进图谱里，即使你的原始文本压根没提到这些“亲戚”。

---

### 3. 本体（Ontology） vs 自定义图谱模型（Graph Model）
很多人容易分不清这两者的区别。简单来说：**一个是管提取前，一个是管提取后。**

| 比较维度 | 自定义图谱模型 (`graph_model`) | 本体 (`Ontology`) |
| :--- | :--- | :--- |
| **本质是什么** | 一个 Pydantic 数据结构（代码里定义的结构） | 一个 RDF/OWL 文件（专业词汇表） |
| **什么时候起作用** | **提取前**：告诉大模型“你只能按这个结构提取” | **提取后**：对大模型已经提取出来的东西进行“对齐、改名、扩充” |
| **严格程度** | **硬限制**：大模型绝对不能返回超出该结构的内容 | **默认较柔和（可改严格）**：默认保留不匹配的词，开严格模式才会丢弃 |
| **什么时候用它** | 当你清楚知道自己需要什么固定格式（如发票、工单）时 | 当你已有行业标准词汇表，想让图谱的名字和分类跟它对齐时 |

---

### 4. 两者可以结合使用吗？
* **不能在单次运行里直接强行混搭**：如果你传了一个非标准的自定义 `graph_model`，Cognee 会直接跳过本体对齐（Grounding）步骤。
* **如果要“既要又要”，有以下几种变通的实操方法**：
  1. **本体 + 自定义提示词（Custom Prompt）**：使用默认图谱结构，但通过自定义 Prompt 提示大模型尽量多用本体里的专业词汇，从而提高匹配率。
  2. **分两次运行**：先用自定义的 `graph_model` 跑一次（搞定严格的数据形状），再用默认结构加本体跑一次（搞定词汇对齐），两次的结果都会写入同一个图谱中。
  3. **直接导入词汇表**：如果你的本体里本来就包含了你关心的实体，可以直接用 `ingest_rdf` 把本体直接作为数据点加载进图谱里。

Run one cognify() with your custom graph_model for the strictly-shaped part of the graph, and another with the default schema plus an ontology for the grounded part. Both write into the same graph.

在 Cognee 中，**自定义图谱模型（`graph_model`）**和**本体对齐（Ontology Grounding）**在单次运行（`cognify()` 或 `remember()`）中是**无法同时完全叠加生效的**（因为传入非标准的 `graph_model` 会直接跳过本体对齐步骤）。

如果你希望**既拥有严格规范的图谱结构，又能够对齐外部的专业本体词汇**，官方文档建议通过**分步执行（两次处理）**来曲线救国：

1. **第一步（跑自定义模型）**：
   运行一次 `cognify()`，并带上你自定义的 `graph_model`。这一步专门用来处理和生成图谱中那些**需要严格限制形态和结构的固定部分**（例如严格约束发票、工单、人员和活动之间的特定字段和关系）。
2. **第二步（跑本体对齐）**：
   再运行另一次 `cognify()`，这次使用默认的构图模式，并加上本体文件（Ontology）。这一步专门用来处理**需要对齐行业标准词汇、规范命名和扩展层级关系的部分**。
3. **写入同一个图谱**：
   由于这两次运行的数据最终都会写入到同一个数据库/图谱后端（同一个 Graph store 中），因此它们的效果会叠加在同一个知识图谱里。


# Which OWL constructs grounding actually reads
### 1. Cognee 使用 OWL 本体文件的“精简子集”
虽然 RDFLib 会解析整个 OWL 文件，但 `RDFLibOntologyResolver` 只查询以下几种特定的三元组（Triples），其余内容全部忽略：
* **`rdf:type owl:Class`**：用来构建“类（Classes）”的查找表，与提取出的节点类型进行匹配。
* **`rdf:type <SomeClass>`**：用来构建“个体（Individuals）”的查找表（仅限已在类查找表中注册的类），并会转化为 `is_a` 边。
* **`rdfs:subClassOf`**：用于向上追溯并生成 `is_a` 边，把父类自动带入图谱。
* **`rdf:type owl:ObjectProperty`**：当谓词属于已声明的对象属性时，会变成一条以该谓词本地名称命名的边（仅限于匹配子图内部的两个端点之间）。

### 2. 被忽略的内容
* **数据属性（`owl:DatatypeProperty`）**：绝不查询。OWL 文件中的文字属性（Literals）不会被复制到图谱节点上。节点属性只来自大模型的提取或自定义图谱模型，绝不来自本体。
* **公理与推理（Axioms & Reasoning）**：
  * 默认情况下（`ONTOLOGY_REASONING=none`），`rdfs:domain`、`rdfs:range`、`owl:equivalentClass` 等推理规则形同虚设，不会运行推理机。
  * 如果开启 `ONTOLOGY_REASONING=owl_rl`，系统会在构建查找表之前，将 OWL 2 RL 闭包推导出的三元组算进去，但**绝不会因为违反公理而拒绝或丢弃任何节点**。
* **`rdfs:label` 不用于匹配**：本体匹配只认 IRI 的本地名（如 `#` 号后面的部分或路径最后一段，转成小写并将空格替换为下划线）。因此，**请为本体术语设置可读的 IRI**（`ingest_rdf` 虽然会读 `rdfs:label`，但本体对齐/Grounding 不读）。

### 3. 声明规则（注意事项）
* **必须显式声明**：一个类必须被声明为 `rdf:type owl:Class` 才能被找到。如果一个类只作为 `rdfs:subClassOf` 的宾语，或者个体没有声明其所属的类，它们将无法进入查找表，最终在子图具体化时会被丢弃。

### 4. `ontology_valid` 标志的真正含义
`ontology_valid` 是每个 DataPoint（数据点）上的布尔标记（默认 `False`），它仅表示“**本体对齐是否找到了匹配项**”，具体表现为：
* **它不是默认的门禁（Gate）**：在默认的 `annotate` 模式下，`ontology_valid = False` 的节点照样会被存储和返回。只有在开启 `ONTOLOGY_MODE=strict`（严格模式）时，未匹配的实体才会被丢弃。
* **它不是模式验证（Schema Validation）**：
  * 匹配是**纯基于名称的**（转小写、下划线替换，使用 `difflib` 进行 0.8 相似度阈值的模糊匹配）。多词名称必须包含所有核心词（去除停用词和复数）才能匹配。
  * 它不强制执行 OWL 的 `rdfs:domain` / `rdfs:range` 约束。
* **它是节点级标志**：只有 `Entity` 和 `EntityType` 节点带有这个标志，图谱中的**边（Edges）没有这个属性**（因为关系名称不会与本体的对象属性进行匹配）。
* **它的主要用途**：作为可供筛选的血缘追溯（Provenance）标记（例如用于图谱可视化时给已对齐的节点上不同颜色，或者在图谱查询中进行过滤）。