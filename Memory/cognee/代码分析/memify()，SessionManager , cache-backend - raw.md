### 1. High-Level Summary

All three pieces confirm the same design philosophy seen elsewhere in cognee: default behavior is deliberately cheap/deterministic (stream triplets, string-format fallback feedback), while LLM calls are opt-in extras gated behind explicit checks, and every LLM-backed stage degrades gracefully to a non-LLM fallback on failure.

### 2. Step-by-Step Execution Flow

**`memify()`** — [File: cognee/modules/memify/memify.py:27-146]

1. `resolve_memify_tasks()` fills in defaults when the caller supplies none: extraction defaults to `[Task(get_triplet_datapoints, triplets_batch_size=100)]` _only if_ `triplet_embedding` config is on, enrichment always defaults to `[Task(index_data_points)]` [cognee/memify_pipelines/memify_default_tasks.py:8-17].
2. `improve()`'s Stage 3 passes `data=[{}]` specifically to dodge the `get_memory_fragment` graph-projection branch (`if not data:` is `False` for a one-element list) [improve.py:279-282, memify.py:116-122] — confirms the earlier claim exactly.
3. `get_triplet_datapoints()` [cognee/tasks/memify/get_triplet_datapoints.py:175-283] ignores that sentinel `data` and instead pages directly through `graph_engine.get_triplets_batch(offset, limit=100)` in a loop, building one `Triplet` DataPoint per edge (`text = "{start}-›{relationship}-›{end}"`).
4. `index_data_points()` [cognee/tasks/storage/index_data_points.py:11-74] — the generic enrichment task — groups the yielded `Triplet`s by type/index-field and calls `vector_engine.create_vector_index()` + `vector_engine.index_data_points()` under a concurrency semaphore. This is the actual embedding call; it isn't triplet-specific, it's the same indexer used for any `DataPoint`.
5. `memify()` and `cognify()` are **sibling pipelines** — `memify()` never imports or calls `cognify()`. The one exception is `distill_session` (see below), which calls `cognify()` directly, bypassing `memify()` entirely.

**`SessionManager` + `SqlCacheAdapter`** — [File: cognee/infrastructure/session/session_manager.py, 938 lines]

1. Every turn — answered or not — ends in one `add_qa()` call inside `_run_session_turn()` [lines 345-458], so conversation history stays complete even for turns that only produced a feedback acknowledgment.
2. `_maybe_extract_agent_context()` [lines 265-304] fires right after a trace step is persisted, gated by `is_auto_feedback_enabled()`; it calls `extract_live_agent_context` (immediate) and `extract_pending_agent_context` (batched, watermark-based) from `session.agent_context_extraction`, both wrapped in bare try/except so a failure only logs — the trace row is already saved regardless.
3. Trace feedback text comes from `generate_agent_trace_feedback()` [cognee/infrastructure/session/session_agent_trace.py:38-81]: if there's no return value it skips the LLM entirely and uses `fallback_agent_trace_feedback()` (pure string templates like `"{origin} succeeded."`); otherwise it calls `LLMGateway.acreate_structured_output(response_model=AgentTraceFeedbackSummary)` and falls back to the same deterministic string on any exception.
4. `SqlCacheAdapter.create_qa_entry()` [cognee/infrastructure/databases/cache/sql/SqlCacheAdapter.py:505-550] takes a Postgres advisory transaction lock before inserting, purges expired rows for that session, then inserts and slides the session TTL forward. `update_qa_entry()` [661-703] uses `SELECT ... FOR UPDATE`, retries up to 3 times with backoff on detected deadlocks.

**`distill_session`** — [File: cognee/modules/session_distillation/distill.py:386-407]

1. Eligibility is **not** turn-count or time-based — the sole gate is whether any usable, "active-guidance" session-context entries exist (`load_distillable_session_inputs`, lines 122-147); raw QA history alone never triggers distillation.
2. A curator LLM call (`curate_batch`, response model `CuratorBatchOutput`) proposes lessons from chronologically interleaved QA + context-entry batches; a writer/rejecter LLM call (`write_or_reject`, response model `WrittenLesson`) then accepts or rejects each proposal, using vector-searched prior lessons and an entity glossary as grounding context.
3. Accepted lessons are **not** a bespoke DataPoint type — they're rendered as plain markdown strings (`render_lesson_document`) and ingested through the system's own `add()` + `cognify()` calls [lines 366-383], tagged with `node_set=["session_learnings", <session-scoped tag>]`. This is a self-contained internal pipeline — it does not call back into `improve()` or `memify()`, matching the no-recursion comment at `improve.py:445-446`.

### 3. Key Mechanisms / Special Handling

- The `data=[{}]` sentinel in `memify.py:116` is a subtle truthiness trick — a one-element list containing an empty dict is still truthy, so it deliberately skips the expensive graph-projection branch while still satisfying "truthy data was passed."
- `SessionManager` always writes a QA entry even for unanswered/feedback-only turns, which is what keeps `select_session_history`'s recency+semantic merge (from the earlier audit) complete.
- Both LLM-backed feedback paths (trace feedback, distillation's curator/writer) share the same philosophy as contradiction detection: wrap in try/except, degrade to something deterministic or a no-op rather than ever blocking the primary write path.

### 4. Unknowns / External Dependencies

- The actual text of the LLM prompt files (`agent_trace_feedback_summary_system.txt`, `session_distillation_curator_system.txt`, `session_distillation_writer_system.txt`) was referenced by filename but not quoted — their exact wording wasn't verified.
- `extract_live_agent_context` / `extract_pending_agent_context` internals (`cognee.infrastructure.session.agent_context_extraction`) were identified as the call targets but not traced line-by-line in this pass.
- The underlying Postgres advisory-lock mechanism and deadlock-detection SQL error codes used by `SqlCacheAdapter` rely on database-engine behavior external to cognee's own code.

Want me to go one level deeper into any of these — e.g. the actual curator/writer prompt text, or `extract_pending_agent_context`'s watermark logic?