https://docs.langchain.com/oss/python/langgraph/stores

LangGraph Stores 提供跨线程的长期记忆（cross-thread long-term memory），这完美补充了仅限单线程生命周期的 Checkpointer（检查点）持久化机制。

Stores 允许 AI Agent（代理）跨多个线程持久化保留信息，包括用户偏好、积累的知识，以及那些应该在单次对话结束后依然存活的事实数据。与 Checkpointer（保存仅作用于单个线程的完整图状态）不同，Stores 可以保存任意的键值对（key-value）数据，并且可以在任何线程中被轻松访问。

> **提示：代理服务器（Agent Server）的自动处理**
> 当您使用 Agent Server 时，您无需手动实现或配置 Stores。系统 API 会自动在后台为您处理所有的存储基础设施。

对于开发和测试，`InMemoryStore` 是合适的选择。而在生产环境中，请使用持久化存储，如 `PostgresStore`、`MongoDBStore`、`RedisStore` 或 `UpstashStore`。所有的实现都继承自 `BaseStore`，您可以在节点函数的参数签名中使用它作为类型注解。

---

## 基础用法 (Basic usage)

以下代码片段展示了如何在不使用 LangGraph 的情况下，独立使用 `InMemoryStore`：

```python
from langgraph.store.memory import InMemoryStore

store = InMemoryStore()
```

记忆是通过 **元组（tuple）** 来进行命名空间划分（namespaced）的。在下面的例子中，命名空间是 `(<user_id>, "memories")`。命名空间可以是任意长度，可以代表任何含义，并不一定非得与特定用户相关。

```python
user_id = "1"
namespace_for_memory = (user_id, "memories")
```

使用 `store.put` 方法可以将记忆保存到 Store 的命名空间中。您需要指定上面定义的命名空间，以及一条记忆的键值对：键（key）是单纯用于标识该记忆的唯一标识符（`memory_id`），而值（value，一个字典格式）则是记忆数据本身。

```python
import uuid

memory_id = str(uuid.uuid4())
memory = {"food_preference" : "I like pizza"}
store.put(namespace_for_memory, memory_id, memory)
```

使用 `store.search` 方法可以从您的命名空间中读取出记忆，它会以列表的形式返回给定用户的记忆，最多返回 `limit` 参数指定的数量（默认值为 10）。在 `InMemoryStore` 中，返回的项目是按照插入顺序排列的，因此最近插入的记忆在列表的最末尾；其他存储后端的排序可能有所不同（请参考“列出命名空间中的项目”一节）。

```python
memories = store.search(namespace_for_memory)
memories[-1].dict()
```
输出结果示例：
```python
{'value': {'food_preference': 'I like pizza'}, 
 'key': '07e0caf4-1631-47b7-b15f-65515d4c1843', 
 'namespace': ['1', 'memories'], 
 'created_at': '2024-10-02T17:22:31.590602+00:00', 
 'updated_at': '2024-10-02T17:22:31.590605+00:00'}
```

每种记忆类型都是一个包含了特定属性的 Python 类（`Item`）。我们可以通过调用 `.dict` 将其转换为字典来访问。它拥有的属性如下：
*   `value`：该记忆的值（本身也是一个字典）。
*   `key`：该记忆在该命名空间中的唯一键。
*   `namespace`：由字符串组成的元组，表示该记忆类型的命名空间。
    *(注意：虽然它的类型是 `tuple[str, ...]`，但在转换为 JSON 时它可能会被序列化为列表，例如 `['1', 'memories']*`)。
*   `created_at`：该记忆被创建时的时间戳。
*   `updated_at`：该记忆被更新时的时间戳。

---

## 列出命名空间中的项目 (Listing items in a namespace)

如果在不提供 `query`（查询）和 `filter`（过滤条件）的情况下调用 `store.search`（或异步的 `store.asearch`），将会返回存储在 `namespace_prefix`（前缀）下的项目，直到达到 `limit` 的上限。当您不需要语义排序时，可以使用此方法枚举命名空间中的所有内容。

```python
# 返回存储在 ("alice", "memories") 下的最多 100 个项目。
items = store.search(("alice", "memories"), limit=100)
```

**有三个关键行为需要牢记：**
1.  **`namespace_prefix` 是通过前缀匹配的，而非精确匹配**。传入 `("alice",)` 也会返回 `("alice", "memories")`、`("alice", "preferences")` 等层级下的项目。要想将其限制在单个层级，请传递完整的命名空间，或者在客户端端侧对返回的 `item.namespace` 进行过滤。
2.  **超过 `limit` 的结果会被静默截断**。系统不会给出溢出信号——请将 `limit` 设置得高于您的预期最大值，或者使用 `offset` 配合进行分页。
3.  **默认排序依赖于具体的 Store 后端实现**。`PostgresStore` 和 `AsyncPostgresStore` 会返回按 `updated_at` 降序排列的结果（最近更新的排在最前面）。而 `InMemoryStore` 则按插入顺序返回结果（最近插入的排在最后面）。请不要依赖不同后端实现的默认排序行为；如果排序非常重要，请在客户端根据 `item.updated_at` 自行排序。

