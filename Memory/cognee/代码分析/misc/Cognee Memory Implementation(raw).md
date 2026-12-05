

Scope: `/Users/yani_dong/Documents/AIPOC/cognee-main`. All findings below are from direct reads of the cited files. No code was modified.

---

## 1. Memory Input, Trigger & Extraction — `[Custom/Alternative Approach Found]`

Cognee does **not** have a single "memory extraction" step like most agent frameworks (no LLM call that decides "is this worth remembering"). Instead it has two structurally different capture paths, both triggered explicitly by the caller — there is no automatic/implicit background scanning of arbitrary conversation text.

**Path 1 — typed session entries (explicit, schema-validated, no LLM judgment of "what to keep"):**  
`remember()` [cognee/api/v1/remember/remember.py:647] accepts a `MemoryEntry`, which is a plain `Union[QAEntry, TraceEntry, FeedbackEntry, SkillRunEntry]` — not a class hierarchy, just a discriminated union defined in [cognee/memory/entries.py]. The caller decides the type at call time; cognee performs no classification. `_dispatch_session_entry()` [remember.py:243] routes each variant straight to a `SessionManager` method (`add_qa`, `add_agent_trace_step`, `add_feedback`). `SkillRunEntry` is the one exception — it's graph-backed, not cache-backed, by design (per its own docstring).

**Path 2 — raw data ingestion (user-explicit, no "keep or discard" judgment at all — everything given is kept):**  
`remember(data, session_id=None)` with no `session_id` falls into `_remember_inner()` → `add()` → `cognify()` → `improve()` [remember.py:1391]. Nothing here evaluates importance; whatever text/file/URL is passed is unconditionally added, chunked, and run through LLM entity/relationship extraction (`extract_graph_from_data`). "What to keep" is 100% user-explicit at the API boundary, not an internal decision.

**With `session_id` (fast path):** `_add_to_session()` [remember.py:148] writes to `SessionManager.add_qa()`, returns immediately (`status="session_stored"`), and — only if `self_improvement=True` (default) — fires a fire-and-forget `asyncio.Task` [remember.py:1358-1379] calling `improve(session_ids=[session_id])` to later bridge the raw session turn into the permanent graph. This is the closest thing to an automatic trigger in the system, but it's a scheduling decision (when to bridge), not a content-selection decision (what to bridge — everything in the session goes in).

