---
内容生成: AI
---

# RDF 与 OWL 本体导入 Neo4j 完全指南：n10s 映射机制、层次区分与安全知识图谱架构实践



当你将 RDF 导入 Neo4j 时，**Neo4j 会将 RDF 三元组转换为其原生的图结构——标签属性图（LPG）**。

然而，这里存在一个极易被混淆的重要区别：导入普通的 RDF 数据与导入本体，是两种截然不同的操作，它们最终生成的图结构也不相同。同时，**RDF 不仅可以描述本体，也可以存储具体的实体数据**——它是一种通用的数据表示模型，并不局限于定义概念。

下面，我们将从底层层次、插件映射机制到架构实践，完整梳理这一过程究竟是如何运作的。

---

## 一、理解 RDF 的两个层次：定义层与实例数据层

要理解导入过程，我们可以先将 RDF 内容划分为两个层次来看待：

### 1. RDF Schema / OWL：定义层
这一层用于定义业务领域中的概念、属性和关系。例如：

```turtle
sec:CloudResource a owl:Class .

sec:CloudDatabase a owl:Class ;
    rdfs:subClassOf sec:CloudResource .

sec:usesEngine a owl:ObjectProperty ;
    rdfs:domain sec:CloudDatabase ;
    rdfs:range sec:DatabaseEngine .
```

这段定义表达了以下语义：
* `CloudResource` 是一个类（Class）。
* `CloudDatabase` 是 `CloudResource` 的子类。
* `usesEngine` 是一种关系。
* `usesEngine` 的起点应该是 `CloudDatabase`，终点应该是 `DatabaseEngine`。

这里描述的是**业务概念及其语义规则**，而不是具体的 AWS RDS 实例。

### 2. RDF 实例数据：实例数据层
这一层描述真实存在的业务实体及其属性和关系。例如：

```turtle
sec:ProductionRDS
    a sec:CloudDatabase ;
    sec:name "Production RDS" ;
    sec:usesEngine sec:PostgreSQL .

sec:PostgreSQL
    a sec:DatabaseEngine ;
    sec:name "PostgreSQL" .
```

这段数据描述的是：
* `ProductionRDS` 是一个具体的 `CloudDatabase`。
* 它的名称是 `Production RDS`。
* 它使用 `PostgreSQL`。
* `PostgreSQL` 是一个具体的 `DatabaseEngine` 实例。

### 3. 两层放在一起是什么样子？
在概念结构上，这两层共同组成了完整的语义图景：

* **本体 / 模式层（Ontology / Schema Layer）**：
  * `CloudResource`（Class）← `SubClassOf` ← `CloudDatabase`（Class）
  * （定义实例类型）
* **实例数据层（Instance Data Layer）**：
  * `ProductionRDS`（具体的数据库实例，`name: Production RDS`，通过 `rdf:type` 属于 `CloudDatabase`）
  * `PostgreSQL`（具体的数据库引擎实例）

这里最重要的一点在于：**本体定义了概念，而实例数据则使用这些概念来描述具体的业务对象。**

因此，如果有人问：“把 RDF 导入 Neo4j，究竟是只导入本体定义，还是连实际业务实体一起导入？”答案是**两者都可以**——RDF 本身同时支持这两种内容。例如，同一个 RDF 文件（如 `security.ttl`）完全可以同时包含这两部分：

```text
security.ttl
    ├── 本体定义（Ontology Definitions）
    │     ├── 类（Classes）
    │     ├── 属性（Properties）
    │     └── 关系（Relationships）
    │
    └── 实例数据（Instance Data）
          ├── AWS RDS
          ├── PostgreSQL
          └── 安全需求（Security Requirements）
```

如果你的 RDF 文件同时包含本体和实例数据，既可以将它们一起导入，也可以分别导入。不过，Neo4j 的 **n10s（Neosemantics）** 插件提供了两种映射方式截然不同的导入过程，我们绝不能简单地认为调用一次就能同时得到完整的本体模型、实例关联和所有 OWL 语义。

---

## 二、使用 `n10s.rdf.import.fetch` 导入 RDF 数据

让我们通过一个具体的例子，看看普通 RDF 导入在 Neo4j 中究竟发生了什么。

### 1. 从一个 RDF 示例开始
假设你有一个名为 `security.ttl` 的 Turtle 文件：

