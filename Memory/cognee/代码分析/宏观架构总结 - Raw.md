Given the scope of this analysis (remember/recall/improve/forget plus session cache internals), I'll delegate deep code tracing to a research agent to keep this thorough and accurate, then synthesize the explanation myself.

### 1. High-Level Summary

Cognee's memory layer has two coupled paths: a **permanent** path (`remember()` → `add()` → `cognify()` → `improve()`, writing into graph/vector DBs) and a **fast session-cache** path (`remember(session_id=...)` writing to a pluggable cache backend, with **graph "bridging"** fired as a background task). `recall()` is an orchestration layer over several **concurrent sources** (session cache, agent trace, session-context, the graph via `authorized_search`, tools, code, skills) with **a regex-only (no-LLM) router** choosing the graph search type and a **regex-only gate** deciding whether to also search skills.

### 2. Step-by-Step Execution Flow

**A. `remember()`** — [File: cognee/api/v1/remember/remember.py]

1. Entry `remember()` (line 647) dispatches by input shape: a `MemoryEntry` (QA/Trace/Feedback) goes straight to `SessionManager` methods via `_dispatch_session_entry()` (line 243); `content_type="code"`/`"skills"` route to dedicated pipelines; everything else falls into `_remember_inner()` (line 942).
2. **No `session_id` (permanent memory):** inside `_remember_inner`'s `_run()` closure (line 1391) it runs, in order: `add()` → `cognify()` → (if `self_improvement`, default `True`) `improve(dataset=..., session_ids=...)`. Defaults: `dataset_name="main_dataset"`, `self_improvement=True` (signature, lines 658-667).
3. **With `session_id` (session memory):** `_add_to_session()` (line 148) writes the data via `SessionManager.add_qa(answer=text)` and `remember()` returns immediately with `status="session_stored"`. If `self_improvement` is true (default), it fires a **non-blocking background task** `_session_improve()` (line 1361) that calls `improve(dataset=dataset_id, session_ids=[session_id])` — this is the "bridge" into the graph. The task is pinned in a module-level set `_BACKGROUND_REMEMBER_TASKS` (line 50) specifically so garbage collection can't cancel it early.

**B. `recall()`** — [File: cognee/api/v1/recall/recall.py, query_router.py, skill_gate.py]

1. `recall()` (line 340) resolves which sources to query via `normalize_scope()` (lines 465-479): with a bare `session_id` it's `["session","graph"]` with `auto_fallthrough=True` (a session hit short-circuits the graph call, line 1018); otherwise it's graph-only unless `scope` is explicit.
2. Sources run through per-source async functions (`_run_session`, `_run_trace`, `_run_session_context`, `_run_graph`, `_run_tools`, `_run_code`) sequentially, each tagging results with a `source` field (`"session"`, `"graph"`, etc.) — this is the `_source` key described in CLAUDE.md.
3. `_run_session`/`_run_trace` (lines 162, 220) do pure **keyword-overlap scoring over** cached Q&A/trace entries — **no LLM call**.
4. `_run_graph` (line 604) resolves `query_type` by calling `route_query()` from `query_router.py` (line 171) when `query_type` isn't pinned — a purely **regex-based weighted-rule scorer** (Cypher syntax, lexical/quoted phrases, temporal patterns, etc.), defaulting to `HYBRID_COMPLETION` on no match. It then calls `authorized_search()` directly (line 766) — the same function the top-level `search()` API ultimately calls — and logs search history itself since it bypasses that wrapper.
5. Concurrently (not blocking the main loop), if graph is in scope and the query looks procedural, `should_search_skills()` in [File: cognee/api/v1/recall/skill_gate.py:64] — another pure regex scorer with a numeric threshold (`_GATE_THRESHOLD=3.0`) — decides whether to also fire a skills lookup as a parallel task, merged in afterward.

**C. `improve()`** — [File: cognee/api/v1/improve/improve.py]

