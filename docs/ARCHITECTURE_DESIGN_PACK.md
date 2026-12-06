# Architecture & Design Pack

Tài liệu này tổng hợp sơ đồ kiến trúc, luồng tuần tự, hợp đồng giao tiếp và mã giả (pseudocode) cho các thành phần cốt lõi của hệ thống **DSA Document Assistant Using Hybrid RAG (MVP V2)**.

---

## 1. System-Context Diagram

```mermaid
flowchart TB
  Student["Sinh viên (Browser)"] -->|HTTP UI :8501| FE["Streamlit Frontend"]
  FE -->|REST + Bearer Token :8000| BE["FastAPI Backend"]
  BE <-->|Vector Search & Payload| QD["Qdrant (Local / Server :6333)"]
  BE <-->|Session Lease & Hash| DB["SQLite Session Registry"]
  BE <-->|Temp Files & Debug Chunks| FS["Runtime Filesystem (data/runtime)"]
  BE -->|Chat / JSON Schema Strict| GROQ["Groq LLM API (gpt-oss-120b)"]
```

---

## 2. Component Diagram (Backend & Frontend)

```mermaid
flowchart LR
  subgraph Frontend["Frontend (frontend/)"]
    APP["app.py (Session + Nav)"]
    CLIENT["api_client.py"]
    SCREENS["chat_ui / upload_ui / quiz_ui / revision_ui"]
    APP --> SCREENS --> CLIENT
  end

  subgraph API["API Gateway (backend/app/api/)"]
    ROUTES["sessions, upload, documents, chat, quiz, revision, health"]
    MW["ObservabilityMiddleware (X-Process-Time-MS + StudyMetrics)"]
  end

  subgraph Orch["Orchestration (backend/app/orchestration/)"]
    SESS["study_sessions.py"]
    ING["ingestion_flow.py"]
    ROUTER["intent_router.py + chat_retrieval.py"]
    REQ["request_flow.py + study_evidence.py"]
  end

  subgraph Core["Core Capabilities"]
    B1["document_processing (Parse, Clean, Chunk, Metadata)"]
    C1["retrieval (BM25 Cache, Dense, RRF, BGE Rerank, Indexing)"]
    C2["generation (llm_client, rag_engine, quiz, revision, study_planner)"]
    D2["safety (guardrail.py, policies.py) -- CHUA TRIEN KHAI"]
  end

  CLIENT -->|HTTP| MW --> ROUTES
  ROUTES --> SESS
  ROUTES --> ING --> B1 --> C1
  ROUTES --> REQ --> ROUTER --> C1
  REQ --> C2
  ROUTES -.->|Dự kiến W6| D2
```

---

## 3. Sequence Diagrams cho các luồng chính

### 3.1. Upload & Ingestion Flow (`POST /api/upload`)

```mermaid
sequenceDiagram
  autonumber
  actor U as Sinh viên
  participant UI as upload_ui.py
  participant API as upload.py
  participant SESS as study_sessions.py
  participant B1 as document_processing
  participant C1 as retrieval/indexing.py
  participant QD as Qdrant

  U->>UI: Chọn tối đa 10 file PDF/DOCX (<=15MB)
  UI->>API: POST /api/upload (Bearer token, file)
  API->>SESS: resolve_scope() -> kiểm tra token hash & TTL
  API->>API: validate_mutable_scope(), kiểm tra định dạng & size
  API->>B1: parse_document() -> clean_text() -> chunk_text() -> build_chunk()
  B1-->>API: list[DocumentChunk]
  API->>C1: build_index(chunks, replace_document_id)
  C1->>QD: Embed MiniLM + Upsert points + Delete stale points
  C1->>C1: invalidate_all_bm25_caches(collection, corpus, workspace)
  API-->>UI: 200 OK (indexed_chunks, replaced, scope_count)
```

### 3.2. Chat Flow (`POST /api/chat`)

