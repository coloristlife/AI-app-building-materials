ontology 机制实际上有三条独立的路径:① cognify() 主流程里,用本地 ontology 文件给 LLM 抽取结果做"校正/过滤";② 直接把一个现成的 RDF 知识库导入成图谱(不经过 LLM);③ 纯粹的 ontology 文件上传/管理 API。下面按这三条路径分别把函数调用链和每个函数的实现方法列出来。

---

## 一、主流程:cognify() 里怎么用 ontology 校正 LLM 抽取结果

### 完整调用链

```
cognify()                                              [cognify.py:106]
  │ 先把 config 解析成"resolver 对象 + mode 字符串"     [cognify.py:350-357]
  ├─> get_configured_ontology_resolver(config)         [get_default_ontology_resolver.py:20]
  │     └─> (没传config时) get_ontology_resolver_from_env()  [同文件:59]
  │           └─> RDFLibOntologyResolver(...)          [RDFLibOntologyResolver.py:43]
  │                 └─> build_lookup()                  [同文件:209]
  ├─> get_configured_ontology_mode(config)             [get_default_ontology_resolver.py:45]
  │
  ├─> get_default_tasks(config=config, ...)            [cognify.py:381]
  │     └─> Task(extract_graph_and_summarize, config=config, ...)  [cognify.py:509-517]
  │
  ▼ (pipeline跑到这一步)
extract_graph_and_summarize()                          [extract_graph_and_summarize.py:12]
  └─> extract_graph_from_data(config=config, ...)      [同文件:23]
        │
        ├─> extract_content_graph(...)  ← LLM抽取,这步跟ontology无关
        │
        ├─> get_configured_ontology_resolver(config)   [extract_graph_from_data.py:238]
        ├─> get_configured_ontology_mode(config)       [同文件:239]
        │
        └─> integrate_chunk_graphs(ontology_resolver, ontology_mode, ...)  [同文件:243]
              │
              └─ (resolver不是None时) ──>
                 construct_data_points_and_edges_with_ontology()   [construct_data_points_and_edges_with_ontology.py:408]
                   │
                   ├─> canonicalize_extracted_graphs()              [同文件:217]
                   │     ├─> ensure_ontology_usable_in_strict_mode() [同文件:54]
                   │     ├─> _find_ontology_matches_for_extracted_graphs()  [同文件:93]
                   │     │     └─> _find_ontology_match()           [同文件:67]
                   │     │           └─> ontology_resolver.get_subgraph()   ← 具体实现在 RDFLibOntologyResolver.get_subgraph() [RDFLibOntologyResolver.py:267]
                   │     │                 └─> find_closest_match()  [同文件:250]
                   │     │                       └─> matching_strategy.find_match()  ← FuzzyMatchingStrategy实现 [matching_strategies.py:34]
                   │     └─> _canonicalize_extracted_graph()        [同文件:133]   ← 真正做"改名字/合并/丢弃"的函数
                   │
                   ├─> construct_data_points_and_edges()   ← 普通的图构建,跟之前几轮讲过的函数是同一个
                   │
                   └─> add_ontology_data_points_and_edges()         [同文件:366]
                         ├─> _add_ontology_data_points()             [同文件:292]
                         │     └─> _mark_existing_ontology_data_point()  [同文件:275]
                         └─> _add_ontology_edges()                   [同文件:335]
```

### 逐个函数拆解

