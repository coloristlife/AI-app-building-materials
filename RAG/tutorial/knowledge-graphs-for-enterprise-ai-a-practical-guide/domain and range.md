`domain` 和 `range` 这两个词，并不是 RDF 自己发明的生僻词，它们直接借用了**中学数学里函数 $y = f(x)$ 的概念**：

* **`Domain` = 定义域**（函数的**输入端 / 自变量 $x$ 的范围**）
* **`Range` = 值域**（函数的**输出端 / 因变量 $y$ 的范围**）

在数学里，一个映射或关系总是**从“定义域（Domain）”出发，指向“值域（Range）”**，写成箭头就是：

$$\text{Domain（定义域 / 起点）} \xrightarrow{\quad f \quad} \text{Range（值域 / 终点）}$$

---

### 一、放到 RDF 关系里，为什么一个是起点、一个是终点？

在 RDF 三元组中，一条具体业务关系的格式永远是**有方向的**（从主语指向宾语）：

$$\text{主语（Subject，起点）} \xrightarrow{\quad \text{谓语/关系（Predicate）} \quad} \text{宾语（Object，终点）}$$

例如，在下面这句具体业务数据中：
```text
ProductionRDS  ──[ usesEngine ]──▶  PostgreSQL
```
* **`ProductionRDS`** 是这条关系的**起点（主语）**，对应数学里的“输入 / 自变量”，也就是 **`Domain`（定义域）**；
* **`PostgreSQL`** 是这条关系的**终点（宾语）**，对应数学里的“输出 / 因变量”，也就是 **`Range`（值域）**。

所以，当我们在本体里定义 `usesEngine` 这条关系时：
1. **`usesEngine` 的 `rdfs:domain` 是 `CloudDatabase`**
   意思是：**`usesEngine` 这根箭头的“定义域（起点/主语）”属于 `CloudDatabase`。**
   （翻译成人话：谁发出 `usesEngine` 这条线，谁就必须是云数据库。）
2. **`usesEngine` 的 `rdfs:range` 是 `DatabaseEngine`**
   意思是：**`usesEngine` 这根箭头的“值域（终点/宾语）”属于 `DatabaseEngine`。**
   （翻译成人话：`usesEngine` 这条线指到谁头上，谁就必须是数据库引擎。）

---

### 二、为什么你看着箭头方向容易绕晕？

之所以很多人看那两行示例时会愣一下，是因为**“定义规则的写法”和“实际业务连线的方向”在视觉上是分开的**：

1. **在写 Turtle 本体文件时**，你的主语是 `usesEngine`（因为你正在给 `usesEngine` 这个属性写说明书）：
   * `usesEngine` ——它的 `rdfs:domain` 是→ `CloudDatabase`
   * `usesEngine` ——它的 `rdfs:range` 是→ `DatabaseEngine`
   *(这里两根箭头都从 `usesEngine` 往外指，只是因为语法上都在描述 `usesEngine` 的属性，并不代表业务数据流向。)*

2. **还原到实际业务关系图时**，方向就理顺了：
   ```text
   CloudDatabase（Domain / 起点） ──[ usesEngine ]──▶ DatabaseEngine（Range / 终点）
   ```

3. **在 Neo4j 用 `n10s.onto.import.fetch` 导入本体后**，n10s 甚至特意把 `DOMAIN` 的箭头方向调转过来，让你在图上一眼就能从左往右顺着读出来：
   ```cypher
   (:Class {name: "CloudDatabase"}) -[:DOMAIN]-> (:Relationship {name: "usesEngine"}) -[:RANGE]-> (:Class {name: "DatabaseEngine"})
   ```
   这样在 Neo4j 画面里，它就直接呈现为：**起点类 (`CloudDatabase`) → 关系 (`usesEngine`) → 终点类 (`DatabaseEngine`)**。

---

### 三、补充一个工程与语义网的细微区别

在日常图建模和工程理解中，我们为了直观，通常会把 `domain` 和 `range` 解释为“起点**必须是** X，终点**必须是** Y”（相当于约束规则）。

如果再严谨一点（从 RDFS/OWL 推理机的角度）：`rdfs:domain` 和 `rdfs:range` 在语义网里其实是**“自动推断规则”**——意思是只要系统看到 `A usesEngine B`，推理机就会自动得出结论：“`A` 一定属于 `CloudDatabase`，`B` 一定属于 `DatabaseEngine`”。但在我们构建 Neo4j 知识图谱时，把它直接理解为**规定关系的“起点类型（Domain）”和“终点类型（Range）”**就完全够用了。