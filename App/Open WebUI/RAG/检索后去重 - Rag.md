这个机制其实是两套独立的去重逻辑,服务于两个不同的重复场景,我把代码原文摆出来讲清楚。

## 目的:防止"同一个 chunk"被算成两条不同的结果

去重要解决的是两种会导致"同一段内容被重复计入"的场景:

1. **同一次混合搜索里,BM25 和向量搜索都命中了同一个 chunk**——如果不去重,这个 chunk 会在最终结果里出现两次,或者在 RRF(倒数排序融合)算分时被错误地当成两个不同文档处理。
2. **一次请求里发起了多个查询/查了多个集合**(比如多查询扩展生成了3条query,或者同时挂了多个文件/知识库)——同一个 chunk 完全可能被不同的查询、不同的集合各自命中一次,汇总结果时需要合并成一份。

## 核心机制:用"内容的SHA-256哈希"当身份证,而不是数据库里的id

```python
CHUNK_HASH_KEY = '_chunk_hash'

def _content_hash(text: str) -> str:
    """SHA-256 hash of text, used as a stable chunk identifier for RRF dedup."""
    return hashlib.sha256(text.encode()).hexdigest()
```

`[Ref: backend/open_webui/retrieval/utils.py:291-296]`

**关键点先澄清一下**:这个哈希**不是**存进向量库的持久化字段,而是**每次拿到搜索结果之后,现场重新计算的**。比如向量搜索的结果被转换成 `Document` 对象时:

```python
def _search_result_to_documents(result):
    ...
    metadata[CHUNK_HASH_KEY] = _content_hash(document)   # document 就是这条结果的文本内容
    ...
```

`[Ref: backend/open_webui/retrieval/utils.py:398-412]`

也就是说,这个哈希只是**这一轮检索请求处理过程中临时算出来、用完就扔的一个"内容指纹"**,不是我们之前讨论"文件切块写入向量库"时那个持久化的 metadata。

## 实现点①:混合搜索里,靠这个哈希让 BM25 和向量检索的结果对齐身份

```python
ensemble_retriever = EnsembleRetriever(
    retrievers=[bm25_retriever, vector_search_retriever],
    weights=[hybrid_bm25_weight, 1.0 - hybrid_bm25_weight],
    id_key=CHUNK_HASH_KEY,   # ← 告诉LangChain:判断"是不是同一份文档"看这个字段,不是看文本内容是否完全相等
)
```

`[Ref: backend/open_webui/retrieval/utils.py:556-574]`

这里有个很值得讲的细节,代码注释里直接写了原因:

```python
# Use CHUNK_HASH_KEY for dedup so enriched BM25 texts don't defeat RRF
```

**为什么不能直接比较文本内容判断是不是同一份**:BM25 检索器搜索用的文本,不是原始 chunk 内容,而是"加强版文本"[[为 BM25 量身定制的“文本增强”机制（`get_enriched_texts`）]]——`get_enriched_texts()` 会把文件名(重复两次、加大权重)、标题这些额外信息拼进去,专门帮 BM25 更容易匹配到"文件名里的关键词":

```python
metadata_parts = [text]
if metadata.get('name'):
    filename_tokens = filename.replace('_', ' ').replace('-', ' ').replace('.', ' ')
    metadata_parts.append(f'Filename: {filename} {filename_tokens} {filename_tokens}')
```

`[Ref: backend/open_webui/retrieval/utils.py:364-374]`

这意味着**同一个 chunk**,向量检索返回的是"原始文本",BM25 检索(如果开了 enriched texts)返回的是"原始文本+文件名+标题"这种拼接后的文本——**这两段文字字符串是不一样的**,如果靠"文本内容是否完全相等"来判断是不是同一份文档,系统会误以为这是两个不同的结果。所以代码故意让 BM25 这边的 chunk,虽然拿"加强版文本"去做关键词匹配,但**metadata 里的 `_chunk_hash` 是用原始文本算出来的**:

```python
bm25_metadatas = [
    {**meta, CHUNK_HASH_KEY: _content_hash(original_texts[idx])}   # ← 注意用的是 original_texts,不是加强版文本
    for idx, meta in enumerate(collection_result.metadatas[0])
]
```

`[Ref: backend/open_webui/retrieval/utils.py:536-540]`

这样一来,向量检索和 BM25 检索,哪怕各自展示的文本内容不一样,只要底层是同一个 chunk,算出来的 `_chunk_hash` 就是一样的——`EnsembleRetriever` 靠这个哈希识别出"这其实是同一份东西",做 RRF 融合时正确合并,而不是当成两条独立命中分别打分。

**为什么必须用内容哈希,而不是向量库自己的行id**:因为 `BM25Retriever` 是用 `BM25Retriever.from_texts(texts=bm25_texts, metadatas=bm25_metadatas)` 现场从文本+元数据构建的一个内存索引,它**根本没有携带向量库那边的原始id**——两个检索器之间唯一能对上号的共同信息,就是"这段文字的内容",所以只能靠对内容(而不是id)求哈希,来充当两边都认得的"身份证"。

## 实现点②:多查询/多集合结果合并时,靠这个哈希决定"留哪一份"

```python
def merge_and_sort_query_results(query_results: list[dict], k: int) -> dict:
    combined = dict()
    for data in query_results:
        for distance, document, metadata in zip(distances, documents, metadatas):
            doc_hash = (metadata or {}).get(CHUNK_HASH_KEY) or _content_hash(document)

            if doc_hash not in combined:
                combined[doc_hash] = (distance, document, metadata)
                continue

            if distance > combined[doc_hash][0]:       # 同一个chunk出现第二次,谁的分数高就留谁
                combined[doc_hash] = (distance, document, metadata)

    combined = list(combined.values())
    combined.sort(key=lambda x: x[0], reverse=True)     # 按分数从高到低排序
    sorted_distances, sorted_documents, sorted_metadatas = zip(*combined[:k]) if combined else ([], [], [])
    return {...}
```

`[Ref: backend/open_webui/retrieval/utils.py:637-677]`

逻辑很直接:把多次查询/多个集合的结果全部塞进一个以 `doc_hash` 为key的字典里——**第一次见到这个哈希就先记下来;后面再遇到同一个哈希(说明这段内容被另一次查询也命中了),就比较两次的相关性分数(`distance`),保留分数更高的那一份,扔掉分数低的**。最后按分数重新整体排序,截断到 `k` 条。

## 一句话总结

**这套去重机制的核心思路是"用内容的SHA-256哈希当作跨检索器/跨查询的统一身份证",而不是依赖任何具体检索方式自带的id——因为BM25索引是现场从文本构建的、根本没有向量库的原始id可用。它在两个地方生效:混合搜索时,让"用原始文本算的哈希"把向量检索和BM25检索(哪怕BM25用的是加了文件名/标题的加强版文本)识别成同一份内容,正确融合评分;多查询/多集合合并时,遇到哈希重复的chunk,只保留分数最高的那一份,最后统一按分数排序截断。整个哈希都是每次请求现场计算、用完即弃的,不是向量库里持久化的字段。**