"""Targeted regression tests for State 2 Live Resolution (Fix A, Fix B, Fix C)."""
from __future__ import annotations

import json
from pathlib import Path

from app.generation.provider_budget import BudgetError, ProviderBudget, estimate_tokens
from app.generation.study_planner import _heading, build_curriculum, roadmap_batches
from app.orchestration.chat_retrieval import _anchors
from app.orchestration.intent_router import plan_chat_query

ROOT = Path(__file__).resolve().parents[2]


# ---- Fix A: Model-compatible token estimation & quota admission ----

def test_fix_a_estimate_tokens_bilingual_and_structured_json_never_underestimates_real_traces() -> None:
    """Validate estimate_tokens against recorded single-call Groq openai/gpt-oss-120b prompt_tokens."""
    checked = 0
    for rel in ("http_e2e/http_chat_config_a.jsonl", "http_e2e/http_chat_config_b.jsonl"):
        path = ROOT / "evaluation" / "results" / rel
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            pt = row.get("provider_telemetry") or {}
            if pt.get("provider_call_count") == 1 and pt.get("prompt_tokens", 0) > 0:
                msgs = [
                    {"role": "system", "content": pt.get("actual_system_prompt") or ""},
                    {"role": "user", "content": pt.get("actual_user_prompt") or ""},
                ]
                est = estimate_tokens(msgs)
                actual = pt["prompt_tokens"]
                assert est >= actual, f"Underestimated {row.get('query_id')}: est={est} < actual={actual}"
                # Must eliminate the 3.5x-4.0x UTF-8 byte over-reservation
                assert est <= actual * 2.0, f"Excessive over-reservation {row.get('query_id')}: est={est} vs actual={actual}"
                checked += 1
    assert checked >= 10


def test_fix_a_estimate_tokens_includes_response_format_and_long_dsa_passages() -> None:
    short_msgs = [{"role": "system", "content": "You are a DSA tutor."}, {"role": "user", "content": "QuickSort là gì?"}]
    long_msgs = [
        {"role": "system", "content": "You are a DSA tutor."},
        {"role": "user", "content": "Độ phức tạp thời gian của QuickSort là O(n log n) trung bình. " * 120},
    ]
    schema = {
        "type": "json_schema",
        "json_schema": {
            "name": "quiz",
            "schema": {"type": "object", "properties": {"questions": {"type": "array"}}},
        },
    }
    est_short = estimate_tokens(short_msgs)
    est_with_schema = estimate_tokens(short_msgs, response_format=schema)
    est_long = estimate_tokens(long_msgs)
    assert est_with_schema > est_short
    assert est_long > est_short * 5
    # A 120-repeat Vietnamese passage (~8.6 KB UTF-8) should fit well inside 8000 TPM
    assert est_long < 4000


def test_fix_a_provider_budget_reconciles_actual_and_keeps_conservative_missing_usage() -> None:
    now = [0.0]
    budget = ProviderBudget(clock=lambda: now[0], sleep=lambda dt: now.__setitem__(0, now[0] + dt))
    r1 = budget.acquire("groq|k|m", 3000, rpm=30, tpm=8000, rpd=1000, deadline=10.0)
    # Reconcile with actual usage (1200) -> frees 1800 immediately for next call
    budget.finish(r1, actual_tokens=1200)
    r2 = budget.acquire("groq|k|m", 6500, rpm=30, tpm=8000, rpd=1000, deadline=10.0)
    # Missing usage -> stays conservatively charged at 6500
    budget.finish(r2, actual_tokens=None)
    # Remaining in current minute is 8000 - (1200 + 6500) = 300 -> requesting 500 before deadline=10 fails
    try:
        budget.acquire("groq|k|m", 500, rpm=30, tpm=8000, rpd=1000, deadline=10.0)
        assert False, "Expected BudgetError('rate_limit')"
    except BudgetError as exc:
        assert exc.code == "rate_limit"


# ---- Fix B: Roadmap catalog heading quality & TPM-safe batching ----

