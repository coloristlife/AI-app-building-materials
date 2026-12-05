

## 1. 核心数据摄入与切分 (Ingestion & Chunking)

**先说一个决定性的架构事实**:根目录下的 [rag.yml](https://claude.ai/epitaxy/rag.yml) 是一份独立的 docker-compose 文件,定义了两个服务:`vectordb`(`pgvector/pgvector:0.8.0-pg15-trixie` 镜像,带 pgvector 扩展的 Postgres)和 `rag_api`(镜像是 `registry.librechat.ai/librechat-ai/librechat-rag-api-dev:latest`)。**这证明了 LibreChat 的 RAG 功能本质上不是这个 JS/TS 仓库自己实现的,而是调用一个完全独立的、容器化部署的 Python 微服务**(`rag_api`,对应开源项目 `danny-avila/rag_api`)。
https://github.com/LibreChat-AI/rag-api
**支持格式与解析器**:本仓库自己**没有任何** PDF/Word/HTML 解析库的调用代码(没有 PyMuPDF/Unstructured 之类的痕迹,因为这是 Python 服务该干的事)。本仓库这一侧能确认的是:文件先经过 `handleFileUpload`([api/server/services/Files/process.js](https://claude.ai/epitaxy/api/server/services/Files/process.js))存进对象存储(S3/本地/Azure/Firebase 任选),然后 `uploadVectors()`([api/server/services/Files/VectorDB/crud.js:67](https://claude.ai/epitaxy/api/server/services/Files/VectorDB/crud.js:67))把文件以 `multipart/form-data` 形式(字段:`file_id`、`file`、可选的 `entity_id`、`storage_metadata`)整份转发给外部服务的 `POST {RAG_API_URL}/embed` 接口。响应里的 `known_type` 布尔值被本仓库用来设置文件的 `embedded` 标记位。

**切分策略(Chunking)——明确结论:未实现(Not implemented,本仓库层面)**。本仓库里**找不到任何 chunk size、overlap、分词器相关的代码**——整份文件字节流原样丢给外部服务的 `/embed` 接口,**解析、切分、生成向量、写入向量库,全部发生在外部 `rag_api` 服务内部**,这部分逻辑不在这个代码库里,无法审计。

## 2. 检索链路与向量数据库 (Retrieval & Storage)

**存储**:`vectordb` 服务用的是 **pgvector**(基于 Postgres 的向量扩展),不是 Pinecone/Weaviate/Milvus 这类专用向量数据库——这是从 `rag.yml` 直接确认的。

**多租户隔离**:本仓库这一侧的隔离机制分两层。第一层是**查询发出之前的访问控制**——[api/app/clients/tools/util/fileSearch.js](https://claude.ai/epitaxy/api/app/clients/tools/util/fileSearch.js) 的 `primeFiles()` 函数会先调用 `filterFilesByAgentAccess({files, userId, role, agentId, resourceType})`,把用户/Agent 无权访问的 `file_id` 过滤掉,**只有过滤后剩下的合法 `file_id` 才会被拿去查询外部服务**。第二层是**认证**——每次调用 `/embed`/`/query`/`/documents` 都带一个 `generateShortLivedToken(userId)` 生成的**短期有效 JWT**,作为 `Authorization: Bearer` 头传给外部服务,把"这个用户是谁"的信息传过去,但**信任外部服务会据此正确隔离数据**,本仓库自己不会在收到查询结果之后,再反过来校验"这条返回结果是不是真的属于这个用户"——这是一个明确的信任边界。另外已验证 [search.ts:77-83](https://claude.ai/epitaxy/packages/api/src/files/rag/search.ts:77) 里有条注释"User attachments must stay user-scoped",专门解释了为什么个人上传的文件**故意不带** `entity_id`(只有属于 Agent 知识库的文件才带),避免个人文件被归到共享的 Agent 命名空间下被检索到。

**检索进阶技术——逐项明确标出"缺失"**:

- **Hybrid Search(稠密向量+BM25 混合检索)**:代码里只发一个简单的 `POST /query`,**没有找到任何混合检索的证据**——是否做了混合检索完全取决于外部 `rag_api` 服务内部,本仓库看不到。
- **Query Rewrite / 多轮改写 / HyDE**:**明确缺失**。已验证 [search.ts:60-84](https://claude.ai/epitaxy/packages/api/src/files/rag/search.ts:60),`query` 字段就是原封不动的用户消息文本,**没有任何改写、扩展、假设性文档生成的中间步骤**。
- **Reranker**:**明确缺失**。检索结果直接按外部服务返回的"距离分数"排序展示,本仓库这一侧**没有调用任何 Cohere/BGE 等重排序模型**(注意这和你之前问的 Web Search 那套 reranker 是完全不同的两套代码,RAG 这边压根没接入)。

**边缘场景(Fallback)**:本仓库有一个专门的健康检查——[packages/api/src/app/checks.ts](https://claude.ai/epitaxy/packages/api/src/app/checks.ts) 启动时会 `fetch({RAG_API_URL}/health)`,只是记录日志说明 RAG 服务是否可达,**这只是一次性的启动自检,不是运行时的容错机制**。真正对话过程中如果 `rag_api` 连接超时或者不可用,**没有找到检索层面的 fallback 或降级策略**——`/query` 请求失败会怎样,取决于调用处有没有 `try/catch`(有基本的错误捕获返回错误信息,但没有"检索不到就换个策略"或者"相关度太低就不用这段内容"的阈值判断逻辑)。

## 3. 上下文组装与 LLM 生成 (Context & Generation)

**引用机制(重点)**——这里有两条并存的技术路径,分别对应新旧两套架构:

**新路径(Agents 架构下的 `file_search` 工具)**:`executeFileSearchQuery()`([packages/api/src/files/rag/search.ts:111-158](https://claude.ai/epitaxy/packages/api/src/files/rag/search.ts:111))把每条检索命中(hit)格式化成:

```
File: {filename}
Anchor: \ue202turn0file{n} ({filename})
Relevance: {score}
Content: {content}
```

多条之间用 `\n---\n` 分隔,作为工具调用的字符串结果返回给模型。**这里直接复用了你之前问过的那套 Web Search 用的 Unicode 私有区引用锚点系统**——`\ue202turn{N}file{index}` 里的 `file` 就是那套通用锚点体系里专门给文件检索预留的 `type`(还记得吗,合法类型列表是 `search|image|news|video|ref|file`)。**这证明了 Web Search 和 RAG 检索共用同一套"引用锚点+前端解析"基础设施,而不是各自造轮子**。

**旧路径(非 Agents 架构,`createRagContextHandlers`)**:[packages/api/src/files/rag/context.ts](https://claude.ai/epitaxy/packages/api/src/files/rag/context.ts) 走的是完全不同的手法——拼一段 XML 风格的提示词,包在 `<files><file><filename>...</filename><context><contextItem><![CDATA[...]]></contextItem></context></file></files>` 里,后面跟一段固定的 `footer` 文案,指示模型"把这些内容当作你自己学到的知识来用,不确定就说不知道,不要向用户提及这些内容的来源"——**这段 footer 提示词本质上是在教模型"伪装"成自己知道这些知识,而不是显式声明引用来源**,这跟新路径"生成可点击引用锚点"的思路是两种截然不同的产品设计哲学,新旧并存也说明这是一次架构迁移中的历史遗留。
[["旧架构"专用的一条代码路径]]

**Context 窗口管理**:检索请求里的 `k: 5`(agents 路径)或 `k: 4`(旧路径)是硬编码在调用代码里的返回条数上限,**没有找到按 Token 预算动态调整返回数量或做二次压缩的逻辑**——这一点跟你之前看过的 Web Search 那边"分块+重排序+多级字符预算截断"的严谨程度相比,明显简陋得多。

**多轮对话处理**:**没有做 Standalone Question 转换**。检索请求里的 `query` 就是用户当前这一轮的原始消息文本,**没有把对话历史拼进去、也没有先用一次 LLM 调用把"这个"、"它"之类的指代消解成完整独立问题**——如果用户问"再讲讲第二点",这个问题原样发给 `rag_api` 去做向量检索,检索质量完全取决于外部服务能不能理解这种指代不明的短查询。[[多轮对话处理]]

## 4. 架构评估与重构建议 (Critique & Actionable Advice)

**系统脆弱点**:

- **配置完全靠环境变量,没有走 `librechat.yaml` 配置体系**——已验证 `packages/data-provider/src/config.ts` 的 `configSchema` 里**没有任何 RAG 相关字段**(没有 embedding 模型选择、chunk size、向量库 provider 这些配置项),这明显违背了这个仓库自己 CLAUDE.md 里"新增的能力开关都要进 `configSchema`"这条规则——**RAG 这部分功能是在这条规则确立之前就存在的历史代码,一直没有补齐**。
- **检索质量没有任何二次把关**:没有相关度阈值判断(检索回来的内容不管分数多低都会被塞进上下文)、没有 reranker、没有 Hybrid Search——**如果向量检索命中的内容和问题其实不相关,系统没有能力识别并剔除**,只能靠模型自己在读到不相关内容后不去理会,这是一个明显的质量隐患。
- **没有摄入侧的增量更新/版本管理机制体现在本仓库**:文件更新/删除就是简单调 `DELETE /documents`,**没有看到"文件更新后旧向量要不要保留、要不要做增量重新嵌入"的判断逻辑**。
- **没有评估管道**:没有找到任何类似 Ragas/TruLens 的评测代码,也没有找到 RAG 全链路的可观测性日志(不像你之前看的 Web Search 那边有专门的 `metrics.ts` 记录每次调用的成败/耗时/失败原因)。

**给你的改进建议**:

1. **把 RAG 配置纳入 `configSchema`**,让运营方能在 `librechat.yaml` 里选择向量库、embedding 模型、chunk 参数,而不是靠散落的环境变量。
2. **引入查询改写层**:多轮对话先用一次轻量 LLM 调用把用户问题改写成独立、完整的检索查询(Standalone Question),再送去做向量检索,显著提升多轮追问场景的检索命中率。
3. **加一层相关度阈值 + Reranker**:检索完不要无条件全部塞进上下文,先用阈值过滤掉低相关度结果,再用一个轻量重排序模型二次排序——你之前研究过的 Web Search 那套 `BaseReranker` 抽象+多供应商实现的模式,完全可以原样搬过来复用在 RAG 检索结果上。
4. **补齐可观测性**:参考 Web Search 那边的 `SearchMetrics` 设计,给 RAG 检索链路加上"这次检索用了多久、命中几条、相关度分布如何"的统一日志埋点,方便运营排查"为什么这次回答没引用到应该用到的文件"这类问题。
5. **建立评估集**:用 Ragas/TruLens 这类工具,针对典型的文件问答场景建一批"问题-标准答案-应引用文件"的测试集,作为每次改动检索/切分策略后的回归测试基线。

## 5. 真实核心源码地图

|文件|作用(已验证)|
|---|---|
|[rag.yml](https://claude.ai/epitaxy/rag.yml)|定义外部 `rag_api` 微服务和 `pgvector` 向量库的独立 docker-compose,证明 RAG 核心逻辑不在本仓库|
|[api/server/services/Files/VectorDB/crud.js](https://claude.ai/epitaxy/api/server/services/Files/VectorDB/crud.js)|`uploadVectors()`/`deleteVectors()`:把文件转发给外部服务 `/embed`,删除向量走 `/documents`|
|[packages/api/src/files/rag/search.ts](https://claude.ai/epitaxy/packages/api/src/files/rag/search.ts)|`executeFileSearchQuery()`:Agents 架构下的检索调用,`POST /query`,并组装带 Unicode 锚点的文本结果|
|[packages/api/src/files/rag/context.ts](https://claude.ai/epitaxy/packages/api/src/files/rag/context.ts)|`createRagContextHandlers()`:旧架构的检索/整篇上下文获取,拼 XML 风格的提示词|
|[api/app/clients/tools/util/fileSearch.js](https://claude.ai/epitaxy/api/app/clients/tools/util/fileSearch.js)|`primeFiles()`:查询发出前的权限过滤,决定哪些 `file_id` 允许被检索|
|[api/server/services/Files/process.js](https://claude.ai/epitaxy/api/server/services/Files/process.js)|文件上传主流程,决定何时触发 `uploadVectors()`|
|[client/src/components/Chat/Messages/Content/RetrievalCall.tsx](https://claude.ai/epitaxy/client/src/components/Chat/Messages/Content/RetrievalCall.tsx)|前端渲染 `file_search` 工具调用结果,解析检索命中并显示相关度/页码|

## 未知/超出本仓库范围的外部依赖

**这次调查最重要的边界声明**:文档解析(PDF/Word/HTML→文本)、切分算法、embedding 模型调用、向量检索的具体算法(是否混合检索、是否重排序)——**这一整套核心 RAG 逻辑全部在外部 `rag_api` 服务(`danny-avila/rag_api`,一个独立的 Python 代码库)内部**,不在本仓库,`node_modules`/依赖里也没有它的源码,本报告完全没有对其内部实现做任何猜测。如果你要"照抄它的 RAG 实现",实际需要去审计那个独立的 Python 仓库,而这次调查能确定的只是**这两个仓库之间的接口契约**(`/embed`、`/query`、`/documents/{id}/context`、`/health` 这几个 HTTP 端点的请求/响应格式)。

需要我们去把 `danny-avila/rag_api` 这个仓库也拉下来,继续深挖它内部真正的切分/检索实现吗?