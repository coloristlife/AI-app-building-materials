我把 `save_docs_to_vector_db` 里真正拼装写入数据的那一段(我们前面读过)重新对照一遍,逐个字段讲清楚——每一条被写进向量库的记录,固定是 `{id, text, vector, metadata}` 这四样东西,但每一样具体装的是什么,值得展开讲。

```python
texts = [sanitize_text_for_db(doc.page_content) for doc in docs]
metadatas = [
    {
        **doc.metadata,
        **(metadata if metadata else {}),
        'embedding_config': {'engine': config.RAG_EMBEDDING_ENGINE, 'model': config.RAG_EMBEDDING_MODEL},
    }
    for doc in docs
]
...
items = [
    {'id': str(uuid.uuid4()), 'text': text, 'vector': embeddings[idx], 'metadata': metadatas[idx]}
    for idx, text in enumerate(texts)
]
VECTOR_DB_CLIENT.insert(collection_name=collection_name, items=items)
```

`[Ref: backend/open_webui/routers/retrieval.py:1754-1838]`

## `id` —— 现场生成的全新 UUID,跟文件id无关

每一个 chunk 都用 `uuid.uuid4()` 现造一个全新的 id,**不是文件的id,也不是知识库的id**——这个 id 只是"这一条切块记录自己的身份证",纯粹为了在向量库里唯一标识这一行数据。

## `text` —— 这个 chunk 切分后的实际文字内容,经过一道"数据库安全过滤"

```python
sanitize_text_for_db(text)
```

`[Ref: backend/open_webui/utils/misc.py:900-907]`

会把文本里的 **null 字节(`\x00`)** 和**非法的 UTF-8 代理对字符**清理掉——这是专门为了兼容 PostgreSQL 这类数据库不允许存 null 字节的限制加的一道净化步骤,正常文本走这一步基本无感(代码里专门做了"没有异常字符就直接跳过"的快速路径,不会拖慢性能)。

## `vector` —— 这段文字对应的 embedding 数组

就是把上面这段 `text` 丢给配置好的 embedding 模型(本地 sentence-transformers 或远程 OpenAI/Azure/Ollama)算出来的那一串浮点数向量,数组长度等于模型的输出维度。

## `metadata` —— 这是信息量最大的部分,由三份来源拼在一起

```python
{**doc.metadata, **(metadata if metadata else {}), 'embedding_config': {...}}
```

**第一份:`doc.metadata`——来自 `Loader`/切分器,内容因加载器而异**

这是我这次专门查证后发现的一个值得注意的细节:调用 `/process/file` 时,代码会先设置 `loader.metadata = {'file_id': ..., 'file_name': ..., 'file_content_type': ...}`,但**这个赋值几乎是"摆设"**——我搜遍了 `Loader` 类的实现,`self.metadata` 这个属性**只在 `external` 引擎(外部加载器插件)这一条分支里被真正用到**:

```python
loader = ExternalDocumentLoader(..., metadata={**self.metadata, 'file_name': filename, 'file_content_type': file_content_type})
```

`[Ref: backend/open_webui/retrieval/loaders/main.py:515-527]`

对于 PyPDFLoader、TikaLoader、DoclingLoader、CSVLoaderWithSummary 这些其他引擎,`self.metadata` 完全没被引用——**这些 chunk 的 `doc.metadata` 具体有什么字段,完全取决于底层这个具体加载器/切分器自己会往 `Document.metadata` 里塞什么**,不同引擎不一样(比如标准 LangChain 的 `PyPDFLoader` 会自带 `source`/`page` 这类字段,`RecursiveCharacterTextSplitter` 因为开了 `add_start_index=True`,还会额外带一个 `start_index` 字段,记录这个 chunk 在原文里的起始位置)。这是唯一"不确定、因引擎而异"的一部分。

**第二份:`metadata` 这个函数参数——由调用方明确指定,内容是确定的**

以最常见的"处理一个已上传文件"这条路径为例,调用方传的是:

```python
metadata={'file_id': file.id, 'name': file.filename, 'hash': hash}
```

`[Ref: backend/open_webui/routers/retrieval.py:2039-2043]`

这三个字段**一定会出现**,不受具体用了哪个加载器影响——`file_id` 指回这个 chunk 属于哪个文件、`name` 是文件名、`hash` 是整篇文件内容的哈希(用于我们前面讲过的查重逻辑)。

另外,如果走的是"内容更新/复用已有chunk/修复"这几条特殊路径(`process_file` 内部),构造 `Document` 时还会额外带上 `created_by`(文件所有者id)和 `source`(通常也是文件名)这两个字段——这些是 `process_file` 自己在构造 `Document` 对象时手写进去的,不是 `Loader` 给的。

**第三份:`embedding_config`——记录这条向量是用什么模型算出来的**

```python
'embedding_config': {'engine': config.RAG_EMBEDDING_ENGINE, 'model': config.RAG_EMBEDDING_MODEL}
```

这个字段是 `save_docs_to_vector_db` **无条件追加**的,跟具体走哪条路径无关。它的作用很直接——**给每条向量记录标注清楚"我是用哪个 embedding 引擎/哪个模型生成的"**,这样将来如果换了模型,系统可以通过检查这个字段判断哪些向量是"旧模型生成的、需要重建"的(虽然我们之前查证过,实际的"维度不匹配自动重建"逻辑走的是捕获报错这条路,不是主动去比对这个字段,但这个字段确实为将来做更精细的"按embedding版本筛选"留了数据基础)。

## 汇总一下,一条典型的、写入向量库的记录长什么样

```json
{
  "id": "b3f8e2a1-...(随机生成的uuid)",
  "text": "(这个chunk切分后的实际文字,已清理null字节)",
  "vector": [0.0123, -0.0456, ...],
  "metadata": {
    // 来自 Loader/切分器,因引擎而异
    "source": "report.pdf",
    "page": 2,
    "start_index": 1500,
    // 来自调用方明确指定
    "file_id": "a1b2c3d4",
    "name": "report.pdf",
    "hash": "9f8e7d6c...",
    // 无条件追加
    "embedding_config": {"engine": "", "model": "sentence-transformers/all-MiniLM-L6-v2"}
  }
}
```

## 一句话总结

**写进向量库的每条记录固定是"随机id + 切块后的净化文本 + 该文本的embedding向量 + 一份三方拼接的metadata"——metadata里"文件id/文件名/哈希"这几项是调用方明确保证一定有的,"用什么模型生成的"这一项是函数自己无条件加的,唯独"来自加载器本身的那部分字段(比如页码、起始位置)"因为不同抽取引擎各自为政、而且我们查证到 `loader.metadata` 这个赋值对绝大多数引擎其实不生效,所以这部分内容具体有什么字段是不确定的、因引擎而异的。**