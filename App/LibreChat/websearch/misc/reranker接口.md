现在有了每个 provider 的完整请求/响应结构定义,可以逐一列清楚接口契约,并解释它们"机制不一样"具体体现在哪。

## 先明确一件事:代码怎么应对"每家 API 长得不一样"这个问题

四个 reranker(`JinaReranker`/`CohereReranker`/`RagApiReranker`/`InfinityReranker`)都继承同一个 `BaseReranker` 抽象类,对外**统一暴露同一个方法签名**:

```ts
rerank(query: string, documents: string[], topK?: number, metrics?: SearchMetrics): Promise<Highlight[]>
```

也就是说,不管你调用的是 Jina 还是 Cohere,外部调用方(`getHighlights()`)看到的都是"给我一个问题字符串 + 一堆文本块字符串 + 要几个结果",拿回来的也都是统一格式的 `{text, score}` 数组。**"每家背后机制不一样"这句话,指的正是 `rerank()` 方法内部——怎么把这个统一的输入,翻译成各家 API 各自要求的请求格式,再把各家格式迥异的返回值,翻译回统一的 `{text, score}`**。下面逐个拆解这层"翻译"。

---

## 1. Jina Reranker

**接口地址**:`https://api.jina.ai/v1/rerank`(默认,可用 `JINA_API_URL` 环境变量覆盖)

**认证方式**:HTTP Header 里带 `Authorization: Bearer <apiKey>`

**请求体(JSON)**:

```json
{
  "model": "jina-reranker-v2-base-multilingual",
  "query": "用户的问题",
  "top_n": 5,
  "documents": ["文本块1", "文本块2", "..."],
  "return_documents": true
}
```

注意 `model` 字段是**代码里写死的固定值**,不允许外部配置换模型。`return_documents: true` 这个开关很关键——它要求 Jina 在返回结果时**把原文一并带回来**,这样代码不用自己再去对照下标找原文。

**响应体**:

```ts
{
  model: string,
  usage?: { total_tokens: number },   // 仅用于统计,不影响排序逻辑
  results: [
    { index: number, relevance_score: number, document?: string | {text: string} }
  ]
}
```

