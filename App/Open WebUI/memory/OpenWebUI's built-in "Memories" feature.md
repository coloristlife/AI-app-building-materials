This matches OpenWebUI's built-in "Memories" feature. Let me do proper Step 1 discovery — read the full implementation and trace how memories get injected back into chat context.

## Step 1 — Discovery Report

**Feature located:** OpenWebUI's persistent memory system (backend), matching your description exactly — it lets the assistant recall durable facts about a user across separate chats.

**Repo:** `/Users/yani_dong/Documents/AIPOC/open-webui-main`

### Complete implementation / call chain

| Layer                | File                                                                                                                                                      | Role                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| -------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Data model           | `backend/open_webui/models/memories.py`                                                                                                                   | `Memory` SQLAlchemy table (`id, user_id, type[user\|context], path, content, meta, created_at, updated_at`) + `MemoriesTable` CRUD, plus `apply_memory_operations()` (batch add/replace/move/remove)                                                                                                                                                                                                                                                   |
| Core logic           | `backend/open_webui/utils/memory.py` (~400 lines)                                                                                                         | Path-based ranking/search (`_path_rank`, `search_memory_rows`), context assembly (`add_memory_context` — builds a `<memory_context>` system-message block from 3 sources: all `user`-type memories, path-neighborhood matches, and vector-search hits), and the periodic **background reviewer** (`review_memory_after_turn` → `_review_memory` → `_generate_memory_operations`, which prompts an LLM every N turns to decide add/replace/move/remove) |
| REST API             | `backend/open_webui/routers/memories.py` (630 lines)                                                                                                      | CRUD + `/query` (vector search), `/search`, `/paths`, `/path`, `/reindex`, `/reset` endpoints; also maintains a per-user vector collection (`user-memory-{user_id}`) in parallel with the SQL rows                                                                                                                                                                                                                                                     |
| Tool-calling surface | `backend/open_webui/tools/builtin.py`                                                                                                                     | Exposes `list_memory_paths`, `read_memory_path`, `search_memories`, add/update as **function-calling tools** the LLM can invoke mid-conversation (a second, active path alongside the passive auto-injection)                                                                                                                                                                                                                                          |
| Wiring into chat     | `backend/open_webui/utils/middleware.py:2667` (inlet) and `:3861` (outlet)                                                                                | Inlet: if the "memory" feature + `memories.system_context.enable` are on, injects context before the LLM call. Outlet: after every Nth user turn, kicks off the async background review                                                                                                                                                                                                                                                                |
| Frontend             | `src/lib/components/chat/Settings/Personalization/MemoryModal.svelte` + toggles in `Personalization.svelte`, `Capabilities.svelte`, `BuiltinTools.svelte` | CRUD UI + per-model/per-chat enable toggles                                                                                                                                                                                                                                                                                                                                                                                                            |

### Project-specific coupling found

- SQLAlchemy `Base` + OpenWebUI's own async session/DB machinery
- A dynamic `Config` singleton (DB-backed runtime settings: `memories.enable`, `memories.system_context.enable`, `memories.review_interval_turns`, `memories.background_review.enable`, `memories.user_char_limit`, `memories.context_char_limit`, `rag.relevance_threshold`)
- `ASYNC_VECTOR_DB_CLIENT` — an abstraction over Chroma/Qdrant/Milvus/pgvector etc.
- `request.app.state.EMBEDDING_FUNCTION` — pluggable, but only reachable via a FastAPI `Request`
- FastAPI `Depends(get_verified_user)` / `Depends(get_admin_user)` auth
- Internal event bus (`publish_event`/`EVENTS`) for realtime UI sync
- Recursion back into OpenWebUI's own `generate_chat_completion()` for the background-review LLM call

### Edge cases / behavior worth preserving

- Path-based ranking (exact match > ancestor > descendant > siblings > shared segments > same leaf name)
- De-duplication across the 3 context sources by memory ID
- Separate character-limit truncation for "user" vs "context" sections
- Idempotent `<memory_context>` block: finds and replaces a prior one in the system message rather than stacking duplicates
- Reviewer only fires every `review_interval_turns` (default 10) turns, as a fire-and-forget background task with failure logged, not raised
- Explicit rule in the review prompt against saving one-off/transient facts, secrets, or credentials
- Duplicate-add detection (same `user_id+content+type+path`) → skipped, not re-inserted

### ⚠️ License flag (needs your decision)

OpenWebUI's license is a modified BSD-3 with a **branding-retention clause**: you can't remove/alter the "Open WebUI" identifiers unless (a) the deployment has ≤50 end users per rolling 30 days, (b) you have written permission, or (c) an enterprise license. There's literally a code comment on the review prompt's system string (`"You are Open WebUI's private memory reviewer."`) saying not to touch it "except as LICENSE permits." If we extract this as a rebranded, standalone library, that string (and the license notice itself) needs to stay intact unless you fall under one of those exceptions.

### Open questions before I move to Step 2

1. **Scope** — backend logic + REST API only, or also port the Svelte `MemoryModal.svelte` UI?
2. **Destination folder** — the source feature lives in `open-webui-main`, not in this `stock` project. Since it's unrelated, should the new component go at `/Users/yani_dong/Documents/AIPOC/<new-folder>/` (sibling to `open-webui-main`), or somewhere under `stock/`?
3. Comfortable with the license constraint above (keep attribution/branding string as-is unless you have a basis to remove it)?