```turtle
@prefix sec: <http://example.com/security#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .

sec:AWSRDS
    rdf:type sec:CloudDatabase ;
    sec:name "Production RDS" ;
    sec:usesEngine sec:PostgreSQL .

sec:PostgreSQL
    rdf:type sec:DatabaseEngine ;
    sec:name "PostgreSQL" .
```

RDF 以“主语-谓语-宾语”三元组的形式表示信息。上面的文件包含了以下几条三元组：

| 主语（Subject） | 谓语（Predicate） | 宾语（Object） |
| :--- | :--- | :--- |
| AWSRDS | rdf:type | CloudDatabase |
| AWSRDS | sec:name | Production RDS |
| AWSRDS | sec:usesEngine | PostgreSQL |
| PostgreSQL | rdf:type | DatabaseEngine |
| PostgreSQL | sec:name | PostgreSQL |

### 2. 初始化配置并执行导入
借助 Neo4j 的 n10s 插件，你可以导入该 RDF 文件。首先，初始化约束和图配置：

```cypher
CREATE CONSTRAINT n10s_unique_uri
FOR (r:Resource)
REQUIRE r.uri IS UNIQUE;

CALL n10s.graphconfig.init({
    handleVocabUris: 'SHORTEN'
});
```

然后执行导入命令：

```cypher
CALL n10s.rdf.import.fetch(
    'file:///security.ttl',
    'Turtle'
);
```

### 3. 导入前后的结构变化与默认映射规则
n10s 会将 RDF 三元组转换为 Neo4j 的节点、关系和属性：

* **导入前（RDF 表示）**：
  * 三元组 1：`AWSRDS → rdf:type → CloudDatabase`
  * 三元组 2：`AWSRDS → name → Production RDS`
  * 三元组 3：`AWSRDS → usesEngine → PostgreSQL`
* **经过 n10s 的 RDF 到 LPG 映射**
* **导入后（Neo4j 表示）**：
  * 节点 `(:Resource:CloudDatabase)`：属性包含 `uri: ...AWSRDS`、`name: Production RDS`，并通过 `usesEngine` 关系指向下一个节点
  * 节点 `(:Resource:DatabaseEngine)`：属性包含 `uri: ...PostgreSQL`、`name: PostgreSQL`

在默认情况下，n10s 的通用映射行为如下表所示：

| RDF 元素 | Neo4j LPG 元素 |
| :--- | :--- |
| 主语（Subject） | 节点（Node） |
| 标识资源的 URI | 节点的 `uri` 属性 |
| `rdf:type` | 节点标签（默认行为） |
| 数据类型属性（Datatype Property） | 节点属性（Node Property） |
| 对象属性（Object Property） | 关系（Relationship） |
| 字面量（Literal） | 属性值（Property value） |

### 4. 常见误区澄清：`n10s.rdf.import.fetch` 不只导入实体数据
需要注意的是，如果认为 `n10s.rdf.import.fetch` 只导入实体数据，这种理解**并不完全准确**。实际上，**`n10s.rdf.import.fetch` 导入的是通用的 RDF 三元组——不仅可以是实体数据，也可以包含模式/本体定义。**

关键在于，RDF 本身并没有强制把模式和实例数据分开。例如，同一个 Turtle 文件可以同时包含以下内容：

**1）模式 / 本体定义**
```turtle
sec:CloudDatabase a owl:Class .

sec:usesEngine a owl:ObjectProperty ;
    rdfs:domain sec:CloudDatabase ;
    rdfs:range sec:DatabaseEngine .
```

**2）实例数据**
```turtle
sec:ProductionRDS
    a sec:CloudDatabase ;
    sec:usesEngine sec:PostgreSQL .

sec:PostgreSQL a sec:DatabaseEngine .
```

当你调用：

```cypher
CALL n10s.rdf.import.fetch(
    'file:///security.ttl',
    'Turtle'
);
```

它会导入文件中的所有 RDF 三元组，并根据 n10s 的配置将它们映射为 Neo4j 的节点、关系和属性。

---

## 三、使用 `n10s.onto.import.fetch` 导入 OWL 本体

当你要专门导入一个本体时，事情会变得更有意思。

### 1. 本体定义与导入命令
假设你的本体定义了以下内容：

```turtle
sec:CloudResource a owl:Class .

sec:CloudDatabase a owl:Class ;
    rdfs:subClassOf sec:CloudResource .

sec:AWSRDS a owl:Class ;
    rdfs:subClassOf sec:CloudDatabase .

sec:usesEngine a owl:ObjectProperty ;
    rdfs:domain sec:CloudDatabase ;
    rdfs:range sec:DatabaseEngine .
```

