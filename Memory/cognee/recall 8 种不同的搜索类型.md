


### 一句话概括

`recall()` 就是你问 cognee 问题时真正走的那扇门。它不是"一种"搜索方式,而是一个**调度员**——你一问问题,它先判断"这个问题应该用哪种搜法最合适",然后再去真正执行搜索。你可以让它自己判断,也可以自己明确指定搜法,跳过调度这一步。

---

### 一、自动路由:不是"3条规则",而是一张"打分表"

**比喻**:你去医院挂号,前台护士(路由器)不是医生,她不负责看病,只负责"你这个症状听起来该挂哪个科"。她手里有一张清单:"说'疼'可能是外科,说'拉肚子'可能是消化科"……每条线索都给对应科室加点分,最后哪个科室分数最高,就把你分诊过去。

**专业解析**,代码在 [query_router.py](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:49):这是一个**纯正则表达式打分器,零 LLM 调用**。我得先纠正一下你贴的内容里的一个说法——它说"只有三条规则(deliberately narrow, only three rules)",但我数了一下实际代码,**远不止三条,而是接近 15 条正则规则,覆盖了 8 种不同的搜索类型**:

- 一看到 `MATCH` 、`RETURN` 这种 Cypher 语法开头 → 判给 `CYPHER`(权重 10,给得最高,因为这种特征几乎不会认错)
- 一看到"coding rules"、"lint"、"refactor"之类的词 → 判给 `CODING_RULES`
- 整句话被双引号包起来 → 判给 `CHUNKS_LEXICAL`(逐字匹配)
- "summarize"、"tl;dr"、"overview" → 判给 `GRAPH_SUMMARY_COMPLETION`
- "why"、"explain"、"step by step" → 判给 `GRAPH_COMPLETION_COT`(带推理链的那种)
- "how is X related to Y"、"connection"、"relationship" → 判给 `GRAPH_COMPLETION_CONTEXT_EXTENSION`
- "when"、"before/after"、年份数字(比如"1990s")、"between 2020 and 2023" → 判给 `TEMPORAL`

每一条命中的规则都会往对应的类型上加分,**最后谁分最高谁赢**([route_query():198-199](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:198))。还有个挺聪明的小设计——"否定词过滤"([_is_negated():39-43](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:39)):如果命中词前面 20 个字符内出现了"not"、"never"、"without"这种否定词,这条命中就**不算数**。比如你问"这两个人之间**没有**关系吧",虽然命中了"relationship"这个词,但前面有"没有",系统就不会傻乎乎地把它判给"关系检索"。

**那"只有三条规则,大部分问题会落到默认值"这句话,对不对?** 规则数量上说错了(不是 3 条,是接近 15 条),但"大部分问题会落到默认值"这个结论,阴差阳错是对的——原因不是规则少,而是**赢家必须拿够 2 分才算数**([`_DEFAULT_BASE_SCORE = 2.0`](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:150))。像"你好吗""帮我查一下合同"这种日常问句,根本不会命中任何一条正则,自然就没有分,直接走默认值 `HYBRID_COMPLETION`。所以"大部分落到默认"是真的,但原因是"大部分问题根本不含那些关键词特征",不是"规则表故意写得很窄"。

---

### 二、session_id 怎么影响"去哪查"

**比喻**:你有个私人小本本(session 缓存,记着你这次对话刚聊过的内容),还有个大图书馆(永久知识图谱)。你问问题时,系统先翻一下小本本"这事儿我们刚聊过吗",翻到了就直接回答,不用跑去图书馆;翻不到才去图书馆。