```mermaid
sequenceDiagram
  autonumber
  actor U as Sinh viên
  participant API as chat.py
  participant ORCH as request_flow & intent_router
  participant RET as RetrievalEngine
  participant GEN as rag_engine.py
  participant LLM as Groq API

  U->>API: POST /api/chat {"query": "..."}
  API->>ORCH: study_request_budget("chat") + plan_chat_query()
  loop Tối đa MAX_CHAT_RETRIEVALS = 4 lần
    ORCH->>RET: retrieve(hybrid_rerank, fallback hybrid_rrf)
    RET-->>ORCH: ranked chunks
    ORCH->>ORCH: _anchors() & _confirmed() lọc theo SCORE_THRESHOLDS
  end
  alt Không có bằng chứng đạt ngưỡng
    ORCH-->>GEN: coverage.passages = []
    GEN-->>API: RAGResponse(generation_mode="abstained", confidence=0.0)
  else Có bằng chứng
    GEN->>LLM: generate_answer(QA_SYSTEM_PROMPT + context + coverage)
    alt LLM lỗi hoặc không gắn citation [n] hợp lệ
      GEN->>GEN: Fallback extractive (trích nguyên văn đoạn nguồn)
    end
    GEN-->>API: RAGResponse(citations, confidence_score, generation_mode)
  end
```

### 3.3. Quiz 3-Pass Verification (`POST /api/quiz`)

```mermaid
sequenceDiagram
  autonumber
  participant API as quiz.py
  participant RET as retrieve_for_quiz
  participant GEN as quiz_generator.py
  participant LLM as Groq (JSON Schema strict)

  API->>RET: Tìm chứng cứ theo chủ đề + diverse_evidence()
  loop Tối đa MAX_PASSES = 3 lượt (khi còn câu thiếu & đủ deadline)
    GEN->>LLM: Pass 1 (quiz.candidate): sinh câu hỏi cho các slot còn trống
    GEN->>GEN: Loại câu thiếu 4 đáp án khác nhau / chứa tham chiếu ẩn
    GEN->>LLM: Pass 2 (quiz.checker): giải độc lập (ẩn đáp án & giải thích draft)
    GEN->>GEN: Kiểm tra unique_answer, on_topic, self_contained, vietnamese, supports_quote()
    GEN->>LLM: Pass 3 (quiz.explanation): kiểm tra giải thích hợp lệ & không trùng ý
    GEN->>GEN: Lọc trùng SequenceMatcher >= 0.90
  end
  API-->>API: Trả QuizResponse (requested_count, generated_count, questions)
```

---

## 4. Interface Contracts chính

