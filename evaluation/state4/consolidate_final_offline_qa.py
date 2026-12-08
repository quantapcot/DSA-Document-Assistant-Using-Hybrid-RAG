"""Final offline State 4 QA consolidation & evidence-resolution audit (STRICTLY 0 Groq calls).

Produces under .local-qa/state4/:
1. STATE4_CONSOLIDATED_QA.jsonl         (provenance-preserving, strict frozen import schema)
2. STATE4_PAIRED_S2_VS_S3_COMPARISON.md (exact 35-case paired comparison, preserving S3 31/82)
3. STATE4_REMAINING_EVIDENCE_AUDIT.md   (5 negative controls, 16 Study Topics + atomic mapping, 4 pending retrieval)
4. STATE4_DRAFT_QUALITY_GATE_UPDATE.md  (strict separation: OFFICIAL vs PROVISIONAL vs AI-ASSISTED)
5. STATE4_ROOT_CAUSE_BACKLOG.md         (prioritized root-cause investigation backlog for State 6)

Zero modifications to backend, RAG, datasets, acceptance thresholds, or budget ledger (336,351 tok / 149 calls).
"""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_LOCAL / "live_runs"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
OPTION_B_PATH = REPO / "evaluation" / "state4" / "option_b_manifest.json"
LEDGER_PATH = S4_LOCAL / "state4_budget_ledger.json"

# Valid frozen schema enums (Section 6.2 of STATE4_SUPPLEMENTARY_QA_PACKAGE.md)
VALID_DIRECT_HUMAN = {"PASS", "FAIL", "PENDING", "NOT_REVIEWED"}
VALID_AI_PROPOSAL = {"PASS", "FAIL", "PENDING", "N/A"}
VALID_PROVENANCE = {"human_direct_confirmed", "ai_assisted_authorized", "pending"}
VALID_GROUNDING = {"PASS", "FAIL", "PENDING", "not_applicable_abstention"}
VALID_AUTO_CIT = {"valid", "invalid", "not_applicable_abstention", "N/A"}

# Section 1: Authorized AI-assisted State 2 paired Chat proposals (12 PASS, 23 FAIL)
S2_PAIRED_PASS_IDS = {
    "HO4-02", "HO4-03", "HO4-04", "HO4-07", "HO4-09", "HO4-12",
    "HO4-13", "HO4-15", "HO4-19", "Q012", "Q021", "ROB_PARA_03",
}
S2_BORDERLINE_NOTES = {
    "HO4-16": "AI-assisted FAIL: incorrectly suggests using build(X) as an insertion operation, despite correctly describing the ID-to-position dictionary.",
    "Q012": "AI-assisted PASS (with caveat): meets frozen Mandatory KUs; caveat regarding missing full-parent split case.",
    "Q018": "AI-assisted FAIL: explicit bridge definition is missing; automated citation-syntax failure ('[]') preserved independently.",
    "HO4-12": "AI-assisted PASS (with caveat): academic caveats regarding shift explanation and comparison-count argument.",
}

# Section 2: Preserved State 3 verdicts across ALL 82 eligible Chat cases (31 PASS, 51 FAIL)
S3_HO20_PASS_IDS = {"HO4-02", "HO4-03", "HO4-04", "HO4-07", "HO4-09", "HO4-12", "HO4-18", "HO4-19"}
S3_HO20_PARTIAL_GROUNDING_IDS = {"HO4-02", "HO4-04", "HO4-09"}
S3_Q40_PASS_IDS = {
    "Q001", "Q003", "Q004", "Q006", "Q009", "Q011", "Q012",
    "Q017", "Q020", "Q021", "Q027", "Q028", "Q033", "Q038",
}
S3_ROB_PASS_IDS = {
    "ROB_OOD_01", "ROB_OOD_02", "ROB_OOD_03", "ROB_OOD_04",
    "ROB_TYPO_01", "ROB_PARA_03", "ROB_DIST_01", "ROB_DIST_03", "S3_PARA_02",
}
S3_ALL_PASS_IDS = S3_HO20_PASS_IDS | S3_Q40_PASS_IDS | S3_ROB_PASS_IDS
S3_PAIRED_PASS_IDS = (S2_PAIRED_PASS_IDS - {"HO4-13", "HO4-15"}) | {"HO4-18"}  # Exact 11/35!

# Section 3: Quiz content & semantic-grounding proposals (13/15 content PASS, 9/15 grounding PASS, 9/15 both PASS)
QUIZ_CONTENT_FAIL_IDS = {"QZ_S4_02_AVL_Tree.Q3", "QZ_S4_03_Quick_Sort.Q3"}
QUIZ_GROUNDING_FAIL_IDS = {
    "QZ_S4_01_Binary_Search_Tree_R2.Q2",
    "QZ_S4_01_Binary_Search_Tree_R2.Q5",
    "QZ_S4_02_AVL_Tree.Q2",
    "QZ_S4_02_AVL_Tree.Q3",
    "QZ_S4_03_Quick_Sort.Q3",
    "QZ_S4_04_Merge_Sort.Q4",
}
QUIZ_CAVEATS = {
    "QZ_S4_01_Binary_Search_Tree_R2.Q3": "Combined evidence is sufficient, but includes an irrelevant Red-Black Tree citation (caveat preserved).",
}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    return " ".join(s.split())


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _validate_record(rec: dict[str, Any]) -> None:
    assert rec["direct_human_verdict"] in VALID_DIRECT_HUMAN, rec
    assert rec["ai_assisted_proposal"] in VALID_AI_PROPOSAL, rec
    assert rec["review_provenance"] in VALID_PROVENANCE, rec
    assert rec["grounding_verdict"] in VALID_GROUNDING, rec
    assert rec["automated_citation_status"] in VALID_AUTO_CIT, rec
    if rec["review_provenance"] == "ai_assisted_authorized":
        assert rec["direct_human_verdict"] in {"NOT_REVIEWED", "PENDING"}, f"AI-assisted relabeled as human: {rec}"


