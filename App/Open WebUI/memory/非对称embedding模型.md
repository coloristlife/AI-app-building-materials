### 先讲"非对称embedding模型"是什么——这是通用的机器学习背景知识
[[非对称 Embedding 模型]]

大部分embedding模型(比如默认用的 `sentence-transformers/all-MiniLM-L6-v2`)是**对称的(symmetric)**:不管你输入的是一个搜索问题,还是一段文档正文,模型都用**同一种方式**去理解、编码成向量,没有区别对待。

但有一类专门为"检索"场景训练的embedding模型是**非对称的(asymmetric)**——这些模型在训练时,就被特意教导"要区分你现在处理的是一个'问题/查询'(query),还是一段'被搜索的文档/段落'(passage/document)",因为这两者在语言结构上天然不对称:**问题通常短小、是疑问句式;文档段落通常长、是陈述句式**。这类模型要求你在把文字喂给它之前,**显式告诉它"这段话的身份是query还是document"**,通常是靠在文字前面拼一段固定的提示词来实现——业界比较有名的例子(这是公开信息,不是这个项目自己发明的):

- **E5系列模型**:要求query前面加 `"query: "`,文档前面加 `"passage: "`。
- **BGE系列模型**:要求query前面加一句更长的指令,比如 `"Represent this sentence for searching relevant passages: "`,文档不用加。

**如果不加对前缀,这类模型的检索效果会明显下降**,因为模型"不知道"你现在给它的这段文字该按哪种方式去理解和编码。

### 再讲这句话在代码里具体怎么实现

RAG_EMBEDDING_QUERY_PREFIX = os.getenv('RAG_EMBEDDING_QUERY_PREFIX', None)
RAG_EMBEDDING_CONTENT_PREFIX = os.getenv('RAG_EMBEDDING_CONTENT_PREFIX', None)
RAG_EMBEDDING_PREFIX_FIELD_NAME = os.getenv('RAG_EMBEDDING_PREFIX_FIELD_NAME', None)

`[Ref: backend/open_webui/config.py:1021-1025]`

**三个配置项默认全是 `None`**——也就是说,默认情况下(用默认的 `all-MiniLM-L6-v2` 这种对称模型时)**什么前缀都不加**,这是对多数普通模型友好的安全默认值。只有管理员显式配置了这两个前缀字符串,才会真正生效。

**实际拼接的地方是这样实现的**:

if prefix is not None and RAG_EMBEDDING_PREFIX_FIELD_NAME is None:
    if isinstance(text, list):
        text = [f'{prefix}{text_element}' for text_element in text]
    else:
        text = f'{prefix}{text}'

`[Ref: backend/open_webui/retrieval/utils.py:1202-1206]`

**这就是最朴素的字符串拼接**——把配置好的前缀字符串,直接粘在原文本前面,再整体丢给embedding模型。比如配置了 `RAG_EMBEDDING_QUERY_PREFIX = "query: "`,你搜"公司请假政策",实际送进模型的文本就变成 `"query: 公司请假政策"`。

**还有第二种更"正规"的实现方式,针对那些API本身就带专门参数的embedding服务**:

if isinstance(RAG_EMBEDDING_PREFIX_FIELD_NAME, str) and isinstance(prefix, str):
    json_data[RAG_EMBEDDING_PREFIX_FIELD_NAME] = prefix

`[Ref: backend/open_webui/retrieval/utils.py:892-893, 922-923, 等多处]`

如果管理员配置了 `RAG_EMBEDDING_PREFIX_FIELD_NAME`(比如某些云端embedding API本身就提供一个叫 `input_type` 之类的结构化参数,专门用来标记"这是查询还是文档",而不需要你自己手动拼字符串),这种情况下就**不再做文本拼接**,而是把前缀值当作一个**独立的API请求字段**发过去——这是给"API本身原生支持区分query/document"的服务准备的更干净的实现方式,两种机制二选一,不会同时生效(代码里的判断条件是互斥的)。

### 回到"写入用CONTENT_PREFIX,查询用QUERY_PREFIX"这句话本身,对应到 Memory 功能的具体调用点

- **写入记忆时**(存进向量库):用 `RAG_EMBEDDING_CONTENT_PREFIX`——因为这时候你在编码的是"一段被检索的内容",身份是 passage/document。
- **搜索记忆时**(`query_memory`):用 `RAG_EMBEDDING_QUERY_PREFIX`——因为这时候你在编码的是"用户想查什么",身份是 query。

vector = await request.app.state.EMBEDDING_FUNCTION(
    memory_vector_text(memory.content, memory.path), prefix=RAG_EMBEDDING_CONTENT_PREFIX, user=user
)

`[Ref: backend/open_webui/routers/memories.py -> add_memory()]`

vector = await request.app.state.EMBEDDING_FUNCTION(form_data.content, prefix=RAG_EMBEDDING_QUERY_PREFIX, user=user)

`[Ref: backend/open_webui/routers/memories.py -> query_memory()]`

**用不同的前缀,同一句"公司请假政策"这几个字,写入记忆库时和作为搜索query时,送进模型前实际的文本是不一样的**——这正是"支持非对称embedding模型"的意思:系统在API层面预留了这个开关,让你可以配置一个非对称模型也能正常工作;如果你用的是普通对称模型,这两个配置项留空(默认值)就完全不受影响。

### 一句话总结

**"非对称embedding模型"指的是那些要求你显式区分"这段文字是查询还是被搜索的文档"才能正常工作的embedding模型(比如E5、BGE系列),这是训练方式决定的,不是所有模型都这样;这个项目通过两个独立的配置项(内容前缀、查询前缀),在真正调用embedding模型之前,把对应的前缀字符串拼进原文本(或者对支持原生参数的API,作为独立字段传过去),从而在同一套代码里同时兼容"普通对称模型(默认不加任何前缀)"和"需要区分身份的非对称模型(管理员按需配置对应前缀)"这两种情况。**