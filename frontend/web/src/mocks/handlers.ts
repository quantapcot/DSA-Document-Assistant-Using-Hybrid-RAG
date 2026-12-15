import { delay, http, HttpResponse } from "msw";
import { MAX_UPLOAD_BYTES, SUPPORTED_EXTENSIONS, getFileExtension } from "@/api/validation";
import {
  MOCK_CITATIONS_AVL,
  MOCK_CITATIONS_GRAPH,
  MOCK_CITATIONS_SORT,
  MOCK_QUIZ_QUESTIONS_AVL,
  MOCK_QUIZ_QUESTIONS_GRAPH,
  MOCK_ROADMAP_TREE,
} from "@/mocks/fixtures";
import {
  createMockSession,
  deleteMockSession,
  expireMockSession,
  getMockSessionStore,
  inferConceptsForFilename,
  mockConfig,
  saveMockMutation,
} from "@/mocks/state";
import type { ChatRequest, QuizRequest, RoadmapRequest, StudyTopicsRequest } from "@/types/api";

function unauthorizedResponse() {
  return HttpResponse.json(
    {
      detail: {
        code: "invalid_session",
        message: "Phiên học không hợp lệ hoặc đã hết hạn.",
      },
    },
    { status: 401 },
  );
}

function isMixedQuizTopic(topic: string): boolean {
  const trimmed = topic.trim();
  if (/^[&,;/+]|(?:[&,;/+]|\b(?:and|or|và|hoặc))$/i.test(trimmed)) return true;
  if (/,,|;;|\|\|/.test(trimmed)) return true;
  const lower = trimmed.toLowerCase();
  const hasTree = /\b(tree|avl|bst|cây)\b/i.test(lower);
  const hasGraph = /\b(graph|bfs|dfs|dijkstra|đồ thị)\b/i.test(lower);
  const hasSort = /\b(sort|sorting|quick sort|merge sort|sắp xếp)\b/i.test(lower);
  const groupCount = [hasTree, hasGraph, hasSort].filter(Boolean).length;
  return groupCount > 1;
}

async function mockPause() {
  if (mockConfig.artificialDelayMs > 0) {
    await delay(mockConfig.artificialDelayMs);
  }
}

