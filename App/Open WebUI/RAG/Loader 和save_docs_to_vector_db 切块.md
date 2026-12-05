问得很准,这正是容易被混淆的一个边界。**结论:`Loader` 不负责切块(chunking),它只负责"把文件解析成文本"。真正的切块是后面单独一步,由 `save_docs_to_vector_db` 里的文本切分器负责,这是两个完全独立的阶段。**

## `Loader` 的职责:只到"拿到干净的文本/结构化 Document",不管切多大块

```python
class Loader:
    def load(self, filename, file_content_type, file_path) -> list[Document]:
        loader = self._get_loader(filename, file_content_type, file_path)
        docs = loader.load()
        return [Document(page_content=ftfy.fix_text(doc.page_content), metadata=doc.metadata) for doc in docs]
```

`[Ref: backend/open_webui/retrieval/loaders/main.py:313-316]`

它做的事情就三件:

1. 根据文件类型/配置的引擎,挑一个合适的底层解析器(PyPDF、Docling、Tika……我们之前梳理过的那一整套)
2. 调用那个解析器把文件内容读出来,变成 LangChain 的 `Document` 对象列表
3. 用 `ftfy.fix_text()` 修一下编码乱码

**它返回的 `list[Document]` 里,一个 `Document` 代表的粒度是不固定的**——完全取决于底层解析器怎么划分:

- `PyPDFLoader` 默认一页 PDF 对应一个 `Document`(不是整份 PDF 一个 `Document`,也不是按你设定的 `CHUNK_SIZE` 来切)
- `Docling` 加载器专门按"分页占位符"切成逐页的 `Document`
- `CSVLoaderWithSummary` 是逐行(+一份摘要)生成 `Document`
- 而纯文本/Markdown/HTML 这些默认走的加载器,通常就是**整个文件一个 `Document`**,完全没有切分

也就是说,`Loader` 输出的这些 `Document` 边界,反映的是**文件本身的天然结构**(页、行、整篇),跟你在后台配置的 `CHUNK_SIZE=1000`/`CHUNK_OVERLAP=100` 这些切块参数**毫无关系**。

## 真正的"切块"在哪——`save_docs_to_vector_db` 里单独一步

```python
def save_docs_to_vector_db(request, docs, collection_name, config, ..., split: bool = True, ...):
    ...
    if split:
        if config.TEXT_SPLITTER in ['', 'character']:
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP, ...)
            docs = text_splitter.split_documents(docs)
        elif config.TEXT_SPLITTER == 'token':
            ...
```

`[Ref: backend/open_webui/routers/retrieval.py:1637, 1687-1749]`

这一步接收的 `docs` 参数,就是 `Loader.aload()` 的输出结果,**在这里才真正按 `CHUNK_SIZE`/`CHUNK_OVERLAP` 把它们切成检索用的小块**。我们前面梳理过的三选一切分策略(`character`/`token`/`token_transformers`)、可选的 Markdown 标题预切分,全部发生在这一步,不在 `Loader` 里。

## 调用顺序摆在一起看就很清楚了

```python
loader = build_loader_from_config(request, loader_config)
docs = await loader.aload(file.filename, ..., file_path)   # ① 解析:拿到"页/行/整篇"粒度的Document
...
result = await run_in_threadpool(
    save_docs_to_vector_db,
    request,
    docs=docs,          # ② 把①的结果传进来,这里才真正切块+embedding+写入向量库
    collection_name=name,
    config=config,
    ...
)
```

`[Ref: backend/open_webui/routers/retrieval.py:1963-1964, 2033-2046]`

## 为什么要拆成两步,而不是让 `Loader` 一口气切好

1. **职责边界清晰**:`Loader` 只关心"怎么从这个文件格式里正确提取出文字"(PDF/Word/OCR各有各的门道),压根不需要知道"检索用多大的块合适"这种检索层面的关心事——这是典型的"解析"和"检索优化"分离。
2. **切块参数是可配置、可复用的**:同一批 `Loader` 解析出来的 `Document`,可以用不同的 `CHUNK_SIZE`/`TEXT_SPLITTER` 配置重新切(比如管理员改了切块策略后,走 `/knowledge/reindex` 重建时,不需要重新解析文件,理论上如果原始文本还在,只需要重新跑切块这一步)。
3. **有一个 `split: bool` 开关能证明这是有意设计成"可插拔"的**——`save_docs_to_vector_db` 的 `split` 参数默认是 `True`,但设计上允许调用方传 `split=False` 跳过切块(比如调用方明确知道传进来的 `docs` 已经是处理好的最终块,不需要再切一遍)。这也从代码结构上印证了"切块"是一个独立、可选的阶段,不是 `Loader` 天然自带的能力。

## 一句话总结

