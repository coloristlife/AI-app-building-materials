

在 Neo4j 中，创建索引通常只需要一条 Cypher 语句，而且在绝大多数情况下，查询规划器会自动为你选择并应用最合适的索引，无需手动干预。然而，在实际生产环境中，开发者常常会遇到两个关键问题：
1. **复合索引在底层究竟是如何存储和工作的？**它是不是另外建立了一个独立的数据库？
2. **如果规划器没有选中最优的索引，如何发现这个问题，又如何在查询中通过“索引提示”进行手动干预？**

本文将从底层数据结构、执行计划诊断到语法实战，系统梳理这两部分核心技术。

---

## 一、复合索引的本质：内部数据结构与使用规则

“复合索引允许你将多个属性组合在一起建立索引。当你的查询总是固定按同一组字段组合进行过滤时，复合索引会非常强大。”

很多初学者容易产生一个误解，认为复合索引是在主数据库之外单独建了一个包含实体和多个属性列的新数据库。实际上，**它不是一个独立的数据库，而是在同一个 Neo4j 数据库内部，由存储引擎自动创建并同步维护的一套辅助数据结构（底层为 B+ 树）。**

### 1. 复合索引在内部存储了什么？
Neo4j 索引的本质，是提供“**从属性值组合到具体实体（节点 ID 或关系 ID）的直接映射**”。

假设你的图数据库中有 1000 万个 `:ClinicalTrial`（临床试验）节点，每个节点包含名称、简介、启动日期、试验分期（`phase`）、申办方（`sponsor`）等 20 个属性。如果你经常需要同时按“分期 + 申办方”过滤试验，可以执行以下命令创建复合索引：

```cypher
CREATE INDEX trial_phase_sponsor_idx IF NOT EXISTS
FOR (ct:ClinicalTrial) ON (ct.phase, ct.sponsor)
```

此时，Neo4j 会在当前数据库内部自动维护一个按 `(phase, sponsor)` 联合排序的内部结构，逻辑上对应如下映射关系：

| 第 1 列 (`phase`) | 第 2 列 (`sponsor`) | 对应的实体指针 (`Node ID`) |
| :--- | :--- | :--- |
| `"Phase I"` | `"AstraZeneca"` | → 指向节点 `#1042` |
| `"Phase II"` | `"Novartis"` | → 指向节点 `#3819` |
| `"Phase III"` | `"Pfizer"` | → 指向节点 `#5521`, `#8903` |
| `"Phase III"` | `"Roche"` | → 指向节点 `#6120` |

这一内部数据结构具备两个显著特征：
* **数据极度精简**：它只存储被索引的属性值和节点 ID 指针，不存储节点上其他无关的长文本或属性，因此占用空间小，更容易常驻内存。
* **严格联合排序**：先按第 1 列 `phase` 排序；在 `phase` 相同的情况下，再按第 2 列 `sponsor` 排序。

### 2. 为什么它比两个独立的单属性索引更快？
考虑以下查询：

```cypher
MATCH (ct:ClinicalTrial {phase: 'Phase III', sponsor: 'Pfizer'})
RETURN ct
```

* **只有两个独立的单属性索引时**：全库中 `Phase III` 的试验可能有 50 万条，`Pfizer` 赞助的试验可能有 10 万条。数据库即使分别查了两个索引，仍然需要取出几十万个候选节点 ID 进行交集计算或二次过滤。
* **使用复合索引时**：由于索引树已经预先将 `(phase, sponsor)` 联合排好序，Neo4j 可以直接在索引中执行一次 $O(\log n)$ 查找，一步定位到 `"Phase III" + "Pfizer"` 对应的记录，直接读取节点 `#5521` 和 `#8903`。

### 3. 使用 Neo4j 复合索引的两条刚性规则
1. **节点必须同时拥有全部被索引属性**：如果某个 `:ClinicalTrial` 节点只有 `phase` 属性而缺少 `sponsor` 属性，它不会被写入这个复合索引中。
2. **查询条件必须包含该索引的字段组合**：在 Neo4j 中，如果你只过滤 `WHERE ct.phase = 'Phase III'` 而完全不提及 `sponsor`，规划器不会使用这个 `(phase, sponsor)` 复合索引（查询中至少需要包含如 `AND ct.sponsor IS NOT NULL` 这样的条件才会触发）。

---

## 二、如何判断 Neo4j 是否选对了索引？

