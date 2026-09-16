## 🎯 核心原则与架构铁律 (Core Architecture Principles)
1.  **Source of Truth**: 原始文件（Markdown/PDF/Word）+ YAML 元数据是唯一的真理来源。Cognee 仅作为可丢弃的语义投射层。
2.  **Strict Metadata (Sidecar Rule)**: 不管什么格式的文件，必须有确定性的元数据。Markdown 用 Frontmatter；非纯文本文件（PDF/Word）强制要求同目录下存在同名的 `.yaml` Sidecar 文件（例如 `guide.pdf` 必须有 `guide.pdf.yaml`）。
3.  **Interface-Driven**: 极度模块化。多格式解析器、分块器、检索策略必须基于抽象接口 (`Protocol`/`ABC`)，并通过工厂模式或依赖注入调用。
4.  **Temporal & Versioned**: 知识必须有时间边界（生效/失效日期），处理逻辑必须记录管线版本（Pipeline Version），以便追踪脏数据来源。
5.  **Visual Transparency & Evals**: 必须通过 UI (Streamlit) 实现状态透明，必须有独立的 Ops 脚本负责自动化评测与灾备清理。

---

## 📁 阶段 1：模块化脚手架与数据模型 (Project Setup & Schemas)

**Action:** 创建基于领域的目录结构，并定义包含时间维度与版本号的数据模型。

### 1.1 核心数据模型 (`core/models.py`)
```python
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
from datetime import date

class DocumentMetadata(BaseModel):
    id: str = Field(..., description="Stable unique identifier")
    type: str 
    status: str = Field(default="active", description="active, deprecated, archived")
    # 补齐: 时间维度知识
    effective_from: Optional[date] = None
    effective_until: Optional[date] = None
    supersedes: Optional[str] = None
    # 补齐: 数据源与处理管线追踪
    mime_type: str = Field(default="text/markdown")
    pipeline_version: str = Field(default="1.0")
    chunker_version: str = Field(default="1.0")

class ParsedDocument(BaseModel):
    metadata: DocumentMetadata
    text_content: str
    deterministic_edges: List[tuple] = [] # e.g., [("doc1", "REFERENCES", "doc2")]

class EvidenceObject(BaseModel):
    document_id: str
    chunk_id: str
    source_file: str 
    text_context: str
    confidence_score: float
    is_deterministic: bool
    metadata: Dict = {} 
```

### 1.2 抽象接口定义 (`core/interfaces.py`)
```python
from typing import Protocol, List
from core.models import DocumentMetadata, ParsedDocument, EvidenceObject

class IFileParser(Protocol):
    """文件解析器接口：负责读取原始文件与对应元数据，输出标准化对象"""
    def supports(self, mime_type: str) -> bool: ...
    def parse(self, file_path: str, raw_bytes: bytes) -> ParsedDocument: ...

class IChunker(Protocol):
    """分块器接口"""
    def chunk(self, document: ParsedDocument) -> List[dict]: ...

class IRetrievalStrategy(Protocol):
    """检索策略接口"""
    async def retrieve(self, query: str) -> List[EvidenceObject]: ...
```

---

## ⚙️ 阶段 2：多格式解析与依赖注入摄入流 (Multi-Format Ingestion)

**Action:** 实现多格式解析工厂与防截断摄入管线。

### 2.1 格式解析器工厂 (Parser Factory)
在 `infrastructure/parsers/` 中实现：
1.  **`MarkdownParser`**: 剥离 Frontmatter，保留层级，用正则提取 `[Link](target.md)` 转换为 `deterministic_edges`。
2.  **`PDFParser` / `DocxParser`**: 使用 `unstructured` 库或类似工具提取文本。**硬性逻辑**：如果在 `file.pdf` 同级目录找不到 `file.pdf.yaml`，直接抛出 `MissingMetadataError`，拒绝将此文件入库。
3.  **`ParserFactory`**: 根据文件后缀或 MIME Type 自动路由给对应的 Parser。

### 2.2 防截断分块与摄入 (`pipeline/ingestor.py`)
1.  **AST 分块保护**: 注入的 `IChunker` 必须包含逻辑：遇到表格 (Table) 和代码块 (Code Block) 作为原子整体保留，绝对不允许按照固定 Token 长度物理截断。
2.  **两步走注入**:
    *   提取文本执行 `cognee.add(...)`。
    *   将 `deterministic_edges`（如 `supersedes`, `references`）直接写入底层图谱数据库，无需大模型参与。
    *   延迟执行统一的 `cognee.cognify(datasets=[...])`。