此时，你不将其作为普通 RDF 导入，而是使用专门的本体导入过程：

```cypher
CALL n10s.onto.import.fetch(
    'file:///security-ontology.ttl',
    'Turtle'
);
```

n10s 会创建一张**代表本体自身结构**的图。例如，在类层级上会形成 `(:Class)-[:SCO]->(:Class)-[:SCO]->(:Class)`（其中 `SCO` 代表 SubClassOf，即子类关系）；而 `usesEngine` 属性则会被表示为一个关系定义节点，并通过 `DOMAIN` 和 `RANGE` 关系连接到它的定义域和值域。

### 2. 深入剖析：Protégé 本体导入后的 Neo4j 图结构
假设你在 Protégé 中定义了以下本体元素：
* `CloudResource`：一个类（Class）
* `CloudDatabase`：一个类，是 `CloudResource` 的子类
* `DatabaseEngine`：一个类
* `usesEngine`：一个对象属性（Object Property），其定义域（Domain）是 `CloudDatabase`，值域（Range）是 `DatabaseEngine`

通过 `n10s.onto.import.fetch` 导入后，Neo4j 中通常生成的不是 `ProductionRDS` 这样的业务实体，而是一张描述**概念、分类体系和属性语义**的本体图。其概念结构如下：

* **类继承关系**：
  * 类节点 `CloudDatabase`（带有 `uri` 和 `name`）`-[:SCO]->` 类节点 `CloudResource`（带有 `uri` 和 `name`）
* **属性定义也被建模为节点**：
  * `CloudDatabase`（Class）`-[:DOMAIN]->` `usesEngine`（Relationship 节点，带有 `uri` 和 `name`）`-[:RANGE]->` `DatabaseEngine`（Class）
  * 此外，数据属性如 `name` 会被建模为 `Property`（DatatypeProperty）节点。

这里有四个非常重要的默认映射细节（均可通过 Graph Config 进行修改）：

1. **Class 会成为节点**：例如 `CloudDatabase` → `(:Class)`、`CloudResource` → `(:Class)`、`DatabaseEngine` → `(:Class)`，这些节点通常带有 `uri` 和 `name` 属性。
2. **ObjectProperty 和 DatatypeProperty 也会成为节点**：例如 `usesEngine` → `(:Relationship)`、`name` → `(:Property)`。**特别注意：这里的 `:Relationship` 是 Neo4j 的一个节点标签，并不是实际的 Neo4j 关系。**
3. **Class 之间的继承关系会成为 Neo4j 关系**：例如：
   ```cypher
   (:Class {name: 'CloudDatabase'})
       -[:SCO]->
   (:Class {name: 'CloudResource'})
   ```
   其中 `SCO` 就是 `SubClassOf` 的缩写。
4. **Domain 和 Range 也会成为 Neo4j 关系**：例如对于 `usesEngine`：
   ```cypher
   CloudDatabase --DOMAIN--> usesEngine
   usesEngine --RANGE--> DatabaseEngine
   ```
   这表达的是 `usesEngine` 这个属性适用于什么类型的 Class，以及它指向什么类型的 Class。

完整的本体元素默认映射关系如下表所示：

| 本体元素 | Neo4j 表示形式 |
| :--- | :--- |
| OWL Class | `:Class` 节点 |
| `rdfs:subClassOf` | `:SCO` 关系 |
| OWL ObjectProperty | `:Relationship` 节点 |
| OWL DatatypeProperty | `:Property` 节点 |
| `rdfs:domain` | `:DOMAIN` 关系 |
| `rdfs:range` | `:RANGE` 关系 |
| `rdfs:subPropertyOf` | `:SPO` 关系 |

### 3. 最重要的是：它不会创建什么？
如果你仅仅执行：

```cypher
CALL n10s.onto.import.fetch(
    'file:///security-ontology.ttl',
    'Turtle'
);
```

它创建的是上面这张**本体定义图**，而不是业务实例图。例如，它不会因为你定义了 `CloudDatabase`，就自动创建 `ProductionRDS`、`ProductionMySQL` 或 `DevelopmentRDS`——这些都属于实例数据，需要另外导入。

两者的内容对比可以这样理解：

