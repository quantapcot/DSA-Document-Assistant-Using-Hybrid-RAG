"""Day 5 Final Roadmap Semantic QA Package & Final Budget/Call Reconciliation Builder (0 Groq calls).

Outputs:
  1. .local-qa/state4/STATE4_FINAL_ROADMAP_QA_PACKAGE.md (+ copy to C:\\Users\\OS\\Downloads\\)
  2. .local-qa/state4/STATE4_FINAL_BUDGET_RECONCILIATION.json
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient

REPO = Path(r"D:\DSA-State2-Review")
S4_DIR = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_DIR / "live_runs"
DOWNLOADS = Path(r"C:\Users\OS\Downloads")

E5_QDRANT_DIR = REPO / ".local-qa" / "state3" / "qdrant_e5_small_recursive_512"
E5_COLLECTION = "eval_e5_small_recursive_512"

SCENARIO_SPECS: dict[str, dict[str, Any]] = {
    "RM_02": {
        "goal": "Ôn cây: binary tree, BST, AVL, heap",
        "expected_requirements": [
            "Cover all 4 explicitly requested tree subtopics: Binary Tree, Binary Search Tree (BST), AVL Tree, and Heap / Priority Queue.",
            "Sequence items in pedagogically sound prerequisite order (foundational tree concepts -> Binary Tree -> BST -> Balanced/AVL Tree -> Heap).",
            "Maintain valid prerequisite references (every listed prerequisite ID exists and appears earlier in the sequence; acyclic DAG).",
            "Provide clear, concrete Vietnamese learning objectives and key knowledge points grounded strictly in cited corpus passages.",
            "Avoid leaking raw PDF boilerplate/slide headers or irrelevant non-tree topics into generated roadmap items or uncovered topics.",
        ],
        "mandatory_knowledge_units": [
            "RM02-KU1: Binary Tree definition, properties, and traversals (pre/in/post-order).",
            "RM02-KU2: Binary Search Tree (BST) ordering invariant and core operations (search/insert/delete).",
            "RM02-KU3: AVL Tree balance factor / self-balancing rotations and height guarantee.",
            "RM02-KU4: Heap / Priority Queue heap-order property and heapify/insert/extract operations.",
        ],
        "expected_subtopic_patterns": {
            "Binary Tree": r"binary\s*tree|cây\s*nhị\s*phân(?!\s*tìm\s*kiếm)",
            "BST": r"\bbst\b|binary\s*search\s*tree|cây\s*(?:tìm\s*kiếm\s*nhị\s*phân|nhị\s*phân\s*tìm\s*kiếm)",
            "AVL": r"\bavl\b",
            "Heap": r"\bheap\b|đống|priority\s*queue|hàng\s*đợi\s*ưu\s*tiên",
        },
        "s2_dec6_baseline": {
            "items": 13, "citations": 15, "inner_calls": 12, "tokens": 19794, "latency_s": 238.9,
            "note": "Frozen Dec 6 State 2 baseline (MiniLM); 100% items cited.",
        },
    },
    "RM_03": {
        "goal": "Ôn đồ thị: biểu diễn, BFS, DFS, đường đi ngắn nhất",
        "expected_requirements": [
            "Cover all 4 explicitly requested graph subtopics: Graph Representations (adjacency matrix/list/edge list), BFS, DFS, and Shortest Path algorithms (e.g., Dijkstra / Bellman-Ford / Floyd-Warshall).",
            "Sequence items in pedagogically sound prerequisite order (Graph fundamentals -> Representations -> Traversals BFS/DFS -> Shortest Paths).",
            "Maintain valid prerequisite references (every listed prerequisite ID exists and appears earlier in the sequence; acyclic DAG).",
            "Provide clear, concrete Vietnamese learning objectives and key knowledge points grounded strictly in cited corpus passages.",
            "Avoid leaking raw PDF boilerplate/slide headers into generated roadmap items or uncovered topics.",
        ],
        "mandatory_knowledge_units": [
            "RM03-KU1: Graph definitions (vertices, edges, directed/undirected, weighted, connectivity) and computer representations (adjacency matrix, adjacency list, edge list).",
            "RM03-KU2: Breadth-First Search (BFS) traversal mechanism, queue usage, and unweighted shortest path / complexity.",
            "RM03-KU3: Depth-First Search (DFS) traversal mechanism, recursion/stack, and applications.",
            "RM03-KU4: Shortest Path problem and algorithms (e.g., Dijkstra, Bellman-Ford, Floyd-Warshall) with preconditions.",
        ],
        "expected_subtopic_patterns": {
            "Graph Representation": r"biểu\s*diễn|ma\s*trận\s*kề|danh\s*sách\s*kề|danh\s*sách\s*cạnh|adjacency",
            "BFS": r"\bbfs\b|breadth[- ]first|tìm\s*kiếm\s*theo\s*chiều\s*rộng|duyệt\s*theo\s*chiều\s*rộng",
            "DFS": r"\bdfs\b|depth[- ]first|tìm\s*kiếm\s*theo\s*chiều\s*sâu|duyệt\s*theo\s*chiều\s*sâu",
            "Shortest Path": r"đường\s*đi\s*ngắn\s*nhất|shortest\s*path|dijkstra|bellman|floyd",
        },
        "s2_dec6_baseline": {
            "items": 11, "citations": 13, "inner_calls": 12, "tokens": 19181, "latency_s": 229.6,
            "note": "Frozen Dec 6 State 2 baseline (MiniLM); 100% items cited; raw slide headings noted.",
        },
    },
}

NOISE_PATTERNS = [
    r"studeersnel",
    r"đỗ\s*bích\s*diệp",
    r"khoa\s*cntt",
    r"đhqg-hcm",
    r"become\s+a\s+better\s+developer",
    r"tips\s*💡",
    r"đang\s*cập\s*nhập",
    r"^goal$|^time$|^base$",
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def load_e5_qdrant() -> dict[str, Any]:
    client = QdrantClient(path=str(E5_QDRANT_DIR))
    by_fp: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    by_fn: dict[str, list[dict[str, Any]]] = defaultdict(list)
    offset = None
    total = 0
    try:
        while True:
            pts, offset = client.scroll(
                collection_name=E5_COLLECTION,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for pt in pts:
                pl = pt.payload or {}
                fn = str(pl.get("filename") or "")
                pg = int(pl.get("page") or 0)
                cid = str(pl.get("chunk_id") or pt.id)
                txt = str(pl.get("text") or "")
                rec = {"chunk_id": cid, "filename": fn, "page": pg, "text": txt, "norm_text": norm_ws(txt)}
                by_fp[(fn, pg)].append(rec)
                by_fn[fn].append(rec)
                total += 1
            if offset is None:
                break
    finally:
        client.close()
    print(f"Loaded E5 Qdrant ({E5_COLLECTION}): {total} chunks", flush=True)
    return {"by_fp": by_fp, "by_fn": by_fn, "total": total}


def resolve_chunk(index: dict[str, Any], filename: str, page: int, snippet: str) -> tuple[str, str, str]:
    snip_clean = norm_ws(snippet).rstrip(".… ").strip()
    candidates = index["by_fp"].get((filename, int(page or 0)), []) or index["by_fn"].get(filename, [])
    if not candidates:
        return ("NOT_PERSISTED", "NOT_PERSISTED", "no_matching_doc_page")
    if snip_clean:
        exact = [c for c in candidates if snip_clean in c["norm_text"]]
        if exact:
            return (exact[0]["chunk_id"], exact[0]["text"], "exact_snippet_substring")
        pref = snip_clean[:60]
        if len(pref) >= 20:
            pm = [c for c in candidates if pref in c["norm_text"]]
            if pm:
                return (pm[0]["chunk_id"], pm[0]["text"], "prefix_60_substring")
        stoks = set(re.findall(r"\w+", snip_clean))
        if stoks:
            scored = sorted(
                ((len(stoks & set(re.findall(r"\w+", c["norm_text"]))) / max(1, len(stoks)), c) for c in candidates),
                key=lambda x: x[0],
                reverse=True,
            )
            if scored and scored[0][0] >= 0.40:
                return (scored[0][1]["chunk_id"], scored[0][1]["text"], f"token_overlap_{scored[0][0]:.2f}")
    if len(candidates) == 1:
        return (candidates[0]["chunk_id"], candidates[0]["text"], "unique_page_chunk")
    return ("NOT_PERSISTED", "NOT_PERSISTED", "unresolved_ambiguous_page")


def analyze_roadmap(rec: dict[str, Any], spec: dict[str, Any], resolved_cits: dict[int, dict[str, Any]]) -> dict[str, Any]:
    items = rec.get("items") or []
    cits = rec.get("citations") or []
    cit_labels = {int(c["label"]) for c in cits if c.get("label") is not None}

    id_to_pos = {str(it.get("id")): idx for idx, it in enumerate(items)}
    missing_prereqs: list[str] = []
    forward_prereqs: list[str] = []
    uncited_items: list[str] = []
    unknown_source_labels: list[str] = []
    quote_verified_count = 0
    quote_unverified_items: list[str] = []
    empty_obj_items: list[str] = []
    empty_kk_items: list[str] = []

    combined_items_text = []
    for idx, it in enumerate(items):
        iid = str(it.get("id") or f"idx_{idx}")
        title = str(it.get("title") or "")
        obj = str(it.get("objective") or "").strip()
        kks = it.get("key_knowledge") or []
        srcs = it.get("sources") or []
        sq = str(it.get("support_quote") or "").strip()
        prereqs = it.get("prerequisites") or []
        combined_items_text.append(f"{title} {obj} {' '.join(str(k) for k in kks)}")

        if not obj:
            empty_obj_items.append(iid)
        if not kks:
            empty_kk_items.append(iid)
        if not srcs:
            uncited_items.append(iid)
        for s in srcs:
            if int(s) not in cit_labels:
                unknown_source_labels.append(f"{iid}->label_{s}")

        # Check support_quote in resolved chunk texts of cited labels
        sq_norm = norm_ws(sq)
        matched_q = False
        if sq_norm:
            for s in srcs:
                rc = resolved_cits.get(int(s))
                if rc and (sq_norm in norm_ws(rc["full_text"]) or sq_norm in norm_ws(rc["snippet"])):
                    matched_q = True
                    break
        if matched_q:
            quote_verified_count += 1
        else:
            quote_unverified_items.append(iid)

        for pr in prereqs:
            pr_s = str(pr)
            if pr_s not in id_to_pos:
                missing_prereqs.append(f"{iid}->missing:{pr_s}")
            elif id_to_pos[pr_s] >= idx:
                forward_prereqs.append(f"{iid}->non_prior:{pr_s}(pos {id_to_pos[pr_s]}>={idx})")

    full_gen_text = " ".join(combined_items_text).lower()
    subtopic_hits = {
        k: bool(re.search(pat, full_gen_text, re.IGNORECASE))
        for k, pat in spec["expected_subtopic_patterns"].items()
    }

    uncovered = rec.get("uncovered_topics") or []
    noise_in_items = [
        str(it.get("title")) for it in items
        if any(re.search(np, str(it.get("title") or ""), re.IGNORECASE) for np in NOISE_PATTERNS)
    ]
    noise_in_uncovered = [
        str(u) for u in uncovered
        if any(re.search(np, str(u), re.IGNORECASE) for np in NOISE_PATTERNS)
    ]

    return {
        "item_count": len(items),
        "citation_count": len(cits),
        "all_items_have_objective": len(empty_obj_items) == 0,
        "all_items_have_key_knowledge": len(empty_kk_items) == 0,
        "all_items_cited": len(uncited_items) == 0,
        "all_source_labels_resolved_to_citations": len(unknown_source_labels) == 0,
        "unknown_source_labels": unknown_source_labels,
        "support_quote_verified_in_cited_chunk": f"{quote_verified_count}/{len(items)}",
        "support_quote_unverified_items": quote_unverified_items,
        "prerequisite_refs_all_valid_in_items": len(missing_prereqs) == 0,
        "missing_prereqs": missing_prereqs,
        "prerequisite_topological_order_valid": len(forward_prereqs) == 0,
        "forward_prereqs": forward_prereqs,
        "subtopic_keyword_hits_in_generated_items": subtopic_hits,
        "noise_titles_in_generated_items": noise_in_items,
        "noise_entries_in_uncovered_topics_count": len(noise_in_uncovered),
        "noise_entries_in_uncovered_topics_sample": noise_in_uncovered[:15],
        "uncovered_topics_count": len(uncovered),
    }


def compute_final_reconciliation() -> dict[str, Any]:
    ledger = json.loads((S4_DIR / "state4_budget_ledger.json").read_text(encoding="utf-8"))
    s3_chat_all = load_jsonl(LIVE_DIR / "chat_state3_e5_frozen.jsonl")
    s3_chat = [r for r in s3_chat_all if r.get("status") == "completed"]
    s2_chat = [r for r in load_jsonl(LIVE_DIR / "chat_state2_minilm_frozen.jsonl") if r.get("status") == "completed"]
    rc_rows = [r for r in load_jsonl(LIVE_DIR / "ragchecker_state3_e5_frozen.jsonl") if r.get("status") == "completed"]
    s3_quiz = [r for r in load_jsonl(LIVE_DIR / "quiz_state3_e5_frozen.jsonl") if r.get("status") != "blocked"]
    s2_quiz = [r for r in load_jsonl(LIVE_DIR / "quiz_state2_minilm_frozen.jsonl") if r.get("status") != "blocked"]
    rm_rows = [r for r in load_jsonl(LIVE_DIR / "roadmap_state3_e5_frozen.jsonl") if r.get("status") != "blocked"]

    preflight_inner = sum(1 for cid in ledger.get("completed_case_ids", []) if str(cid).startswith("preflight::"))
    s3_chat_inner = sum(1 for r in s3_chat if (r.get("provider_token_usage") or {}).get("total_tokens", 0) > 0)
    s3_chat_quota_blocked = sum(
        1 for r in s3_chat_all if r.get("status") == "blocked" and "quota" in str(r.get("error") or "").lower()
    )
    s2_chat_inner = sum(1 for r in s2_chat if (r.get("provider_token_usage") or {}).get("total_tokens", 0) > 0)
    rc_inner = sum(1 for r in rc_rows if (r.get("provider_token_usage") or {}).get("total_tokens", 0) > 0)
    s3_quiz_inner = sum(int(r.get("provider_calls") or 0) for r in s3_quiz)
    s2_quiz_inner = sum(int(r.get("provider_calls") or 0) for r in s2_quiz)
    rm_inner = sum(int(r.get("provider_calls") or 0) for r in rm_rows)
    total_inner = (
        preflight_inner + s3_chat_inner + s3_chat_quota_blocked
        + s2_chat_inner + rc_inner + s3_quiz_inner + s2_quiz_inner + rm_inner
    )

    crows = load_jsonl(S4_DIR / "STATE4_CONSOLIDATED_QA.jsonl")
    prov = Counter(r["review_provenance"] for r in crows)
    assert len(crows) == 199, f"Expected 199 consolidated QA rows, got {len(crows)}"
    assert prov["human_direct_confirmed"] == 34
    assert prov["ai_assisted_authorized"] == 148
    assert prov["pending"] == 17

    daily = ledger.get("daily_committed_tokens") or {}
    task_comm = ledger["task_committed_tokens"]
    task_caps = ledger["task_caps"]
    reserve_cap = int(task_caps["reserve"])
    spendable_cap = int(ledger["max_total_tokens"]) - reserve_cap

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "eligible_live_execution_complete": True,
        "formal_state4_closed": False,
        "quality_verdict": "NO-GO (PENDING ROADMAP SEMANTIC QA & PROJECT OWNER CLOSURE DECISION)",
        "global_budget": {
            "max_total_tokens": int(ledger["max_total_tokens"]),
            "spendable_operational_cap": spendable_cap,
            "locked_reserve_tokens": reserve_cap,
            "reserve_approved": bool(ledger["reserve_approved"]),
            "committed_tokens": int(ledger["committed_tokens"]),
            "remaining_total_tokens": int(ledger["max_total_tokens"]) - int(ledger["committed_tokens"]),
            "remaining_spendable_tokens": spendable_cap - int(ledger["committed_tokens"]),
            "max_total_calls": int(ledger["max_total_calls"]),
            "committed_ledger_calls": int(ledger["committed_calls"]),
            "remaining_ledger_calls": int(ledger["max_total_calls"]) - int(ledger["committed_calls"]),
            "halted_reason": ledger.get("halted_reason"),
            "inflight_count": len(ledger.get("inflight") or {}),
            "completed_case_ids_count": len(ledger.get("completed_case_ids") or []),
        },
        "per_task_budget": {
            k: {
                "cap": int(task_caps[k]),
                "committed": int(task_comm.get(k, 0)),
                "remaining": int(task_caps[k]) - int(task_comm.get(k, 0)),
            }
            for k in ["task4", "task5", "task6_roadmap", "reserve"]
        },
        "daily_utc_tokens": daily,
        "day5_session_delta": {
            "utc_date": "2026-12-10",
            "session_tokens": int(daily.get("2026-12-10", 0)),
            "session_ledger_calls": 3,
            "session_inner_provider_requests": 1 + rm_inner,
            "breakdown": {
                "preflight_2026_12_10": 90,
                "RM_02": (rm_rows[0].get("provider_token_usage") or {}).get("total_tokens", 0) if len(rm_rows) >= 1 else 0,
                "RM_03": (rm_rows[1].get("provider_token_usage") or {}).get("total_tokens", 0) if len(rm_rows) >= 2 else 0,
            },
        },
        "ledger_vs_inner_provider_requests": {
            "ledger_committed_calls": int(ledger["committed_calls"]),
            "total_observed_inner_provider_requests": total_inner,
            "breakdown": {
                "preflight_probes": preflight_inner,
                "s3_chat_nonzero_tokens": s3_chat_inner,
                "s3_chat_quota_blocked_day1": s3_chat_quota_blocked,
                "s2_paired_chat_nonzero_tokens": s2_chat_inner,
                "ragchecker_12": rc_inner,
                "s3_quiz_and_probes_inner": s3_quiz_inner,
                "s2_paired_quiz_inner": s2_quiz_inner,
                "s3_roadmap_rm02_rm03_inner": rm_inner,
            },
        },
        "live_coverage_final": {
            "http_edge_cases": "9/9 (100%)",
            "candidate_s3_chat_eligible": "82/82 (100%: HO20 20/20 + Q40 40/40 + ROB eligible 22/22; 5 unvalidated negative controls excluded)",
            "paired_s2_chat": "35/35 (100%)",
            "ragchecker_sample": "12/12 (100%)",
            "candidate_s3_quiz_primary": "8/8 (100% executed; 22/40 accepted; 1/8 clean 5/5)",
            "paired_s2_quiz_primary": "8/8 (100% executed; 22/40 accepted; 1/8 clean 5/5)",
            "transferred_quiz_probes": "2/2 (100% executed: QZ_08 0/5, QZ_03_RAW_VALIDATION 4/5)",
            "legacy_roadmap_s3": f"{len(rm_rows)}/2 (100% executed: RM_02 & RM_03)",
        },
        "consolidated_qa_199_preserved": {
            "total_units": len(crows),
            "human_direct_confirmed": prov["human_direct_confirmed"],
            "ai_assisted_authorized": prov["ai_assisted_authorized"],
            "pending": prov["pending"],
            "separate_contextual_retrieval_adjudications": 4,
            "new_roadmap_scenarios_pending_semantic_qa": ["RM_02", "RM_03"],
        },
    }


def main() -> None:
    e5_idx = load_e5_qdrant()
    rm_rows = [r for r in load_jsonl(LIVE_DIR / "roadmap_state3_e5_frozen.jsonl") if r.get("status") != "blocked"]
    assert len(rm_rows) == 2, f"Expected 2 Roadmap records, got {len(rm_rows)}"
    by_id = {r["scenario_id"]: r for r in rm_rows}
    assert "RM_02" in by_id and "RM_03" in by_id

    recon = compute_final_reconciliation()
    (S4_DIR / "STATE4_FINAL_BUDGET_RECONCILIATION.json").write_text(
        json.dumps(recon, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    md: list[str] = []
    md.append("# STATE 4 — FINAL ROADMAP SEMANTIC QA EVIDENCE PACKAGE (`RM_02` & `RM_03`)")
    md.append("")
    md.append(f"- **Generated (UTC):** `{now_iso}` (offline package generation after Day 5 live run)")
    md.append("- **System Arm:** `state3_e5_frozen` (`intfloat/multilingual-e5-small` + `BAAI/bge-reranker-v2-m3`, `recursive_512_100`)")
    md.append("- **Live Execution Coverage Status:** **100% OF ELIGIBLE OPTION B LIVE CASES COMPLETED** (5 unvalidated negative controls remain excluded by design).")
    md.append("- **State 4 Formal Closure Status:** **`INCOMPLETE / NO-GO — NOT CLOSED`** (awaiting Roadmap semantic QA on `RM_02`/`RM_03` and Project Owner final closure decision).")
    md.append("- **Missing Trace Policy:** Internal candidate rejection/drop logs from `roadmap.review`, `roadmap.quote`, and `roadmap.content` were NOT persisted by the frozen backend and are explicitly marked **`NOT_PERSISTED`**.")
    md.append("")
    md.append("---")
    md.append("")
    md.append("## 1. Frozen Legacy Roadmap Evaluation Rubric")
    md.append("")
    md.append("Evaluate each scenario independently across five dimensions (do NOT conflate HTTP 200 or structural citation presence with semantic/pedagogical quality):")
    md.append("1. **Topic Coverage:** Does the generated sequence cover all explicitly requested subtopics and Mandatory Knowledge Units without omitting core concepts?")
    md.append("2. **Sequencing & Prerequisite Consistency:** Are prerequisites valid, acyclic, and topologically ordered from foundational to advanced topics?")
    md.append("3. **Learning Objectives & Key Knowledge Quality:** Are objectives and key knowledge points academically accurate, concrete, and non-trivial?")
    md.append("4. **Semantic Grounding & Citations:** Does each item's `support_quote` and `key_knowledge` faithfully reflect its cited verbatim chunk(s)?")
    md.append("5. **Cleanliness / Noise Absence:** Are generated items and `uncovered_topics` free of PDF boilerplate, author headers, or unrelated topics?")
    md.append("")
    md.append("---")
    md.append("")

    total_cits = 0
    resolved_cits_total = 0
    unresolved_cits_total = 0
    analyses: dict[str, Any] = {}

    for sid in ["RM_02", "RM_03"]:
        rec = by_id[sid]
        spec = SCENARIO_SPECS[sid]
        tok = rec.get("provider_token_usage") or {}
        cits = rec.get("citations") or []
        items = rec.get("items") or []

        resolved_map: dict[int, dict[str, Any]] = {}
        for c in cits:
            total_cits += 1
            lbl = int(c.get("label") or 0)
            fn = str(c.get("filename") or "NOT_PERSISTED")
            pg = c.get("page")
            pg_int = int(pg) if isinstance(pg, int) else 0
            snip = str(c.get("snippet") or "")
            cid_res, full_txt, method = resolve_chunk(e5_idx, fn, pg_int, snip) if fn != "NOT_PERSISTED" else ("NOT_PERSISTED", "NOT_PERSISTED", "missing_filename")
            if cid_res != "NOT_PERSISTED":
                resolved_cits_total += 1
            else:
                unresolved_cits_total += 1
            resolved_map[lbl] = {
                "label": lbl,
                "filename": fn,
                "page": pg,
                "section": str(c.get("section") or "NOT_PERSISTED"),
                "snippet": snip,
                "chunk_id": cid_res,
                "full_text": full_txt,
                "match_method": method,
            }

        an = analyze_roadmap(rec, spec, resolved_map)
        analyses[sid] = an
        b2 = spec["s2_dec6_baseline"]

        md.append(f"## 2.{1 if sid == 'RM_02' else 2}. Scenario `{sid}` (`state3_e5_frozen::roadmap::{sid}`)")
        md.append("")
        md.append("### A. Input, Requirements, Mandatory KUs & Execution Telemetry")
        md.append("")
        md.append("| Field | Value |")
        md.append("|---|---|")
        md.append(f"| **Scenario ID / Composite ID** | `{sid}` / `state3_e5_frozen::roadmap::{sid}` |")
        md.append(f"| **Benchmark Goal Input** | `{rec['goal']}` |")
        md.append(f"| **Execution Status / HTTP / Mode** | `{rec['status']}` / `HTTP {rec['http_status']}` / `{rec['generation_mode']}` (`generation_error={rec.get('generation_error')}`) |")
        md.append(f"| **Tokens (Prompt / Completion / Total)** | `{tok.get('prompt_tokens', 0)}` / `{tok.get('completion_tokens', 0)}` / **`{tok.get('total_tokens', 0)}`** |")
        md.append(f"| **Latency / Inner Provider Requests** | `{rec.get('latency_ms', 0):.1f} ms` (`{rec.get('latency_ms', 0)/1000.0:.2f}s`) / **`{rec.get('provider_calls', 0)}` inner calls** (`1` ledger call) |")
        md.append(f"| **Generated Items / Citations / Uncovered** | `{len(items)}` items / `{len(cits)}` citations / `{len(rec.get('uncovered_topics') or [])}` uncovered entries |")
        md.append(f"| **Dec 6 Frozen State 2 Baseline (Ref only)** | `{b2['items']}` items, `{b2['citations']}` citations, `{b2['inner_calls']}` calls, `{b2['tokens']}` tokens, `{b2['latency_s']}s` ({b2['note']}) |")
        md.append("| **Internal Rejected-Candidate Trace** | `NOT_PERSISTED` *(console logs showed `roadmap.review`/`roadmap.quote`/`roadmap.content` rejections, but raw rejected payloads are not persisted by frozen backend)* |")
        md.append("| **Semantic Correctness / Grounding Status** | **`PENDING`** *(Reviewer: Correctness `[ ] PASS [ ] FAIL [ ] PENDING` \| Grounding `[ ] PASS [ ] FAIL [ ] PENDING`)* |")
        md.append("")
        md.append("**Expected Requirements:**")
        for req in spec["expected_requirements"]:
            md.append(f"- {req}")
        md.append("")
        md.append("**Mandatory Knowledge Units:**")
        for ku in spec["mandatory_knowledge_units"]:
            md.append(f"- `{ku}`")
        md.append("")
        md.append("### B. Automated Structural, Prerequisite, Coverage & Citation Audit")
        md.append("")
        md.append("| Automated Check | Result |")
        md.append("|---|---|")
        md.append(f"| All items have non-empty `objective` | `{'PASS' if an['all_items_have_objective'] else 'FAIL'}` |")
        md.append(f"| All items have non-empty `key_knowledge` | `{'PASS' if an['all_items_have_key_knowledge'] else 'FAIL'}` |")
        md.append(f"| All items have `>= 1` source label | `{'PASS' if an['all_items_cited'] else 'FAIL'}` |")
        md.append(f"| All `item.sources` map to returned `citations` | `{'PASS' if an['all_source_labels_resolved_to_citations'] else 'FAIL'}` ({an['unknown_source_labels'] or '0 unresolved'}) |")
        md.append(f"| Item `support_quote` found verbatim in cited chunk | **`{an['support_quote_verified_in_cited_chunk']}`** (unmatched: `{an['support_quote_unverified_items'] or 'None'}`) |")
        md.append(f"| All `prerequisites` exist in generated item IDs | `{'PASS' if an['prerequisite_refs_all_valid_in_items'] else 'FAIL'}` ({an['missing_prereqs'] or '0 missing'}) |")
        md.append(f"| Topological prerequisite ordering (every prereq appears earlier) | `{'PASS' if an['prerequisite_topological_order_valid'] else 'FAIL'}` ({an['forward_prereqs'] or '0 inversions'}) |")
        md.append(f"| Requested subtopic keyword presence in generated items | `{json.dumps(an['subtopic_keyword_hits_in_generated_items'], ensure_ascii=False)}` |")
        md.append(f"| Boilerplate/header noise in generated item titles | `{len(an['noise_titles_in_generated_items'])}` ({an['noise_titles_in_generated_items'] or 'None'}) |")
        md.append(f"| Boilerplate/header noise detected in `uncovered_topics` | **`{an['noise_entries_in_uncovered_topics_count']} / {an['uncovered_topics_count']}`** (sample: `{an['noise_entries_in_uncovered_topics_sample'][:6]}`) |")
        md.append("")
        md.append("### C. Complete Generated Roadmap Output")
        md.append("")
        md.append(f"**Warnings (`{len(rec.get('warnings') or [])}`):**")
        for w in (rec.get("warnings") or []):
            md.append(f"- {w}")
        md.append("")
        md.append(f"**Uncovered Topics (`{len(rec.get('uncovered_topics') or [])}`):** `{', '.join(rec.get('uncovered_topics') or [])}`")
        md.append("")
        for idx, it in enumerate(items, start=1):
            md.append(f"#### {sid} — Item {idx:02d}: `{it.get('id')}` — {it.get('title')}")
            md.append(f"- **Prerequisites:** `{it.get('prerequisites') or []}`")
            md.append(f"- **Source Citation Labels:** `{it.get('sources') or []}`")
            md.append(f"- **Learning Objective:** {it.get('objective')}")
            md.append("- **Key Knowledge:**")
            for kk in (it.get("key_knowledge") or []):
                md.append(f"  - {kk}")
            md.append(f"- **Support Quote:** `{it.get('support_quote')}`")
            md.append("")

        md.append(f"### D. All Cited Passages & Full Resolved Verbatim Source Chunks (`{len(cits)}` Citations)")
        md.append("")
        for c in cits:
            lbl = int(c.get("label") or 0)
            rc = resolved_map[lbl]
            md.append(f"- **Citation Label `[{lbl}]`** | source: `{rc['filename']}` | page: `{rc['page']}` | section: `{rc['section']}` | chunk_id: `{rc['chunk_id']}` | match: `{rc['match_method']}`")
            md.append(f"  - *Persisted Snippet:* {rc['snippet']}")
            md.append("  - *Full Verbatim Chunk Text (from frozen E5 Qdrant store):*")
            md.append("```text")
            md.append(rc["full_text"])
            md.append("```")
        md.append("")
        md.append("---")
        md.append("")

    out_local = S4_DIR / "STATE4_FINAL_ROADMAP_QA_PACKAGE.md"
    out_dl = DOWNLOADS / "STATE4_FINAL_ROADMAP_QA_PACKAGE.md"
    out_local.write_text("\n".join(md) + "\n", encoding="utf-8")
    shutil.copy2(out_local, out_dl)

    sha_local = hashlib.sha256(out_local.read_bytes()).hexdigest()
    sha_dl = hashlib.sha256(out_dl.read_bytes()).hexdigest()
    assert sha_local == sha_dl, "SHA-256 mismatch between local and Downloads copy!"

    print(json.dumps({
        "status": "OK",
        "local_path": str(out_local),
        "downloads_path": str(out_dl),
        "size_bytes": out_local.stat().st_size,
        "sha256": sha_local,
        "citations_total": total_cits,
        "citations_resolved_verbatim": resolved_cits_total,
        "citations_unresolved": unresolved_cits_total,
        "analyses": analyses,
        "reconciliation_summary": {
            "committed_tokens": recon["global_budget"]["committed_tokens"],
            "remaining_total_tokens": recon["global_budget"]["remaining_total_tokens"],
            "remaining_spendable_tokens": recon["global_budget"]["remaining_spendable_tokens"],
            "committed_ledger_calls": recon["global_budget"]["committed_ledger_calls"],
            "total_observed_inner_provider_requests": recon["ledger_vs_inner_provider_requests"]["total_observed_inner_provider_requests"],
            "day5_session_tokens": recon["day5_session_delta"]["session_tokens"],
            "qa_199_preserved": recon["consolidated_qa_199_preserved"],
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
