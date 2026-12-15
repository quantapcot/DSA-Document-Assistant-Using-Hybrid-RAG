"""Exercise uploads, real scoped retrieval and the Study APIs with a mock gateway."""
import json
import re
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import fitz
import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.api.routes import upload
from app.generation import quiz_generator, rag_engine
from app.main import app
from app.orchestration.study_sessions import SessionRegistry
from app.retrieval import indexing
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid_search import RetrievalEngine

BFS = "Breadth-first search uses a queue to visit vertices in increasing distance from the start vertex."
SORT = "Merge sort divides an array into halves, sorts the halves recursively, and then merges them in order."
PRIVATE = "A private worksheet explains that a directed graph uses ordered pairs for its edges."
BENCH = "The benchmark corpus contains a reference chapter about depth-first search on a directed graph."
TREE = "A tree is a hierarchical structure of nodes with a root and edges that connect parents and children."
BINARY_TREE = "A binary tree is a tree where each node has at most two children called the left and right child."

STATE2_GOALS = [json.loads(line)["goal"] for line in (
    Path(__file__).resolve().parents[2] / "evaluation/results/study_features/live_http/http_roadmap.jsonl"
).read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.mark.parametrize("goal,contents,expected", [
    (STATE2_GOALS[0], ["An array stores elements contiguously in memory.", "A linked list stores nodes connected by pointers.",
                      "A stack uses LIFO ordering for push and pop operations.", "A queue uses FIFO ordering for enqueue and dequeue."],
     {"Mảng", "Danh sách liên kết", "Ngăn xếp", "Hàng đợi"}),
    (STATE2_GOALS[1], [BINARY_TREE, "A binary search tree stores smaller keys in the left subtree.",
                      "An AVL tree is a balanced binary search tree with height balancing rotations.",
                      "A heap is a complete binary tree storing keys according to heap order."],
     {"Binary Tree", "Binary Search Tree", "AVL Tree", "Heap"}),
    (STATE2_GOALS[2], ["A graph represents vertices and edges using an adjacency list or matrix.", BFS,
                      "DFS uses a stack to visit graph vertices and backtracks after exploring a branch.",
                      "Dijkstra finds shortest paths in a graph with nonnegative edge weights."],
     {"Đồ thị", "BFS", "DFS", "Dijkstra"}),
    (STATE2_GOALS[3], [SORT, "Time complexity measures running time as a function of input size.",
                      "Dynamic programming stores solutions to overlapping subproblems in a table."],
     {"Merge sort", "Độ phức tạp", "Quy hoạch động"}),
])
def test_state2_original_roadmap_goals_keep_all_supported_topics(study_client, monkeypatch, goal, contents, expected):
    for index, text in enumerate(contents):
        _upload(study_client, f"Lesson-{index}.pdf", text, "alice")
    _upload(study_client, "Private.pdf", contents[0], "bob")
    _upload(study_client, "Unrelated.pdf", "A hash table maps keys into buckets using a hash function.", "alice")
    def mock(system, prompt, **kwargs):
        assert "Private.pdf" not in prompt and "Unrelated.pdf" not in prompt and "bench.pdf" not in prompt
        return _roadmap_items(system, prompt)
    monkeypatch.setattr(rag_engine, "generate_answer", mock)
    response = study_client.post("/api/roadmap", json={"topic": goal, "workspace_id": "alice"})
    assert response.status_code == 200
    result = response.json()
    assert result["generation_mode"] == "llm" and result["generation_error"] is None
    assert expected <= {item["title"] for item in result["items"]}
    seen = set()
    for item in result["items"]:
        assert set(item["prerequisites"]) <= seen
        seen.add(item["id"])
        assert item["support_quote"] and item["sources"]


@pytest.mark.parametrize("topic,text", [
    ("Array & Linked List", "A dynamic array stores elements contiguously and grows capacity when full."),
    ("Stack & Queue", "A queue uses FIFO ordering and supports enqueue and dequeue operations."),
    ("Tree and BST & AVL", "An AVL tree is a binary search tree with height balancing rotations."),
    ("Graph Algorithms", BFS),
    ("Searching & Sorting", SORT),
    ("Time & Space Complexity", "Space complexity measures auxiliary memory used as a function of input size."),
    ("Hashing", "A hash table maps keys into buckets and resolves collisions using chaining."),
    ("Algorithm Design Techniques", "Dynamic programming stores overlapping subproblem results for reuse."),
])
def test_state2_eight_valid_quiz_groups_complete_all_verified_slots(study_client, monkeypatch, topic, text):
    """Mocked verification tests workflow/counts, not live pedagogical quality."""
    _upload(study_client, "Own.pdf", text, "alice")
    _upload(study_client, "Private.pdf", text, "bob")
    stems = ["Cấu trúc nào phù hợp với thao tác đã chọn?", "Khi nào bất biến của thuật toán được duy trì?",
             "Điều kiện nào bảo đảm xử lý dữ liệu hợp lệ?", "Bước khởi tạo cần trạng thái như thế nào?",
             "Phép biến đổi nào bảo toàn thứ tự phần tử?"]
    stages = []
    def mock(system, prompt, **kwargs):
        assert "Private.pdf" not in prompt and "bench.pdf" not in prompt
        passages = _passages(prompt)
        stages.append(system)
        if "Independently solve" in system:
            inputs = json.loads(prompt.split("## CÂU HỎI\n\n", 1)[1])
            assert all("correct_index" not in item and "explanation" not in item for item in inputs)
            return json.dumps({"checks": [{"slot": item["slot"], "correct_index": 0, "unique_answer": True,
                "on_topic": True, "self_contained": True, "vietnamese": True,
                "source": 1, "quote": passages[1]} for item in inputs]})
        if "Audit every question" in system:
            inputs = json.loads(prompt.split("## CÂU HỎI\n\n", 1)[1])
            return json.dumps({"checks": [{"slot": item["slot"], "supported": True, "distinct": True}
                                          for item in inputs["questions"]]})
        return json.dumps({"questions": [{"slot": index, "question": stem,
            "options": ["Phương án đúng", "Lựa chọn thứ hai", "Lựa chọn thứ ba", "Lựa chọn thứ tư"],
            "correct_index": 0, "explanation": "Đáp án dựa trên nguyên lý trong nguồn đã trích.", "sources": [1]}
            for index, stem in enumerate(stems, 1)]})
    monkeypatch.setattr(rag_engine, "generate_answer", mock)
    response = study_client.post(
        "/api/quiz",
        json={"topic": topic, "num_questions": 5, "workspace_id": "alice", "quiz_generation_mode": "document_grounded"},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["generated_count"] == len(result["questions"]) == result["requested_count"] == 5
    assert result["generation_error"] is None and len(stages) == 3
    assert {citation["filename"] for citation in result["citations"]} == {"Own.pdf"}


def pdf(sentence):
    with fitz.open() as document:
        document.new_page().insert_textbox(
            fitz.Rect(40, 40, 550, 160),
            sentence + " Students can trace the data structure state after each operation to verify the result.",
        )
        return document.tobytes()


def _passages(prompt):
    return {int(label): passage.strip()
            for label, passage in re.findall(r"(?m)^\[(\d+)\][^\n]*\n([^\n]+)", prompt)}


def _roadmap_items(system, prompt):
    if "Steps to audit: " in system:
        steps, _ = json.JSONDecoder().raw_decode(system.split("Steps to audit: ", 1)[1])
        return json.dumps({"items": [
            {"topic_id": step["topic_id"], "on_topic": True, "supported": True} for step in steps
        ]})
    passages = _passages(prompt)
    topics, _ = json.JSONDecoder().raw_decode(system.split("Assigned topics: ", 1)[1])
    return json.dumps({"items": [{
        "topic_id": topic["id"], "objective": f"Hiểu {topic['title']}",
        "key_knowledge": [f"Ôn {topic['title']}"],
        "sources": [topic["sources"][0]], "support_quote": passages[topic["sources"][0]],
    } for topic in topics]})


@pytest.fixture
def study_client(monkeypatch, tmp_path):
    client = QdrantClient(":memory:")
    config = RetrievalConfig(qdrant_mode="memory")
    engine = RetrievalEngine(
        client=client, config=config, query_embedder=lambda _: [1., 0.],
        rerank_scorer=lambda pairs: [.85] * len(pairs),
    )
    monkeypatch.setattr(app.state, "retrieval_engine", engine, raising=False)
    monkeypatch.setattr(upload, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(indexing, "embedding_dimension", lambda *args, **kwargs: 2)
    monkeypatch.setattr(indexing, "embed_texts", lambda texts, *args, **kwargs: [[1., 0.]] * len(texts))
    monkeypatch.setattr(app.state, "study_sessions", SessionRegistry(tmp_path / "runtime", 3600), raising=False)
    indexing.build_index([{
        "chunk_id": "benchmark", "document_id": "bench", "filename": "bench.pdf", "page": 1, "text": BENCH,
    }], client=client, config=config, workspace_id="research", corpus_id="benchmark-v1")
    try:
        yield TestClient(app)
    finally:
        client.close()


def _upload(client, name, content, workspace):
    response = client.post("/api/upload", files={"file": (name, pdf(content))},
                           data={"workspace_id": workspace})
    assert response.status_code == 200, response.text


def test_upload_retrieve_quiz_and_answer_key(study_client, monkeypatch):
    _upload(study_client, "BFS.pdf", BFS, "alice")
    _upload(study_client, "Sort.pdf", SORT, "alice")
    _upload(study_client, "Private.pdf", PRIVATE, "bob")
    calls = []

    def mock_groq(system, prompt, *, response_format, temperature, **kwargs):
        assert temperature in (0.0, 0.7)
        assert response_format["type"] == "json_schema"
        assert "Private.pdf" not in prompt and "bench.pdf" not in prompt
        passages = _passages(prompt)
        # The topic gate keeps the unrelated Sort.pdf chunk out of a BFS quiz.
        assert len(passages) == 1
        source = next(label for label, passage in passages.items() if BFS in passage)
        calls.append(system)
        if "Audit every question" in system:
            return json.dumps([{"slot": 1, "supported": True, "distinct": True}])
        if "Independently solve" in system:
            return json.dumps([{
                "slot": 1, "correct_index": 1, "unique_answer": True,
                "on_topic": True, "self_contained": True, "vietnamese": True, "source": source, "quote": BFS,
            }])
        if "Slots: [1," not in system:
            return "[]"
        return json.dumps([{
            "slot": 1, "question": "Which data structure does BFS use?", "options": ["Stack", "Queue", "Heap", "Tree"],
            "correct_index": 1, "explanation": "A queue visits vertices in increasing distance.",
            "sources": [source],
        }])

    monkeypatch.setattr(rag_engine, "generate_answer", mock_groq)
    monkeypatch.setattr(quiz_generator, "MAX_PASSES", 2)
    response = study_client.post("/api/quiz", json={
        "query": "BFS graph traversal", "workspace_id": "alice", "num_questions": 5, "difficulty": "Easy",
        "quiz_generation_mode": "document_grounded",
    })
    assert response.status_code == 200, response.text
    quiz = response.json()
    assert (quiz["generated_count"], quiz["requested_count"]) == (1, 5)
    assert quiz["generation_error"] == "invalid_output" and "1/5" in quiz["answer"]
    assert len(calls) == 4 and [cite["filename"] for cite in quiz["citations"]] == ["BFS.pdf"]
    assert quiz["questions"][0]["options"][quiz["questions"][0]["correct_index"]] == "Queue"
    assert "difficulty" not in quiz["questions"][0]

    monkeypatch.setattr(rag_engine, "generate_answer", lambda *args, **kwargs: pytest.fail("called model"))
    invalid = study_client.post("/api/quiz", json={"topic": "BFS, sorting", "workspace_id": "alice"})
    assert invalid.status_code == 422 and "chỉ nhận một chủ đề" in invalid.json()["detail"][0]["msg"]
    missing = study_client.post(
        "/api/quiz",
        json={"query": "Trie", "workspace_id": "alice", "quiz_generation_mode": "document_grounded"},
    ).json()
    assert missing["generation_mode"] == "abstained" and not missing["questions"]
    assert "không có trong các tài liệu" in missing["answer"]


def test_quiz_one_short_topic_with_grounded_evidence(study_client, monkeypatch):
    _upload(study_client, "BFS.pdf", BFS, "alice")
    _upload(study_client, "Sort.pdf", SORT, "alice")
    _upload(study_client, "Other.pdf", SORT, "bob")

    def mock_groq(system, prompt, **kwargs):
        assert "BFS.pdf" not in prompt and "Other.pdf" not in prompt and "bench.pdf" not in prompt
        passages = _passages(prompt)
        assert len(passages) == 1
        source = next(label for label, text in passages.items() if SORT in text)
        if "Independently solve" in system:
            return json.dumps([{"slot": 1, "correct_index": 0, "unique_answer": True, "on_topic": True, "self_contained": True, "vietnamese": True,
                                "source": source, "quote": SORT}])
        if "Audit every question" in system:
            return json.dumps([{"slot": 1, "supported": True, "distinct": True}])
        return json.dumps([{
            "slot": 1, "question": "What does merge sort do after sorting both halves?",
            "options": ["Merge them", "Discard one", "Reverse both", "Hash them"],
            "correct_index": 0, "explanation": "It merges the sorted halves in order.", "sources": [source],
        }])

    monkeypatch.setattr(rag_engine, "generate_answer", mock_groq)
    response = study_client.post(
        "/api/quiz",
        json={"topic": "sort", "num_questions": 1, "workspace_id": "alice", "quiz_generation_mode": "document_grounded"},
    )
    assert response.status_code == 200, response.text
    quiz = response.json()
    assert quiz["requested_count"] == quiz["generated_count"] == 1
    assert quiz["generation_error"] is None and [cite["filename"] for cite in quiz["citations"]] == ["Sort.pdf"]


def test_session_roadmap_shows_only_requested_learning_steps(study_client, monkeypatch):
    from streamlit.testing.v1 import AppTest

    frontend = Path(__file__).resolve().parents[2] / "frontend"
    monkeypatch.syspath_prepend(str(frontend))
    import api_client

    calls = []

    def post(url, *, timeout, json=None, headers=None):
        endpoint = urlsplit(url).path
        response = study_client.post(endpoint, json=json, headers=headers)
        calls.append((endpoint, json, response.json()))
        return SimpleNamespace(ok=response.is_success, status_code=response.status_code,
                               json=response.json, headers=response.headers)

    monkeypatch.setattr(api_client, "check_health", lambda: (True, {}))
    monkeypatch.setattr(api_client.requests, "post", post)

    def mock_groq(system, prompt, *, task, **kwargs):
        assert task == "revision"
        assert "Sorting.pdf" not in prompt and "PrivateTree.pdf" not in prompt and "bench.pdf" not in prompt
        return _roadmap_items(system, prompt)

    monkeypatch.setattr(rag_engine, "generate_answer", mock_groq)
    ui = AppTest.from_file(str(frontend / "app.py")).run()
    session = calls[0][2]
    assert session["corpus_id"] == "study-sessions"
    assert not ui.sidebar.text_input
    headers = {"Authorization": f"Bearer {session['token']}"}
    for filename, content in [("A-Binary.pdf", BINARY_TREE), ("Z-Tree.pdf", TREE), ("Sorting.pdf", SORT)]:
        response = study_client.post("/api/upload", headers=headers, files={"file": (filename, pdf(content))})
        assert response.status_code == 200
    other = study_client.post("/api/sessions").json()
    other_headers = {"Authorization": f"Bearer {other['token']}"}
    assert study_client.post("/api/upload", headers=other_headers,
                             files={"file": ("PrivateTree.pdf", pdf(TREE))}).status_code == 200
    navigation = ui.sidebar.radio[0]
    navigation.set_value(navigation.options[3]).run()
    next(field for field in ui.text_input if field.label == "Chủ đề muốn ôn tập").set_value("Tree")
    next(button for button in ui.button if button.label == "Tạo lộ trình ôn tập").click().run()
    assert not ui.exception
    roadmap = next(item for item in calls if item[0] == "/api/roadmap")
    assert roadmap[1] == {"topic": "Tree"}
    items = roadmap[2]["items"]
    assert [item["title"] for item in items] == ["Tree Fundamentals", "Binary Tree"]
    assert all(item["objective"] and item["key_knowledge"] and "activity" not in item for item in items)
    assert {source["filename"] for source in roadmap[2]["citations"]} == {"A-Binary.pdf", "Z-Tree.pdf"}
    assert [item.value for item in ui.subheader] == ["Bước 1 — Tree Fundamentals", "Bước 2 — Binary Tree"]
    assert any("Kiến thức trọng tâm" in item.value for item in ui.markdown)
    assert all(".pdf" not in item.value for item in ui.markdown) and not ui.get("popover")
    assert not ui.checkbox and not ui.number_input and not ui.date_input
    assert not any("Luyện quiz" in button.label for button in ui.button)

    next(button for button in ui.sidebar.button if button.label == "Tạo phiên học mới").click().run()
    fresh = calls[-1][2]
    assert fresh["workspace_id"] != session["workspace_id"]
    assert not ui.exception and not ui.chat_message
    fresh_auth = {"Authorization": f"Bearer {fresh['token']}"}
    assert study_client.get("/api/documents", headers=fresh_auth).json()["total"] == 0
    navigation = ui.sidebar.radio[0]
    navigation.set_value(navigation.options[3]).run()
    assert not ui.subheader


@pytest.mark.parametrize("extra_chapters", [0, 10])
def test_roadmap_excludes_unrelated_chapters_and_distinguishes_empty_scope(study_client, monkeypatch, extra_chapters):
    _upload(study_client, "Chapter 1 BFS.pdf", BFS, "alice")
    _upload(study_client, "Chapter 2 Sorting.pdf", SORT, "alice")
    for chapter in range(3, extra_chapters + 3):
        _upload(study_client, f"Chapter {chapter} Arrays.pdf",
                "An array stores elements in contiguous memory so an index identifies the position to read.",
                "alice")
    _upload(study_client, "Private.pdf", PRIVATE, "bob")
    calls = []

    def mock_groq(system, prompt, **kwargs):
        assert "Private.pdf" not in prompt and "bench.pdf" not in prompt and "Sorting.pdf" not in prompt
        calls.append(system)
        assert kwargs["max_tokens"] <= 4000 and kwargs["task"] == "revision"
        return _roadmap_items(system, prompt)

    monkeypatch.setattr(rag_engine, "generate_answer", mock_groq)
    response = study_client.post("/api/roadmap", json={"workspace_id": "alice", "topic": "Graph"})
    assert response.status_code == 200, response.text
    result = response.json()
    filenames = {item["filename"] for item in result["citations"]}
    assert filenames == {"Chapter 1 BFS.pdf"}
    assert len(result["items"]) == 1
    generated_batches = len(calls)
    assert generated_batches == 2
    for path, body in (("roadmap", {"topic": "Graph"}), ("quiz", {"query": "BFS"})):
        empty = study_client.post(f"/api/{path}", json={**body, "workspace_id": "empty"})
        assert empty.status_code == 200 and empty.json()["generation_mode"] == "abstained"
        assert "chưa có tài liệu" in empty.json()["answer"]
    irrelevant = study_client.post("/api/roadmap", json={"workspace_id": "alice", "topic": "Disjoint Set"})
    assert irrelevant.status_code == 200 and irrelevant.json()["generation_mode"] == "abstained"
    assert "Disjoint Set" in irrelevant.json()["answer"]
    assert study_client.post("/api/roadmap", json={"workspace_id": "alice", "topic": " "}).status_code == 422
    assert len(calls) == generated_batches