export const handlers = [
  http.get(/\/health$/, async () => {
    await mockPause();
    if (mockConfig.forceHealthDown) {
      return HttpResponse.json({ detail: "service_unavailable" }, { status: 503 });
    }
    return HttpResponse.json({
      status: "healthy",
      service: "DSA Study Assistant AI Agent (Mock Mode)",
      environment: "mock",
      version: "1.0.0",
      study_request_timeouts: {
        chat: 90,
        quiz: 240,
        revision: 240,
      },
    });
  }),

  http.get(/\/ready$/, async () => {
    await mockPause();
    if (mockConfig.forceHealthDown || mockConfig.forceNotReady) {
      return HttpResponse.json({ detail: "qdrant_unavailable" }, { status: 503 });
    }
    return HttpResponse.json({
      status: "ready",
      retrieval: "ready",
      qdrant: "ready",
      reranker_configured: true,
    });
  }),

  http.post(/\/api\/sessions$/, async () => {
    await mockPause();
    if (mockConfig.forceHealthDown) {
      return HttpResponse.json({ detail: "Backend unavailable" }, { status: 503 });
    }
    const session = createMockSession();
    return HttpResponse.json(session, {
      status: 201,
      headers: { "Cache-Control": "no-store" },
    });
  }),

  http.delete(/\/api\/sessions\/current$/, async ({ request }) => {
    await mockPause();
    const authHeader = request.headers.get("Authorization");
    const entry = getMockSessionStore(authHeader);
    if (!entry) {
      return unauthorizedResponse();
    }
    const url = new URL(request.url);
    const forcePending =
      typeof window !== "undefined" && window.sessionStorage.getItem("dsa_mock_force_delete_202") === "true";
    if (forcePending) {
      window.sessionStorage.removeItem("dsa_mock_force_delete_202");
    }
    const pending =
      url.searchParams.get("pending") === "true" ||
      entry.session.token.endsWith("_pending") ||
      forcePending;
    deleteMockSession(entry.session.token);
    if (pending) {
      return new HttpResponse(null, { status: 202 });
    }
    return HttpResponse.json({ status: "deleted" }, { status: 200 });
  }),

  http.get(/\/api\/documents$/, async ({ request }) => {
    await mockPause();
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();
    return HttpResponse.json({
      documents: entry.documents,
      total: entry.documents.length,
      workspace_id: entry.session.workspace_id,
      corpus_id: entry.session.corpus_id,
    });
  }),

  http.post(/\/api\/upload$/, async ({ request }) => {
    await delay(Math.max(mockConfig.artificialDelayMs, 260));
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const formData = await request.formData();
    const file = formData.get("file");
    if (!(file instanceof File)) {
      return HttpResponse.json({ detail: "Missing file field." }, { status: 400 });
    }

    const filename = file.name;
    const ext = getFileExtension(filename);
    if (!SUPPORTED_EXTENSIONS.includes(ext as (typeof SUPPORTED_EXTENSIONS)[number])) {
      return HttpResponse.json({ detail: "Only PDF, DOCX, PNG, JPG, and JPEG files are supported." }, { status: 400 });
    }
    if (file.size === 0) {
      return HttpResponse.json({ detail: "The file is empty." }, { status: 400 });
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      return HttpResponse.json({ detail: "The maximum file size is 15 MB." }, { status: 413 });
    }
    const lower = filename.toLowerCase();
    if (lower.includes("corrupt") || lower.includes("scanned") || lower.includes("empty_text")) {
      return HttpResponse.json({ detail: `No readable text in '${filename}'.` }, { status: 400 });
    }
    if (lower.includes("503")) {
      return HttpResponse.json({ detail: "Retrieval is not ready." }, { status: 503 });
    }

    const existingIdx = entry.documents.findIndex((d) => d.filename === filename);
    const replaced = existingIdx >= 0;
    const docId = replaced
      ? entry.documents[existingIdx].document_id
      : `doc_${Math.random().toString(16).slice(2, 10)}`;
    const sizeKb = Math.max(1, Number((file.size / 1024).toFixed(2)));
    const indexedChunks = Math.max(4, Math.min(48, Math.round(sizeKb / 12) + 4));
    const pageCount = Math.max(1, Math.round(indexedChunks / 2));

    const isImage = ext === ".png" || ext === ".jpg" || ext === ".jpeg";
    const newDoc = {
      document_id: docId,
      filename,
      chunk_count: indexedChunks,
      page_count: isImage ? 1 : pageCount,
      file_type: isImage ? "image" : ext.slice(1),
      size_kb: sizeKb,
      uploaded_at: new Date().toISOString(),
      ocr_used: isImage,
      extraction_source: isImage ? "ocr" : "native",
    };

    if (replaced) {
      entry.documents[existingIdx] = newDoc;
      entry.concepts = entry.concepts.filter((c) => c.document_id !== docId);
    } else {
      entry.documents.push(newDoc);
    }

    const inferred = inferConceptsForFilename(
      filename,
      docId,
      entry.session.workspace_id,
      entry.session.corpus_id,
    );
    for (const concept of inferred) {
      if (!entry.concepts.some((existing) => existing.canonical_id === concept.canonical_id)) {
        entry.concepts.push(concept);
      }
    }
    saveMockMutation();

    return HttpResponse.json({
      filename,
      document_id: docId,
      total_chunks: indexedChunks,
      indexed_chunks: indexedChunks,
      scope_count: entry.documents.reduce((acc, d) => acc + d.chunk_count, 0),
      corpus_id: entry.session.corpus_id,
      workspace_id: entry.session.workspace_id,
      status: "success",
      stored_as: `${docId}${ext}`,
      size_kb: sizeKb,
      replaced,
      message: `Đã lập chỉ mục ${indexedChunks} chunks cho '${filename}'.`,
    });
  }),

  http.delete(/\/api\/documents\/([^/?]+)$/, async ({ request }) => {
    await mockPause();
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const pathname = new URL(request.url).pathname;
    const documentId = decodeURIComponent(pathname.split("/").pop() || "");
    const idx = entry.documents.findIndex((d) => d.document_id === documentId);
    if (idx < 0) {
      return HttpResponse.json({ detail: "Document not found in this scope." }, { status: 404 });
    }
    const [removed] = entry.documents.splice(idx, 1);
    entry.concepts = entry.concepts.filter((c) => c.document_id !== documentId);
    saveMockMutation();

    return HttpResponse.json({
      status: "deleted",
      document_id: documentId,
      filename: removed.filename,
      workspace_id: entry.session.workspace_id,
      corpus_id: entry.session.corpus_id,
      deleted_chunks: removed.chunk_count,
      deleted_physical_files: [`${documentId}.${removed.file_type}`],
      message: `Deleted '${removed.filename}'.`,
    });
  }),

  http.post(/\/api\/chat$/, async ({ request }) => {
    await delay(Math.max(mockConfig.artificialDelayMs, 250));
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const body = (await request.json()) as Partial<ChatRequest>;
    const query = (body.query || "").trim();
    if (!query || query.length > 2000) {
      return HttpResponse.json({ detail: "Câu hỏi phải từ 1 đến 2000 ký tự." }, { status: 422 });
    }
    if (body.history) {
      if (!Array.isArray(body.history) || body.history.length > 12) {
        return HttpResponse.json({ detail: "History vượt quá 12 lượt." }, { status: 422 });
      }
      for (const turn of body.history) {
        if (turn.role !== "user" && turn.role !== "assistant") {
          return HttpResponse.json({ detail: "History role không hợp lệ." }, { status: 422 });
        }
      }
    }

    const qLower = query.toLowerCase();
    if (qLower.includes("504") || qLower.includes("simulate_timeout")) {
      return HttpResponse.json(
        { detail: { code: "timeout", message: "Groq đã vượt thời gian xử lý cho phép." } },
        { status: 504 },
      );
    }
    if (qLower.includes("429") || qLower.includes("simulate_rate_limit")) {
      return HttpResponse.json({ detail: "Rate limit exceeded." }, { status: 429 });
    }
    if (qLower.includes("503")) {
      return HttpResponse.json({ detail: "Hệ thống truy xuất chưa sẵn sàng." }, { status: 503 });
    }
    if (qLower.includes("401") || qLower.includes("simulate_expired")) {
      expireMockSession(entry.session.token);
      return unauthorizedResponse();
    }
    if (qLower.includes("network_error")) {
      return HttpResponse.error();
    }

    if (entry.documents.length === 0) {
      return HttpResponse.json(
        {
          query,
          answer: "Workspace chưa có tài liệu nào. Vui lòng tải tài liệu môn học (PDF/DOCX) để bắt đầu.",
          citations: [],
          confidence_score: 0.0,
          is_safe: true,
          generation_mode: "abstained",
          generation_error: null,
        },
        { headers: { "X-Process-Time-MS": "42.10" } },
      );
    }

    if (qLower.includes("extractive") || qLower.includes("fallback") || qLower.includes("truncated")) {
      return HttpResponse.json(
        {
          query,
          answer:
            "**[1]** Cây AVL là cây nhị phân tìm kiếm tự cân bằng trong đó hiệu chiều cao giữa cây con trái và cây con phải (hệ số cân bằng) tại mọi nút thuộc {-1, 0, 1}.\n\n" +
            "**[2]** Nhờ duy trì chiều cao O(log n), các thao tác tìm kiếm, chèn và xóa trên cây AVL đều có độ phức tạp thời gian trường hợp xấu nhất là O(log n).",
          citations: MOCK_CITATIONS_AVL,
          confidence_score: 0.78,
          is_safe: true,
          generation_mode: "extractive",
          generation_error: "truncated_text",
        },
        { headers: { "X-Process-Time-MS": "312.40" } },
      );
    }

    if (qLower.includes("abstain") || qLower.includes("blockchain") || qLower.includes("quantum")) {
      return HttpResponse.json(
        {
          query,
          answer:
            "⚠️ **Không tìm thấy nội dung phù hợp trong tài liệu.**\n\n" +
            "Hệ thống chưa tìm thấy bằng chứng liên quan đến câu hỏi của bạn trong kho tài liệu hiện tại.",
          citations: [],
          confidence_score: 0.0,
          is_safe: true,
          generation_mode: "abstained",
          generation_error: null,
        },
        { headers: { "X-Process-Time-MS": "118.25" } },
      );
    }

    const historyText = (body.history || []).map((h) => h.content.toLowerCase()).join(" ");
    const isFollowUpAboutNegativeWeights =
      (qLower.includes("âm") || qLower.includes("negative") || qLower.includes("nó")) &&
      (qLower.includes("dijkstra") || historyText.includes("dijkstra"));

    if (isFollowUpAboutNegativeWeights || qLower.includes("dijkstra") || qLower.includes("đồ thị") || qLower.includes("bfs")) {
      return HttpResponse.json(
        {
          query,
          answer: isFollowUpAboutNegativeWeights
            ? "Tài liệu quy định **thuật toán Dijkstra** áp dụng cho đồ thị có **trọng số cạnh không âm** [1]. Khi có cạnh trọng số âm, tài liệu **không đảm bảo tính đúng đắn** của kết quả Dijkstra vì chiến lược tham lam giả định độ dài đường đi không giảm khi mở rộng thêm cạnh [2].\n\nĐộ phức tạp với Binary Heap và danh sách kề là $O((V + E) \\log V)$ [2]."
            : "### Thuật toán Dijkstra [1]\n\nThuật toán Dijkstra sử dụng **Priority Queue** để tìm đường đi ngắn nhất từ một đỉnh nguồn trên đồ thị có trọng số cạnh không âm [1].\n\n- Độ phức tạp thời gian: $O((V + E) \\log V)$ khi dùng Binary Heap [2].\n- Lưu ý điều kiện: Tài liệu nêu rõ chỉ đảm bảo đúng khi mọi cạnh có trọng số $\\ge 0$ [2].\n\n```python\nimport heapq\n\ndef dijkstra(adj, start):\n    dist = {start: 0}\n    pq = [(0, start)]\n    while pq:\n        d, u = heapq.heappop(pq)\n        if d > dist.get(u, float('inf')):\n            continue\n        for v, w in adj[u]:\n            if d + w < dist.get(v, float('inf')):\n                dist[v] = d + w\n                heapq.heappush(pq, (dist[v], v))\n    return dist\n```",
          citations: MOCK_CITATIONS_GRAPH,
          confidence_score: 0.89,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
        },
        { headers: { "X-Process-Time-MS": "485.60" } },
      );
    }

    if (qLower.includes("sort") || qLower.includes("sắp xếp")) {
      return HttpResponse.json(
        {
          query,
          answer:
            "### So sánh độ phức tạp Merge Sort [1]\n\nMerge Sort chia đôi mảng và trộn tuyến tính theo hệ thức truy hồi:\n\n$$T(n) = 2T(n/2) + O(n) = O(n \\log n)$$\n\nThuật toán luôn giữ độ phức tạp $O(n \\log n)$ trong cả trường hợp tốt nhất, trung bình và xấu nhất [1].",
          citations: MOCK_CITATIONS_SORT,
          confidence_score: 0.85,
          is_safe: true,
          generation_mode: "llm",
          generation_error: null,
        },
        { headers: { "X-Process-Time-MS": "390.12" } },
      );
    }

    return HttpResponse.json(
      {
        query,
        answer:
          "### Cây cân bằng AVL [1]\n\n**Cây AVL** là một cây nhị phân tìm kiếm (BST) tự cân bằng, trong đó tại mọi nút thì hiệu chiều cao giữa cây con trái và cây con phải (hệ số cân bằng) luôn thuộc $\\{-1, 0, 1\\}$ [1].\n\n- **Tìm kiếm, chèn, xóa:** đều đạt độ phức tạp trường hợp xấu nhất là $O(\\log n)$ nhờ 4 phép quay `LL`, `RR`, `LR`, `RL` [2].\n\n```cpp\nint balanceFactor(Node* node) {\n    if (!node) return 0;\n    return height(node->left) - height(node->right);\n}\n```",
        citations: MOCK_CITATIONS_AVL,
        confidence_score: 0.91,
        is_safe: true,
        generation_mode: "llm",
        generation_error: null,
      },
      { headers: { "X-Process-Time-MS": "412.80" } },
    );
  }),

  http.post(/\/api\/quiz$/, async ({ request }) => {
    await delay(Math.max(mockConfig.artificialDelayMs, 300));
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const body = (await request.json()) as Partial<QuizRequest>;
    const topic = (body.topic || "").trim();
    const numQuestions = Number(body.num_questions ?? 5);

    if (!topic || topic.length > 150 || numQuestions < 1 || numQuestions > 5) {
      return HttpResponse.json({ detail: "Tham số Quiz không hợp lệ." }, { status: 422 });
    }
    if (isMixedQuizTopic(topic)) {
      return HttpResponse.json(
        {
          detail:
            "Mỗi bài Quiz chỉ nhận một chủ đề hoặc nhóm kiến thức liên quan. Các mục liệt kê phải được nhận diện và thuộc cùng một nhóm.",
        },
        { status: 422 },
      );
    }

    const tLower = topic.toLowerCase();
    if (tLower.includes("504")) {
      return HttpResponse.json(
        { detail: { code: "timeout", message: "Groq đã vượt thời gian xử lý cho phép." } },
        { status: 504 },
      );
    }
    if (tLower.includes("429")) {
      return HttpResponse.json({ detail: "Rate limit exceeded." }, { status: 429 });
    }

    if (entry.documents.length === 0 || tLower.includes("empty") || tLower.includes("segment tree")) {
      return HttpResponse.json(
        {
          query: topic,
          answer: `Chỉ tạo được 0/${numQuestions} câu đạt kiểm tra. Không đủ bằng chứng trong tài liệu hiện tại.`,
          citations: [],
          confidence_score: 0.0,
          is_safe: true,
          generation_mode: "abstained",
          generation_error: null,
          requested_count: numQuestions,
          generated_count: 0,
          questions: [],
        },
        { headers: { "X-Process-Time-MS": "240.00" } },
      );
    }

    if (tLower.includes("unavailable") || tLower.includes("quota")) {
      return HttpResponse.json(
        {
          query: topic,
          answer: `Chỉ tạo được 0/${numQuestions} câu đạt kiểm tra. Groq đã hết hạn mức.`,
          citations: [],
          confidence_score: 0.0,
          is_safe: true,
          generation_mode: "unavailable",
          generation_error: "quota_exceeded",
          requested_count: numQuestions,
          generated_count: 0,
          questions: [],
        },
        { headers: { "X-Process-Time-MS": "510.00" } },
      );
    }

    const isGraph = tLower.includes("dijkstra") || tLower.includes("graph") || tLower.includes("bfs") || tLower.includes("partial");
    const pool = isGraph ? MOCK_QUIZ_QUESTIONS_GRAPH : MOCK_QUIZ_QUESTIONS_AVL;
    const generatedCount = isGraph ? Math.min(numQuestions, 3) : Math.min(numQuestions, pool.length);
    const questions = pool.slice(0, generatedCount).map((q) => ({ ...q, topic }));

    const isPartial = generatedCount < numQuestions;
    return HttpResponse.json(
      {
        query: topic,
        answer: isPartial
          ? `Chỉ tạo được ${generatedCount}/${numQuestions} câu đạt kiểm tra. Chưa đủ câu hỏi tự đầy đủ ngữ cảnh, khác ý và có đáp án được xác minh từ nguồn.`
          : `Đã tạo đủ ${generatedCount}/${numQuestions} câu đạt kiểm tra.`,
        citations: isGraph ? MOCK_CITATIONS_GRAPH : MOCK_CITATIONS_AVL,
        confidence_score: isPartial ? 0.79 : 0.91,
        is_safe: true,
        generation_mode: "llm",
        generation_error: isPartial ? "invalid_output" : null,
        requested_count: numQuestions,
        generated_count: generatedCount,
        questions,
      },
      { headers: { "X-Process-Time-MS": "820.35" } },
    );
  }),

  http.post(/\/api\/study-topics$/, async ({ request }) => {
    await mockPause();
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const body = (await request.json()) as Record<string, unknown>;
    const allowedKeys = new Set(["topic_filter", "include_mentioned_only", "workspace_id", "corpus_id"]);
    for (const key of Object.keys(body)) {
      if (!allowedKeys.has(key)) {
        return HttpResponse.json(
          { detail: [{ msg: `Extra inputs are not permitted (${key})` }] },
          { status: 422 },
        );
      }
    }

    const req = body as StudyTopicsRequest;
    const includeMentioned = req.include_mentioned_only ?? true;
    const filter = typeof req.topic_filter === "string" ? req.topic_filter.trim() : null;

    if (entry.documents.length === 0) {
      return HttpResponse.json({
        workspace_id: entry.session.workspace_id,
        corpus_id: entry.session.corpus_id,
        topic_filter: filter || null,
        topics: [],
        total: 0,
        supported_count: 0,
        mentioned_only_count: 0,
        uncertain_count: 0,
        warnings: ["Chưa có tài liệu nào trong phiên hiện tại."],
        extraction_version: "state3-v1",
        llm_calls: 0,
        cache_hit: false,
      });
    }

    let filtered = [...entry.concepts];
    if (!includeMentioned) {
      filtered = filtered.filter((c) => c.evidence_status !== "mentioned_only");
    }
    if (filter) {
      const fLower = filter.toLowerCase();
      filtered = filtered.filter(
        (c) =>
          c.name.toLowerCase().includes(fLower) ||
          (c.category && c.category.toLowerCase().includes(fLower)) ||
          c.aliases.some((a) => a.toLowerCase().includes(fLower)),
      );
    }

    return HttpResponse.json({
      workspace_id: entry.session.workspace_id,
      corpus_id: entry.session.corpus_id,
      topic_filter: filter || null,
      topics: filtered,
      total: filtered.length,
      supported_count: filtered.filter((c) => c.evidence_status === "supported").length,
      mentioned_only_count: filtered.filter((c) => c.evidence_status === "mentioned_only").length,
      uncertain_count: filtered.filter((c) => c.evidence_status === "uncertain").length,
      warnings: filtered.length ? [] : ["Không tìm thấy chủ đề phù hợp với bộ lọc trong tài liệu hiện tại."],
      extraction_version: "state3-v1",
      llm_calls: 0,
      cache_hit: false,
    });
  }),

  http.post(/\/api\/roadmap$/, async ({ request }) => {
    await delay(Math.max(mockConfig.artificialDelayMs, 260));
    const entry = getMockSessionStore(request.headers.get("Authorization"));
    if (!entry) return unauthorizedResponse();

    const body = (await request.json()) as Partial<RoadmapRequest>;
    const topic = (body.topic || "").trim();
    if (!topic || topic.length > 150) {
      return HttpResponse.json({ detail: "Chủ đề lộ trình không hợp lệ." }, { status: 422 });
    }

    if (entry.documents.length === 0) {
      return HttpResponse.json({
        query: topic,
        answer: "Workspace chưa có tài liệu nào. Vui lòng tải tài liệu môn học (PDF/DOCX) để bắt đầu.",
        citations: [],
        confidence_score: 0.0,
        is_safe: true,
        generation_mode: "abstained",
        generation_error: null,
        items: [],
        uncovered_topics: [],
        warnings: [],
      });
    }

    return HttpResponse.json({
      query: topic,
      answer: `Lộ trình ôn tập: ${topic}`,
      citations: MOCK_CITATIONS_AVL,
      confidence_score: 0.87,
      is_safe: true,
      generation_mode: "llm",
      generation_error: null,
      items: MOCK_ROADMAP_TREE,
      uncovered_topics: ["Red-Black Tree (chỉ nhắc trong mục lục)"],
      warnings: ["Một số mục chưa có nội dung được xác minh hoặc chỉ được nhắc qua trong tài liệu."],
    });
  }),
];