若要在一个庞大的命名空间中进行分页遍历：

```python
page_size = 50
offset = 0
while True:
    page = store.search(("alice", "memories"), limit=page_size, offset=offset)
    if not page:
        break
    for item in page:
        pass  # 在此处处理 item
    offset += page_size
```

要想探索发现了哪些命名空间（例如，您想在列出每个用户的记忆前遍历所有用户），请使用 `store.list_namespaces` 或 `store.alist_namespaces`：

```python
# 找出所有以 ("alice",) 开头的命名空间，结果深度最多截断为 2 层。
namespaces = store.list_namespaces(prefix=("alice",), max_depth=2)
```

---

## 语义搜索 (Semantic search)

除了简单的检索之外，Store 还支持语义搜索，允许您基于“含义”而非单纯的“精确匹配”来查找记忆。为了启用此功能，请在配置 Store 时提供一个嵌入模型（embedding model）：

```python
from langchain.embeddings import init_embeddings

store = InMemoryStore(
    index={
        "embed": init_embeddings("openai:text-embedding-3-small"), # 嵌入模型提供商
        "dims": 1536,                                            # 嵌入维度
        "fields": ["food_preference", "$"]                       # 需要被嵌入的字段
    }
)
```





配置好之后，您在搜索时就可以使用自然语言查询来查找相关记忆了：

```python
# 查找有关食物偏好的相关记忆
# (这可以在将记忆数据 put 到 Store 之后进行)
memories = store.search(
    namespace_for_memory,
    query="What does the user like to eat?",
    limit=3  # 返回匹配度最高的前 3 个结果
)
```

您还可以通过配置 `fields` 参数，或者在存入记忆时指定 `index` 参数，来精准控制记忆中的哪些部分被提取为向量嵌入：

```python
# 存储数据，并指定仅嵌入特定字段
store.put(
    namespace_for_memory,
    str(uuid.uuid4()),
    {
        "food_preference": "I love Italian cuisine",
        "context": "Discussing dinner plans"
    },
    index=["food_preference"] # 仅仅对 "food_preferences" 字段做嵌入处理
)

# 存储数据，但不进行任何嵌入（后续仍可通过精确查找检索到，但无法进行语义搜索）
store.put(
    namespace_for_memory,
    str(uuid.uuid4()),
    {"system_info": "Last updated: 2024-01-01"},
    index=False
)
```

在 LangGraph Store 的语义搜索配置中，**`"dims": 1536`** 里的 `dims` 是 **dimensions（维度）** 的缩写。它指的是**向量嵌入（Vector Embeddings）的维度数量**。

为了让你彻底明白这个数字的含义，我们可以从以下三个层面来理解：

### 1. 什么是“向量的维度”？
当我们要让计算机理解文本的“语义”时，大模型（比如 OpenAI 的嵌入模型）会把你的一句话（比如 "I like pizza"）翻译成一串**浮点数数组（数学向量）**。
* 如果是二维向量，它看起来像这样：`[0.12, -0.45]`。
* **1536 维向量**，意思就是这段文本被转换成了一个**由 1536 个浮点数组成的超长数组**。这 1536 个数字共同在多维空间中定位了这句话的准确“语义坐标”。

### 2. 为什么正好是 1536 这个数字？
这个数字并不是随便填的，它完全**取决于你所使用的 Embeddings 模型**。
在官方的示例代码中，使用的模型是 `openai:text-embedding-3-small`：
```python
"embed": init_embeddings("openai:text-embedding-3-small")
```
OpenAI 的这个经典文本嵌入模型（包括上一代最常用的 `text-embedding-ada-002`），其默认输出的向量长度**固定就是 1536**。

如果你换了其他公司的模型，这个数字就需要跟着改。例如：
* 很多开源的小型模型（如 BERT 的变体），维度可能是 **384** 或 **768**。
* OpenAI 的大型嵌入模型 `text-embedding-3-large`，维度默认是 **3072**。

### 3. 为什么在配置 Store 时必须告诉它这个数字？
在 LangGraph 中，当 `Store` 开启语义搜索功能时，它本质上是在充当一个**向量数据库（Vector Database）**。
底层的数据库机制需要提前知道你要存入的数组有多长，原因有两点：
1. **分配存储空间**：数据库需要精确知道每个格子该留多大空间来存放这串数字。
2. **构建索引与计算搜索**：当你发起 `query="用户喜欢吃什么?"` 时，系统也需要把这句话转成 1536 维的向量，然后拿它去和数据库里所有的 1536 维向量做数学计算（比如余弦相似度），找出最相近的数据返回给你。不知道维度就无法进行这种底层的矩阵运算。