def test_fix_b_roadmap_heading_rejects_fragments_code_and_boilerplate() -> None:
    noisy = [
        "ce interface",
        "lve an Algorithms Problem",
        "ữ số trong hệ cơ số BASE,",
        "cả các tọa độ vào mảng x,",
        "int dep[N] - lưu độ sâu của các nút,",
        "//#pragma comment(linker, \"/STACK:667772160\")",
        "if (r - l == s)",
        "S(n - 1)",
        "t",
        "7",
        "Lecture 4: Hashing",
        "Phase 2: Code Practice (C++ & Python)",
        "Chương trình minh họa",
        "Giải thuật tầm thường",
    ]
    for raw in noisy:
        assert _heading(raw) is None, f"Noisy heading should be rejected: {raw!r}"

    valid = [
        ("Ngăn xếp", "Ngăn xếp"),
        ("Stack", "Ngăn xếp"),
        ("Binary Search Tree", "Binary Search Tree"),
        ("AVL Tree", "AVL Tree"),
        ("BFS", "BFS"),
        ("Các thao tác cơ bản trên stack", "Các thao tác cơ bản trên stack"),
        ("Biểu diễn đồ thị trên máy tính", "Biểu diễn đồ thị trên máy tính"),
    ]
    for raw, expected in valid:
        assert _heading(raw) == expected


def test_fix_b_roadmap_build_curriculum_filters_off_topic_headings_and_batches_safely() -> None:
    goal = "Sinh viên năm nhất ôn tập nền tảng cấu trúc dữ liệu tuyến tính (Mảng, Danh sách liên kết, Stack, Queue)"
    evidence = [
        {
            "chunk_id": "c1", "filename": "01.pdf", "page": 1,
            "section": "Lecture 4: Hashing",
            "text": "Stack hỗ trợ thao tác push và pop theo nguyên tắc LIFO.\nNgăn xếp dùng mảng hoặc danh sách liên kết.",
        },
        {
            "chunk_id": "c2", "filename": "01.pdf", "page": 2,
            "section": "cả các tọa độ vào mảng x,",
            "text": "Queue hoạt động theo nguyên tắc FIFO với enqueue và dequeue.",
        },
        {
            "chunk_id": "c3", "filename": "01.pdf", "page": 3,
            "section": "Danh sách liên kết",
            "text": "Danh sách liên kết đơn gồm các nút có con trỏ next.",
        },
    ]
    catalog, passages = build_curriculum(evidence, goal)
    titles = {t.title for t in catalog}
    assert "Lecture 4: Hashing" not in titles
    assert "cả các tọa độ vào mảng x," not in titles
    assert {"Ngăn xếp", "Hàng đợi", "Danh sách liên kết"} <= titles
    batches = list(roadmap_batches(catalog, passages))
    assert batches and all(len(b) <= 4 for b in batches)


# ---- Fix C: Unanswerable specific algorithm / compound entity vs generic alias ----

def test_fix_c_unindexed_specific_algorithm_not_swallowed_by_generic_tree_alias() -> None:
    """Specific named algorithms & compound structures (e.g. Ukkonen / Suffix Tree) must not fall back to generic Tree."""
    plan = plan_chat_query(
        "Thuật toán Ukkonen xây dựng Suffix Tree tuyến tính O(n) sử dụng quy tắc mở rộng pha và suffix links ra sao?"
    )
    target_names = {t.name for t in plan.targets}
    assert "Tree" not in target_names
    assert any("suffix tree" in t.aliases for t in plan.targets)
    assert any("ukkonen" in t.aliases for t in plan.targets)

    # Generic Binary Tree / BST chunk MUST NOT anchor Ukkonen or Suffix Tree
    generic_tree_chunk = {
        "text": "2. Cây (Trees) & Cây tìm kiếm nhị phân (BST). Cây nhị phân giới hạn tối đa 2 node con Left và Right.",
        "section": "Trees & BST",
    }
    assert all(not _anchors(generic_tree_chunk, t, plan) for t in plan.targets)


def test_fix_c_legitimate_tree_and_bst_queries_still_preserved() -> None:
    p_bst = plan_chat_query("Giải thích Binary Search Tree và thao tác chèn xóa?")
    assert any(t.name == "Binary Search Tree" for t in p_bst.targets)

    p_tree = plan_chat_query("Cấu trúc dữ liệu Tree cơ bản gồm những thành phần nào?")
    assert any(t.name == "Tree" for t in p_tree.targets)

    p_van = plan_chat_query("How does Van Emde Boas Tree achieve O(log log U) operations?")
    assert "Tree" not in {t.name for t in p_van.targets}
    assert any("boas tree" in " ".join(t.aliases) for t in p_van.targets)