**`Loader` 的任务边界止于"把各种文件格式统一转换成干净的、结构对齐原文件的 `Document` 文本对象"(解析/抽取层),它产出的 `Document` 粒度是"页"或"整篇"这种天然结构,不是检索用的小块;真正按 `CHUNK_SIZE`/`CHUNK_OVERLAP` 切成检索粒度的工作,是流水线的下一个独立阶段,在 `save_docs_to_vector_db` 里通过专门的文本切分器完成——这是两个职责分开、由不同代码负责的阶段,不能把切块也算进 `Loader` 的职责里。**


--

## 先说结论:你的直觉是对的,`save_docs_to_vector_db` 的切块能力确实比专用 Loader "知道"的信息要粗糙得多

`Loader` 拿到的原始结构其实信息量不小——PDF 按页分、Docling 按页分、CSV 按行分,这些边界本身就是有意义的结构信号(一页是一个完整的语义单元,一行是一条完整的记录)。但 `save_docs_to_vector_db` 里真正切块的三种算法(`character`/`token`/`token_transformers`),清一色是**只看字符数/token数、找通用分隔符**的算法,完全不知道"这里是一个表格""这是一个标题""这是一页的结尾"这些语义信息——**唯一的例外**是可选的 `MarkdownHeaderTextSplitter`,而且它只在开了 `ENABLE_MARKDOWN_HEADER_TEXT_SPLITTER` 且原文本身带 Markdown 标题(`#`)时才有用——一份从 PDF 抽取出来的纯文本,压根没有 `#` 符号,这个"结构感知"能力就完全用不上。`[Ref: backend/open_webui/routers/retrieval.py:1687-1749]`

## 我直接翻代码找到一个更有力的证据:连"页边界"这种结构信息,在 Open WebUI 自己写的合并逻辑里都没被当回事

```python
def can_merge_chunks(a: Document, b: Document) -> bool:
    if a.metadata.get('source') != b.metadata.get('source'):
        return False
    a_file_id = a.metadata.get('file_id')
    b_file_id = b.metadata.get('file_id')
    if a_file_id is not None and b_file_id is not None:
        return a_file_id == b_file_id
    return True
```

`[Ref: backend/open_webui/routers/retrieval.py:1503-1513]`

这是"把过小的块合并到目标大小"那个功能(`CHUNK_MIN_SIZE_TARGET`)背后的判断逻辑——**它只检查两个块是不是同一个 `source`/`file_id`,完全没检查是不是同一页**。也就是说,如果 Docling/PDF Loader 原本把第1页和第2页拆成了两个独立的 `Document`(这本来是有意义的结构边界),只要这两页各自切出来的小块都低于 `CHUNK_MIN_SIZE_TARGET`,这套合并逻辑完全可能把**第1页结尾的内容和第2页开头的内容拼进同一个 chunk 里**——因为它俩"同一个文件"这个条件就够了,页边界这个更细粒度的结构信息,在这一步被直接忽略了。这是我这次直接读代码确认的,不是猜测。

## 但有一处我没法帮你验证到底——需要诚实说明

`text_splitter.split_documents(docs)` 这个调用用的是第三方库 LangChain 的方法(`RecursiveCharacterTextSplitter`/`TokenTextSplitter` 都继承自它)。**这次我没能核实清楚 LangChain 这个方法内部到底是"逐个 Document 独立切"(章节边界至少会被保留成 chunk 边界),还是"把所有 Document 的文本拼一起再切"(章节边界可能被彻底打散)**——本来按项目里 `find-docs`/Context7 的规范应该去查一下官方文档确认,但这次两次尝试都因为沙箱网络策略被拦截(`registry.npmjs.org` 被拒),而这台机器上也没有安装 LangChain 包可以直接翻源码。所以这一点我不能给你一个"已核实"的答案,只能说:**不管 LangChain 内部具体怎么实现,Open WebUI 自己在切块之后又加的这一层"小块合并"逻辑,已经确认不区分页边界**——所以哪怕 LangChain 本身在切分阶段老老实实按 Document 边界切,合并这一步也可能把边界重新打破。

## 一句话总结

**你说得对——`save_docs_to_vector_db` 用的是一套通用的、只看长度和字符/token分隔符的切块算法,完全没有利用 `Loader` 已经掌握的"页/行/章节"这类结构信息,唯一的例外是范围很窄的 Markdown 标题预切分。更进一步,我直接读代码确认了,连 Open WebUI 自己写的"小块合并"逻辑都只守住"同一个文件"这条底线,不区分页边界,这意味着专用加载器(Docling、PDF逐页解析)辛辛苦苦保留下来的结构信息,在切块+合并这两步之后很可能已经被冲淡甚至丢失了。如果要复用这套架构,这正是我们之前"5大挑战"里第1条(Chunking决定检索上限)指出的短板——值得重新设计成"切块时优先尊重 Loader 已经给出的结构边界",而不是照搬现在这套纯长度驱动的算法。**