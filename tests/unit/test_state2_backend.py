"""State 2 reproductions: natural concept plans and body-grounded topic gates."""
import asyncio
import json
from pathlib import Path

import pytest

from app.orchestration.intent_router import plan_chat_query
from app.orchestration.chat_retrieval import retrieve_chat_evidence
from app.orchestration.study_evidence import quiz_topic_filter, roadmap_topic_filter
from app.generation.study_planner import build_curriculum, curriculum_dependencies, order_topics

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("query,names", [
    ("Giúp mình hiểu mảng động (Dynamic Array) tăng dung lượng khi đầy như thế nào?", ["Dynamic Array"]),
    ("How does a Doubly Linked List differ structurally from a Singly Linked List?", ["Doubly Linked List", "Singly Linked List"]),
    ("Hàng đợi hai đầu (Deque) khác gì hàng đợi thông thường?", ["Deque", "Queue"]),
    ("Can you explain how breadth-first search uses its frontier?", ["BFS"]),
    ("giai thich do phuc tap cua binary-search", ["Binary Search"]),
    ("How does Djikstra find a shortest path?", ["Dijkstra", "Shortest Path"]),
    ("Vì sao quy hoạch động lưu kết quả bài toán con?", ["Dynamic Programming"]),
])
def test_natural_dsa_concepts(query, names):
    plan = plan_chat_query(query)
    assert [target.name for target in plan.targets] == names
    assert plan.query == query
    assert all(len(target.aliases[0].split()) <= 4 for target in plan.targets)


def test_unknown_topic_is_not_coerced_into_a_dsa_concept():
    plan = plan_chat_query("What is the weather forecast for tomorrow?")
    assert len(plan.targets) == 1
    assert "weather" in plan.targets[0].name


def test_binary_search_is_not_binary_search_tree():
    plan = plan_chat_query("Giải thích binary search tree trong quản lý khóa")
    assert [target.name for target in plan.targets] == ["Binary Search Tree"]


@pytest.mark.parametrize("query,names", [
    ("So sánh tính ổn định, bộ nhớ phụ và độ phức tạp giữa Quick Sort và Merge Sort", ["Quick Sort", "Merge Sort"]),
    ("So sánh ưu điểm và nhược điểm giữa mảng và danh sách liên kết về bộ nhớ", ["Array", "Linked List"]),
    ("Trình bày các bước hoạt động của thuật toán sắp xếp chèn", ["Insertion Sort"]),
    ("Mảng động mở rộng dung lượng hoạt động ra sao?", ["Dynamic Array"]),
    ("Compare DFS and BFS with graph traversal", ["DFS", "BFS", "Graph traversal"]),
    ("Compare the memory usage and runtime of arrays and linked lists", ["Array", "Linked List"]),
    ("What are the differences between binary search trees and AVL trees?", ["Binary Search Tree", "AVL"]),
])
def test_facets_and_accent_collisions_are_not_entities(query, names):
    assert [target.name for target in plan_chat_query(query).targets] == names


def test_natural_tree_goal_does_not_silently_lose_heap_evidence():
    goal = roadmap_goals()[1]
    text = "A heap is a complete binary tree storing keys according to heap order."
    catalog, _ = build_curriculum([dict(text=text, filename="heap.pdf", page=1)], goal)
    assert "Heap" in {topic.title for topic in catalog}


def test_natural_mixed_goal_retains_space_complexity_in_catalog():
    text = "Space complexity measures the amount of auxiliary memory used as a function of input size."
    catalog, _ = build_curriculum([dict(text=text, filename="complexity.pdf", page=1)], roadmap_goals()[3])
    assert [topic.title for topic in catalog] == ["Độ phức tạp"]


def test_natural_question_keeps_grounded_passage_and_rejects_scope_and_toc(caplog):
    text = "A dynamic array stores elements contiguously and doubles its capacity when full."
    async def retrieve(query):
        return [
            {"filename": "own.pdf", "text": text, "score": .9, "workspace_id": "alice", "corpus_id": "uploads"},
            {"filename": "private.pdf", "text": text, "score": 1., "workspace_id": "bob", "corpus_id": "uploads"},
            {"filename": "toc.pdf", "text": "Contents Chapter 1 Dynamic Array Chapter 2 Graph Chapter 3 Sorting", "score": .99},
            {"filename": "noise.pdf", "text": "The climate forecast is sunny with mild temperatures for the entire week.", "score": 1.},
        ], "hybrid_rerank"
    context = asyncio.run(retrieve_chat_evidence(plan_chat_query("Giải thích mảng động tăng dung lượng khi đầy"), retrieve, "alice", "uploads"))
    assert [hit["filename"] for hit in context.passages] == ["own.pdf"]
    assert context.covered == {"Dynamic Array": (1,)} and context.calls <= 4