在极少数情况下（例如刚刚批量导入大量数据导致内部统计信息未及时反映真实数据分布），Neo4j 基于成本的查询规划器可能会选中一个次优的索引，甚至没有使用索引。

要判断它有没有选对，**不能靠主观猜测，必须通过在查询前加上 `EXPLAIN` 或 `PROFILE` 来检查执行计划**：
* **`EXPLAIN`**：不实际运行查询，仅展示规划器生成的执行计划，零数据开销；
* **`PROFILE`**：实际运行查询，并给出每个算子真实处理的行数与磁盘/缓存命中次数（`DB Hits`）。

在执行计划中，重点排查以下三个明确信号：

### 1. 信号一：完全未使用索引，退化为全扫描
如果在执行计划的起始算子位置看到的不是 `NodeIndexSeek`（索引查找），而是 **`NodeByLabelScan`**（按标签全节点扫描）或 **`AllNodesScan`**（全库节点扫描），说明索引完全没有生效。
* **常见原因**：`MATCH` 语句漏写了节点标签（例如写了 `MATCH (n {name: 'Imatinib'})`）；索引尚处于 `POPULATING` 构建状态而未达到 `ONLINE`；或者在属性上套用了函数（如 `toLower(d.name)`）导致索引无法匹配。

### 2. 信号二：多条件查询中，选错了起始索引
假设图谱中有 1,000 个 `:Drug` 节点，以及 500 万个 `:ClinicalTrial` 节点。考虑以下查询：

```cypher
PROFILE
MATCH (d:Drug)-[:HAS_TRIAL]->(ct:ClinicalTrial)
WHERE d.name = 'Imatinib' AND ct.phase = 'Phase III'
RETURN d, ct
```

从数据量来看，先通过 `:Drug(name)` 索引定位（仅命中 1 个节点），再顺着关系遍历到临床试验，效率远高于先通过 `:ClinicalTrial(phase)` 索引筛选出数百万个 III 期试验节点。
* **判断依据**：查看 `PROFILE` 输出，如果最先执行的 `NodeIndexSeek` 作用在 `:ClinicalTrial(phase)` 上，且 `Estimated Rows`（预估行数）和 `DB Hits` 高达数十万甚至数百万，就证明规划器选错了切入索引。

### 3. 信号三：选错了索引类型
如果针对同一个字符串属性同时建立了 `RANGE`（范围）索引和 `TEXT`（文本）索引，可以在 `EXPLAIN` 或 `PROFILE` 算子的详细参数中，直接查看规划器实际调用了哪一种索引类型。如果在执行 `CONTAINS` 包含查询时未能命中 `TEXT` 索引，查询延迟就会明显升高。




#### 问题一：怎么在 `EXPLAIN` 或 `PROFILE` 中查看算子的“详细参数”？

当你在 Neo4j Browser（或 `cypher-shell` 命令行）里执行一条带 `PROFILE` 的查询时，例如：

```cypher
PROFILE
MATCH (d:Drug)
WHERE d.name CONTAINS 'mab'
RETURN d.name
```

##### 1. 在界面中怎么查看？
* **可视化视图（Neo4j Browser 默认的 `Plan` 视图）**：画面上会出现一个个相连的方框，每个方框代表一个执行算子（如 `NodeIndexContainsScan`、`Filter`）。用鼠标**直接点击该算子方框**，或展开方框右下角的小箭头，即可看到里面的详细参数（`Details`、`DB Hits`、`Rows`）。
* **表格 / 文本视图（最直观）**：在结果面板左侧切换为 **`Table`（或 `Text`）视图**，或者直接在终端 `cypher-shell` 中运行。系统会输出一张标准的执行计划表，其中专门有一列就叫 **`Details`（详细参数）**。

##### 2. 具体看什么？（三种真实输出对比）

在这张表的 **`Operator`（算子名称）** 和 **`Details`（详细参数）** 这两列中，可以直接看出 Neo4j 实际调用了哪种索引：

**情况 A：成功命中了 `TEXT` 索引（理想情况）**
![[Pasted image 20261215160615.png]]
* **判断要点**：在 `Details` 列中明确显示为 **`TEXT INDEX d:Drug(name)`**。

**情况 B：未建 `TEXT` 索引，或误用了 `RANGE` 索引**
![[Pasted image 20261215160633.png]]
* **判断要点**：`Details` 列中显示为 **`RANGE INDEX d:Drug(name)`**。虽然同样触发了 `NodeIndexContainsScan`，但右侧的 `DB Hits` 会暴涨至数十万（实际上把整个索引全扫了一遍）。