**Transformation before storage:** the cache-layer schema differs from the `remember()`-facing schema — `QAEntry` (caller-facing) maps to `SessionQAEntry` (storage-facing) [cognee/infrastructure/databases/cache/models.py], adding `time`, `qa_id`, `used_graph_element_ids` (which graph nodes/edges this answer drew on — used later for feedback-weight propagation), and `memify_metadata` (a bool flag tracking whether feedback weights have already been applied, so `improve()` doesn't double-apply them).

---

## 2. Storage & Indexing Mechanism — `[Implemented]`, with genuinely swappable backends

Cognee splits storage into two parallel systems that are **not** the same thing, and conflating them would misrepresent the architecture:

**(a) Session cache** — a pluggable key/row store, selected by `CACHE_BACKEND` [cognee/infrastructure/databases/cache/get_cache_engine.py:63]:

- **SQL** (sqlite/postgres, same adapter code): tables `cache_qa_entries` (columns: `seq` PK, `user_id`, `session_id`, `qa_id`, `payload` JSON/JSONB, `created_at`, `expires_at`; unique on `(user_id, session_id, qa_id)`), `cache_trace_entries` (append-only, no unique key), `cache_session_context`, `cache_usage_logs`, `cache_kv` [cognee/infrastructure/databases/cache/sql/tables.py] — plain key-value JSON blobs in relational rows, not a document/vector schema.
- **FS**: `diskcache`-backed, one key per `(user, session)` holding a JSON-serialized **list** of entries (whole-list read/write, not row-level) [FsCacheAdapter.py].
- **Redis**: identical key-naming scheme (`agent_sessions:{user}:{session}`, etc.), TTL per session (604800s default).
- **Tapes**: a thin subclass of the FS adapter that _also_ POSTs each QA turn to an external `{tapes_ingest_url}/v1/ingest` service as a provider-shaped chat turn — explicitly documented as append-only and not mirroring updates/deletes.

This is a flat, non-vector cache by default — closer to "structured session log" than "memory database."

**(b) Permanent graph+vector storage** — the actual knowledge representation uses Pydantic models extending `DataPoint` [cognee/infrastructure/engine/models/DataPoint.py]: every graph node carries `id`, `created_at`/`updated_at`, `version`, `valid_to` (bi-temporal close marker), `feedback_weight: float=0.5`, `importance_weight`, and a `metadata={"index_fields": [...]}` dict declaring which fields get embedded. Concrete node types found: `DocumentChunk`, `Entity` (deterministic id = `Entity:<name>` via `identity_fields`), `TextSummary`, `GlobalContextSummary`, `Triplet`, `UserPreference` (an `InternalDataPoint` — never embedded or surfaced in retrieval), and the code-graph family (`CodeRepository`, `CodeSymbol`, `CodeModule`, etc.).

**Indexing:** `metadata.index_fields` on each `DataPoint` subclass is what gets embedded — e.g. `Entity` indexes `name`, `DocumentChunk` indexes `text`, `UserPreference` indexes nothing (by design). This is a per-model opt-in, not a blanket "embed everything" policy.

---

## 3. Retrieval & Context Integration — `[Implemented]`, hybrid keyword+semantic, no token-budget enforcement

`recall()` is a fan-out over several sources (session cache, agent trace, session-context, graph, tools, code), each a dedicated async runner. Matching strategy differs per source — there is **no single retrieval algorithm**:

- Session-cache and trace matching [cognee/api/v1/recall/recall.py: `_run_session`, `_run_trace`] use **pure keyword/token-overlap scoring** (regex word-tokenization, overlap count) — explicitly not semantic search, no LLM call.
- Graph matching routes to one of ~16 `SearchType`s via `route_query()` [cognee/api/v1/recall/query_router.py:171] — a **pure regex weighted-rule scorer** (pattern → SearchType → weight, with negation lookback), not an LLM classifier. The winning type then calls `authorized_search()` [verified to be the same function the top-level `search()` API uses].
- Conversation-history selection for prompt context is a **hybrid union**, not pure recency or pure semantic: `select_session_history()` [cognee/infrastructure/session/session_turn.py:93-140] merges a "last N" window (`session_history_last_n`, default 10) with a vector-similarity lane (`search_session_qa_ids`, top_k=3 via `VECTOR_RECALL_TOP_K`) via `merge_hybrid_qa_entries` (dedup by `qa_id`, re-sorted chronologically). On failure it degrades to recency-only.
- Graph-side context retrievers use bounded top-k fetches: `GraphCompletionRetriever` does brute-force triplet search (`top_k=5` default, `wide_search_top_k=100`); `HybridRetriever` fetches chunks (`chunks_top_k=5`) + entity neighborhoods (`entities_top_k=5`, capped at `max_edges_per_entity=10` per entity) + ranked facts.

**Prompt injection:** `build_completion_prompts()` [cognee/modules/retrieval/utils/completion.py:11-39] renders a Jinja2 template with just `{question, context}` as the user prompt; if session conversation history exists, it's **prepended to the system prompt** as `conversation_history + "\nTASK:" + system_prompt` — i.e., retrieved facts go in the user turn, session memory/guidance goes in the system turn. These are two separate injection channels, not one unified context block.

**Token/context-window handling — explicit finding, not inferred:** a real tokenizer subsystem exists (`cognee/infrastructure/llm/tokenizer/`, used at ingestion/chunking time), but it is **never called** anywhere in the retrieval/completion path traced. There is also a `max_context_chars` parameter threaded through all four retrievers' `get_completion_from_context` methods and into `generate_session_answer` — but grep confirms `self.max_context_chars` is never _set_ anywhere, and the receiving function never _reads_ the parameter it's passed. This is **dead plumbing**: a truncation hook that exists in every call signature but is wired to nothing. The only real caps in this path are retrieval top-k limits and a 2000-char cap on the _rewritten query_ (`MAX_CONVERSATIONAL_QUERY_CHARS`), not on the assembled context/prompt. If the final prompt exceeds the model's context window, that failure happens inside litellm/the provider — cognee's own code does not guard against it.

---

## 4. Memory Lifecycle & Maintenance — `[Implemented]`, with one explicit non-handled gap stated by the code itself

**Update (conflict-free, identity-preserving):** `incremental_update()` [cognee/api/v1/update/incremental.py] diffs new content against stored text, re-chunks only the changed spans, and preserves unchanged chunk identity via a content-derived scheme: `chunk_id = uuid5(NAMESPACE_OID, f"{document_id}:{sha256(text)}:{occurrence}")` [cognee/modules/chunking/chunk_id.py]. It explicitly falls back to full delete+re-add+cognify on six named precondition failures (unsupported backend, unsupported chunker, metadata change, no stored baseline, chunks-don't-reassemble, unreadable text) — each has a named `RefusalReason`, so the fallback trigger set is fully enumerated in code, not implicit.

**Deletion:** `forget()` [cognee/api/v1/forget/forget.py:22] has six distinct branches by scope (everything / dataset / dataset-memory-only / item / item-memory-only), with `memory_only` variants explicitly preserving the raw file and resetting only the `cognify_pipeline` status key so re-cognification is possible later.

**Conflict/contradiction handling — found, opt-in, additive-only:** `detect_contradictions()` [cognee/tasks/graph/detect_contradictions.py] runs as the last cognify task, _if_ `CONTRADICTION_DETECTION=true`. It gathers the 1-hop neighborhood of touched entities (new + pre-existing facts), asks one LLM call which fact pairs cannot both be true, and for confident hits (`confidence >= 0.5` default) **adds** a `contradicts` edge carrying both fact texts and the reason. It **never rewrites or deletes** conflicting facts — contradictions are flagged, not resolved. The whole function is wrapped in try/except that swallows all errors, by explicit design, so this feature can never break ingestion.

**Duplicates — explicitly NOT handled generically.** Outside of (a) deterministic `Entity` ids preventing duplicate entity nodes by name, and (b) chunk-identity preservation during incremental update, there is no generic deduplication pass over the graph. The code does not claim to merge duplicate facts beyond these two mechanisms — stating this gap explicitly rather than assuming a dedup layer exists.

**Outdated information — not actively pruned**, only flagged via the contradiction edge (if enabled) or superseded by `UserPreference`'s single-node-per-(user,dataset) overwrite pattern [cognee/modules/user_preferences/models.py]. There is no TTL/decay mechanism found for graph facts (session cache entries do have `expires_at`/TTL, but that's the cache layer, not the permanent graph).

---

## 5. Architecture & Extensibility — `[Implemented]`, genuinely modular via interface+registry pattern

Both graph and vector backends are defined as formal interfaces — `GraphDBInterface(ABC)` and `VectorDBInterface(Protocol)` [cognee/infrastructure/databases/graph/graph_db_interface.py, .../vector/vector_db_interface.py] — with broad abstract method surfaces (node/edge CRUD, feedback-weight getters/setters, neighborhood queries, etc.). New backends register via a one-line dict insertion: `use_vector_adapter(name, adapter)` / `use_graph_adapter(name, adapter)` simply do `supported_databases[name] = adapter`. Multi-tenant isolation is a **separate, optional** layer on top: `DatasetDatabaseHandlerInterface` with `use_dataset_database_handler()`, independently registered — a backend can support the storage interface without supporting per-dataset isolation (confirming CLAUDE.md's multi-tenancy support matrix at the code level, not just the doc level).

The session-cache layer is similarly pluggable (`CACHE_BACKEND` → sqlite/postgres/fs/redis/tapes dispatch in one factory function), and is a genuinely separate subsystem from the graph/vector layer — not a leaky abstraction, confirmed by the fact that `SessionManager` never touches `GraphDBInterface`/`VectorDBInterface` directly; bridging is the explicit, separate job of `improve()`.

---

## 6. Final Architecture Summary

### A. Core Architecture Flow

```
remember(data)                                   remember(data, session_id=X)
     │                                                    │
     ▼                                                    ▼
  add() → cognify() → improve()               SessionManager.add_qa()  →  (returns immediately)
     │         │                                          │
     │         │                                          └─ asyncio background task (if self_improvement)
     │         ▼                                                │
     │   extract_graph_from_data (LLM)                           ▼
     │         │                                          improve(session_ids=[X])
     │         ▼                                                │
     │   add_data_points → Graph DB + Vector DB  ◄──────────────┘  (bridges session text into graph)
     │
     └─ [optional] detect_contradictions (LLM, adds "contradicts" edges only)

recall(query, session_id?)
     │
     ├─ scope="session" → keyword-overlap over cached QA  ─┐
     ├─ scope="trace"   → keyword-overlap over traces      ├─ merged, each tagged by `source`
     ├─ scope="graph"   → route_query() [regex] → authorized_search() ─┘
     │                         │
     │                         ▼
     │               GraphCompletionRetriever / HybridRetriever
     │                  (top-k triplets / chunks+entities+facts)
     │                         │
     ▼                         ▼
build_session_prompt()   build_completion_prompts()
(history+guidance → system prompt)   (context → user prompt via Jinja2)
     │                         │
     └────────────► LLMGateway.acreate_structured_output() [external: litellm/provider]
                              │
                              ▼
                         answer returned
                   (no token-budget check anywhere in this chain)
```

### B. Key Components Table

|Component Role|File Path|Class/Function|Actual Implementation Details|Status|
|---|---|---|---|---|
|Memory entry point|`cognee/api/v1/remember/remember.py`|`remember()`|Dispatches by input type; session branch is fire-and-forget|Implemented|
|Session storage|`cognee/infrastructure/session/session_manager.py`|`SessionManager.add_qa/get_session`|Writes `SessionQAEntry`, delegates to pluggable cache adapter|Implemented|
|Cache backend dispatch|`cognee/infrastructure/databases/cache/get_cache_engine.py`|`create_cache_engine()`|Switches on `CACHE_BACKEND`: sql/fs/redis/tapes|Implemented, modular|
|Session→graph bridge|`cognee/api/v1/improve/improve.py`|`improve()`, `_bridge_sessions`|Feedback-weight application + cognifying QA text; non-fatal per stage|Implemented|
|Graph node schema|`cognee/infrastructure/engine/models/DataPoint.py`|`DataPoint`|Bi-temporal fields, feedback/importance weights, per-field index opt-in|Implemented|
|Entity extraction|`cognee/tasks/graph/extract_graph_from_data.py`|(LLM-driven)|Not re-traced in this pass; referenced from CLAUDE.md and cognify flow|Implemented (per CLAUDE.md)|
|Query routing|`cognee/api/v1/recall/query_router.py`|`route_query()`|Deterministic regex scoring, no LLM|Custom/Alternative|
|Graph context retrieval|`cognee/modules/retrieval/graph_completion_retriever.py`|`GraphCompletionRetriever`|Brute-force triplet search, top_k=5|Implemented|
|Hybrid context retrieval|`cognee/modules/retrieval/hybrid_retriever.py`|`HybridRetriever`|Chunks + entity neighborhoods + facts, each top-k bounded|Implemented|
|Prompt assembly|`cognee/modules/retrieval/utils/completion.py`|`build_completion_prompts()`|Jinja2 template; history prepended to system prompt|Implemented|
|Token-budget enforcement|—|`max_context_chars` (dead param)|Threaded through 4 retrievers, never set, never read|**Not Implemented** (dead code)|
|Contradiction detection|`cognee/tasks/graph/detect_contradictions.py`|`detect_contradictions()`|1-hop neighborhood, 1 LLM call, adds `contradicts` edges only; opt-in, fail-open|Implemented, additive-only|
|Incremental update|`cognee/api/v1/update/incremental.py`|`incremental_update()`|Content-hash diffing, chunk-identity preservation, 6 named fallback triggers|Implemented|
|Deletion|`cognee/api/v1/forget/forget.py`|`forget()`|6 branches; `memory_only` preserves raw file|Implemented|
|Backend extensibility|`cognee/infrastructure/databases/vector/use_vector_adapter.py`|`use_vector_adapter()`|One-line registry insertion|Implemented, genuinely modular|

### C. Memory Data Model / Schema (verbatim field lists, abbreviated)

```python
# cognee/memory/entries.py — caller-facing union, remember()
QAEntry: question, answer, context="", feedback_text, feedback_score, used_graph_element_ids
TraceEntry: origin_function, status, method_params, method_return_value, memory_query, memory_context
FeedbackEntry: qa_id, feedback_text, feedback_score
SkillRunEntry: run_id, selected_skill_id, success_score[0-1], feedback[-1,1], tool_trace

# cognee/infrastructure/databases/cache/models.py — storage-facing
SessionQAEntry: time, question, context, answer, qa_id, used_graph_element_ids{node_ids,edge_ids}, memify_metadata

# cognee/infrastructure/engine/models/DataPoint.py — every graph node
DataPoint: id(UUID), created_at, updated_at, version, valid_to, feedback_weight=0.5,
           importance_weight=0.5, metadata={"index_fields":[...]}, type

# Concrete nodes:
DocumentChunk(DataPoint): text, chunk_index, content_hash, max_chunk_tokens, is_part_of: Document
Entity(DataPoint): name, is_a, description; metadata identity_fields=["name"] → deterministic id
UserPreference(InternalDataPoint): user_id, dataset_id, text, turn_counter  # never embedded
```

### D. Unique Patterns & Innovative Features

1. **Deterministic, content-derived chunk IDs** (`uuid5(doc:sha256(text):occurrence)`) make incremental re-chunking identity-stable without any external diff/merge database — a genuinely elegant, non-standard solution to the usual "re-chunk → lose all downstream links" problem.
2. **Dual-lane concurrent session search**: rather than paying sequential latency for query-rewrite-then-retrieve, concurrent mode runs the raw query and a deterministic (LLM-free) rewritten query in parallel and merges results with a reserved quota for the rewritten lane (`merge_ranked`, `conversational_reserve`) — trading a small result-quality cost for halved latency.
3. **Additive-only contradiction detection**: rather than resolving conflicts, cognee simply records a typed `contradicts` edge with both facts and a confidence score, leaving resolution to the consumer. A deliberately conservative, non-destructive design choice.
4. **`InternalDataPoint` as an access-control mechanism**: `UserPreference` is excluded from embedding/retrieval purely by subclassing a different base, not by a runtime permission check — a type-level privacy boundary.
5. **Regex-only routing at two decision points** (search-type routing, skill gate) — a deliberate choice to keep query classification free of LLM latency/cost, at the price of being less flexible than an LLM classifier for ambiguous queries.

### E. Limitations, Trade-offs & Critical Analysis

- **No real token-budget enforcement.** The `max_context_chars` parameter is dead plumbing — present in every retriever signature but never populated or consumed. For large retrieved contexts (many chunks/entities/facts plus session history), the prompt can silently exceed a model's context window, with failure handled only by whatever litellm/the provider does (truncate, error, or degrade) — not by cognee.
- **Dedup is narrow, not general.** Entity dedup works only because entity identity is name-keyed; two differently-named mentions of the same real-world entity will create separate nodes with no merge step. Contradiction detection flags conflicting facts but does not merge or retire the stale one, so the graph can accumulate directly contradictory statements indefinitely if nothing consumes the `contradicts` edges.
- **Cache-backend feature parity is uneven.** The Tapes backend explicitly does not mirror updates, deletes, trace steps, or usage logs — only initial QA creation. Swapping `CACHE_BACKEND=tapes` silently narrows functionality compared to sqlite/postgres/redis, a trade-off a user could easily miss.
- **Keyword-overlap retrieval for session/trace sources** is cheap and LLM-free but will miss paraphrased or semantically-related-but-lexically-different matches — a real precision/recall trade-off versus the vector-backed graph path.
- **Fire-and-forget background bridging** (session → graph via an unmonitored `asyncio.Task`) trades reliability guarantees for responsiveness: if the process exits or the task's exception is swallowed, a session's distilled learnings may never reach the permanent graph, and the caller has no signal that this happened (by design — it's fully decoupled from the `remember()` return value).
- **Contradiction detection scope is narrow by construction**: only a 1-hop neighborhood of entities touched by _this_ ingestion is checked, capped at 500 facts — contradictions between facts that are more than one hop apart, or introduced by unrelated prior ingestions, are never compared.

Want me to go deeper into any single piece — e.g. `extract_graph_from_data`'s actual LLM extraction prompt, the `HybridRetriever`'s fact-ranking formula, or the `UserPreference`/personalization weighting math?