**代码里怎么"翻译"回统一格式**([rerankers.ts:212-234](https://claude.ai/agents-main%202/src/tools/search/rerankers.ts:212))：因为请求时开了 `return_documents: true`,响应里每条结果自带 `document` 字段,代码优先直接用它;但 Jina 的 `document` 字段本身**可能是纯字符串,也可能是 `{text: string}` 这种对象**——所以代码里专门做了类型判断兼容两种情况;如果 `document` 字段压根没有,才退回用 `result.index` 去原始 `documents` 数组里按下标取。

---

## 2. Cohere Reranker

**接口地址**:`https://api.cohere.com/v2/rerank`(默认,可用 `COHERE_API_URL` 覆盖)

**认证方式**:同样 `Authorization: Bearer <apiKey>`

**请求体**:

```json
{
  "model": "rerank-v3.5",
  "query": "用户的问题",
  "top_n": 5,
  "documents": ["文本块1", "文本块2", "..."]
}
```

和 Jina 相比,**Cohere 的请求体里没有 `return_documents` 这个选项**——这正是"机制不一样"的第一处体现:Cohere 的 API 设计里,返回结果**永远只给下标,不会把原文带回来**。

**响应体**:

```ts
{
  results: [{ index: number, relevance_score: number }],
  id: string,
  meta?: { billed_units?: { search_units: number } }
}
```

**代码里怎么翻译**([rerankers.ts:312-319](https://claude.ai/agents-main%202/src/tools/search/rerankers.ts:312))：因为 Cohere 不返回原文,代码**只能**用 `result.index` 回原始 `documents` 数组里按下标取文本——这一步是**强制性**的,不像 Jina 那样有"优先用返回值、没有再退回下标"的双重路径。这也意味着:如果 Cohere 哪天返回了一个越界的 `index`,代码目前**没有做额外的边界检查**(不像下面要讲的 RagApi 那样有专门校验)。

---

## 3. RagApi Reranker(项目自建的内部服务)

这是三者里接口设计最"讲究"、也是代码里防护最严密的一个,因为它是自家服务,代码可以对它的契约做更细的约束。

**接口地址**:`{baseUrl}/v1/rerank`(`baseUrl` 来自配置,没有硬编码默认值——必须显式配置)

**认证方式**:**和前两家完全不同的机制**——不是固定的 API Key,而是每次调用前先执行一个 `tokenSupplier(signal)` 回调,**现场铸造一个短期有效的 JWT 令牌**,再用这个令牌走 `Authorization: Bearer <token>`。这是"机制不一样"最明显的一处:前两家是"你有一把长期有效的钥匙,直接开门",RagApi 是"每次进门前先去前台换一张当场生效、用完即弃的临时通行证"。

**请求体**:

```ts
{
  profile: string,        // 比如 "fast-v1",指定用哪套排序模型/策略
  query: string,
  candidates: [{ id: string, text: string, base_score: number }],  // 注意不是简单字符串数组
  top_n: number
}
```

和前两家"文本块直接是字符串数组"不同,RagApi 要求每个候选项包一层对象,**带一个 `id`(代码里用候选项在数组里的下标字符串化充当,`toRagApiCandidate`)和一个 `base_score`(代码里恒定传 0)**——这是第三处"机制不一样":它的接口设计允许调用方提前给每个候选项一个"基础分",本服务在此基础上重新打分,只是这里没有用到这个能力。

**接口的硬性限制,代码里专门做了适配**:

- 候选项数量最多 **50 个**,超过就在发请求前截断(`RAG_API_MAX_CANDIDATES`)
- 要几个结果最多 **25 个**,超过就夹紧(`RAG_API_MAX_TOP_N`)

**响应体**:

```ts
{
  profile: string,
  model: string,
  results: [{ id: string, index: number, score: number }]
}
```

**代码里的翻译和校验**比前两家严格得多([rerankers.ts:538-550](https://claude.ai/agents-main%202/src/tools/search/rerankers.ts:538))：

- `isValidRagApiResult()` 逐条检查 `index` 是不是整数、在不在合法范围内、`score` 是不是有限数字
- `isValidRagApiBatch()` 还要检查**有没有重复的 `index`**(一个下标被映射进多个结果槽位,会导致别的候选项莫名其妙"消失")
- `sortRagApiResults()` 手动按分数从高到低重新排序,**分数相同时按原始下标排序**保证结果稳定可复现,不依赖对方接口本身返回的顺序是否已经排好

这一层严格校验前两家(Jina/Cohere)完全没有——因为那两家是成熟的商业 API,默认信任它们返回的数据是合规的;而 RagApi 是自建服务,代码选择"不完全信任对方,自己再校验一遍"。

---

## 4. Infinity Reranker——没有真实接口

这个类**压根没有发任何网络请求**,`rerank()` 方法直接调用 `fallback(..., 'placeholder')`,永远原样返回输入顺序的前几个。它不属于"机制不一样的第四种真实实现",而是一个**还没接入真实服务的占位符**,代码注释也写明"以后会被真正的实现替换"。

---

## 用一张表总结四家的接口差异

| |Jina|Cohere|RagApi(自建)|Infinity|
|---|---|---|---|---|
|认证方式|固定 API Key|固定 API Key|每次现铸临时 JWT|无|
|候选项格式|字符串数组|字符串数组|带 `id`+`base_score` 的对象数组|—|
|返回是否带原文|可选,请求时要求|不带,只给下标|不带,只给下标|—|
|数量限制|无(代码层面)|无(代码层面)|候选≤50,结果≤25,超限自动截断|—|
|返回校验严格度|只检查是不是数组|只检查是不是数组|逐条校验类型/范围/查重|—|
|模型可配置|否(写死 v2)|否(写死 v3.5)|是(`profile` 字段)|—|

## 为什么要设计成这样(而不是让上层调用方直接对接每家 API)

这正是"策略模式"的价值所在:**上层的 `getHighlights()`/`createSourceProcessor()` 完全不需要知道也不需要关心"现在配的是 Jina 还是 Cohere 还是自建服务"**,它只管调用统一的 `reranker.rerank(query, documents, topK, metrics)`。所有"这家 API 要不要传 `return_documents`""这家返回值里有没有原文""这家有没有数量上限"这些千差万别的细节,全部被封装、隐藏在各自的实现类内部,不会泄漏到调用方的代码里——这也是为什么运维只需要改一个配置项 `rerankerType`,就能在几家服务之间自由切换,而不需要改动搜索流程本身的任何一行代码。