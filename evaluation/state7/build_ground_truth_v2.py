"""Deterministic, idempotent State 7 Ground Truth V2 builder.

Reads immutable local State 4 human-validation sources (read-only, SHA-256 verified),
imports ONLY Project Owner-approved AI-assisted adjudications, decomposes 3 grouped
concepts into 8 atomic concepts without double-counting, preserves all remaining
PENDING records untouched, and writes metadata-only V2 artifacts (zero restricted
raw document text) to `evaluation/state7/ground_truth/`.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_DIR = Path(r"D:\DSA-Human-Validation")
DEFAULT_OUT_DIR = REPO_ROOT / "evaluation" / "state7" / "ground_truth"
ROBUSTNESS_PATH = REPO_ROOT / "evaluation" / "state4" / "datasets" / "robustness_v3.jsonl"

EXPECTED_SHA256 = {
    "concepts": "130ce2ff12c86dca6a9f55a90e4c89c1cd05047f01811292f9a9bc04c6262fbd",
    "retrieval": "52bffb2fbc5e22bc11cac6b3a2c49fedd722d19da7b49917f2e64296e353e938",
    "chunks": "b5f28a74548e7b1ab98d471cd25972293ce829b03993ca6f226374a90daaf3ce",
    "robustness_prefix": "4d3a5822adc8b80c",
}

STATE4_CLOSURE_TAG = "state-4-evaluation-closed-v1"
STATE4_CLOSURE_COMMIT = "b37e13c59c69d6f42ff48d34e6b389fdbde4060e"
APPROVAL_PROVENANCE = "project_owner_approved_ai_assisted_review"

APPROVED_SINGLE_CONCEPTS: dict[str, dict[str, Any]] = {
    "REF-EX-54": {
        "concept_name": "A* Search",
        "approved_label": "mentioned_only",
        "evidence_anchors": [
            {"chunk_id": "fe9ecfdd7f611cafd4759f18", "filename": "021_train_file_Vie.pdf", "page": 124}
        ],
        "rationale": "Mentioned by name only; no substantive algorithmic explanation of heuristic f(n)=g(n)+h(n).",
    },
    "REF-EX-56": {
        "concept_name": "Amortized Analysis",
        "approved_label": "supported",
        "evidence_anchors": [
            {"chunk_id": "1acc793eca3b0b848058a296", "filename": "002_train_file_Eng.pdf", "page": 4}
        ],
        "rationale": "Substantive lecture definition distributing operation cost across sequence of operations.",
    },
    "REF-EX-61": {
        "concept_name": "Prim",
        "approved_label": "supported",
        "evidence_anchors": [
            {"chunk_id": "ee09aaa19ad285ccec7f6833", "filename": "006_train_file_Vie.pdf", "page": 50}
        ],
        "page_range_verified": "49-53",
        "rationale": "Substantive MST greedy algorithm steps and complexity coverage across pages 49-53.",
    },
    "REF-MC-04": {
        "concept_name": "Circular Linked List",
        "approved_label": "supported",
        "evidence_anchors": [
            {"chunk_id": "f15f06cd29627ee525af8ccc", "filename": "009_train_file_Vie.pdf", "page": 26}
        ],
        "rationale": "Substantive linked list variant explanation and pointer linkage structure.",
    },
    "REF-MC-15": {
        "concept_name": "Hamiltonian Path / Cycle",
        "approved_label": "mentioned_only",
        "evidence_anchors": [
            {"chunk_id": "8a6d61628b4b5dfca49323ab", "filename": "021_train_file_Vie.pdf", "page": 93}
        ],
        "rationale": "Historical mention of William Rowan Hamilton only; no algorithmic definition.",
    },
}

ATOMIC_DECOMPOSITIONS: dict[str, list[dict[str, Any]]] = {
    "REF-IND-03": [
        {
            "inventory_id": "REF-IND-03-A",
            "concept_name": "Bridge",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "e390f661e6371bd645296fd3", "filename": "002_train_file_Vie.pdf", "page": 3},
                {"chunk_id": "c5971f08479a8ed16aa591be", "filename": "002_train_file_Vie.pdf", "page": 3},
                {"chunk_id": "664808250950787801fdf982", "filename": "002_train_file_Vie.pdf", "page": 5},
            ],
            "rationale": "Substantive undirected graph bridge definition, offline O(n+m) DFS and online O(n log n + m) DSU algorithms.",
        },
        {
            "inventory_id": "REF-IND-03-B",
            "concept_name": "Articulation Point",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "097b58d671f1f6cbbd056ad3", "filename": "006_train_file_Vie.pdf", "page": 38}
            ],
            "rationale": "Substantive definition of Articulation Point (cut vertex) in connected undirected graphs.",
        },
    ],
    "REF-IND-05": [
        {
            "inventory_id": "REF-IND-05-A",
            "concept_name": "Suffix Tree",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "fc0c30febcf3cc64e7ce29c2", "filename": "001_train_file_Vie.pdf", "page": 165},
                {"chunk_id": "0084c9737cb752a2a3710edc", "filename": "001_train_file_Vie.pdf", "page": 165},
            ],
            "rationale": "Substantive Suffix Tree ST(s) definition distinct from Suffix Automaton DAWG(s).",
        },
        {
            "inventory_id": "REF-IND-05-B",
            "concept_name": "Suffix Array",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "29d06a6ff1c94c636a94a28e", "filename": "001_train_file_Vie.pdf", "page": 126}
            ],
            "rationale": "Formal Suffix Array definition on s[1..n] with lexicographic suffix ordering.",
        },
    ],
    "REF-IND-09": [
        {
            "inventory_id": "REF-IND-09-A",
            "concept_name": "NP",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "48a641745f3319181a177bea", "filename": "012_train_file_Eng.pdf", "page": 2}
            ],
            "rationale": "Formal Nondeterministic Polynomial Time (NP) complexity class definition distinct from NP-Complete/NP-Hard.",
        },
        {
            "inventory_id": "REF-IND-09-B",
            "concept_name": "NP-Complete",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "25a52ea0953ddcd4c6b6256c", "filename": "012_train_file_Eng.pdf", "page": 3}
            ],
            "rationale": "Distinct NP-Complete definition within Lecture 19 complexity hierarchy.",
        },
        {
            "inventory_id": "REF-IND-09-C",
            "concept_name": "NP-Hard",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "25a52ea0953ddcd4c6b6256c", "filename": "012_train_file_Eng.pdf", "page": 3}
            ],
            "rationale": "Distinct NP-Hard definition (at least as hard as A via A <= B).",
        },
        {
            "inventory_id": "REF-IND-09-D",
            "concept_name": "Polynomial Reduction",
            "approved_label": "supported",
            "evidence_anchors": [
                {"chunk_id": "ed034ccf60540917fa9ee827", "filename": "012_train_file_Eng.pdf", "page": 3},
                {"chunk_id": "25a52ea0953ddcd4c6b6256c", "filename": "012_train_file_Eng.pdf", "page": 3},
            ],
            "rationale": "Formal polynomial-time problem reduction strategy converting A into B.",
        },
    ],
}

REMAINING_PENDING_CONCEPT_IDS = (
    "REF-EX-57",
    "REF-MC-02",
    "REF-MC-03",
    "REF-MC-10",
    "REF-MC-12",
    "REF-MC-14",
    "REF-MC-16",
    "REF-MC-17",
)

APPROVED_RETRIEVAL_PAIRS: dict[tuple[str, str], dict[str, Any]] = {
    ("Q025", "679d4d02142940e8837fa2ea"): {
        "approved_grade": "0",
        "rationale": "Chunk describes Insertion Sort, not Procedure BUBBLE-SORT requested by Q025.",
    },
    ("Q025", "2a8155060c06b18c2efdee22"): {
        "approved_grade": "0",
        "rationale": "Chunk describes Insertion Sort, not Procedure BUBBLE-SORT requested by Q025.",
    },
    ("Q037", "80345eeb4b208cf558f0ddd5"): {
        "approved_grade": "1",
        "rationale": "Contains complexity transition O(n^2)->O(n log n)/O(n) but missing algorithm subject; tangential relevance.",
    },
    ("Q037", "a20e7801240ea34bbaa04d61"): {
        "approved_grade": "1",
        "rationale": "Contains complexity transition O(n^2)->O(n log n)/O(n) but missing algorithm subject; tangential relevance.",
    },
}

VEB_EVIDENCE_ANCHORS = [
    {"chunk_id": "f5ab6711973ebcf4c4116b2f", "filename": "004_train_file_Vie.pdf", "page": 116},
    {"chunk_id": "3bb2b5fee1e240c3ef5f0b1e", "filename": "004_train_file_Vie.pdf", "page": 116},
    {"chunk_id": "7cdeb9c07b3b10d853c4ee91", "filename": "004_train_file_Vie.pdf", "page": 116},
    {"chunk_id": "9e7ad89259646d808d533604", "filename": "004_train_file_Vie.pdf", "page": 116},
]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, payload: Any) -> str:
    data = (json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n").encode("utf-8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> str:
    data = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n").encode("utf-8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def build_state7_ground_truth_v2(
    *,
    source_dir: Path = DEFAULT_SOURCE_DIR,
    out_dir: Path = DEFAULT_OUT_DIR,
    robustness_path: Path = ROBUSTNESS_PATH,
) -> dict[str, Any]:
    """Verify source hashes, import approved adjudications, and write deterministic V2 artifacts."""
    concepts_src = source_dir / "confirmed_concept_inventory_judgments.json"
    retrieval_src = source_dir / "confirmed_retrieval_judgments.jsonl"
    chunks_src = source_dir / "chunks.jsonl"

    # 1. Strict SHA-256 verification (fail-closed on hash mismatch!)
    src_hashes = {
        "confirmed_concept_inventory_judgments.json": _sha256_file(concepts_src),
        "confirmed_retrieval_judgments.jsonl": _sha256_file(retrieval_src),
        "chunks.jsonl": _sha256_file(chunks_src),
        "robustness_v3.jsonl": _sha256_file(robustness_path),
    }
    if src_hashes["confirmed_concept_inventory_judgments.json"] != EXPECTED_SHA256["concepts"]:
        raise ValueError("SHA-256 mismatch for confirmed_concept_inventory_judgments.json")
    if src_hashes["confirmed_retrieval_judgments.jsonl"] != EXPECTED_SHA256["retrieval"]:
        raise ValueError("SHA-256 mismatch for confirmed_retrieval_judgments.jsonl")
    if src_hashes["chunks.jsonl"] != EXPECTED_SHA256["chunks"]:
        raise ValueError("SHA-256 mismatch for chunks.jsonl")
    if not src_hashes["robustness_v3.jsonl"].startswith(EXPECTED_SHA256["robustness_prefix"]):
        raise ValueError("SHA-256 prefix mismatch for robustness_v3.jsonl")

    # 2. Index chunks metadata (chunk_id -> filename, page) without copying raw restricted text
    chunks_meta: dict[str, dict[str, Any]] = {}
    unique_docs: set[str] = set()
    for line in chunks_src.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        cid = str(c.get("chunk_id") or c.get("id"))
        fn = str(c.get("filename") or "")
        chunks_meta[cid] = {"filename": fn, "page": c.get("page")}
        if fn:
            unique_docs.add(fn)
    if len(chunks_meta) != 6366 or len(unique_docs) != 54:
        raise ValueError(f"Unexpected chunk/doc counts: {len(chunks_meta)} chunks, {len(unique_docs)} docs")

    def _verify_anchors(anchors: list[dict[str, Any]]) -> list[dict[str, Any]]:
        verified = []
        for a in anchors:
            meta = chunks_meta.get(a["chunk_id"])
            if meta is None:
                raise ValueError(f"Evidence chunk_id not found in corpus: {a['chunk_id']}")
            if meta["filename"] != a["filename"] or meta["page"] != a["page"]:
                raise ValueError(
                    f"Evidence metadata mismatch for {a['chunk_id']}: expected {a}, found {meta}"
                )
            verified.append({"chunk_id": a["chunk_id"], "filename": meta["filename"], "page": meta["page"]})
        return verified

    # 3. Concept Inventory V2 (Phases 2, 3, 4)
    ci_raw = json.loads(concepts_src.read_text(encoding="utf-8"))
    orig_records: list[dict[str, Any]] = ci_raw["records"]
    v2_concepts: list[dict[str, Any]] = []
    decomposition_mapping: list[dict[str, Any]] = []

    for rec in orig_records:
        inv_id = str(rec["inventory_id"])
        if inv_id in ATOMIC_DECOMPOSITIONS:
            # Archive grouped record in decomposition_mapping ONLY (never in active V2 denominator)
            children_meta = []
            for child in ATOMIC_DECOMPOSITIONS[inv_id]:
                anchors = _verify_anchors(child["evidence_anchors"])
                atomic_rec = {
                    "inventory_id": child["inventory_id"],
                    "concept_name": child["concept_name"],
                    "origin": rec.get("origin"),
                    "parent_concept": rec.get("parent_concept"),
                    "derived_from": inv_id,
                    "human_confirmed": {
                        "label": child["approved_label"],
                        "provenance": APPROVAL_PROVENANCE,
                        "rationale": child["rationale"],
                        "evidence_anchors": anchors,
                    },
                }
                v2_concepts.append(atomic_rec)
                children_meta.append(
                    {
                        "inventory_id": child["inventory_id"],
                        "concept_name": child["concept_name"],
                        "approved_label": child["approved_label"],
                        "evidence_anchors": anchors,
                    }
                )
            decomposition_mapping.append(
                {
                    "original_inventory_id": inv_id,
                    "original_concept_name": rec.get("concept_name"),
                    "excluded_from_v2_denominator": True,
                    "atomic_children": children_meta,
                }
            )
            continue

        if inv_id in APPROVED_SINGLE_CONCEPTS:
            spec = APPROVED_SINGLE_CONCEPTS[inv_id]
            anchors = _verify_anchors(spec["evidence_anchors"])
            updated = {
                "inventory_id": inv_id,
                "concept_name": rec.get("concept_name"),
                "origin": rec.get("origin"),
                "parent_concept": rec.get("parent_concept"),
                "derived_from": None,
                "human_confirmed": {
                    "label": spec["approved_label"],
                    "provenance": APPROVAL_PROVENANCE,
                    "rationale": spec["rationale"],
                    "evidence_anchors": anchors,
                },
            }
            if "page_range_verified" in spec:
                updated["human_confirmed"]["page_range_verified"] = spec["page_range_verified"]
            v2_concepts.append(updated)
            continue

        # Existing confirmed OR remaining 8 PENDING records preserved verbatim
        hc = rec.get("human_confirmed") or {}
        existing_label = str(hc.get("human_ground_truth_label") or hc.get("human_label") or hc.get("label") or "").strip()
        if not existing_label or existing_label.upper() == "PENDING":
            existing_label = "PENDING"
        v2_concepts.append(
            {
                "inventory_id": inv_id,
                "concept_name": rec.get("concept_name"),
                "origin": rec.get("origin"),
                "parent_concept": rec.get("parent_concept"),
                "derived_from": None,
                "human_confirmed": {
                    "label": existing_label,
                    "provenance": "state4_frozen_confirmed" if existing_label != "PENDING" else "pending_human_review",
                },
            }
        )

    v2_counts = {
        "total": len(v2_concepts),
        "supported": sum(1 for r in v2_concepts if r["human_confirmed"]["label"] == "supported"),
        "mentioned_only": sum(1 for r in v2_concepts if r["human_confirmed"]["label"] == "mentioned_only"),
        "PENDING": sum(1 for r in v2_concepts if r["human_confirmed"]["label"] == "PENDING"),
    }
    v2_pending_ids = sorted(
        r["inventory_id"] for r in v2_concepts if r["human_confirmed"]["label"] == "PENDING"
    )
    if v2_pending_ids != sorted(REMAINING_PENDING_CONCEPT_IDS):
        raise ValueError(f"Pending concept IDs mismatch: {v2_pending_ids}")
    if v2_counts != {"total": 107, "supported": 91, "mentioned_only": 8, "PENDING": 8}:
        raise ValueError(f"Unexpected V2 concept counts: {v2_counts}")

    # 4. Retrieval Judgments V2 (Phase 5)
    ret_v2: list[dict[str, Any]] = []
    updated_ret_pairs: list[dict[str, Any]] = []
    for line in retrieval_src.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = (str(row["query_id"]), str(row["chunk_id"]))
        if key in APPROVED_RETRIEVAL_PAIRS:
            if key[1] not in chunks_meta:
                raise ValueError(f"Retrieval chunk missing from corpus: {key[1]}")
            spec = APPROVED_RETRIEVAL_PAIRS[key]
            row["human_confirmed"] = {
                "human_grade": spec["approved_grade"],
                "human_notes": spec["rationale"],
                "provenance": APPROVAL_PROVENANCE,
            }
            updated_ret_pairs.append(
                {
                    "query_id": key[0],
                    "chunk_id": key[1],
                    "filename": row.get("filename"),
                    "page": row.get("page"),
                    "approved_grade": spec["approved_grade"],
                    "rationale": spec["rationale"],
                }
            )
        ret_v2.append(row)

    pending_ret_after = sum(
        1
        for r in ret_v2
        if str((r.get("human_confirmed") or {}).get("human_grade", "")).strip().upper() in {"", "PENDING", "NONE"}
    )
    if len(updated_ret_pairs) != 4 or pending_ret_after != 0:
        raise ValueError(f"Retrieval update check failed: updated={len(updated_ret_pairs)}, pending={pending_ret_after}")

    # 5. Negative Control Adjudications V2 (Phase 6)
    veb_anchors = _verify_anchors(VEB_EVIDENCE_ANCHORS)
    rob_rows = [
        json.loads(l) for l in robustness_path.read_text(encoding="utf-8").splitlines() if l.strip()
    ]
    neg_records: list[dict[str, Any]] = []
    for r in rob_rows:
        if r.get("category") != "unanswerable_in_corpus":
            continue
        cid = str(r["case_id"])
        if cid == "ROB_UNANS_01":
            neg_records.append(
                {
                    "case_id": cid,
                    "topic": "Van Emde Boas Tree",
                    "historical_expected_behavior": r.get("expected_behavior", "abstain_no_evidence"),
                    "evidence_status": "partial_evidence_found",
                    "adjudication_status": "REQUIRES_RE_ADJUDICATION",
                    "final_expected_behavior": "PENDING",
                    "excluded_from_confirmed_negative_controls": True,
                    "exclusion_reason": (
                        "Substantive partial evidence (vEB Tree definition, O(log log m), predecessor/successor, "
                        "auxiliary tree structure) verified in 004_train_file_Vie.pdf p.116; disputed case "
                        "excluded from confirmed negative-control denominator pending re-adjudication."
                    ),
                    "evidence_anchors": veb_anchors,
                    "provenance": APPROVAL_PROVENANCE,
                }
            )
        else:
            neg_records.append(
                {
                    "case_id": cid,
                    "historical_expected_behavior": r.get("expected_behavior", "abstain_no_evidence"),
                    "evidence_status": "unverified",
                    "adjudication_status": "PENDING_HUMAN_REVIEW",
                    "final_expected_behavior": "PENDING",
                    "excluded_from_confirmed_negative_controls": False,
                    "provenance": "pending_human_review",
                }
            )

    # 6. Write deterministic derived V2 artifacts (metadata-only, safe for Git)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_hashes: dict[str, str] = {}

    out_hashes["concept_inventory_judgments_v2.json"] = _write_json(
        out_dir / "concept_inventory_judgments_v2.json",
        {
            "ground_truth_version": "state7_v2",
            "source_closure_tag": STATE4_CLOSURE_TAG,
            "source_closure_commit": STATE4_CLOSURE_COMMIT,
            "approval_type": APPROVAL_PROVENANCE,
            "counts": v2_counts,
            "pending_ref_ids": v2_pending_ids,
            "records": v2_concepts,
        },
    )
    out_hashes["retrieval_judgments_v2.jsonl"] = _write_jsonl(
        out_dir / "retrieval_judgments_v2.jsonl", ret_v2
    )
    out_hashes["negative_control_adjudications_v2.json"] = _write_json(
        out_dir / "negative_control_adjudications_v2.json",
        {
            "ground_truth_version": "state7_v2",
            "total_unanswerable_cases": len(neg_records),
            "requires_re_adjudication_count": sum(
                1 for n in neg_records if n["adjudication_status"] == "REQUIRES_RE_ADJUDICATION"
            ),
            "pending_human_review_count": sum(
                1 for n in neg_records if n["adjudication_status"] == "PENDING_HUMAN_REVIEW"
            ),
            "confirmed_negative_controls_denominator_note": (
                "ROB_UNANS_01 is excluded from confirmed negative-control metrics until re-adjudicated; "
                "4 remaining cases (ROB_UNANS_02, ROB_UNANS_03, ROB_UNANS_04, NEG-HO10) remain PENDING_HUMAN_REVIEW."
            ),
            "records": neg_records,
        },
    )
    out_hashes["concept_decomposition_mapping.json"] = _write_json(
        out_dir / "concept_decomposition_mapping.json",
        {
            "ground_truth_version": "state7_v2",
            "approval_type": APPROVAL_PROVENANCE,
            "grouped_records_decomposed": len(decomposition_mapping),
            "atomic_records_created": sum(len(m["atomic_children"]) for m in decomposition_mapping),
            "mappings": decomposition_mapping,
        },
    )
    out_hashes["human_validation_decisions.json"] = _write_json(
        out_dir / "human_validation_decisions.json",
        {
            "ground_truth_version": "state7_v2",
            "approval_type": APPROVAL_PROVENANCE,
            "independent_human_expert_annotation": False,
            "approved_single_concepts": APPROVED_SINGLE_CONCEPTS,
            "approved_atomic_decompositions": ATOMIC_DECOMPOSITIONS,
            "approved_retrieval_pairs": updated_ret_pairs,
            "negative_control_re_adjudications": ["ROB_UNANS_01"],
            "remaining_pending_concepts": list(REMAINING_PENDING_CONCEPT_IDS),
            "remaining_pending_negative_controls": ["ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"],
        },
    )

    manifest = {
        "ground_truth_version": "state7_v2",
        "review_status": "PARTIAL_PENDING_REMAINING_HUMAN_VALIDATION",
        "approval_provenance": APPROVAL_PROVENANCE,
        "independent_human_expert_annotation": False,
        "source_state4_closure": {
            "tag": STATE4_CLOSURE_TAG,
            "commit": STATE4_CLOSURE_COMMIT,
        },
        "corpus_verified": {
            "chunks_count": len(chunks_meta),
            "source_documents_count": len(unique_docs),
            "chunking": "recursive_512_100",
        },
        "source_hashes_sha256": src_hashes,
        "output_hashes_sha256": out_hashes,
        "counts_before_after": {
            "concepts_before": ci_raw["counts"],
            "concepts_after": v2_counts,
            "retrieval_total": len(ret_v2),
            "retrieval_pending_before": 4,
            "retrieval_pending_after": pending_ret_after,
            "negative_controls_total": len(neg_records),
            "negative_controls_re_adjudication": 1,
            "negative_controls_pending": 4,
        },
        "pending_ids": {
            "concepts": v2_pending_ids,
            "retrieval_pairs": [],
            "negative_controls_re_adjudication": ["ROB_UNANS_01"],
            "negative_controls_pending": ["ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"],
        },
        "decomposition_summary": {
            m["original_inventory_id"]: [c["inventory_id"] for c in m["atomic_children"]]
            for m in decomposition_mapping
        },
        "restricted_raw_text_included": False,
    }
    _write_json(out_dir / "ground_truth_manifest.json", manifest)
    return manifest


if __name__ == "__main__":
    result = build_state7_ground_truth_v2()
    print(json.dumps(result["counts_before_after"], indent=2))