**总结：**
`"dims": 1536` 就是在向系统声明：“我将要用来做语义搜索的 OpenAI 模型，会把文字变成长度为 1536 的数字数组，请你按这个规格帮我建好索引数据库。”

---

## 在 LangGraph 中使用 (Using in LangGraph)

Store 与 Checkpointer 是紧密协同工作的：如上所述，Checkpointer 负责将状态保存到具体的线程（thread）中，而 Store 允许你存储可供跨线程访问的任意信息。在使用时，您可以像下面这样同时将 Checkpointer 和 Store 编入图（Graph）中。

```python
from dataclasses import dataclass
from langgraph.checkpoint.memory import InMemorySaver
# 假设 StateGraph 和 MessagesState 已经导入

@dataclass
class Context:
    user_id: str

# 我们需要 checkpointer，因为我们要启用线程（对话）能力
checkpointer = InMemorySaver()

# ... 定义你的图 ...

# 使用 checkpointer 和 store 编译图
builder = StateGraph(MessagesState, context_schema=Context)
# ... 添加节点(nodes)和边(edges) ...
graph = builder.compile(checkpointer=checkpointer, store=store)
```

然后，你可以像以前一样附带一个 `thread_id` 调用该图，同时附带一个 `user_id` 参数，该参数和上面演示的一样充当这位特定用户的记忆命名空间。

```python
# 调用图
config = {"configurable": {"thread_id": "1"}}

# 首先，我们只是对 AI 简单地打个招呼
for update in graph.stream(
    {"messages": [{"role": "user", "content": "hi"}]},
    config,
    stream_mode="updates",
    context=Context(user_id="1"),
):
    print(update)
```

通过使用 `Runtime` 对象，您能够从任何节点（node）内访问 Store 以及 `user_id`。当您在节点函数参数中添加 `Runtime` 时，LangGraph 会自动帮您将其注入。您可以使用它保存新的记忆：

```python
from langgraph.runtime import Runtime
from dataclasses import dataclass
import uuid

@dataclass
class Context:
    user_id: str

async def update_memory(state: MessagesState, runtime: Runtime[Context]):
    # 从运行时上下文中获取 user_id
    user_id = runtime.context.user_id
    
    # 设定记忆的命名空间
    namespace = (user_id, "memories")
    
    # ... 在这里分析对话内容并生成一条新记忆 ...
    memory = "User loves pizza." # 仅为示例
    
    # 生成一个新的 memory ID
    memory_id = str(uuid.uuid4())
    
    # 将新记忆写入 Store
    await runtime.store.aput(namespace, memory_id, {"memory": memory})
```

您同样可以在任意节点通过 `store.search` 访问存储，并读取出相应的记忆。记忆是以对象列表的形式返回的，并能转换成字典：

```python
memories[-1].dict()
```
```python
{'value': {'food_preference': 'I like pizza'}, 
 'key': '07e0caf4-1631-47b7-b15f-65515d4c1843', 
 'namespace': ['1', 'memories'], 
 'created_at': '2024-10-02T17:22:31.590602+00:00', 
 'updated_at': '2024-10-02T17:22:31.590605+00:00'}
```

您可以读取这些记忆并在模型调用过程当中使用它们。

```python
from dataclasses import dataclass
from langgraph.runtime import Runtime

@dataclass
class Context:
    user_id: str

async def call_model(state: MessagesState, runtime: Runtime[Context]):
    # 从运行时上下文获取 user id
    user_id = runtime.context.user_id
    
    # 设定命名空间
    namespace = (user_id, "memories")
    
    # 基于最近的一条消息作为 query，搜索相关记忆
    memories = await runtime.store.asearch(
        namespace, 
        query=state["messages"][-1].content, 
        limit=3
    )
    
    info = "\n".join([d.value["memory"] for d in memories])
    
    # ... 将拼接好的 info 记忆传入大模型调用 ...
```

如果您开启了一个新线程，只要 `user_id` 保持不变，图依旧能够访问相同的记忆：

```python
# 基于一个新线程调用图
config = {"configurable": {"thread_id": "2"}}

# 让我们再次向 AI 问好，并让它描述出我们的记忆
for update in graph.stream(
    {"messages": [{"role": "user", "content": "hi, tell me about my memories"}]},
    config,
    stream_mode="updates",
    context=Context(user_id="1"),
):
    print(update)
```

当您在本地使用 LangSmith（例如在 Studio 中）或使用托管环境时，基础 Store 是默认开启可用的，此时不需要您在图编译期间特别去指定它。但是，若想启用语义搜索，您必须要前往 `langgraph.json` 文件内配置相关索引（index）设置。示例如下：