| 本体图（Ontology Graph） | 实例图（Instance Graph） |
| :--- | :--- |
| `CloudDatabase` | `ProductionRDS` |
| `DatabaseEngine` | `PostgreSQL` |
| `usesEngine` | `ProductionRDS` 使用 `PostgreSQL` |
| `CloudDatabase SubClassOf CloudResource` | `ProductionRDS` 属于 `CloudDatabase` |

**一句话总结**：`n10s.onto.import.fetch` 将你定义的业务概念、概念之间的继承关系，以及属性的语义定义，转换成 Neo4j 中的一张图。它描述的是你的知识模型，而不是具体的业务事实。

### 4. 本体导入的功能边界
必须注意一个关键点：`n10s.onto.import.fetch` 只导入一部分选定的本体声明，而不是所有的 OWL 构造。特别是像复杂的限制条件（OWL Restrictions）以及其他高级 OWL 公理，都不会被该过程自动导入。此外，不同版本的 n10s 对 OWL Restrictions 等高级定义的支持范围也有所不同，不能假设所有的 OWL 公理都会被完整导入。

---

## 四、核心对比：`n10s.rdf.import.fetch` vs `n10s.onto.import.fetch`

为了彻底理清两者的定位，我们可以将这两种导入方式总结如下：

| 导入命令 | 主要用途 |
| :--- | :--- |
| `n10s.rdf.import.fetch` | 导入 RDF 三元组，包括实例数据，也可以包含模式/本体相关的三元组 |
| `n10s.onto.import.fetch` | 专门将本体定义导入 Neo4j，形成可查询的本体结构 |

因此，千万不要简单地将两者划等号为 `RDF Import = 实体数据`、`Ontology Import = Schema`。更准确的说法是：**`RDF Import` 是通用的 RDF 数据导入，而 `Ontology Import` 是针对本体结构的专门导入。**

同时还要记住：普通的 RDF 导入并不等于完整的 OWL 语义推理。即便导入了 `rdfs:subClassOf`、`rdfs:domain` 等定义，也并不意味着 Neo4j 会自动执行相应的逻辑推理。

---

## 五、如何将本体图与实际业务数据连接起来？

既然本体图和实例图各有用途，我们能否将它们在 Neo4j 中连接起来呢？答案是**可以**，而且这是 n10s 最实用的能力之一。

你可以先导入本体，然后再导入 RDF 实例数据。不过需要注意：在默认配置下，`rdf:type` 会被映射为节点的标签（Node Label），这意味着业务实例节点并不会直接与本体中的 `:Class` 节点相连。

如果你希望实际的业务实例能够连接到它们对应的本体 `:Class` 节点上，只需在初始化配置中启用以下参数：

```cypher
CALL n10s.graphconfig.init({
    handleRDFTypes: 'LABELS_AND_NODES'
});
```

随后再分别导入本体数据和实例数据。在概念上，最终生成的图谱结构就会变成这样：

* **本体层（Ontology layer）**：`(:Class)`
* ↕ 通过 `rdf_type` 关系连接
* **实例数据层（Instance data layer）**：`(:Resource:CloudDatabase)`（`name: Production RDS`）

n10s 正是利用双方共享的 URI，将业务实例准确地连接到了对应的本体类节点上。

---

## 六、Neo4j 导入 RDF 的三大收益与推理边界

将 RDF 导入 Neo4j 实际上能带来三大核心收益：

1. **统一的图存储**：RDF 数据变得可以使用 Cypher 以及 Neo4j 强大的图遍历能力进行查询。
2. **本体可视化与结构化表示**：你可以把类层级结构、属性定义以及定义域/值域信息直接作为一张图来存储。
3. **语义集成**：你可以将业务实例连接到它们的本体定义上，并利用 n10s 的能力实现基础推理和 SHACL 验证。

但是，**导入 RDF 并不意味着 Neo4j 自动变成了一个完整的 OWL 推理引擎**。你不应假定所有的本体规则都会被 Neo4j 自动强制执行或自动推理出来。

---

## 七、安全知识图谱架构实践：关键设计决策

针对构建“安全知识图谱”的实际项目，这里有一个非常重要的架构设计决策建议——将图谱明确区分为两个层次：

| 层次 | 包含内容 | 示例 |
| :--- | :--- | :--- |
| 本体（Ontology） | 概念与关系的定义 | `CloudResource`、`SecurityRequirement`、`HAS_REQUIREMENT` |
| 实例图（Instance graph） | 实际的业务知识 | `Production RDS`、`PostgreSQL`、`Encryption Requirement` |

