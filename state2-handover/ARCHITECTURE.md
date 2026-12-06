# State 2 architecture survey

Survey date: 2026-11-30 (Asia/Saigon). Source baseline: `0a0eefa3a721fd0ca7b48f58d0644244f6a96bb5`.

| Area | Actual call path and dependencies |
|---|---|
| Boot | `main.lifespan` loads retrieval YAML, creates the engine, warms embedding/reranker models, starts session cleanup. `/health` describes task deadlines; `/ready` checks availability. |
| Scope | `study_sessions.resolve_scope` checks bearer leases and legacy scope. Session registry stores hashed tokens and expiry in SQLite. Upload/delete and indexing invalidate scoped caches. |
| Ingestion | Upload validates PDF/DOCX and size, then `ingestion_flow` parses, cleans, chunks (512/100), builds stable metadata and indexes; debug exports are optional. |
| Retrieval | `RetrievalEngine` uses scoped BM25 + dense, RRF, reranking, cache invalidation. `request_flow.execute_retrieval` falls back to RRF for reranker/device failures within the same scope. |
| Chat | Route budget covers retrieval + worker generation. `plan_chat_query` produces bounded targets; `retrieve_chat_evidence` gates body anchors, method-specific scores and coverage; `rag_engine` generates cited text or extracts evidence. |
| Quiz | Scope emptiness check, `quiz_topic_filter`, retrieval top-k 8, diverse evidence; generation drafts, independently solves without seeing the proposed answer, audits explanations/distinctness, refills missing slots. |
| Roadmap | Scoped inventory scroll, body topic filter, catalog filter, deduplicated curriculum, evidence-based dependencies, topological ordering, draft/review JSON and validated assembly. |
| LLM | Shared OpenAI-compatible client, SDK retries disabled, bounded application retries, ContextVar absolute monotonic deadlines propagated into worker threads. HTTP cancellation releases the caller; it cannot guarantee cancellation of an SDK call already in flight. |
| Frontend | Streamlit screens use `api_client`; task read timeouts derive from `/health` plus margin. Error codes map to human messages. Counts, sources and modes must be checked separately from HTTP 200. |
| Evaluation | Stage 02/03 corpus and labels frozen; Stage 04 controlled retrieval/generation and AC-04 live HTTP are distinct protocols; Stage 05 consolidates results. Original reports remain immutable. |

Directly reviewed: State 2 plan (all sections), README, data contracts, architecture, MVP description, retrieval/generation configs; the five Evaluation reports; Evaluation README, CLI, server runner, HTTP pacing and judging; orchestration, LLM, RAG, study generation, output validation, citations, scores, API routes/config, session and document lifecycle paths; frontend API and relevant unit/integration tests. Large datasets were inspected through JSON schemas/records and manifests rather than read line by line. Repository file inventory was scanned across backend, frontend, configs, docs, tests and evaluation.

`ROADMAP_TO_FINAL.md` is absent in this checkout; the State 2 plan refers to an agreed conversation copy. Several old READMEs and `docs/architecture.md` describe skeletons although production modules are already implemented. Current source and `docs/data_contracts.md` take precedence.

Protected State 3 variables: BM25, dense embeddings, RRF/reranker, chunking, default candidate pool/top-k, ground truth, benchmark artifacts and original runtime indexes. No optimization sweep belongs to State 2.
