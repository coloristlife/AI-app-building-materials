https://docs.cognee.ai/core-concepts/sessions-and-caching

在 Cognee 中，会话（Session）定义了单次对话或智能体运行（Agent run）的作用域。它维护了一个短期信息的缓存，包含最近的查询、响应以及用于回答这些问题的上下文。

---

## 1. 核心概念：什么是 Cognee 中的会话（Sessions）？

当你使用相同的 `session_id` 连续多次调用 `recall()` 时，Cognee 会记住先前的问题和答案，从而实现具备上下文感知的追问。

*   **短期记忆 vs 永久知识图谱**：
    *   **会话缓存（Session Cache）**：速度极快，采用纯文本或轻量级缓存写入，不需要经历沉重的图谱提取流程（无 chunking、无图谱提取）。
    *   **永久图谱（Permanent Graph）**：通过 `remember()` 或后续的 `improve()` 流程，将短期会话中的关键洞察蒸馏并固化到长期的知识图谱中。

---

## 2. 缓存后端与配置（Caching & Backends）

Cognee 的会话依赖于底层的缓存层。你可以通过 `.env` 文件或配置来选择不同的后端适配器：

*   **启用/禁用缓存**：由 `CACHING` 开关控制（默认通常为 `CACHING=true`）。
*   **支持的后端（`CACHE_BACKEND`）**：
    *   `sqlite`（默认值：在关系型 SQLite 数据库旁边生成 `cache.db`）
    *   `postgres`（使用 PostgreSQL 作为后端）
    *   `redis`（适用于生产环境或分布式共享缓存）
    *   `fs`（基于文件系统的缓存）
    *   `tapes`

如果将缓存完全禁用（`CACHING=false`），依赖会话的功能（如带 `session_id` 的 `remember()` 或会话记忆装饰器）将无法正常持久化短期记忆。

---

## 3. 会话的应用场景与协同流程

### ① 基础的对话上下文记忆（Conversational Memory）
通过在 `recall()` 中传入相同的 `session_id`，模型能够理解代词指代（例如：“她是谁？”中的“她”指的是上一轮提到的 Alice）。

```python
import asyncio
import cognee
from cognee import SearchType

async def main():
    # 第一次召回 - 开启新会话 conversation_1
    result1 = await cognee.recall(
        query_text="Where does Alice live?",
        query_type=SearchType.GRAPH_COMPLETION,
        session_id="conversation_1",
    )
    
    # 后续召回 - 使用相同的 session_id 继承对话历史
    result2 = await cognee.recall(
        query_text="What does she do for work?",
        query_type=SearchType.GRAPH_COMPLETION,
        session_id="conversation_1", # 相同的会话 ID
    )
```

### ② 会话持久化（Session Persistence）
在对话中产生的高价值 Q&A 历史或智能体追踪轨迹，可以通过 `improve()`（或底层的 `persist_sessions_in_knowledge_graph_pipeline`）被“桥接”并固化到长效的知识图谱中，成为可被永久检索的一部分。

---

## 4. 相关配置与特性概览

*   **隔离性**：不同的会话通过 `session_id` 严格隔离。同时，如果未提供 `session_id` 但指定了数据集，Cognee 会自动应用数据集作用域的默认会话（`default_session_<dataset_id>`），防止不同数据集的上下文相互污染。
*   **反馈系统（Feedback System）**：通过 `cognee.session.add_feedback`，你可以为会话中的特定 Q&A 条目添加文本评论或 1–5 分的评分，这些反馈后续可以通过 `improve()` 影响知识图谱的检索权重。