**情况 C：根本没有命中任何索引（最糟糕情况）**
![[Pasted image 20261215160957.png]]
* **判断要点**：算子退化为 **`NodeByLabelScan`** + **`Filter`**，完全没有出现 `INDEX` 字样——意味着全库所有的 `:Drug` 节点都被逐一读取并过滤了一遍。[[Neo4j EXPLAIN 和 PROFILE]]

---

#### 问题二：`CONTAINS` 查询未命中 `TEXT` 索引时，延迟为什么会明显升高？

背后的底层逻辑在于：**`RANGE` 索引**和 **`TEXT` 索引**在底层的数据存储结构完全不同。

##### 1. 为什么 `RANGE`（范围）索引天生不适合做 `CONTAINS`？
`RANGE` 索引底层是一棵**严格按字母表从左到右（从第一个字符开始）排序的 B+ 树**。

假设库中有 100 万个药物名称，它们在 `RANGE` 索引中按首字母顺序排列：
* `"Adalimumab"`（A 开头）
* `"Aspirin"`（A 开头）
* `"Bevacizumab"`（B 开头）
* `"Imatinib"`（I 开头）
* `"Rituximab"`（R 开头）

* **当你执行 STARTS WITH 'Ima' 或 = 'Imatinib' 时**：因为从第一个字母就锁定了 'I'，B+ 树可以直接跳过 A 到 H，定位到 'I' 所在的分支，耗时极短。
* **但当你执行 `CONTAINS 'mab'` 时**（子串位于单词中间或末尾）：带有 `'mab'` 的药物（如 `"Adalimumab"` 在 A 区，`"Bevacizumab"` 在 B 区，`"Rituximab"` 在 R 区）**分散在字母表树的各个分支中**。`RANGE` 索引无法做二分定位，只能从 `'A'` 到 `'Z'` 把索引里的 100 万条字符串逐一扫描比对，导致延迟和 `DB Hits` 急剧升高。

*(注：如果连 `RANGE` 索引都没有而触发 `NodeByLabelScan`，不仅要遍历全部节点，还必须顺着每个节点去属性存储区读取字符串值，产生额外的寻址开销，耗时更长。)*

##### 2. 为什么 `TEXT` 索引处理 `CONTAINS` 能够保持高速？
在 Neo4j 5 中，`TEXT` 索引**不按字母表顺序存储字符串**，而是采用 **Trigram（三字符切片）倒排索引技术**：
1. 建立索引时，它把 `"Adalimumab"` 按每 3 个连续字符切分：`"Ada"`, `"dal"`, `"ali"`, `"lim"`, `"imu"`, `"mum"`, `"uma"`, `"mab"`。
2. 构建反向映射关系：
   * `"mab"` → `[Adalimumab, Bevacizumab, Rituximab]`
   * `"spi"` → `[Aspirin]`
3. 当执行 `WHERE d.name CONTAINS 'mab'` 时，`TEXT` 索引**直接查找 `"mab"` 这一切片条目**，直接返回这几个目标节点，**跳过其他 99.99% 不包含 `'mab'` 的药物（如 Aspirin、Imatinib）**。

---

#### 补充：实战中导致 `CONTAINS` “未命中 `TEXT` 索引”的常见原因

1. **在属性外层套用了函数（最常见踩坑）**
   Neo4j 的 `TEXT` 索引是**区分大小写**的。如果为了忽略大小写而写成：
   ```cypher
   WHERE toLower(d.name) CONTAINS 'mab'
   ```
   由于索引中存储的是原始字符串的切片，而不是经过 `toLower` 转换后的结果，规划器会**完全跳过 `TEXT` 索引**，直接退化为 `NodeByLabelScan` 全标签扫描。
2. **建错了索引类型**
   只使用默认命令 `CREATE INDEX ...` 创建索引（默认创建的是 `RANGE` 索引），而未显式使用 `CREATE TEXT INDEX ...`，导致执行 `CONTAINS` 时只能全扫整个 `RANGE` 索引。
3. **字符串超长或规划器统计偏差**
   当字符串长度超过 `RANGE` 索引约 8 KB 的上限但仍在 `TEXT` 索引约 32 KB 的上限以内时，只有 `TEXT` 索引能够生效；此外，如果同一属性上同时存在多种索引而规划器未自动选中 `TEXT` 索引，可以通过 `USING TEXT INDEX d:Drug(name)` 手动指定。