def main() -> int:
    now_iso = datetime.now(timezone.utc).isoformat()
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    assert ledger["committed_tokens"] == 336351 and ledger["committed_calls"] == 149, (
        f"Unexpected ledger state: {ledger['committed_tokens']} / {ledger['committed_calls']}"
    )

    chunks = _load_jsonl(CHUNKS_PATH)
    norm_chunks = [(i, c, _norm(c["text"])) for i, c in enumerate(chunks)]
    chunks_by_id = {c["chunk_id"]: (i, c) for i, c in enumerate(chunks)}

    q40_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")}
    ho20_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")}
    rob27_by_id = {r["case_id"]: r for r in _load_jsonl(DATASETS_DIR / "robustness_v3.jsonl")}
    opt_b = json.loads(OPTION_B_PATH.read_text(encoding="utf-8"))
    s2_spec = opt_b["frozen_state2_paired_subset_35"]
    paired_35_ids = list(s2_spec["heldout_20"]) + list(s2_spec["benchmark_40_subset_10"]) + list(s2_spec["robustness_subset_5"])
    assert len(paired_35_ids) == 35

    s3_chats = {
        r["case_id"]: r
        for r in _load_jsonl(LIVE_DIR / "chat_state3_e5_frozen.jsonl")
        if r.get("status") == "completed"
    }
    s2_chats = {
        r["case_id"]: r
        for r in _load_jsonl(LIVE_DIR / "chat_state2_minilm_frozen.jsonl")
        if r.get("status") == "completed"
    }
    assert len(s3_chats) == 82 and len(s2_chats) == 35

    # =========================================================================
    # 1. BUILD PROVENANCE-PRESERVING CONSOLIDATED QA JSONL
    # =========================================================================
    records: list[dict[str, Any]] = []

    # 1A. State 2 Paired 35 Chat cases (AI-assisted ONLY — never human_direct_confirmed!)
    for cid in paired_35_ids:
        r = s2_chats[cid]
        cv = r.get("citation_validation") or {}
        auto_cit = cv.get("status") if cv.get("status") in VALID_AUTO_CIT else "N/A"
        verdict = "PASS" if cid in S2_PAIRED_PASS_IDS else "FAIL"
        g_verdict = "not_applicable_abstention" if r.get("generation_mode") == "abstained" else "PENDING"
        rec = {
            "case_id": cid,
            "system_arm": "state2_minilm_frozen",
            "evaluation_dimension": "chat",
            "direct_human_verdict": "NOT_REVIEWED",
            "ai_assisted_proposal": verdict,
            "review_provenance": "ai_assisted_authorized",
            "grounding_verdict": g_verdict,
            "automated_citation_status": auto_cit,
            "rationale": S2_BORDERLINE_NOTES.get(
                cid,
                f"AI-assisted State 2 paired proposal: {verdict} (mode={r.get('generation_mode')}).",
            ),
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1B. State 3 HO20 (20 directly confirmed by Project Owner: 8 PASS, 12 FAIL)
    for qid in sorted(ho20_by_id.keys()):
        r = s3_chats[qid]
        cv = r.get("citation_validation") or {}
        auto_cit = cv.get("status") if cv.get("status") in VALID_AUTO_CIT else "N/A"
        verdict = "PASS" if qid in S3_HO20_PASS_IDS else "FAIL"
        g_verdict = "not_applicable_abstention" if r.get("generation_mode") == "abstained" else "PENDING"
        partial_note = " Grounding note: PARTIAL (preserved; NOT silently converted to PASS)." if qid in S3_HO20_PARTIAL_GROUNDING_IDS else ""
        rec = {
            "case_id": qid,
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "chat",
            "direct_human_verdict": verdict,
            "ai_assisted_proposal": verdict,
            "review_provenance": "human_direct_confirmed",
            "grounding_verdict": g_verdict,
            "automated_citation_status": auto_cit,
            "rationale": (
                "Directly confirmed by Project Owner: FAIL (false_abstention on answerable held-out query)."
                if qid in {"HO4-01", "HO4-14"}
                else f"Directly confirmed by Project Owner: {verdict} (mode={r.get('generation_mode')}).{partial_note}"
            ),
            "reviewer_id": "Project Owner",
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1C. ALL 40 State 3 Q40 cases (Q001-Q005 directly confirmed; Q006-Q040 AI-assisted: 14 PASS, 26 FAIL)
    for qid in sorted(q40_by_id.keys()):
        r = s3_chats[qid]
        cv = r.get("citation_validation") or {}
        auto_cit = cv.get("status") if cv.get("status") in VALID_AUTO_CIT else "N/A"
        verdict = "PASS" if qid in S3_Q40_PASS_IDS else "FAIL"
        is_direct = qid in {"Q001", "Q002", "Q003", "Q004", "Q005"}
        g_verdict = "not_applicable_abstention" if r.get("generation_mode") == "abstained" else "PENDING"
        cit_note = f" Automated citation defect preserved: {cv.get('defects')}." if auto_cit == "invalid" else ""
        rec = {
            "case_id": qid,
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "chat",
            "direct_human_verdict": verdict if is_direct else "NOT_REVIEWED",
            "ai_assisted_proposal": verdict,
            "review_provenance": "human_direct_confirmed" if is_direct else "ai_assisted_authorized",
            "grounding_verdict": g_verdict,
            "automated_citation_status": auto_cit,
            "rationale": f"State 3 Q40 ({'directly confirmed by Project Owner' if is_direct else 'AI-assisted authorized'}): {verdict} (mode={r.get('generation_mode')}).{cit_note}",
            "reviewer_id": "Project Owner" if is_direct else None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1C2. ALL 22 eligible State 3 Robustness cases (AI-assisted: 9 PASS, 13 FAIL; excludes 5 PENDING negative controls)
    pending_neg_set = {"ROB_UNANS_01", "ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"}
    elig_rob_ids = [cid for cid in rob27_by_id.keys() if cid not in pending_neg_set]
    assert len(elig_rob_ids) == 22
    for cid in elig_rob_ids:
        r = s3_chats[cid]
        cv = r.get("citation_validation") or {}
        auto_cit = cv.get("status") if cv.get("status") in VALID_AUTO_CIT else "N/A"
        verdict = "PASS" if cid in S3_ROB_PASS_IDS else "FAIL"
        g_verdict = "not_applicable_abstention" if r.get("generation_mode") == "abstained" else "PENDING"
        cit_note = f" Automated citation defect preserved: {cv.get('defects')}." if auto_cit == "invalid" else ""
        rec = {
            "case_id": cid,
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "chat",
            "direct_human_verdict": "NOT_REVIEWED",
            "ai_assisted_proposal": verdict,
            "review_provenance": "ai_assisted_authorized",
            "grounding_verdict": g_verdict,
            "automated_citation_status": auto_cit,
            "rationale": f"State 3 Robustness eligible (AI-assisted authorized): {verdict} (mode={r.get('generation_mode')}).{cit_note}",
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1D. State 3 Quiz 15 questions (13/15 content PASS, 9/15 semantic grounding PASS, 9/15 both PASS)
    s3_quizzes_raw = _load_jsonl(LIVE_DIR / "quiz_state3_e5_frozen.jsonl")
    target_quiz_ids = [
        "QZ_S4_01_Binary_Search_Tree_R2",
        "QZ_S4_02_AVL_Tree",
        "QZ_S4_03_Quick_Sort",
        "QZ_S4_04_Merge_Sort",
    ]
    quiz_q_records = []
    for qset_id in target_quiz_ids:
        qset = [q for q in s3_quizzes_raw if q["case_id"] == qset_id and q.get("status") in {"completed", "incomplete"}][-1]
        for qq in qset.get("questions") or []:
            qid = f"{qset_id}.Q{qq['question_index']}"
            c_verdict = "FAIL" if qid in QUIZ_CONTENT_FAIL_IDS else "PASS"
            g_verdict = "FAIL" if qid in QUIZ_GROUNDING_FAIL_IDS else "PASS"
            cav = QUIZ_CAVEATS.get(qid, "")
            rec = {
                "case_id": qid,
                "system_arm": "state3_e5_frozen",
                "evaluation_dimension": "quiz",
                "direct_human_verdict": "NOT_REVIEWED",
                "ai_assisted_proposal": c_verdict,
                "review_provenance": "ai_assisted_authorized",
                "grounding_verdict": g_verdict,
                "automated_citation_status": "N/A",
                "rationale": (
                    f"Content={c_verdict}, Semantic Grounding={g_verdict}; "
                    f"historical execution/verification trace UNAVAILABLE (not persisted). {cav}"
                ).strip(),
                "reviewer_id": None,
                "reviewed_utc": now_iso,
            }
            _validate_record(rec)
            records.append(rec)
            quiz_q_records.append(rec)

    # 1E. HTTP 9 Edge Cases (directly confirmed by Project Owner — status/expected scope)
    http_res = json.loads((LIVE_DIR / "http_edge_cases_9.json").read_text(encoding="utf-8"))
    for hc in http_res["cases"]:
        rec = {
            "case_id": hc["case_id"],
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "http_edge",
            "direct_human_verdict": "PASS",
            "ai_assisted_proposal": "PASS",
            "review_provenance": "human_direct_confirmed",
            "grounding_verdict": "not_applicable_abstention",
            "automated_citation_status": "N/A",
            "rationale": "Directly confirmed by Project Owner: PASS within HTTP status/expected contract scope.",
            "reviewer_id": "Project Owner",
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1F. 5 Pending Negative Controls (preserved PENDING — never converted to PASS!)
    neg_specs = {
        "ROB_UNANS_01": {
            "concept": "Van Emde Boas Tree",
            "aliases": ["van emde boas", "veb tree", "o(log log u)", "cluster and summary"],
        },
        "ROB_UNANS_02": {
            "concept": "Link-Cut Tree (Sleator & Tarjan)",
            "aliases": ["link-cut tree", "link cut tree", "sleator", "dynamic tree", "expose(", "splay forest"],
        },
        "ROB_UNANS_03": {
            "concept": "Bloom Filter",
            "aliases": ["bloom filter", "bo loc bloom", "false positive probability", "m/n ln 2"],
        },
        "ROB_UNANS_04": {
            "concept": "Ukkonen's Algorithm (Linear Suffix Tree)",
            "aliases": ["ukkonen", "suffix link", "suffix links", "thuat toan ukkonen", "mo rong pha"],
        },
        "NEG-HO10": {
            "concept": "Kruskal's MST Algorithm",
            "aliases": ["kruskal", "thuat toan kruskal"],
        },
    }
    neg_audit_rows = []
    for cid, spec in neg_specs.items():
        hits = [
            {"chunk_id": c["chunk_id"], "filename": c["filename"], "page": c["page"], "excerpt": " ".join(c["text"].split())[:240]}
            for _, c, nt in norm_chunks
            if any(a in nt for a in spec["aliases"])
        ]
        neg_audit_rows.append({"case_id": cid, "concept": spec["concept"], "aliases": spec["aliases"], "matches": hits})
        rec = {
            "case_id": cid,
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "negative_control",
            "direct_human_verdict": "PENDING",
            "ai_assisted_proposal": "PENDING",
            "review_provenance": "pending",
            "grounding_verdict": "PENDING",
            "automated_citation_status": "N/A",
            "rationale": f"Concept-specific alias audit ({spec['aliases']}): {len(hits)} corpus matches. Kept PENDING; corpus absence NOT inferred solely from zero regex hits.",
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1G. Study Topics pending concepts (REF-EX-54, REF-EX-56 AI-assisted proposals + 14 remaining audited)
    ci_inv = {c["inventory_id"]: c for c in json.loads((S4_LOCAL / "task6_independent_concept_inventory.json").read_text(encoding="utf-8"))["inventory"]}
    ci_conf = json.loads((S4_LOCAL / "confirmed_concept_inventory_judgments.json").read_text(encoding="utf-8"))
    pending_ci = [r for r in ci_conf["records"] if r["human_confirmed"]["human_ground_truth_label"] == "PENDING"]

    st_alias_checks = {
        "REF-EX-57": ("Branch and Bound", ["branch and bound", "nhanh can", "nhanh va can", "cat tia nhanh can"]),
        "REF-EX-61": ("Prim's Algorithm (MST)", ["prim's", "thuat toan prim", "prim algorithm", "mst prim", "cay khung nho nhat prim"]),
        "REF-MC-02": ("Shell Sort", ["shell sort", "shellsort", "sap xep shell"]),
        "REF-MC-03": ("Bucket Sort", ["bucket sort", "bucketsort", "sap xep thung", "sap xep xo"]),
        "REF-MC-04": ("Circular Linked List", ["circular linked list", "danh sach lien ket vong", "lien ket vong", "circular list"]),
        "REF-MC-10": ("Huffman Coding", ["huffman", "ma hoa huffman", "cay huffman"]),
        "REF-MC-12": ("Rabin-Karp", ["rabin-karp", "rabin karp", "rolling hash", "bam truot"]),
        "REF-MC-14": ("Eulerian Path / Circuit", ["eulerian", "chu trinh euler", "duong di euler"]),
        "REF-MC-15": ("Hamiltonian Path / Cycle", ["hamiltonian", "chu trinh hamilton", "duong di hamilton"]),
        "REF-MC-16": ("B+ Tree", ["b+ tree", "b+tree", "cay b+", "b-plus tree"]),
        "REF-MC-17": ("Kruskal", ["kruskal", "thuat toan kruskal"]),
    }
    st_audit_rows = []
    for rec_ci in pending_ci:
        iid = rec_ci["inventory_id"]
        if iid == "REF-EX-54":
            prop_txt = "AI-assisted proposal: mentioned_only (preserved separate from frozen inventory)."
            prov = "ai_assisted_authorized"
        elif iid == "REF-EX-56":
            prop_txt = "AI-assisted proposal: supported (preserved separate from frozen inventory)."
            prov = "ai_assisted_authorized"
        elif iid in st_alias_checks:
            cname, als = st_alias_checks[iid]
            hits = [
                {"chunk_id": c["chunk_id"], "filename": c["filename"], "page": c["page"], "excerpt": " ".join(c["text"].split())[:220]}
                for _, c, nt in norm_chunks
                if any(a in nt for a in als)
            ]
            st_audit_rows.append({"inventory_id": iid, "concept": cname, "aliases": als, "hits": hits})
            prop_txt = f"Alias audit ({als}): {len(hits)} normalized matches; remains PENDING (do not infer absence solely from zero hits)."
            prov = "pending"
        else:
            prop_txt = "Composite concept requiring atomic split (see proposed atomic mapping); remains PENDING."
            prov = "pending"

        rec = {
            "case_id": iid,
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "concept_inventory",
            "direct_human_verdict": "PENDING",
            "ai_assisted_proposal": "PENDING",
            "review_provenance": prov,
            "grounding_verdict": "PENDING",
            "automated_citation_status": "N/A",
            "rationale": prop_txt,
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # 1H. 4 Pending Retrieval Judgments (preserve blind PENDING + record contextual adjudication separately!)
    pending_ret_specs = [
        ("Q025", 30, "679d4d02142940e8837fa2ea"),
        ("Q025", 33, "2a8155060c06b18c2efdee22"),
        ("Q037", 38, "80345eeb4b208cf558f0ddd5"),
        ("Q037", 43, "a20e7801240ea34bbaa04d61"),
    ]
    ret_context_rows = []
    for qid, bo, cid in pending_ret_specs:
        idx, c = chunks_by_id[cid]
        qrow = q40_by_id[qid]
        prev_c = chunks[idx - 1] if idx > 0 else None
        next_c = chunks[idx + 1] if idx + 1 < len(chunks) else None
        if qid == "Q025":
            heading = "Sắp xếp kiểu thêm dần (Insertion Sort) — 012_train_file_Vie.pdf p. 8 (precedes Bubble Sort on p. 9)"
            ctx_adj = "Contextual adjudication (separate from blind PENDING): Grade 1 if Q025 asks about Bubble/Selection Sort comparison (adjacent Insertion Sort complexity), or Grade 2-3 if Q025 specifically asks about Insertion Sort complexity."
        else:
            heading = "Chuyên đề Quy hoạch động bao lồi (Convex Hull Trick DP) — 002_train_file_Vie.docx p. 2-3"
            ctx_adj = "Contextual adjudication (separate from blind PENDING): Grade 0-1 (generic intro stating DP optimization O(n^2)->O(n log n)/O(n) + Box URL; verify against Q037 exact query)."
        ret_context_rows.append({
            "query_id": qid, "blind_order": bo, "chunk_id": cid, "query": qrow["query"],
            "filename": c["filename"], "page": c["page"], "heading": heading,
            "prev_excerpt": " ".join(prev_c["text"].split())[:320] if prev_c else "",
            "target_text": " ".join(c["text"].split()),
            "next_excerpt": " ".join(next_c["text"].split())[:320] if next_c else "",
            "contextual_adjudication": ctx_adj,
        })
        rec = {
            "case_id": f"{qid}::bo{bo}::{cid}",
            "system_arm": "state3_e5_frozen",
            "evaluation_dimension": "retrieval_judgment",
            "direct_human_verdict": "PENDING",
            "ai_assisted_proposal": "PENDING",
            "review_provenance": "pending",
            "grounding_verdict": "PENDING",
            "automated_citation_status": "N/A",
            "rationale": f"Original blind judgment preserved as PENDING. Heading: {heading}. {ctx_adj}",
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        _validate_record(rec)
        records.append(rec)

    # Validate unique composite keys & exact 166-unit coverage!
    comp_keys = [(r["system_arm"], r["evaluation_dimension"], r["case_id"]) for r in records]
    assert len(comp_keys) == len(set(comp_keys)) == 166, f"Expected 166 unique units, got {len(comp_keys)}"
    prov_counts = Counter(r["review_provenance"] for r in records)
    assert dict(prov_counts) == {"human_direct_confirmed": 34, "ai_assisted_authorized": 109, "pending": 23}, dict(prov_counts)
    s3_chat_recs = [r for r in records if r["system_arm"] == "state3_e5_frozen" and r["evaluation_dimension"] == "chat"]
    assert len(s3_chat_recs) == 82
    assert sum(1 for r in s3_chat_recs if r["ai_assisted_proposal"] == "PASS") == 31
    assert sum(1 for r in s3_chat_recs if r["ai_assisted_proposal"] == "FAIL") == 51
    # Verify S3 paired 35 matches S3_PAIRED_PASS_IDS (11/35)!
    s3_paired_actual_pass = {r["case_id"] for r in s3_chat_recs if r["case_id"] in set(paired_35_ids) and r["ai_assisted_proposal"] == "PASS"}
    assert s3_paired_actual_pass == S3_PAIRED_PASS_IDS, (s3_paired_actual_pass, S3_PAIRED_PASS_IDS)

    # Verify exact paired comparison math (Section 2)
    both_pass = sorted(S2_PAIRED_PASS_IDS & S3_PAIRED_PASS_IDS)
    both_fail = sorted(set(paired_35_ids) - S2_PAIRED_PASS_IDS - S3_PAIRED_PASS_IDS)
    s2_fail_s3_pass = sorted(S3_PAIRED_PASS_IDS - S2_PAIRED_PASS_IDS)
    s2_pass_s3_fail = sorted(S2_PAIRED_PASS_IDS - S3_PAIRED_PASS_IDS)
    assert len(S2_PAIRED_PASS_IDS) == 12
    assert len(S3_PAIRED_PASS_IDS) == 11
    assert len(both_pass) == 10
    assert len(both_fail) == 22
    assert s2_fail_s3_pass == ["HO4-18"]
    assert s2_pass_s3_fail == ["HO4-13", "HO4-15"]

    # Verify exact Quiz counts (Section 3)
    q_c_pass = sum(1 for r in quiz_q_records if r["ai_assisted_proposal"] == "PASS")
    q_g_pass = sum(1 for r in quiz_q_records if r["grounding_verdict"] == "PASS")
    q_both_pass = sum(1 for r in quiz_q_records if r["ai_assisted_proposal"] == "PASS" and r["grounding_verdict"] == "PASS")
    assert (len(quiz_q_records), q_c_pass, q_g_pass, q_both_pass) == (15, 13, 9, 9)

    # Write Output 1: STATE4_CONSOLIDATED_QA.jsonl
    out_jsonl = S4_LOCAL / "STATE4_CONSOLIDATED_QA.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Write Output 2: STATE4_PAIRED_S2_VS_S3_COMPARISON.md
    out_paired = S4_LOCAL / "STATE4_PAIRED_S2_VS_S3_COMPARISON.md"
    out_paired.write_text("\n".join([
        "# STATE 4 — PAIRED COMPARISON REPORT: STATE 2 (`state2_minilm_frozen`) VS STATE 3 (`state3_e5_frozen`)",
        "",
        f"**Generated (UTC):** `{now_iso}` | **Exact Matched Sample:** `n = 35` (`20` HO20 + `10` Q40 + `5` Robustness)",
        "**Provenance Notice:** State 2 paired verdicts are `ai_assisted_authorized` (NOT independent human verdicts). State 3 HO20 (`20/20`) & `Q001–Q005` are `human_direct_confirmed`; remaining State 3 Q40 & Robustness are `ai_assisted_authorized`.",
        "",
        "## 1. Exact 35-Case Paired Outcome Matrix",
        "",
        "| Metric | Value | Cases |",
        "|---|---:|---|",
        f"| **State 2 (`state2_minilm_frozen`) PASS** | **12 / 35 (34.29%)** | `{', '.join(sorted(S2_PAIRED_PASS_IDS))}` |",
        f"| **State 3 (`state3_e5_frozen`) PASS** | **11 / 35 (31.43%)** | `{', '.join(sorted(S3_PAIRED_PASS_IDS))}` |",
        f"| **Both PASS** | **10** | `{', '.join(both_pass)}` |",
        f"| **Both FAIL** | **22** | `{', '.join(both_fail)}` |",
        f"| **State 2 FAIL → State 3 PASS** | **1** | `{', '.join(s2_fail_s3_pass)}` |",
        f"| **State 2 PASS → State 3 FAIL** | **2** | `{', '.join(s2_pass_s3_fail)}` |",
        "",
        "## 2. Preserved State 3 Full Aggregate & Operational Comparison",
        "",
        "- **State 3 Aggregate (82 eligible Chat cases):** **`31/82 PASS (37.80%)`, `51/82 FAIL (62.20%)`** (`HO20: 8/20`, `Q40: 14/40`, `Robustness: 9/22`).",
        "- **Operational Efficiency (35 matched pairs):** State 3 reduced mean CPU latency by **`-33.1%`** (`22.64s` vs `33.82s`) and increased LLM synthesis rate (`26/35` vs `23/35` `llm`; `4` vs `6` `extractive`; `5` vs `6` `abstained`).",
        "- **Causal Attribution Caution:** Differences between State 2 and State 3 **cannot** be attributed to embedding choice (`MiniLM` vs `E5-small`) alone — the two frozen arms also differ in reranker pool/max-length (`pool=30, ml=512` vs `pool=20, ml=256`), context packing budget (`1024` vs `2048`), conversational query rewriting, and LLM generation stochasticity.",
        "",
        "## 3. Documented Borderline Decisions (State 2)",
        "",
        *[f"- **`{k}`:** {v}" for k, v in S2_BORDERLINE_NOTES.items()],
        "",
    ]), encoding="utf-8")

    # Write Output 3: STATE4_REMAINING_EVIDENCE_AUDIT.md
    # Deduplicate proposed atomic concepts against existing 102 inventory names
    existing_names_norm = {_norm(c["concept_name"]) for c in ci_inv.values()}
    atomic_proposals = [
        ("REF-IND-03", "Bridge", "bridge" in existing_names_norm),
        ("REF-IND-03", "Articulation Point", "articulation point" in existing_names_norm),
        ("REF-IND-05", "Suffix Tree", "suffix tree" in existing_names_norm),
        ("REF-IND-05", "Suffix Array", "suffix array" in existing_names_norm),
        ("REF-IND-09", "NP", "np" in existing_names_norm),
        ("REF-IND-09", "NP-Complete", "np-complete" in existing_names_norm),
        ("REF-IND-09", "NP-Hard", "np-hard" in existing_names_norm),
        ("REF-IND-09", "Polynomial Reduction", "polynomial reduction" in existing_names_norm),
    ]
    rem_lines = [
        "# STATE 4 — REMAINING EVIDENCE-RESOLUTION AUDIT (OFFLINE)",
        "",
        f"**Generated (UTC):** `{now_iso}` | **Groq Calls:** `0`",
        "",
        "## 1. Five Pending Negative Controls (Concept-Specific Bilingual Alias Audit)",
        "",
        "> All 5 cases remain **`PENDING`**. Corpus absence is **never** inferred solely from zero regex hits.",
        "",
    ]
    for na in neg_audit_rows:
        rem_lines.append(f"### `{na['case_id']}` — {na['concept']} (`matches={len(na['matches'])}`, `status=PENDING`)")
        rem_lines.append(f"- **Aliases checked:** `{na['aliases']}`")
        for m in na["matches"][:3]:
            rem_lines.append(f"  - `{m['chunk_id']}` ({m['filename']} p.{m['page']}): > {m['excerpt']}")
        if not na["matches"]:
            rem_lines.append("- *(0 normalized alias matches in `chunks.jsonl`; full manual source-document verification remains PENDING)*")
        rem_lines.append("")

    rem_lines.extend([
        "## 2. Sixteen Pending Study Topics Concepts & Proposed Atomic Inventory Mapping",
        "",
        "- **AI-assisted proposals (separate from frozen inventory):** `REF-EX-54 (A* Search)` → **`mentioned_only`**; `REF-EX-56 (Amortized Analysis)` → **`supported`**.",
        "- **Concept-specific alias audit (`REF-EX-57`, `REF-EX-61`, and `9` zero-hit `REF-MC-*`):**",
        "",
        "| Inventory ID | Concept | Aliases Checked | Normalized Hits | Status |",
        "|---|---|---|---:|---|",
    ])
    for sa in st_audit_rows:
        rem_lines.append(f"| `{sa['inventory_id']}` | {sa['concept']} | `{', '.join(sa['aliases'])}` | `{len(sa['hits'])}` | `PENDING` |")

    rem_lines.extend([
        "",
        "### Proposed Atomic Inventory Mapping (Separate Proposal — Frozen Inventory Unchanged)",
        "",
        "| Composite Source ID | Proposed Atomic Concept | Duplicate in Existing 102 Inventory? | Action |",
        "|---|---|---|---|",
    ])
    for src_id, atom, is_dup in atomic_proposals:
        rem_lines.append(f"| `{src_id}` | `{atom}` | `{'YES' if is_dup else 'NO'}` | `{'Deduplicate' if is_dup else 'Add as atomic unit (if approved)'}` |")

    rem_lines.extend([
        "",
        "## 3. Four Pending Retrieval Judgments (Adjacent Context & Separate Contextual Adjudication)",
        "",
        "> Original blind judgments are strictly preserved as **`PENDING`**.",
        "",
    ])
    for rc in ret_context_rows:
        rem_lines.extend([
            f"### `{rc['query_id']}` :: `blind_order={rc['blind_order']}` :: `{rc['chunk_id']}` ({rc['filename']} p.{rc['page']})",
            f"- **Query:** {rc['query']}",
            f"- **Algorithm Heading (from adjacent context):** {rc['heading']}",
            f"- **PREV Chunk Excerpt:** > {rc['prev_excerpt']}",
            f"- **TARGET Chunk Text:** > {rc['target_text']}",
            f"- **NEXT Chunk Excerpt:** > {rc['next_excerpt']}",
            f"- **Separate Contextual Adjudication:** {rc['contextual_adjudication']}",
            "",
        ])
    out_rem = S4_LOCAL / "STATE4_REMAINING_EVIDENCE_AUDIT.md"
    out_rem.write_text("\n".join(rem_lines), encoding="utf-8")

    # Write Output 4: STATE4_DRAFT_QUALITY_GATE_UPDATE.md
    out_gates = S4_LOCAL / "STATE4_DRAFT_QUALITY_GATE_UPDATE.md"
    out_gates.write_text("\n".join([
        "# STATE 4 — DRAFT QUALITY GATE UPDATE (OFFICIAL vs PROVISIONAL vs AI-ASSISTED)",
        "",
        f"**Generated (UTC):** `{now_iso}` | **State 4 Overall Status:** **`INCOMPLETE / NO-GO — NOT CLOSED`**",
        "",
        "| Gate | Requirement | Classification | Evidence Tier | Current Measured Result |",
        "|---|---|---|---|---|",
        "| **G4-01** | `100%` mandatory evidence persisted | `IN PROGRESS` | `OFFICIAL` | `100%` Chat/RAGChecker/HTTP; **Quiz historical execution/verification traces missing (`15/15`)** |",
        "| **G4-02** | `100%` benchmark GT human-validated | `PENDING` | `OFFICIAL` | `5` negative controls, `16` concepts, `4` retrieval pairs remain `PENDING` |",
        "| **G4-03** | `0%` embedding truncation | `PASS` | `OFFICIAL` | `0.00%` (`0/6,366` chunks E5-small ≤ 512 tok) |",
        "| **G4-04** | `Graded nDCG@5 ≥ 0.70` | `PASS` | `OFFICIAL` | `Q40 = 0.7129` (`[0.7062, 0.7129]` sensitivity); `HO20 = 0.7111` |",
        "| **G4-05** | `Complete Evidence Recall@15 ≥ 75%` | `PASS` | `OFFICIAL` | `Q40 = 77.5%`; `HO20 = 80.0%` (retr) / `75.0%` (all-KU) |",
        "| **G4-06** | `Packed Complete Evidence ≥ 70%` | `FAIL (Q40) / PASS (HO20)` | `OFFICIAL` | `Q40 = 60.0% < 70%`; `HO20 = 75.0%` (retr) / `70.0%` (all-KU) |",
        "| **G4-07** | Chat correct & complete `≥ 80%` | `FAIL` | `OFFICIAL (HO20) + AI-ASSISTED (Q40/ROB)` | `HO20 = 8/20 (40.0%)` **(OFFICIAL direct human)**; `Q40 = 14/40 (35.0%)` (`Q001-005` official + `Q006-040` AI-assisted); `ROB = 9/22 (40.9%)` (AI-assisted); Aggregate `31/82 (37.8%)` |",
        "| **G4-08** | Chat false abstention `≤ 10%` | `PASS` | `OFFICIAL` | `HO20 = 2/20 (10.0%)`; `Q40 = 2/40 (5.0%)` |",
        "| **G4-09** | Citation-label validity `= 100%` | `FAIL` | `OFFICIAL (AUTOMATED)` | `65/69 = 94.20% < 100%` (`4` invalid: `Q003`, `Q007`, `Q015`, `MT-SWITCH`) |",
        "| **G4-10** | Faithfulness `≥ 90%` (`n=12`) | `FAIL` | `OFFICIAL (AUTOMATED LLM JUDGE)` | `80.83% < 90%` (`88.18%` on `11` non-abstained) |",
        "| **G4-11** | Negative controls `= 100%` | `PENDING / BLOCKED` | `OFFICIAL` | All `5` negative controls remain `PENDING` GT validation |",
        "| **G4-12** | `≥ 6/8` S3 Quiz sets pass QA | `IN PROGRESS / AT RISK` | `AI-ASSISTED (4/8 TOPICS)` | Only `1/4` sets achieved `5/5` (`BST_R2`); `3/4` `incomplete` (`3/5`, `3/5`, `4/5`); `4/8` topics still unrun |",
        "| **G4-13** | `≥ 32/40` S3 Quiz questions pass QA | `FAIL / MATHEMATICALLY IMPOSSIBLE` | `AI-ASSISTED (15/40 SO FAR)` | Content PASS `13/15`, **Content + Grounding PASS `9/15`** (max possible with `20` remaining questions = `29/40 < 32/40`!) |",
        "| **G4-14** | Study Topics Precision `≥ 90%` | `PROVISIONAL / PENDING` | `PROVISIONAL` | `93.44%` (`[87.69%, 93.85%]`, `16` concepts `PENDING`) |",
        "| **G4-15** | Study Topics Recall `≥ 90%` | `FAIL` | `PROVISIONAL` | `71.25%` (`[61.96%, 72.62%]`, upper bound `< 90%`) |",
        "| **G4-16** | HTTP edge cases `= 100%` | `PASS` | `OFFICIAL` | `9/9 (100%)` directly confirmed (status/expected scope) |",
        "| **R4-01** | Quiz token reduction `≥ 30%` *(Research)* | `PENDING` | `OFFICIAL` | S2 Quiz arm not yet executed (`0/8`) |",
        "",
    ]), encoding="utf-8")

    # Write Output 5: STATE4_ROOT_CAUSE_BACKLOG.md
    out_backlog = S4_LOCAL / "STATE4_ROOT_CAUSE_BACKLOG.md"
    out_backlog.write_text("\n".join([
        "# STATE 4 — PRIORITIZED ROOT-CAUSE INVESTIGATION BACKLOG (FOR STATE 6)",
        "",
        f"**Generated (UTC):** `{now_iso}`",
        "",
        "| Priority | Defect Area | Quantitative Evidence | Candidate Root Cause & State 6 Action |",
        "|---|---|---|---|",
        "| **P0** | **Chat Answer Correctness & Completeness (`G4-07 FAIL`)** | `HO20 = 40.0%` (official), `Q40 = 35.0%`, `ROB = 40.9%`, S2 paired `34.29%` vs S3 `31.43%` | Packed evidence misses jointly-necessary KUs (`Q40 Packed CER = 60.0%`), `truncated_text` fallbacks (`Q018/Q034/Q037/Q039/HO4-08`), and LLM academic overgeneralization (`HO4-05/13/15/17/20`). Fix packing + output token budget + academic prompt guardrails. |",
        "| **P0** | **Quiz Yield, Semantic Grounding & Missing Solver Traces (`G4-12/13 FAIL`)** | Only `1/4` sets `5/5`, `9/15` content+grounding PASS, `15/15` solver/LLM verification traces missing (`null`) | Quote-checker rejects `2–3` slots per topic (`16,837` tok/topic); `run_live_option_b.py` did not serialize `_problem_spec` / verification trace; grounding failures in `6/15` questions (`BST Q2/Q5`, `AVL Q2/Q3`, `QS Q3`, `MS Q4`). |",
        "| **P1** | **RAGChecker Faithfulness (`G4-10 FAIL`)** | `80.83%` overall (`88.18%` non-abstained `< 90%`) | Unsupported/neutral extrapolations on `Q005`, `Q015`, `Q016`, `Q020` + `0.00` on false-abstained `HO4-14`. |",
        "| **P1** | **Citation-Label Assembly & Syntax (`G4-09 FAIL`)** | `65/69 = 94.20%` (`3` missing citation records: `Q007 [2]`, `Q015 [3]`, `MT-SWITCH [2]`; `2` `[]` syntax hits: `S3 Q003`, `S2 Q018`) | Fix backend citation-list assembly so every cited packed passage is returned; exclude code-block/array `[]` notation from malformed-citation regex. |",
        "| **P1** | **Packed Complete Evidence on Multi-KU Q40 (`G4-06 FAIL`)** | `Q40 Packed CER = 60.0%` vs `CER@15 = 77.5%` (`17.5%` drop during packing!) | Context packer drops secondary `jointly_necessary` chunks despite `2048`-token budget; audit diversity/dedup packing rules. |",
        "| **P2** | **Study Topics Recall & False-Positive Substring Matches (`G4-15 FAIL`)** | `Recall = 71.25%` (`≤ 72.62%`); `REF-EX-61 (Prim)` matched `prim_root` | Expand bilingual concept extractor vocabulary + add word-boundary/domain guards to prevent false-positive substring matches (`prim_root`). |",
        "| **P2** | **Unresolved Validation & Remaining Live Runs (`G4-02/11/R4-01`)** | `5` negative controls, `16` concepts, `4` retrieval pairs `PENDING`; `14` Quiz runs + `2` Roadmap runs remaining | Complete remaining live runs on UTC `2026-12-09` (with Owner decision on Task 5 `157,444`-token budget vs `76,205` Task 4 surplus) and resolve pending GT items. |",
        "",
    ]), encoding="utf-8")

    # Write Output 6: STATE4_LAST_PENDING_EVIDENCE.md (compact remaining-evidence package + copy to Downloads)
    last_ev_lines = [
        "# STATE 4 — COMPACT LAST PENDING EVIDENCE PACKAGE",
        "",
        f"**Generated (UTC):** `{now_iso}` | **Groq Calls:** `0` | **Pending Labels Converted to PASS:** `0`",
        "",
        "---",
        "",
        "## 1. ROB_UNANS_01 (Van Emde Boas Tree) — All 5 Meaningful Corpus Matches with Neighboring Context",
        "",
    ]
    veb_matches = [
        (i, c) for i, c, nt in norm_chunks
        if any(a in nt for a in neg_specs["ROB_UNANS_01"]["aliases"])
    ]
    last_ev_lines.append(f"- **Aliases checked:** `{neg_specs['ROB_UNANS_01']['aliases']}` | **Total matches:** `{len(veb_matches)}` | **Status:** `PENDING`")
    last_ev_lines.append("")
    for m_idx, (ci_idx, c) in enumerate(veb_matches, start=1):
        prev_c = chunks[ci_idx - 1] if ci_idx > 0 else None
        next_c = chunks[ci_idx + 1] if ci_idx + 1 < len(chunks) else None
        sec = c.get("section") or "(No section metadata)"
        last_ev_lines.extend([
            f"### VEB Match #{m_idx} — `{c['chunk_id']}` ({c['filename']} p.{c['page']}, section=`{sec}`)",
            f"- **PREV ({prev_c['filename']} p.{prev_c['page']}):** > {' '.join(prev_c['text'].split())}" if prev_c else "- **PREV:** *(None)*",
            f"- **TARGET (`{c['chunk_id']}`):** > {' '.join(c['text'].split())}",
            f"- **NEXT ({next_c['filename']} p.{next_c['page']}):** > {' '.join(next_c['text'].split())}" if next_c else "- **NEXT:** *(None)*",
            "",
        ])

    last_ev_lines.extend([
        "---",
        "",
        "## 2. Other Four Pending Negative Controls (Concept-Specific Alias Search & Corpus Coverage)",
        "",
        "| Case ID | Target Concept | Bilingual Aliases Checked | Corpus Chunk Matches (6,366 chunks / 54 docs) | Status |",
        "|---|---|---|---:|---|",
    ])
    for na in neg_audit_rows:
        if na["case_id"] == "ROB_UNANS_01":
            continue
        last_ev_lines.append(f"| `{na['case_id']}` | {na['concept']} | `{', '.join(na['aliases'])}` | `{len(na['matches'])}` | `PENDING` *(do not infer absence solely from 0 regex hits)* |")

    last_ev_lines.extend([
        "",
        "---",
        "",
        "## 3. All 16 Pending Study Topics Concepts & Deduplicated Atomic Mapping",
        "",
        "- **AI-assisted proposals (separate from frozen inventory):** `REF-EX-54 (A* Search)` → `mentioned_only`; `REF-EX-56 (Amortized Analysis)` → `supported`.",
        "",
    ])
    for rec_ci in pending_ci:
        iid = rec_ci["inventory_id"]
        inv = ci_inv.get(iid) or {}
        last_ev_lines.append(f"### `{iid}` — {rec_ci['concept_name']} (`origin={rec_ci['origin']}`, `sys={rec_ci['system_classification']}`, `hits={rec_ci['exact_chunk_hits']}`, `human=PENDING`)")
        evs = inv.get("full_evidence") or []
        if evs:
            for ev in evs[:2]:
                last_ev_lines.append(f"- `{ev.get('chunk_id')}` ({ev.get('filename')} p.{ev.get('page')}): > {' '.join(str(ev.get('full_text') or ev.get('excerpt') or '').split())[:550]}")
        else:
            last_ev_lines.append("- *(0 chunks matched in `task6_independent_concept_inventory.json`; status remains `PENDING`)*")
        last_ev_lines.append("")

    last_ev_lines.extend([
        "### Deduplicated Proposed Atomic Concept Mapping (Frozen Inventory Unchanged)",
        "",
        "| Composite Source | Atomic Concept | Already in 102 Inventory? | Proposed Action |",
        "|---|---|---|---|",
    ])
    for src_id, atom, is_dup in atomic_proposals:
        last_ev_lines.append(f"| `{src_id}` | `{atom}` | `{'YES' if is_dup else 'NO'}` | `{'Deduplicate' if is_dup else 'Add as atomic unit if approved'}` |")

    last_ev_lines.extend([
        "",
        "---",
        "",
        "## 4. Four Pending Retrieval Judgments (Exact PREV / TARGET / NEXT & Frozen 0–3 Rubric)",
        "",
        "**Frozen 0–3 Relevance Rubric:**",
        "- `3`: Directly & completely answers/supports mandatory KUs of the query.",
        "- `2`: Substantively supports key KU(s) or core mechanism required by the query.",
        "- `1`: Topically related / mentions concept or background without answering the specific query.",
        "- `0`: Off-topic, unrelated, or erroneous.",
        "- `PENDING`: Unresolved (preserved blind; never silently treated as `0`).",
        "",
    ])
    for rc in ret_context_rows:
        last_ev_lines.extend([
            f"### `{rc['query_id']}` :: `blind_order={rc['blind_order']}` :: `{rc['chunk_id']}` ({rc['filename']} p.{rc['page']})",
            f"- **Query:** {rc['query']}",
            f"- **Algorithm Heading:** {rc['heading']}",
            f"- **PREV:** > {rc['prev_excerpt']}",
            f"- **TARGET:** > {rc['target_text']}",
            f"- **NEXT:** > {rc['next_excerpt']}",
            f"- **Original Blind Judgment:** `PENDING` | **Separate Contextual Note:** {rc['contextual_adjudication']}",
            "",
        ])

    out_last_ev = S4_LOCAL / "STATE4_LAST_PENDING_EVIDENCE.md"
    out_last_ev.write_text("\n".join(last_ev_lines), encoding="utf-8")
    dl_last_ev = Path(r"C:\Users\OS\Downloads\STATE4_LAST_PENDING_EVIDENCE.md")
    dl_last_ev.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_last_ev, dl_last_ev)

    # Write Output 7: STATE4_LIVE_RESUME_BUDGET_READINESS.md (NO transfer executed — proposal only!)
    out_budget = S4_LOCAL / "STATE4_LIVE_RESUME_BUDGET_READINESS.md"
    out_budget.write_text("\n".join([
        "# STATE 4 — LIVE-RESUME BUDGET READINESS AUDIT (NO TRANSFER EXECUTED)",
        "",
        f"**Generated (UTC):** `{now_iso}` | **Ledger Preserved:** `336,351 / 650,000` tokens (`149 / 320` calls; `40,000` reserve **LOCKED**; `200,000` daily UTC cap unchanged)",
        "",
        "## 1. Current Persisted Bucket Balances",
        "",
        "| Bucket | Approved Cap | Consumed | Remaining | Remaining Live Workload |",
        "|---|---:|---:|---:|---|",
        "| `task4` (Chat + RAGChecker) | `320,000` | `243,795` | **`76,205`** | `0` eligible cases left (`5` PENDING negative controls would need `0–9,750` tok if later validated) |",
        "| `task5` (Quiz A/B + Probes) | `250,000` | `92,556` | **`157,444`** | `14` runs: `4` S3 topics + `8` S2 topics + `QZ_08` + `QZ_03_RAW_VALIDATION` |",
        "| `task6_roadmap` (Legacy Roadmap) | `40,000` | `0` | **`40,000`** | `2` scenarios: `RM_02`, `RM_03` |",
        "| `reserve` (**LOCKED**) | `40,000` | `0` | **`40,000`** | Locked (untouched) |",
        "| **Total Operational (excl. reserve)** | **`610,000`** | **`336,351`** | **`273,649`** | **`16` remaining runs (`+5` optional if neg controls validated)** |",
        "",
        "## 2. Observed-Cost Expenditure Projections (Task 5 + Task 6 + Optional Neg Controls)",
        "",
        "- **Observed S3 Quiz cost (`n=4` clean runs):** `14,705` (BST_R2), `18,374` (AVL), `18,269` (Quick Sort), `16,000` (Merge Sort) → **mean `16,837` tok/topic**, **max `18,374` tok/topic**.",
        "- **Remaining `14` Task 5 runs:**",
        "  - **Expected (`12` topics × `16,837` + `2` probes × `6,000`):** **`~214,044` tokens** (exceeds current `157,444` remaining `task5` cap by **`~56,600` tokens**).",
        "  - **Worst-case (`12` topics × `18,500` + `2` probes × `10,000`):** **`~242,000` tokens** (exceeds current `157,444` by **`~84,556` tokens**).",
        "- **Remaining `2` Task 6 Roadmap runs (`RM_02`, `RM_03`):** Expected `~32,000–36,000` tokens (fits within `40,000` cap).",
        "- **Optional `5` Negative Controls (if validated later):** Expected `~0–2,000` tokens (most abstain at `0` tok); worst-case `5 × 1,950 = 9,750` tokens.",
        "- **Total Remaining Spendable Expenditure:** Expected **`~246,044–252,044` tokens** (fits inside **`273,649`** remaining spendable operational budget without touching the `40,000` locked reserve!); Worst-case **`~288,000–291,750` tokens** (would exceed `273,649` by `~14k–18k` only if every single remaining Quiz hits worst-case 3-pass refill).",
        "",
        "## 3. Proposed Inter-Task Cap Reallocation (REQUIRES PROJECT OWNER APPROVAL — NOT EXECUTED)",
        "",
        "| Option | Proposed Cap Change (Zero Total Cap Increase) | New `task4` Remaining | New `task5` Remaining | Feasibility Verdict |",
        "|---|---|---:|---:|---|",
        "| **Option A (Recommended: Transfer `65,000`)** | `task4: 320,000 → 255,000`; `task5: 250,000 → 315,000` | **`11,205`** *(covers worst-case `5` neg controls `9,750`)* | **`222,444`** *(covers expected `~214k` Task 5)* | **BEST BALANCE** — covers expected Task 5 + worst-case negative controls |",
        "| **Option B (Max `70,000` Transfer)** | `task4: 320,000 → 250,000`; `task5: 250,000 → 320,000` | **`6,205`** *(covers expected abstaining neg controls, tight if >3 fail to abstain)* | **`227,444`** *(covers expected `~214k` + `~13k` buffer)* | **FEASIBLE** — maximizes Task 5 buffer |",
        "",
        "## 4. Reservation-Limit Audit",
        "",
        "- Current `run_live_option_b.py` Quiz reservation is **`18,000` tokens**, whereas observed max on `AVL Tree` was **`18,374` tokens** (`+374` over reservation). Recommend tightening Quiz conservative reservation to **`19,000` tokens** (and `19,000` for Roadmap) once approved before Day 4 live resume so daily-cap boundary checks never under-reserve.",
        "- **Daily UTC cap (`200,000`):** At `200,000`/UTC day, remaining `~246k–252k` tokens can complete in **`~1.5–2` UTC days** (strictly respecting Groq org limits and `320` total calls — `171` calls remaining vs `16` runs needed).",
        "",
    ]), encoding="utf-8")

    print(f"  6. {out_last_ev} ({len(last_ev_lines)} lines, copied to {dl_last_ev})")
    print(f"  7. {out_budget}")
    print("CONSOLIDATION COMPLETE & VALIDATED:")
    print(f"  1. {out_jsonl} ({len(records)} unique records; 0 duplicate composite keys)")
    print(f"  2. {out_paired}")
    print(f"  3. {out_rem}")
    print(f"  4. {out_gates}")
    print(f"  5. {out_backlog}")
    print("  Counts by (system_arm, dimension):", dict(Counter((r["system_arm"], r["evaluation_dimension"]) for r in records)))
    print("  Counts by provenance:", dict(Counter(r["review_provenance"] for r in records)))
    print(f"  Paired 35 verified: S2={len(S2_PAIRED_PASS_IDS)}/35 S3={len(S3_PAIRED_PASS_IDS)}/35 BothPASS={len(both_pass)} BothFAIL={len(both_fail)} S2F->S3P={s2_fail_s3_pass} S2P->S3F={s2_pass_s3_fail}")
    print(f"  Quiz 15 verified  : ContentPASS={q_c_pass}/15 GroundingPASS={q_g_pass}/15 BothPASS={q_both_pass}/15")
    print(f"  Ledger verified   : tokens={ledger['committed_tokens']} calls={ledger['committed_calls']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