```json
{
  "...": "...",
  "store": {
    "index": {
      "embed": "openai:text-embeddings-3-small",
      "dims": 1536,
      "fields": ["$"]
    }
  }
}
```
*(详情可参阅部署指南了解配置细节与选项。)*

---

## 构建自定义 Store (Build a custom store)

若想要使用非内置实现的其他存储后端，您需要继承基类 `BaseStore` 并实现它要求的所有方法。其中，内置的 `InMemoryStore` 就是最简单的参考实现。

### 1. 基础契约 (Base contract)

子类必须实现所有的 5 个异步方法（async methods）。它们的同步（Sync）版本（如 `put`, `get`, `delete`, `search`, `list_namespaces`）是可选的，但强烈建议也实现它们，以保障同步执行图过程中的兼容性。

| 方法 | 描述 |
| :--- | :--- |
| `aput(namespace, key, value, index=None)` | 存储或覆盖一条单项数据 |
| `aget(namespace, key)` | 根据键检索出单条数据；如果数据缺失则返回 `None` |
| `adelete(namespace, key)` | 删除特定的单条数据 |
| `asearch(namespace_prefix, *, query=None, filter=None, limit=10, offset=0)` | 搜索某个命名空间前缀下的项目；支持可选地通过语义 `query` 搜索 |
| `alist_namespaces(*, prefix=None, suffix=None, max_depth=None, limit=100, offset=0)` | 按指定的前缀/后缀模式列出符合条件的命名空间列表 |

在实现你的方法之前，可以利用以下代码查阅确切的函数参数签名：

```python
import inspect
from langgraph.store.base import BaseStore

print(inspect.getsource(BaseStore))
```

### 2. 命名空间设计 (Namespace design)

命名空间是多级字符串组成的元组（tuples of strings），例如 `("user_id", "memories")`。您的 Store 实现必须要支持：
*   **前缀匹配 (Prefix matching)**：即执行 `asearch(("alice",))` 时，必须返回属于 `("alice",)` 层级下，以及 `("alice", "memories")` 和任意更深子命名空间下的项目。
*   **精确键查找 (Exact key lookup)**：执行 `aget(("alice", "memories"), "some-key")` 获取指定数据的性能必须达到 `O(1)`，或者非常接近它。

对于基于 SQL 的底层后端，这是一种典型的基础表结构参考：

```sql
CREATE TABLE store_items (
  namespace TEXT[] NOT NULL,
  key TEXT NOT NULL,
  value JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (namespace, key)
);
CREATE INDEX ON store_items USING gin(namespace);
```

### 3. 序列化 (Serialization)

存入 Store 的值只需是普通的 Python 字典即可 —— 不强制要求您提供特殊的序列化器（serializer）。直接使用 `json.dumps` / `json.loads` 或者在数据库中使用原生的 JSONB 字段来序列化即可。请注意不要往里直接存入不可被 JSON 序列化的原始 Python 对象。

### 4. 语义搜索支持 (Semantic search support)

如果您的底层后端原生支持向量搜索，请为 `asearch` 实现对 `query` 参数的支持：
*   在函数签名中接受一个 `query: str | None` 的传参。
*   当 `query` 参数不为 `None` 时，计算它的嵌入表示，并根据余弦相似度（cosine similarity）将搜索结果进行排名。
*   当用户提供了 `query` 时，返回的每一个 `Item` 对象里都应该附带一个额外的 `score`（得分）字段。

如果您的后端本身不支持向量搜索，请在调用该函数时只要检测到传入了 `query` 参数，就直接抛出 `NotImplementedError`。

### 5. 测试 (Testing)

目前针对自定义 Stores 还暂时没有官方标准的合规性测试套件。建议以官方的 `InMemoryStore` 作为参考标的，按下面的方式验证您的测试用例：

```python
import pytest
from langgraph.store.memory import InMemoryStore
from your_module import YourStore

@pytest.fixture
async def store():
    async with YourStore.create() as s:
        yield s

@pytest.fixture
def reference():
    return InMemoryStore()

async def test_put_and_get(store, reference):
    ns = ("test", "ns")
    for s in [store, reference]:
        await s.aput(ns, "k1", {"val": 1})
        item = await s.aget(ns, "k1")
        assert item is not None
        assert item.value == {"val": 1}

async def test_delete(store, reference):
    ns = ("test", "ns")
    for s in [store, reference]:
        await s.aput(ns, "k1", {"val": 1})
        await s.adelete(ns, "k1")
        assert await s.aget(ns, "k1") is None

async def test_search_prefix(store, reference):
    for s in [store, reference]:
        await s.aput(("user", "memories"), "m1", {"text": "likes pizza"})
        results = await s.asearch(("user",))
        assert any(r.key == "m1" for r in results)
```