---

## 🔍 阶段 3：带时间推理与重排逻辑的路由 (Knowledge Router)

**Action:** 在 `api/router.py` 中实现智能分类、策略调用与打分重排。

### 3.1 路由策略分类
接收 Agent Query 后，判断并路由：
1.  **Exact Lookup**: 问询具体 ID，走直接查询。
2.  **Graph Traversal**: 顺着 Deterministic 边遍历。
3.  **Semantic Search**: 开放问答，走 Cognee 混合检索。

### 3.2 高级重排器 (Advanced Reranker)
计算公式：`FinalScore = BaseConfidence + Authority + Freshness + TemporalMatch`
*   **Authority**: Policy (+0.3) > Standard (+0.2)。
*   **Freshness**: status 为 `deprecated` 扣分 (-0.5)。
*   **TemporalMatch (补齐)**: 检查 `effective_from` 和 `effective_until`。如果用户的提问包含了时间边界（例如："2025年的安全标准是什么？"），而找到的文档已经失效且不在该时间段内，将其权重暴降 (-1.0)。
*   将扣分/加分明细写入返回结果的 `metadata['scoring_trace']`。

---

## 🖥️ 阶段 4：透明化监控台 (Visual Transparency Dashboard)

**Action:** 使用 `Streamlit` 在 `dashboard/` 目录下开发模块化监控面板。

1.  **Tab 1: Pipeline & Registry**: 显示当前系统中文档的总数、格式比例 (MD vs PDF)。提供 "Run Sync" 按钮，实时滚动输出 Pipeline 的日志。
2.  **Tab 2: Retrieval Debugger**: 搜索测试器。输入问题，白盒展示 Router 的分类决策、Reranker 的公式打分明细。
3.  **Tab 3: Dual-Graph Explorer**: 渲染知识图谱。必须在 UI 上视觉区分：🔵 纯代码提取的确定性关系 (Deterministic)，🟠 LLM 猜测的语义关系 (Semantic)。
4.  **Tab 4: Review Queue (审核队列)**:
    *   展示缺乏 Sidecar YAML 导致解析失败的 PDF 列表。
    *   展示 Cognee 侦测到的“知识矛盾 (Contradictions)”。

---

## 🧪 阶段 5：自动化运维与评测基建 (Operations & Evals)

**Action:** 在 `ops/` 目录下编写完全脱离业务流程的独立维护脚本。

1.  **`ops/eval_retrieval.py` (CI/CD 自动化评测)**:
    *   读取 `eval.yaml` (包含 query 和 expected_docs)。
    *   断言 `KnowledgeAPI` 能够准确召回目标，计算 `Recall@K` 并拦截导致准确率下降的代码/配置合并。
2.  **`ops/rebuild_store.py` (重构与灾备)**:
    *   包含清除特定 `pipeline_version` 或 `chunker_version` 数据的逻辑。
    *   一键清空 Cognee 图谱并从头读取本地文件重建。
3.  **`ops/audit_stale.py` (生命周期巡检)**:
    *   找出超出 `effective_until` 但状态仍未被人工改为 `deprecated` 的文档。
    *   发出告警，数据流入 Dashboard 的 Review Queue。

---

## 🚦 给 Code Assistant 的终极执行指令 (Execution Protocol)

请代码助手严格遵循以下步骤进行开发，**不要一次性生成所有代码**：

1.  **Acknowledge**: 阅读完毕后，请总结你对这 5 个阶段的理解，特别是你对 **"Sidecar Metadata"** 和 **"接口驱动 (Interface-Driven)"** 的理解。
2.  **Tech Constraints**: 
    *   后端使用 `asyncio`, `Pydantic v2`。
    *   接口必须使用 `typing.Protocol` 抽象。
    *   不准使用 mock 数据糊弄 Markdown 解析和防截断切块逻辑，必须给出可用实现。
3.  **First Action**: 请先创建完整的目录结构，并仅仅输出 `core/interfaces.py` 和 `core/models.py` 的代码。输出后停止，等待我 Review 并下达第二步指令。