def test_complexity_facet_retains_grounded_partial_definitions(monkeypatch):
    from app.generation import rag_engine
    async def retrieve(query):
        return [{"filename": "graph.pdf", "text": "BFS uses a queue to visit vertices layer by layer.", "score": .99},
                {"filename": "graph.pdf", "text": "DFS uses a stack and backtracks after visiting each branch.", "score": .99}], "hybrid_rerank"
    query = "Explain BFS and DFS and their time complexity"
    plan = plan_chat_query(query)
    context = asyncio.run(retrieve_chat_evidence(plan, retrieve, "alice", "uploads"))
    assert set(context.covered) == {"BFS", "DFS"}
    assert len(context.missing_facets) == 2 and context.reason is None
    monkeypatch.setattr(rag_engine, "generate_answer", lambda *args, **kwargs: rag_engine.NO_EVIDENCE_MESSAGE)
    result = rag_engine.build_chat_response(query, context.passages, plan.intent, coverage=context)
    assert result.generation_mode == "extractive" and result.citations
    assert "độ phức tạp của BFS" in result.answer and "độ phức tạp của DFS" in result.answer


@pytest.mark.parametrize("topic,positive,negative", [
    ("Array & Linked List", "A linked list stores nodes linked by pointers.", "A stack uses LIFO ordering."),
    ("Stack & Queue", "A queue uses FIFO ordering for enqueue and dequeue.", "A hash table resolves collisions."),
    ("Tree and BST & AVL", "An AVL tree uses rotations to maintain balanced height.", "Binary search divides a sorted array."),
    ("Graph Algorithms", "BFS uses a queue to traverse vertices.", "A paragraph contains multiple sentences."),
    ("Searching & Sorting", "Merge sort merges sorted halves.", "A binary search tree stores keys in nodes."),
    ("Time & Space Complexity", "Space complexity measures auxiliary memory usage.", "Memory contains the program data."),
    ("Hashing", "A hash table resolves collisions using chaining.", "An array stores elements contiguously."),
    ("Algorithm Design Techniques", "Dynamic programming reuses overlapping subproblems.", "A queue uses FIFO ordering."),
])
def test_original_quiz_topic_groups_are_body_grounded(topic, positive, negative):
    _, matches = quiz_topic_filter(topic)
    assert matches({"text": positive})
    assert not matches({"text": negative, "section": topic})


def roadmap_goals():
    path = ROOT / "evaluation/results/study_features/live_http/http_roadmap.jsonl"
    return [json.loads(line)["goal"] for line in path.read_text(encoding="utf-8").splitlines() if line]


@pytest.mark.parametrize("goal,positive,negative", list(zip(roadmap_goals(), [
    "A queue uses FIFO ordering to process pending requests.",
    "An AVL tree is a balanced binary search tree using rotations.",
    "BFS uses a queue to visit vertices layer by layer.",
    "Dynamic programming stores solutions to overlapping subproblems.",
], [
    "A hash table resolves collisions using chaining.",
    "Binary search divides a sorted array into halves.",
    "An array stores elements in contiguous memory locations.",
    "A linked list stores nodes connected by pointers.",
])))
def test_original_roadmap_goals_match_inventory_and_catalog(goal, positive, negative):
    matches = roadmap_topic_filter(goal)
    assert matches(positive) and not matches(negative)
    evidence = [dict(text=text, filename=f"{i}.pdf", page=1, chunk_id=str(i)) for i, text in enumerate((positive, negative))]
    catalog, passages = build_curriculum(evidence, goal)
    assert catalog and all(item["text"] == positive for item in passages)
    ordered = order_topics(catalog, curriculum_dependencies(catalog, passages))
    assert len({entry.id for entry in ordered}) == len(catalog)


def test_roadmap_specific_bst_goal_excludes_binary_search():
    matches = roadmap_topic_filter("Ôn thi về cây tìm kiếm nhị phân (BST) từ cơ bản")
    assert matches("A binary search tree contains ordered keys in its nodes.")
    assert not matches("Binary search repeatedly halves a sorted array.")