---

## 三、如何通过索引提示（Index Hints）手动干预？

当 `PROFILE` 明确证实规划器没有选择最合适的索引时，可以使用 **`USING`** 关键字在 Cypher 查询中添加索引提示，强制规划器按你的要求执行。

### 1. 索引提示的核心语法
索引提示必须写在 **`MATCH` 子句之后、`WHERE` 子句之前**：

```cypher
// 1. 基础节点索引提示：指定使用某个标签和属性的索引
USING INDEX 变量名:标签(属性名)

// 2. 强制使用索引查找（Index Seek），比宽泛的索引扫描更严格
USING INDEX SEEK 变量名:标签(属性名)

// 3. 在 Neo4j 5 中显式指定索引类型（RANGE / TEXT / POINT）
USING [RANGE | TEXT | POINT] INDEX 变量名:标签(属性名)

// 4. 针对关系（边）属性的索引提示
USING [RANGE | TEXT | POINT] INDEX 关系变量名:关系类型(属性名)
```

### 2. 三种典型实战用法

#### 用法一：多条件查询时强制指定最优起始索引
针对前面药物与临床试验的查询，强制要求规划器从 `:Drug(name)` 索引开始查找：

```cypher
MATCH (d:Drug)-[:HAS_TRIAL]->(ct:ClinicalTrial)
USING INDEX d:Drug(name)
WHERE d.name = 'Imatinib' AND ct.phase = 'Phase III'
RETURN d.name, ct.nct_id
```
添加提示后再次运行 `PROFILE`，执行计划就会切换为从 `d:Drug(name)` 执行 `NodeIndexSeek`，`DB Hits` 会显著下降。

#### 用法二：显式指定具体类型的索引
当同一个属性存在多种索引时，强制指定使用 `TEXT` 索引来加速字符串包含匹配：

```cypher
MATCH (d:Drug)
USING TEXT INDEX d:Drug(name)
WHERE d.name CONTAINS 'mab'
RETURN d.name
```

#### 用法三：同时指定多个变量的索引提示
如果确实需要从模式两端各自通过索引定位后再合并，可以对不同变量分别添加 `USING INDEX`（注意：同一个变量只能指定一个提示；同时强制两个起点会在执行计划中引入连接算子 `NodeHashJoin`，需通过 `PROFILE` 确认性能确实有所提升）：[[看懂 Cypher 执行计划：什么时候该从模式两端同时走索引]]

```cypher
MATCH (d:Drug)-[:HAS_TRIAL]->(ct:ClinicalTrial)
USING INDEX d:Drug(name)
USING INDEX ct:ClinicalTrial(nct_id)
WHERE d.name = 'Imatinib' AND ct.nct_id = 'NCT00001'
RETURN d, ct
```

### 3. 使用索引提示的限制与工程警示
1. **语法位置与谓词限制**：`USING` 只能放在 `MATCH` 之后，不能用于 `OPTIONAL MATCH`；且所对应的 `WHERE` 条件必须是索引原生支持的谓词（如 =、`>`、`<`、`IN`、`STARTS WITH`、`IS NOT NULL`，或 `TEXT` 索引支持的 `CONTAINS` 和 `ENDS WITH`）。
2. **避免滥用硬编码提示**：索引提示属于高级调优手段。因为数据库中的数据分布会随时间变化（例如某类原本只有 10 个节点的实体，半年后可能增长到 1000 万个），硬编码索引提示会让规划器失去根据最新数据统计信息动态调整执行计划的能力。**只有在通过 `PROFILE` 实测确认规划器选错索引，且你明确掌握当前数据分布特征时，才应当使用索引提示。**

---

## 四、总结

在 Neo4j 生产级索引工程中，合理的数据结构设计与精准的执行监控相辅相成：
1. 对于高频固定组合的查询条件，在库内建立**复合索引**，将多列属性联合排序后直接映射到实体 ID；
2. 习惯性使用 **`EXPLAIN` 与 `PROFILE`** 核查实际执行计划与 `DB Hits`，及时发现全表扫描、错选起始索引或错选索引类型的问题；
3. 在确有必要时，通过 **`USING INDEX`** 提示精确纠偏，同时保持对后续数据规模演进的持续关注。