Chi tiết schema chuẩn nằm trong [backend/app/schemas/contracts.py](file:///c:/Users/ASUS/OneDrive/Desktop/DSA-Document-Assistant-Using-Hybrid-RAG/backend/app/schemas/contracts.py) và [docs/data_contracts.md](file:///c:/Users/ASUS/OneDrive/Desktop/DSA-Document-Assistant-Using-Hybrid-RAG/docs/data_contracts.md):

- **B1 → C1:** `DocumentChunk(chunk_id, document_id, filename, page, section, text, metadata)`
- **C1 → C2/A1:** Danh sách dict evidence gồm `chunk_id`, `document_id`, `filename`, `page`, `section`, `text`, `metadata`, `score`, `rank`, `retrieval_method`, `corpus_id`, `workspace_id`.
- **C2 → A1 → A2:** `RAGResponse` (`query`, `answer`, `citations`, `confidence_score`, `is_safe`, `generation_mode`, `generation_error`), mở rộng cho `QuizResponse` (`questions`, `requested_count`, `generated_count`) và `RoadmapResponse` (`items`, `uncovered_topics`, `warnings`).
- **D2 → A1/C2 (chờ triển khai):** `GuardrailResult(is_safe, risk_category, refusal_message)`.

---

## 5. Pseudocode các thuật toán cốt lõi

### 5.1. Hybrid Retrieval + Cache Fingerprint + RRF + Rerank Fallback (`hybrid_search.py`, `request_flow.py`)

```text
FUNCTION ExecuteRetrieval(engine, query, workspace_id, corpus_id, top_k=5):
    TRY:
        RETURN HybridRetrieve(engine, query, "hybrid_rerank", top_k, corpus_id, workspace_id)
    CATCH exc IF exc mentions CUDA/OOM/rerank/torch:
        LOG warning("Reranking failed; falling back to hybrid_rrf")
        RETURN HybridRetrieve(engine, query, "hybrid_rrf", top_k, corpus_id, workspace_id)

FUNCTION HybridRetrieve(engine, query, method, top_k, corpus_id, workspace_id):
    candidate_k = MAX(top_k, config.candidate_top_k)
    scope = ScopeFilter(corpus_id, workspace_id)

    IF method != "dense":
        fp = ComputeScopeFingerprint(client, scope)  // count + hash 5 point đầu
        bm25 = BM25Cache.Get(scope, ttl=config.bm25_cache_ttl, fingerprint=fp)
        IF bm25 IS NULL:
            records = ScrollAllPayloads(client, scope)
            bm25 = BuildBM25(records, k1, b, accent_insensitive) // dùng PyVi tokenize
            BM25Cache.Put(scope, bm25, fp)
        lexical = bm25.Search(query, candidate_k)

    IF method != "bm25":
        dense = SearchDenseQdrant(client, Embed(query), scope, candidate_k)

    IF method == "bm25": RETURN lexical[:top_k]
    IF method == "dense": RETURN dense[:top_k]

    // Reciprocal Rank Fusion
    scores = {}
    FOR list IN [lexical, dense]:
        FOR rank, chunk IN enumerate(list, start=1):
            scores[chunk.chunk_id] += 1.0 / (config.rrf_k + rank)
    fused = SortByScoreDesc(scores)[:candidate_k]

    IF method == "hybrid_rrf": RETURN fused[:top_k]
    RETURN CrossEncoderRerank(query, fused, model=config.reranker_model, top_k=top_k)
```

### 5.2. Roadmap Prerequisite DAG & Topological Order (`study_planner.py`)

```text
FUNCTION BuildOrderedRoadmap(evidence, topic):
    catalog, passages = BuildCurriculum(evidence, topic) // tối đa 2 passage / subtopic
    graph = {t.id: [] for t in catalog}

    FOR t IN catalog:
        text = JoinPassages(t.sources)
        explicit = ExtractConceptsAfterDependencyKeywords(text) // "requires", "tiên quyết", ...
        related = {p IN FOUNDATIONS[tag] IF p mentioned in text}
        FOR parent_name IN (explicit UNION related):
            FOR candidate IN catalog matching parent_name:
                IF NOT Reaches(graph, candidate.id, t.id): // tránh chu trình (DAG)
                    graph[t.id].append(candidate.id)

    // Topological sort ưu tiên mục cơ bản trước, nâng cao sau
    pending = Sort(catalog, key = is_advanced - is_basic)
    completed = SET()
    order = []
    WHILE pending NOT EMPTY:
        next_topic = First(c IN pending WHERE graph[c.id] SUBSET OF completed)
        pending.remove(next_topic)
        completed.add(next_topic.id)
        order.append(next_topic)
    RETURN order, passages, graph
```

### 5.3. Session Lifecycle & TTL Purge (`study_sessions.py`)

```text
FUNCTION CreateSession():
    workspace = "session-" + RandomHex(32)
    token = RandomUrlSafe(32)
    INSERT INTO study_sessions(workspace, sha256(token), now + TTL)
    RETURN {token, workspace, "study-sessions", expires_at}

FUNCTION BackgroundSweepLoop(engine):
    WHILE NOT stopping:
        expired_or_deleted = SELECT workspace FROM study_sessions WHERE expires <= now OR deleting = 1
        FOR ws IN expired_or_deleted:
            WITH scope_mutation_lock(collection, "study-sessions", ws):
                DeleteQdrantPoints(scope_filter("study-sessions", ws))
                InvalidateBM25Cache("study-sessions", ws)
                RemoveDebugAndUploadDirs(ws)
                DELETE FROM study_sessions WHERE workspace = ws AND deleting = 1
        WAIT(SESSION_CLEANUP_SECONDS)
```