**`get_configured_ontology_resolver` / `get_configured_ontology_mode`**([get_default_ontology_resolver.py:20-56](https://claude.ai/epitaxy/cognee/modules/ontology/get_default_ontology_resolver.py:20))  
技术要点:这两个函数做的事情很简单——"配置优先级裁决"。如果调用时传了 `config` 参数(字典里带 `ontology_config`),就直接用里面的 `ontology_resolver`/`ontology_mode`,哪怕是 `None`(代码里 `config is not None` 分支直接 `return` 结果,不会掉到环境变量分支去);如果没传 `config`,才去读环境变量(`ONTOLOGY_FILE_PATH`/`ONTOLOGY_RESOLVER`/`MATCHING_STRATEGY`/`ONTOLOGY_MODE`)。这里有一处明确的安全检查:如果环境变量配好的模式是 `strict`,会立刻调用 `ensure_ontology_usable_in_strict_mode(resolver)`([同文件:40](https://claude.ai/epitaxy/cognee/modules/ontology/get_default_ontology_resolver.py:40))——目的是在"流水线真正开始跑之前"就把"ontology文件路径打错导致读出空ontology"这种情况拦下来,而不是等流水线跑到一半、把整个图都删空了才发现。

**`get_ontology_resolver_from_env`**([同文件:59-96](https://claude.ai/epitaxy/cognee/modules/ontology/get_default_ontology_resolver.py:59))  
技术要点:这是个工厂函数,目前只支持一种组合——resolver类型必须是 `"rdflib"`,匹配策略必须是 `"fuzzy"`。如果 `ontology_file_path` 里有逗号,就按逗号切分成多个文件路径的列表(支持同时加载多个本体文件)。不满足这个固定组合就直接抛 `EnvironmentError`——没有任何降级或静默跳过的逻辑。

**`RDFLibOntologyResolver.__init__`**([RDFLibOntologyResolver.py:43-131](https://claude.ai/epitaxy/cognee/modules/ontology/rdf_xml/RDFLibOntologyResolver.py:43))  
技术要点:这个构造函数要处理很多种输入形式——单个文件路径字符串、文件路径列表、单个文件对象(有 `.read()` 方法的)、文件对象列表。核心逻辑是把所有输入都汇总进同一个 `rdflib.Graph()` 对象里。对"文件对象"这种情况(比如API上传的文件),它调用 `_parse_file_object`,这个函数会按"候选格式列表"(从文件名猜、从 content-type 猜、最后再按固定的 `FALLBACK_FORMATS` 顺序)依次尝试 `Graph().parse(data=content, format=rdf_format)`,一旦某种格式解析成功就把这部分三元组(triple)并进主图里,不再往下试——这是一种"猜测式多格式兜底解析"。任何一个文件加载失败只是记警告日志(`logger.warning`),不会让整个构造函数失败,只有"一个文件都没加载成功"才会报错。

**`build_lookup`**([同文件:209-244](https://claude.ai/epitaxy/cognee/modules/ontology/rdf_xml/RDFLibOntologyResolver.py:209))  
技术要点:这是把 RDF 图转换成两个普通字典的预处理步骤——`classes`(所有 `rdf:type owl:Class` 的节点)和 `individuals`(所有"类型是某个class"的节点)。字典的 key 是 `_uri_to_key()` 算出来的"归一化名字"(取 URI 里 `#` 或最后一个 `/` 之后的部分,转小写、空格转下划线),value 是原始 URI。这一步是一次性的预处理,后面所有的模糊匹配都只在这两个字典的 key 集合里查找,不会每次都重新扫一遍 RDF 图——这是典型的"建索引换查询速度"的做法。

**`FuzzyMatchingStrategy.find_match`**([matching_strategies.py:34-53](https://claude.ai/epitaxy/cognee/modules/ontology/matching_strategies.py:34))  
技术要点:先查精确匹配(`name in candidates`),查不到才退到用 Python 标准库 `difflib.get_close_matches` 做模糊匹配,`cutoff=0.8`(相似度低于80%就算不匹配,返回 `None`)。注意:这不是什么向量语义相似度,是纯字符串编辑距离层面的相似度(`difflib` 内部是基于最长公共子串的序列比对算法),所以像"公司"和"企业"这种同义词但字面完全不像的词,是匹配不上的。

**`RDFLibOntologyResolver.get_subgraph`**([同文件:267-348](https://claude.ai/epitaxy/cognee/modules/ontology/rdf_xml/RDFLibOntologyResolver.py:267))  
技术要点:这是核心的图遍历函数,用的是标准的**广度优先搜索(BFS)**,`deque` 做队列。先用 `find_closest_match` 找到起点节点,然后从这个节点开始一圈一圈往外扩:如果是在找"个体"(`individuals`),先找它的 `rdf:type` 父类;不管找什么,都会找 `rdfs:subClassOf` 父类(这两类边都标记成 `"is_a"` 关系);然后再遍历图里所有的 `owl:ObjectProperty`(对象属性,即两个实体之间的关系),把起点节点作为主语能连到的所有宾语都抓进来。每找到一个新节点就塞进队列,直到队列空了为止——也就是说返回的不是"一条路径",而是"从起点出发能连通的整个子图"。`directed` 参数控制要不要反向也遍历(即起点作为宾语的那些三元组)。

**`canonicalize_extracted_graphs` / `_canonicalize_extracted_graph`**([construct_data_points_and_edges_with_ontology.py:217](https://claude.ai/epitaxy/cognee/modules/ontology/construct_data_points_and_edges_with_ontology.py:217) / [133](https://claude.ai/epitaxy/cognee/modules/ontology/construct_data_points_and_edges_with_ontology.py:133))  
技术要点:这是整个 ontology 机制里最关键的一步,在"构图之前"对 LLM 抽取出来的原始 `KnowledgeGraph`(节点+边,还只是内存里的 pydantic 对象,还没变成 DataPoint)做三件事:

1. **改名字**——如果某个节点的 `type` 匹配上了 ontology 里的某个 class,就把 `node.type` 替换成 ontology 里的"标准名字"(`canonical_name`);`name` 匹配上了 individual 同理替换 `node.name`。
2. **合并重复节点**——如果两个不同的抽取节点都被匹配成同一个 ontology 实体(比如LLM在两段文字里分别抽出"苹果公司"和"Apple Inc",但两个都模糊匹配到同一个 ontology 个体),后出现的那个节点会被标记为"被合并的",它身上的边会被重新接到"先出现的那个存活节点"上(`surviving_node_id_by_collapsed_node_id` 这个字典记录"谁被谁替代了")。
3. **严格模式下丢弃节点**——只有 `strict=True` 时才会真的删节点:一个节点只要 `type` 或 `name` 任一个匹配上了 ontology,就保留;两个都没匹配上才丢弃,丢弃节点的同时把它牵连的边也一并删掉。`annotate`(默认)模式下这一步完全不会删东西,只做前两件事(改名字、合并)。

值得注意的技术细节:这里对"匹配结果"做了去重缓存——`_find_ontology_matches_for_extracted_graphs` 先把本批次所有 chunk 里出现过的"(类别,归一化名字)"组合去重后只查一次 ontology(`lookup_key in ontology_match_lookup` 判断,[同文件:111](https://claude.ai/epitaxy/cognee/modules/ontology/construct_data_points_and_edges_with_ontology.py:111)),避免同一个名字在多个 chunk 里重复出现时,反复调用耗时的 BFS 遍历。

**`add_ontology_data_points_and_edges`**([同文件:366-406](https://claude.ai/epitaxy/cognee/modules/ontology/construct_data_points_and_edges_with_ontology.py:366))  
技术要点:前面 `canonicalize` 只是改了 LLM 抽取节点的名字,这一步才是真正地把 ontology 本体里的"周边节点"(比如起点的父类、父类的父类、相关的对象属性目标)也当作正式的 `Entity`/`EntityType` 对象加进最终要存库的数据集合里,并打上 `ontology_valid=True`、`ontology_uri=...` 这两个标记字段。`added_ontology_root_keys` 这个 `set` 保证"同一个 ontology 子图不会因为在多个 chunk 里都匹配到而被重复添加"。`_mark_existing_ontology_data_point`([同文件:275](https://claude.ai/epitaxy/cognee/modules/ontology/construct_data_points_and_edges_with_ontology.py:275))处理的是另一种情况:如果这个 ontology 节点本来就已经作为 LLM 抽取结果存在(已经在 `data_points_by_id` 里了),就不新建一份,只是在已有对象上补上 `ontology_valid`/`ontology_uri` 这两个字段——避免同一个实体在图里出现两份。

---

## 二、独立路径:直接导入现成的 RDF 知识库(不经过LLM)

这条路径和上面完全不相关,是 `cognee/modules/ontology/rdf_xml/rdf_ingest.py` 提供的另一个功能:把一份外部 RDF/OWL 文件(T-Box类定义 + A-Box实例数据)原样转换成 cognee 的图,**不做任何模糊匹配和改名**,节点身份直接用 RDF 的 URI 算(`Entity.id_for(str(ind_uri))`),保证同一个 URI 重复导入是幂等的。

```
ingest_rdf(source, ctx)                        [rdf_ingest.py:246]
  ├─> load_rdf_graph(source)                   [同文件:88]  ← 复用 RDFLibOntologyResolver 的多格式解析能力
  ├─> build_graph_from_rdf(rdf_graph)          [同文件:206]
  │     ├─> _build_class_nodes()               [同文件:114]  ← owl:Class → EntityType
  │     ├─> _attach_subclass_relations()       [同文件:129]  ← rdfs:subClassOf → is_a边
  │     ├─> _build_individual_nodes()          [同文件:145]  ← rdf:type实例 → Entity
  │     ├─> _attach_extra_type_relations()     [同文件:165]
  │     └─> _build_object_property_edges()     [同文件:189]  ← 其余谓词 → 自定义边,带predicate_uri
  └─> add_data_points(data_points, custom_edges=..., ctx=ctx)   ← 复用标准入库函数
```

技术要点:它把"谓词 URI"转换成一个确定性的关系名(`rdf_<本地名>_<sha256前12位>`,[同文件:75-78](https://claude.ai/epitaxy/cognee/modules/ontology/rdf_xml/rdf_ingest.py:75)),用哈希值是为了避免不同命名空间下同名谓词互相冲突,同时把真正的谓词 URI 存进边的 `predicate_uri` 自定义属性里,供 `cognee/modules/graph/rdf/export.py` 反向导出用。只有"两端都在本次导入范围内的个体"之间的对象属性才会被转换成边——这是文档注释里明确写的范围限制([同文件:23-27](https://claude.ai/epitaxy/cognee/modules/ontology/rdf_xml/rdf_ingest.py:23))。

---

## 三、辅助路径:ontology 文件管理 API

`cognee/api/v1/ontologies/ontologies.py` 是一层纯粹的"文件存取"CRUD,跟上面两条匹配/构图逻辑完全不相关——`upload_ontology` 把上传的本体文件存到用户目录下,同时维护一份 `metadata` 字典记录 `ontology_key → 文件信息`的映射;`get_ontology_contents`/`delete_ontology` 按 key 读取/删除。它只是给前端/API 调用方一个"先把本体文件存起来,后面再通过 `ontology_file_path` 或显式传 `ontology_resolver` 来使用"的入口,本身不做任何解析或匹配。

---

**一句话总结三条路径的关系**:第一条路径是"让 ontology 去校正/约束 LLM 的抽取结果"(cognify 的核心用法,`ONTOLOGY_MODE` 控制宽严);第二条路径是"把 ontology 本身当成要导入的数据"(不需要 LLM);第三条只是文件托管。三者共享同一个 `RDFLibOntologyResolver` 做 RDF 解析,但触发方式和目的完全不同。