1. `improve()` (line 39) always runs a `memify()` call (line 284) for triplet-embedding indexing, as the last stage.
2. When called with `session_ids` (the bridge path from remember's background task), it additionally runs, each wrapped to fail open: feedback-weight application + cognifying session Q&A text into the graph (`_bridge_sessions`, line 338), persisting trace feedback (`_persist_session_traces`, line 514), pending-context extraction gated on `is_auto_feedback_enabled()` (`_extract_agent_context`, line 387), per-session distillation (`_distill_sessions`, line 428), and user-preference updates that no-op when `PERSONALIZATION_ENABLED` is off (`_update_user_preferences`, line 470).
3. A session-scoped mutex (`try_acquire_improve_lock`/`release_improve_lock`, lines 173-314) prevents two concurrent `improve()` calls on the same session from duplicating work.

**D. `forget()`** — [File: cognee/api/v1/forget/forget.py]

1. `forget()` (line 22) requires exactly one of `dataset`/`dataset_id`, then branches (lines 79-90) on `everything` / `memory_only` / `data_id` into six distinct handlers, ranging from full-account wipe (`_forget_everything`, line 192) down to single-item memory-only deletion that preserves the raw file (`_forget_data_memory`, line 379, resets only the `cognify_pipeline` status key).
2. Authorization (`_resolve_dataset_id`, line 476, requiring `"delete"` permission) is checked **before** any dataset-database context is entered, and the dataset lock is acquired before the DB-queue slot — both ordering choices are explicitly commented as deliberate fixes for prior bugs.

### 3. Key Mechanisms / Special Handling

- **No LLM calls anywhere in recall's routing or gating logic.** Both `route_query()` [File: cognee/api/v1/recall/query_router.py:171] and `should_search_skills()` [File: cognee/api/v1/recall/skill_gate.py:64] are deterministic regex/weight scorers with negation detection (a 20-char lookback for "not/n't/no/never/without/lack"). This matches CLAUDE.md's claim that auto-routing is "free" (no LLM call).
- **The session→graph "bridge" is not a daemon.** It's a plain `asyncio.create_task()` fired inline inside `remember()` [File: cognee/api/v1/remember/remember.py:1358-1379] whenever `self_improvement=True`. The agent noted `improve.py`'s docstring also references an "idle-watcher" and "SessionEnd" as other triggers of the same lock, implying other background callers exist elsewhere — but only the `remember()`-fired task was directly verified.
- **`AUTO_FEEDBACK`'s per-turn call** is the one real LLM call in this whole flow: `analyze_turn_for_session_context()` [File: cognee/infrastructure/session/feedback_detection.py:45] calls `LLMGateway.acreate_structured_output(..., response_model=SessionTurnAnalysis)`, wrapped in try/except so an LLM failure returns an empty analysis rather than blocking the turn.
- **`memory_only` deletes are strictly narrower than full deletes**: they drop graph/vector state but keep the raw file and `Data` row, only resetting the `cognify_pipeline` status key so a later `cognify()` can rebuild — confirmed in `_forget_data_memory` / `_forget_dataset_memory` [File: cognee/api/v1/forget/forget.py:379, 268].

### 4. Unknowns / External Dependencies

- The actual network call and provider-side behavior of `LLMGateway.acreate_structured_output` (ultimately via litellm to OpenAI/Anthropic/Gemini/Bedrock/Ollama/etc.) is not in the local codebase.
- Cache backends `RedisAdapter` and `TapesCacheAdapter` (the latter calling an external `tapes_ingest_url` service, default `http://localhost:8082`) rely on external servers whose internal behavior wasn't traced.
- The underlying vector/graph/relational database engines (LanceDB, Kuzu/Ladybug, Neo4j, pgvector, SQLite/Postgres via SQLAlchemy) are external infrastructure — only the adapter call sites were confirmed, not the databases' own internals.
- `memify()`'s internal triplet-embedding mechanics were referenced by `improve.py`'s comments but not read line-by-line in this pass — flagged as not fully verified rather than guessed.

Want me to go deeper into any specific piece — e.g. the `memify()` internals, the `SessionManager`/cache-backend code itself, or the `distill_session` / contradiction-detection logic?