**专业解析**,代码在 [recall.py:454-479](https://claude.ai/epitaxy/cognee/api/v1/recall/recall.py:454):这里其实分三种情况,不是笼统的"先查 session 再查 graph":

1. **只给了 `session_id`,没给 `datasets` 也没给 `query_type`**:查小本本(session)+ 图书馆(graph),而且**小本本命中了就直接拿这个答案,不会再去翻图书馆**(代码里叫 `auto_fallthrough=True`)。
2. **给了 `session_id`,但同时还指定了 `datasets` 或 `query_type`**:两边都查,**不会短路**——小本本和图书馆的结果都会被用上,不是"翻到就停"。
3. **压根没给 `session_id`**:只查图书馆(graph),小本本这个选项根本不参与。

所以"session-aware,可能先查缓存再 fallthrough 到图谱"这句话方向是对的,但实际触发条件比这更细——只有"单纯只给了 session_id,什么都没多给"的最简单情况,才会出现"命中就短路、不用再查图"的效果。

---

### 三、默认是"图谱检索",不是"查个相似度就完事"——但这里有个你贴的内容完全没提到的隐藏机关

**比喻**:默认搜法 `HYBRID_COMPLETION` 像是"既看文件内容、也看人物关系网"的综合查案方式。但系统还留了一道"安检口"——如果你的具体查询条件跟"综合查案"这套流程不兼容,系统会不声不响地把你**偷偷换成**另一种更纯粹的"只看关系网"的查法(`GRAPH_COMPLETION`),而且不会特意告诉你换了。

**专业解析**,代码在 [get_retriever_output.py:23-43](https://claude.ai/epitaxy/cognee/modules/search/methods/get_retriever_output.py:23) 的 `_effective_search_type()` 和 [hybrid_deferral.py](https://claude.ai/epitaxy/cognee/modules/search/methods/hybrid_deferral.py):

即使路由器(或者你自己)选定了 `HYBRID_COMPLETION`,系统还会再做一次"兼容性检查"([hybrid_deferral_reason():57](https://claude.ai/epitaxy/cognee/modules/search/methods/hybrid_deferral.py:57)),遇到下面任何一种情况,就会把它**临时降级成 `GRAPH_COMPLETION`**:

- 你传了一个"自定义节点类型"的过滤条件(`node_type` 不是默认的 `NodeSet`)
- 你传了 `neighborhood_depth`(邻域检索深度)
- 你传了 `feedback_influence > 0`(要用上用户反馈权重)
- 图里连 `DocumentChunk_text`(存文档片段向量的那个集合)都还没建出来

换句话说,"HYBRID_COMPLETION 是兜底方案,大部分情况走它"这句话是对的,**但只对"什么特殊参数都没传"的最简单调用成立**——你一旦用了稍微高级一点的参数,系统会在你不知情的情况下把你切到另一条路上去。这是你贴的内容完全没有提到的一层。

---

### 四、结果上都贴了"来源标签"

**比喻**:每份检索结果出来,都像是盖了个章——告诉你这份材料是从哪个档案柜翻出来的。

**专业解析**:`recall()` 返回的每条结果都带一个 `_source` 字段(docstring 明确写了,[recall.py:384](https://claude.ai/epitaxy/cognee/api/v1/recall/recall.py:384)),常见取值有 `"graph"`(来自永久知识图谱)、`"session"`(来自这次对话的缓存)、`"trace"`(agent 执行轨迹)、`"session_context"`(会话指导性信息)等——这样你拿到一堆混在一起的结果时,能分清楚"这条是刚才聊天时顺手记下的,那条是很早以前存进图谱里的"。这部分你贴的内容说得对,没有问题。

---

### 总结一下这次的修正点

| 原文说法                            | 实际情况                                                                       |                                                                                                                   |
| ------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| "路由表只有三条规则"                     | 接近 15 条正则规则,覆盖 8 种搜索类型,只是大部分日常问句凑不够 2 分门槛,所以看起来像"很少生效"                     |                                                                                                                   |
| "HYBRID_COMPLETION 是兜底,常见情况都走它" | 对,但有个没提到的"安检口"——某些参数组合会让它被悄悄换成 `GRAPH_COMPLETION`,调用者毫无感知                  |                                                                                                                   |
| "session-aware,命中就 fallthrough" | 对,但只在"只给 session_id、什么都不额外指定"这一种情况下才会真的短路;一旦加了 datasets 或 query_type,两边都会查 |                                                                                                                   |
| "每条结果带来源标签"                     | 完全正确                                                                       | 代码在 [query_router.py:49-147](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:49),完整的 `_RULES` 列表里: |
|                                 |                                                                            |                                                                                                                   |
|                                 |                                                                            |                                                                                                                   |

### 1. Cypher 语法 → `CYPHER`,权重 10

```python
# query_router.py:51-55
(
    re.compile(r"(^MATCH\s|^RETURN\s|^CREATE\s|^MERGE\s|--\(|\)--)"),
    SearchType.CYPHER,
    10.0,
),
```

匹配"句首是 `MATCH` /`RETURN` /`CREATE` /`MERGE` "或者出现 Cypher 画边的符号 `--(`、`)--`。10 分是整张表里权重最高的,其他规则都没有超过 8 分的。

### 2. "coding rules"、"lint"、"refactor" → `CODING_RULES`

```python
# query_router.py:57-64
(
    re.compile(
        r"\b(coding rules?|code review|best practice|lint(ing|er)?|refactor(ing)?)\b",
        re.IGNORECASE,
    ),
    SearchType.CODING_RULES,
    5.0,
),
```

注意实际能命中的词比我上次说的更多:`coding rule(s)`、`code review`、`best practice`、`lint`/`linting`/`linter`、`refactor`/`refactoring`,权重 5。(代码里紧接着还有一条权重 1 的辅助规则,专门抓 `def` 、`async` 、`.py`这类代码片段特征,[65-72行](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:65),权重较低,算是"看起来像代码但没明说"的弱信号。)

### 3. 双引号包裹的整句 → `CHUNKS_LEXICAL`

```python
# query_router.py:74-78
(
    re.compile(r'^"[^"]+"$'),
    SearchType.CHUNKS_LEXICAL,
    8.0,
),
```

这条正则要求**从头到尾**都被一对双引号包住(`^"..."$`),不是"句子里有引号"就算,是"整句话就是一个引号短语"才算,权重 8。

### 4. "summarize"、"tl;dr"、"overview" → `GRAPH_SUMMARY_COMPLETION`

```python
# query_router.py:85-92
(
    re.compile(
        r"\b(summarize|summary|overview|outline|tl;?dr|gist|main points?|key takeaways?|high.?level)\b",
        re.IGNORECASE,
    ),
    SearchType.GRAPH_SUMMARY_COMPLETION,
    5.0,
),
```

实际覆盖的词比我概括的多:`summarize`/`summary`、`overview`、`outline`、`tl;dr`、`gist`、`main point(s)`、`key takeaway(s)`、`high level`/`high-level`,权重 5。

### 5. "why"、"explain"、"step by step" → `GRAPH_COMPLETION_COT`

```python
# query_router.py:94-98
(
    re.compile(r"\b(why|explain|reasoning|step.by.step|chain of thought)\b", re.IGNORECASE),
    SearchType.GRAPH_COMPLETION_COT,
    4.0,
),
```

权重 4。另外还有一条附加规则专门抓"because"、"therefore"、"consequently"这类表示因果推理的连接词,[99-103行](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py:99),权重只有 2,属于比较弱的辅助信号。

### 6. "how is X related to Y"、"connection"、"relationship" → `GRAPH_COMPLETION_CONTEXT_EXTENSION`

这条我上次其实简化了,实际代码里是**三条规则**叠加打分的,不是一条:

```python
# query_router.py:105-112,权重5
re.compile(r"\b(how (is|are|does|do)\s+\w+\s+(related|connected|linked))\b", re.IGNORECASE)

# query_router.py:113-120,权重5
re.compile(r"\b(what (connects|links|ties)|path between|degree of separation)\b", re.IGNORECASE)

# query_router.py:121-125,权重3(最弱的兜底词)
re.compile(r"\b(connection|relationship|related to|linked to)\b", re.IGNORECASE)
```

如果一句话同时命中多条(比如又出现"how is X related to Y"又出现"relationship"),分数是**累加**的,5+3=8 分,比单独命中任何一条都更有把握。

### 7. "when"、"before/after"、年份数字、"between 2020 and 2023" → `TEMPORAL`

同样是**四条规则**叠加,不是一条:

```python
# query_router.py:127-131,权重3
re.compile(r"\b(when|before|after|during|since|until)\b", re.IGNORECASE)

# query_router.py:132-136,权重4
re.compile(r"\b(timeline|chronolog|era|decade|century)\b", re.IGNORECASE)

# query_router.py:137-141,权重3(裸年份,比如"1990s"或"2023")
re.compile(r"\b\d{4}s?\b")

# query_router.py:142-146,权重6(专门抓"between 2020 and 2023"这种明确区间,给分最高)
re.compile(r"\bbetween\s+\d{4}\s+and\s+\d{4}\b", re.IGNORECASE)
```

值得一提:这四条都给了 `TEMPORAL`,如果一句话里又有"when"又有具体年份,比如"when did this happen in 2023",会同时命中第 1 条和第 3 条,3+3=6 分——这也是为什么我上次说"TEMPORAL"类型比较容易触发,因为它覆盖的信号最多最细。

---

**一句话验证方法**:你可以自己打开 [cognee/api/v1/recall/query_router.py](https://claude.ai/epitaxy/cognee/api/v1/recall/query_router.py) 这个文件,从第 49 行的 `_RULES: list[...] = [` 一直往下看到第 147 行的 `]`,我上面列的每一条都能原样对上,顺序也完全一致。


全部用代码核实过了,挨个讲清楚每种搜法"数据存在哪、写的时候怎么处理、查的时候怎么处理"。因为这 7 条规则对应的类型,加上没撞上任何规则时的默认值 `HYBRID_COMPLETION`,正好是 8 种——`HYBRID_COMPLETION` 和 `TEMPORAL` 之前几轮已经讲得很细了,这里简单带一句,重点讲另外 6 种。

---

### 1. `CYPHER` —— 压根没有专属存储,直接"裸查"图数据库

**比喻**:这就像你直接拿着图书馆的后台管理员密码,跳过所有检索系统,自己写 SQL 去数据库里扒数据。

**存**:什么都不存,它用的就是 cognify 阶段早就写进图数据库(Ladybug/Neo4j)里的全部节点和边,没有专门为它建任何表或集合。

**取**:[cypher_search_retriever.py:57](https://claude.ai/epitaxy/cognee/modules/retrieval/cypher_search_retriever.py:57) 一行代码——`graph_engine.query(你写的Cypher字符串)`,原样执行,原样把结果行返回给你。它甚至**不经过 LLM**:`get_context_from_objects` 和 `get_completion_from_context` 两个方法都直接 `return None`([cypher_search_retriever.py:83,107](https://claude.ai/epitaxy/cognee/modules/retrieval/cypher_search_retriever.py:83))——这是唯一一个"纯数据库查询,不找 AI 帮忙组织语言"的搜法。

---

### 2. `CODING_RULES` —— 图里一个专门的"规则标签柜"

**比喻**:公司有个专门的"团队规范墙",上面贴满了小卡片(每条编码规范一张),每张卡片还钉了一根线,牵回最初提出这条规范的那次聊天记录。

**存**:[coding_rule_associations.py](https://claude.ai/epitaxy/cognee/tasks/codingagents/coding_rule_associations.py) 里的 `add_rule_associations()` 干了四件事:

1. 让 LLM 把对话内容结构化成一条条 `Rule`(规则文本)。
2. 把这些 `Rule` 统一挂到一个**名字固定生成 ID** 的 `NodeSet` 标签上([119行](https://claude.ai/epitaxy/cognee/tasks/codingagents/coding_rule_associations.py:119):`uuid5(NAMESPACE_OID, name=rules_nodeset_name)`)——这意味着只要标签名字一样(默认叫 `coding_agent_rules`),不管什么时候写,都会挂到同一个柜子里,不会重复开柜子。
3. 拿这段原文去**向量库的 `DocumentChunk_text` 集合里反查**,找到最匹配的原始 chunk,打一条叫 `rule_associated_from` 的边,把规则和它的"出处"连起来([58-85行](https://claude.ai/epitaxy/cognee/tasks/codingagents/coding_rule_associations.py:58))。
4. 最后 `add_data_points` 把规则写进图+向量双库。

**取**:[coding_rules_retriever.py:23-31](https://claude.ai/epitaxy/cognee/modules/retrieval/coding_rules_retriever.py:23) ——完全不做任何相似度打分,就是拿着标签名字(默认 `coding_agent_rules`)直接把这个柜子里**所有**卡片的文字原样掏出来,是"全量拉取",不是 Top-K 检索,也不经过 LLM 二次处理。

---

### 3. `CHUNKS_LEXICAL` —— 不单独存,临时在内存里现算

**比喻**:这不是去图书馆的检索系统里查,而是有人把全馆的书**全部搬到你桌子上**,现场一本本翻,数关键词出现了几次。

**存**:它**没有专属存储**,复用的就是 cognify 阶段 `extract_chunks_from_documents`/`add_data_points` 早就写进图数据库的普通 `DocumentChunk` 节点,没有另外建索引。

**取**,[lexical_retriever.py:46-89](https://claude.ai/epitaxy/cognee/modules/retrieval/lexical_retriever.py:46):第一次查询时,`initialize()` 会把图里**所有** `type=DocumentChunk` 的节点一次性读到 Python 内存里(`get_filtered_graph_data`),现场分词、现场算 BM25 需要的统计量(每个词的 IDF、chunk 平均长度),缓存在内存字典里。之后每次查询,就是纯 Python 代码跑一遍 Okapi BM25 公式([bm25_retriever.py:89-104](https://claude.ai/epitaxy/cognee/modules/retrieval/bm25_retriever.py:89)),**完全不碰向量数据库**,是"一次性全量搬进内存 + 现算分数"的笨办法,不是数据库原生的全文检索功能。

---

### 4. `GRAPH_SUMMARY_COMPLETION` —— 存储跟 `GRAPH_COMPLETION` 一样,只是查完之后多磨一道"再总结"

**比喻**:别人帮你查完一堆资料交给你(跟 `GRAPH_COMPLETION` 一模一样的检索过程),但这次多了个秘书,把这堆资料**重新读一遍、帮你写成一段摘要**再给你。

**存**:**没有专属存储**,和 `GRAPH_COMPLETION` 共用同一套图数据库三元组 + 向量库里的 `*_text` 集合。

这里要纠正一个容易产生的误解——它的名字里带"Summary",很容易让人以为用的是 cognify 阶段**提前算好、存进库里**的摘要(就是 `summarize_text` 这个 pipeline 任务产出的 `TextSummary` 节点)。但实际代码[graph_summary_completion_retriever.py:53-73](https://claude.ai/epitaxy/cognee/modules/retrieval/graph_summary_completion_retriever.py:53)显示:它是先完整走一遍父类 `GraphCompletionRetriever` 的三元组检索,把结果转成文字之后,**现场再发一次 LLM 请求**(用 `summarize_search_results.txt` 这个提示词)把这段文字压缩成摘要——是**查询时临时生成的摘要**,不是去读库里存好的那种。(那种"预先算好存库里"的摘要,是另一个完全独立的 `SUMMARIES` 搜索类型在用,别搞混。)

---

### 5. `GRAPH_COMPLETION_COT` —— 存储原封不动,查的时候变成"多轮审问"

**存**:[graph_completion_cot_retriever.py:37](https://claude.ai/epitaxy/cognee/modules/retrieval/graph_completion_cot_retriever.py:37) 显示它是 `GraphCompletionRetriever` 的子类,存储**跟 `GRAPH_COMPLETION` 完全一样**,没有新增任何专属的库或集合。

**取**:区别全在"查"这一步——默认最多跑 **4 轮**(`max_iter`)"提问→验证→追问"的循环:每一轮都重新去图里检索一次,再让 LLM 判断"这个答案够不够有把握",不够就生成一个追问,再查一轮。相当于普通检索是"问一次就给答案",这个是"反复刨根问底四次才给最终答案"。

---

### 6. `GRAPH_COMPLETION_CONTEXT_EXTENSION` —— 存储也不变,查的时候变成"滚雪球式扩圈"

**存**:[graph_completion_context_extension_retriever.py:15](https://claude.ai/epitaxy/cognee/modules/retrieval/graph_completion_context_extension_retriever.py:15) 同样是 `GraphCompletionRetriever` 的子类,存储**跟 `GRAPH_COMPLETION` 完全一样**。

**取**:默认跑 **4 轮**(`context_extension_rounds`)——第一轮正常检索一遍,后面每一轮都在**上一轮已经捞到的上下文基础上**继续往外扩一层图邻域,一轮轮把上下文滚雪球似地堆大,最后拿累积出来的全部内容喂给 LLM。跟上面的 COT 不一样的地方在于:COT 是"反复验证、不满意就追问",这个是"不验证,但每轮都主动把检索范围扩大"。

---

### 已经讲过的两个,简单带一句

- **`HYBRID_COMPLETION`(默认值)**:之前详细讲过——`HybridRetriever` 并发跑多条检索"车道"(chunk 向量检索、实体邻域、事实三元组),合并后一起喂给 LLM,存储上同时用到图数据库和向量库好几个集合。
- **`TEMPORAL`**:前几轮刚讲完——存储是图数据库里专门的 `Timestamp`/`Event`/`Interval` 节点(只有开了 `temporal_cognify=True` 才会有),查询时先让 LLM 把问题里的时间范围抽出来,再去图里按时间区间过滤。

---

### 一张表总结"存在哪、怎么写、怎么取"

|搜索类型|数据存在哪|写入方式|取出方式|
|---|---|---|---|
|CYPHER|复用已有图数据库|无专属写入|原始 Cypher 直接执行|
|CODING_RULES|图里的 NodeSet 规则柜 + 向量库出处反查|LLM 抽规则→挂固定 ID 的 NodeSet→反查向量库建出处边|按标签全量拉取,不打分|
|CHUNKS_LEXICAL|复用已有图数据库(DocumentChunk 节点)|无专属写入|全量读进内存,现算 BM25|
|GRAPH_SUMMARY_COMPLETION|复用 GRAPH_COMPLETION 的图+向量库|无专属写入|先正常检索,再临时调 LLM 摘要一次|
|GRAPH_COMPLETION_COT|复用 GRAPH_COMPLETION 的图+向量库|无专属写入|多轮"检索+验证+追问"循环(默认4轮)|
|GRAPH_COMPLETION_CONTEXT_EXTENSION|复用 GRAPH_COMPLETION 的图+向量库|无专属写入|多轮"滚雪球扩邻域"(默认4轮)|
|TEMPORAL|图里专属的 Timestamp/Event/Interval 节点|需要 `temporal_cognify=True` 专门写|先抽时间范围,再按区间过滤|
|HYBRID_COMPLETION(默认)|图数据库+向量库多个集合|cognify 默认流程写入|并发多车道检索后合并|