在你的项目中，建议**将本体作为独立维护的 OWL 文件来管理，而使用 Neo4j 来存储实际的业务安全知识**；当你需要探索或查询本体定义时，再将本体作为参考层导入 Neo4j 即可。

### 核心要点总结
**将 RDF 导入 Neo4j 并不是简单地把 RDF 三元组原封不动地复制进去，而是将 RDF 表示转换为属性图。至于它具体如何转换，则取决于你调用的是 `n10s.rdf.import.fetch` 还是 `n10s.onto.import.fetch`。**

参考资料：[Neo4j n10s 官方文档概览](https://neo4j.com/labs/neosemantics/)



-----


好的，我明白你的意思——把前面那个解释“RDF 与本体区别”的初版回答，按照我们刚刚对齐的严谨逻辑重新重写一遍，**消除“把 RDF 等同于实例数据”以及“把两个导入命令简单二分化”的歧义和错误说法**，使其与完整指南 100% 保持一致。

以下是修正并重写后的清晰版本：

---

# 彻底搞懂 RDF、本体与 Neo4j 的两种导入操作

之所以在学习时容易把“RDF 数据”和“本体（Ontology）”搞混，是因为**它们在文件格式上长得一模一样**——全都是用“主语—谓语—宾语”的三元组语法写出来的，甚至可以写在同一个 `.ttl` 文件里。

要彻底理清它们的区别，以及为什么导入 Neo4j 时会生成完全不同的图结构，只需要分清**“载体格式”**、**“内容层次”**和**“翻译规则”**这三个层面。
 
---

### 一、 先回答核心疑问：RDF 是为了描述层次关系，还是实体关系？

**答案是：两者都可以描述。**

因为 **RDF 本身不是某种特定内容，而是一种“通用的数据表示模型（三元组语言/载体）”**，就像 JSON 或 XML 一样。只要符合“主语—谓语—宾语”格式，你用它写什么都可以。

根据往 RDF 里面写的内容不同，它自然分成了**两个层次**：

#### 1. 实例数据层（用 RDF 描述“具体实体之间的关系”）
这一层描述的是**现实世界中真实存在的具体业务对象、属性以及它们之间发生的事实**。
* **例子**：
  * `ProductionRDS —[rdf:type]→ CloudDatabase`（ProductionRDS 是一个云数据库）
  * `ProductionRDS —[name]→ "Production RDS"`（它的名称是 Production RDS）
  * `ProductionRDS —[usesEngine]→ PostgreSQL`（它使用 PostgreSQL 引擎）
* **技术类比**：相当于关系型数据库里的**具体数据行（`INSERT INTO` 写入的业务记录）**，或面向对象编程里的**对象实例（Object）**。

#### 2. 定义层 / 本体层（用 RDF 描述“概念的层次关系与语义规则”）
这一层描述的是**业务领域里有哪些抽象概念、概念之间的上下级层次，以及关系能够连接谁**。这里面**不包含具体的业务实例**（不提哪台具体的 RDS 服务器）。
* **例子**：
  * `CloudDatabase —[rdfs:subClassOf]→ CloudResource`（**层次关系**：云数据库是云资源的子类）
  * `usesEngine —[rdfs:domain]→ CloudDatabase`（**语义规则**：`usesEngine` 的起点必须是云数据库）
  * `usesEngine —[rdfs:range]→ DatabaseEngine`（**语义规则**：`usesEngine` 的终点必须是数据库引擎） 
  [[domain and range]]
* **技术类比**：相当于关系型数据库里的**表结构与外键定义（`CREATE TABLE` Schema）**，或面向对象编程里的**类定义与继承体系（Class）**。

---

### 二、 内容层对比：RDF 实例数据 vs RDF 本体（OWL / RDFS）

> 注意：这两者**不是“RDF 和非 RDF”的并列关系**，而是**“同一种 RDF 载体内部装的两种不同层级的内容”**。

| 对比维度 | RDF 实例数据（Instance Data） | RDF 本体（Ontology，基于 RDFS / OWL） |
| :--- | :--- | :--- |
| **描述的对象** | 具体的个体、属性值、个体之间的真实业务联系 | 抽象的概念分类、继承层次、属性的定义域与值域规则 |
| **典型三元组** | `ProductionRDS usesEngine PostgreSQL` | `CloudDatabase subClassOf CloudResource` |
| **数据库类比** | 表里面的**具体数据行** | 数据库的**表结构定义（Schema）** |
| **编程类比** | 内存中的**具体对象实例** | 代码里的**类定义与继承声明** |

---

### 三、 既然都是 RDF 三元组，为什么导入 Neo4j 时操作和图结构截然不同？

因为 Neo4j 的 **n10s（Neosemantics）** 插件提供了两个**翻译规则完全不同**的导入命令。它们不是按“文件里有没有本体”来简单二选一，而是决定了**“用哪一套逻辑把三元组映射成 Neo4j 的属性图”**。

#### 1. `n10s.rdf.import.fetch` —— 通用的 RDF 三元组导入器
* **它的工作方式**：它是一个**不挑食的通用翻译器**。无论文件里装的是实例数据，还是也混杂了模式/本体三元组，它都会把文件里的所有 RDF 三元组，按照**统一的默认映射规则**直接翻译进 Neo4j：
  * 主语 → 节点（默认带 `:Resource` 标签和 `uri` 属性）
  * `rdf:type` → 节点的标签（Label）
  * 数据类型属性 → 节点的属性键值对
  * 对象属性 → 节点之间的带方向关系
* **生成的典型图结构（以实例数据为例）**：
  ```cypher
  (:Resource:CloudDatabase {uri: "...AWSRDS", name: "Production RDS"})
      -[:usesEngine]->
  (:Resource:DatabaseEngine {uri: "...PostgreSQL", name: "PostgreSQL"})
  ```
* **需要注意的边界**：如果你用它去导入包含 `owl:Class` 和 `rdfs:subClassOf` 的本体文件，它也会导入，但只会当成普通的 `:Resource` 节点和普通边照搬进去，**不会**帮你整理成专门的本体字典结构，也不会自动触发完整的 OWL 语义推理。

#### 2. `n10s.onto.import.fetch` —— 专用的本体结构导入器
* **它的工作方式**：它是一个**只提取本体结构的专用翻译器**。它专门解析 `owl:Class`、`rdfs:subClassOf`、`owl:ObjectProperty`、`owl:DatatypeProperty`、`rdfs:domain`、`rdfs:range` 等本体关键字，生成一张**用来查询“概念模型与规则”的本体图**。
* **生成的典型图结构（概念字典图 / 元模型图）**：
  ```cypher
  // 1. 类和继承层次变成了 :Class 节点与 :SCO（SubClassOf）关系
  (:Class {name: "CloudDatabase"}) -[:SCO]-> (:Class {name: "CloudResource"})

  // 2. 属性和关系定义本身也被建模为节点，并用 :DOMAIN 和 :RANGE 连向对应的类
  (:Class {name: "CloudDatabase"})
      -[:DOMAIN]-> (:Relationship {name: "usesEngine"}) -[:RANGE]->
  (:Class {name: "DatabaseEngine"})
  ```
  *(注意：这里的 `:Relationship` 和 `:Property` 是 Neo4j 的节点标签，不是实际的 Neo4j 关系边。)*
* **最重要的是它不会创建什么**：执行这个命令**不会**创建 `ProductionRDS`、`PostgreSQL` 这样的具体业务实体节点。此外，像复杂的 OWL 限制（Restrictions）等高级公理也不会被它自动导入。

#### 3. 进阶：如果想把这两层图在 Neo4j 里连起来怎么办？
默认情况下，实例节点上只有 `:CloudDatabase` 标签，并不直接连向本体的 `:Class` 节点。如果希望两者打通，可以在导入前配置：
```cypher
CALL n10s.graphconfig.init({ handleRDFTypes: 'LABELS_AND_NODES' });
```
配置后，再分别导入本体和实例数据，n10s 就会根据共享的 URI，自动用 `rdf_type` 关系把实例节点连接到它所属的本体 `:Class` 节点上。

---

### 四、 一句话总结（消除一切误区）

1. **RDF** 是通用的“三元组格式载体”，既可以写**具体实体关系（实例数据）**，也可以写**概念层次与规则（本体）**。
2. **`n10s.rdf.import.fetch`** 不是“只能导实体数据”，而是**“通用 RDF 三元组导入”**（只是最常用来导入包含业务实体的图数据）。
3. **`n10s.onto.import.fetch`** 则是**“专门针对本体定义的导入”**，专门把概念、继承层次和定义域/值域规则提取成一张可查询的本体元模型图。