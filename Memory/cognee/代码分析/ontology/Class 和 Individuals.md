你可以用生活中的**“标签分类”和“具体事物”**来理解它们的区别：

* **`classes`（类）＝ “物种 / 分类 / 模具”**（抽象概念，代表一类东西的统称）。
* **`individuals`（个体 / 实例）＝ “具体的某一个对象”**（实实在在存在的东西）。

打个比方：**“犬科动物”、“狗”** 是 **`class`**；而你家养的那只叫 **“旺财”** 的狗，就是 **`individual`**。

放到你刚才看的 **OWL 文件** 和 **Cognee 代码** 里，它们的区别具体体现在下面 4 个地方：

---

### 一、 在你的 OWL 文件里长什么样？

对照你发的那份汽车和科技公司的 OWL，一眼就能分清：

| 对比维度         | `classes`（分类/概念）                                 | `individuals`（具体实例）                                   |
| :----------- | :----------------------------------------------- | :---------------------------------------------------- |
| **直觉例子**     | `Company`（公司）、`Car`（汽车）、`SUV`、`ElectricCar`（电动车） | `Volkswagen`（大众）、`VW_Golf`（高尔夫）、`Apple`、`iPhone`      |
| **OWL 里的标记** | `<rdf:type rdf:resource="...#Class"/>`           | `<rdf:type rdf:resource="...#SUV"/>`（它的类型指向某个 Class）  |
| **上下级怎么连**   | 用 **`rdfs:subClassOf`** 连（比如：`SUV` 是 `Car` 的子类）  | 用 **`rdf:type`** 归入某个 Class（比如：`VW_Touareg` 属于 `SUV`） |
| **代表什么关系**   | “**一种**包含另一种”（集合与子集）                             | “**某一个**属于某一类”（元素与集合）                                 |

*(注：在你的代码注释里，这两种连线最后都会被 `get_subgraph()` 统一简写成 `"is_a"` 这条边，方便后续处理。)*

---

### 二、 在你刚才看的那两份 Cognee 代码里，它们有 4 个实际区别！

在 Cognee 的流水线里，节点被标记成 `"classes"` 还是 `"individuals"`，直接决定了程序后面怎么对待它：

#### 1. 建索引时挑法不同（`RDFLibOntologyResolver.build_lookup`）
* **`classes`**：专门去抓所有声明了 `owl:Class` 的节点（建在 `self.lookup["classes"]`）。
* **`individuals`**：去抓所有 `rdf:type` **指向上述某个 Class** 的节点（建在 `self.lookup["individuals"]`）。

#### 2. 和 LLM 抽取的词对暗号时，看的字段不同（`_find_ontology_matches_for_extracted_graphs`）
当 LLM 从文章里抽出一个节点（比如 `Node(name="VW Golf", type="Sedan")`）时：
* Cognee 会拿它的 **`node.type`（`"Sedan"`）**，去 **`classes`** 字典里匹配！
* Cognee 会拿它的 **`node.name`（`"VW Golf"`）**，去 **`individuals`** 字典里匹配！

#### 3. 严格模式（`strict=True`）下的“免死金牌”机制不同（`_canonicalize_extracted_graph`）
代码里有一条很实用的容错规则：
* 如果文章里提到了一个 OWL 里**没写过的新车**（比如 `"小米SU7"`），它在 `individuals` 里匹配不到；
* 但只要 LLM 给它标的类型 `"ElectricCar"` 在 **`classes`** 里匹配上了，**这个新实体依然会被保留下来**，不会在严格模式下被删掉！
* 反之，如果名字既不在 `individuals` 里，类型也不在 `classes` 里（比如 `"Bob"` / `"Person"`），就会直接被丢弃。

#### 4. 最后存进 Cognee 图数据库时，变成的对象类型不同（`_get_data_point_class_for_ontology_category`）
在最后入库阶段，它们会彻底分化成两种不同的数据库表/节点模型：
* **`classes`** → 变成 **`EntityType`**（实体类型节点，充当分类标签，比如 `Car`、`Sedan`）。
* **`individuals`** → 变成 **`Entity`**（具体实体节点，代表业务主角，比如 `Volkswagen`、`VW_Golf`，还会带上文档归属集合 `belongs_to_set`）。
* *(而像 `owl:Class`、`owl:NamedIndividual` 这种既不在 classes 也不在 individuals 里的系统自带语法词，在之前被标成了 `"unknown"`，入库时返回 `None`，会被直接跳过不入库。)*

---

### 三、 一个常见的初学者小疑问

你可能会想：“不对呀，‘大众高尔夫（`VW_Golf`）’难道不是一类车的统称吗？马路上那么多辆高尔夫，为什么在 OWL 里算 `individual`（个体），不算 `class`（类）？”

**答案是：取决于你的业务建模粒度（你看待世界的层级）。**
* 如果你做的是**车管所系统**，每辆上牌的车（车架号 XYZ123）才是你的关注对象，那“大众高尔夫”就是 `Class`，车架号 XYZ123 才是 `Individual`。
* 如果你做的是**商业公司与产品图谱**（就像你这份 OWL），你最关心的最小颗粒度就是“品牌”和“车型/产品”，不再往下细分到每一台具体车架号，那么 `Apple`、`BMW`、`VW_Golf`、`iPhone` 就都是 `Individual`，而比它们高一层的 `CarManufacturer`、`Sedan`、`Hardware` 才是 `Class`。