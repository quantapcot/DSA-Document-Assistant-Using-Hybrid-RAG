"""Task 6.2 Independent Study Topics Reference Inventory Builder (0 Groq tokens).

Expands beyond the existing 65 extracted concepts + 17 prior missed candidates by scanning
all 6,366 chunks / 54 documents for additional substantive DSA concepts, bilingual VI/EN aliases,
and explicit parent-child hierarchies.
- Provides COMPLETE chunk text (zero truncation) for every concept's representative evidence.
- Distinguishes keyword/regex absence from verified corpus absence.
- Does NOT publish definitive precision/recall before independent human validation.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "backend"))

CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
PRIOR_AUDIT_PATH = REPO / ".local-qa" / "state4" / "task6_study_topics_exact_audit.json"
OUT_DIR = REPO / ".local-qa" / "state4"

# Additional independent DSA concepts NOT in the existing 65 extracted concepts or 17 prior missed candidates
INDEPENDENT_EXTRA_CONCEPTS: list[dict[str, Any]] = [
    {
        "name": "Johnson's Algorithm",
        "parent": "Shortest Path",
        "aliases": ["Johnson", "Johnson's Algorithm", "Thuật toán Johnson", "Potential Reweighting"],
        "patterns": [r"\bjohnson\b"],
    },
    {
        "name": "DAG Relaxation",
        "parent": "Shortest Path",
        "aliases": ["DAG Relaxation", "DAG Shortest Paths"],
        "patterns": [r"\bdag relaxation\b", r"\bdag shortest path"],
    },
    {
        "name": "Bridges & Articulation Points (Cutpoints)",
        "parent": "DFS",
        "aliases": ["Bridge", "Cutpoint", "Articulation Point", "Cầu", "Khớp", "Tarjan"],
        "patterns": [r"\bcutpoint\b", r"\barticulation point\b", r"tìm cầu", r"\bfup\["],
    },
    {
        "name": "Treap",
        "parent": "Binary Search Tree",
        "aliases": ["Treap", "Cây Treap", "Cartesian Tree"],
        "patterns": [r"\btreap\b"],
    },
    {
        "name": "Suffix Tree / Suffix Array",
        "parent": "String Algorithms",
        "aliases": ["Suffix Tree", "Suffix Array", "Cây hậu tố", "Mảng hậu tố"],
        "patterns": [r"\bsuffix tree\b", r"\bsuffix array\b", r"mảng hậu tố", r"cây hậu tố"],
    },
    {
        "name": "x-fast Trie",
        "parent": "Trie",
        "aliases": ["x-fast trie", "x-fast-trie"],
        "patterns": [r"x[- ]fast[- ]trie"],
    },
    {
        "name": "Direct Access Array",
        "parent": "Array",
        "aliases": ["Direct Access Array", "Direct-Access Array"],
        "patterns": [r"\bdirect[- ]access array\b"],
    },
    {
        "name": "Universal Hashing",
        "parent": "Hash Table",
        "aliases": ["Universal Hashing", "Hàm băm toàn cục"],
        "patterns": [r"\buniversal hash"],
    },
    {
        "name": "NP / NP-Complete / NP-Hard & Reduction",
        "parent": "Complexity",
        "aliases": ["NP-complete", "NP-hard", "Polynomial Reduction", "Quy dẫn đa thức"],
        "patterns": [r"\bnp[- ]complete\b", r"\bnp[- ]hard\b"],
    },
    {
        "name": "Rod Cutting",
        "parent": "Dynamic Programming",
        "aliases": ["Rod Cutting", "Cắt thanh"],
        "patterns": [r"\brod cutting\b"],
    },
    {
        "name": "Subset Sum",
        "parent": "Dynamic Programming",
        "aliases": ["Subset Sum", "Tổng tập con"],
        "patterns": [r"\bsubset sum\b"],
    },
    {
        "name": "Pseudopolynomial Time",
        "parent": "Complexity",
        "aliases": ["Pseudopolynomial", "Giả đa thức"],
        "patterns": [r"\bpseudopolynomial\b"],
    },
    {
        "name": "Two Pointers",
        "parent": "Algorithm Design",
        "aliases": ["Two Pointers", "Hai con trỏ"],
        "patterns": [r"\btwo[- ]pointer", r"hai con trỏ"],
    },
    {
        "name": "Fast Exponentiation (Binary Exponentiation)",
        "parent": "Divide and Conquer",
        "aliases": ["Fast Exponentiation", "Lũy thừa nhanh", "Binary Exponentiation", "binpow"],
        "patterns": [r"lũy thừa nhanh", r"\bfast exponentiation\b", r"\bbinary exponentiation\b", r"\bbinpow\b"],
    },
    {
        "name": "Comparison Sorting Lower Bound (Decision Tree)",
        "parent": "Sorting",
        "aliases": ["Comparison Model", "Decision Tree Lower Bound", "Cận dưới sắp xếp so sánh"],
        "patterns": [r"\bcomparison model\b", r"\bdecision tree\b"],
    },
    {
        "name": "Subtree Augmentation",
        "parent": "AVL",
        "aliases": ["Subtree Augmentation", "Augmented Tree", "Tăng cường cây con"],
        "patterns": [r"\bsubtree augment", r"\baugmentation\b", r"\baugmented\b"],
    },
    {
        "name": "Call Stack & Stack/Heap Memory",
        "parent": "Complexity",
        "aliases": ["Stack Memory", "Heap Memory", "Call Stack", "Stack Overflow"],
        "patterns": [r"\bstack overflow\b", r"\bstack memory\b", r"\bheap memory\b"],
    },
    {
        "name": "Least Common Ancestor (LCA)",
        "parent": "Tree",
        "aliases": ["LCA", "Least Common Ancestor", "Cha chung gần nhất"],
        "patterns": [r"\bleast common ancestor\b", r"cha chung gần nhất", r"\blca\b"],
    },
    {
        "name": "Directed Acyclic Graph (DAG)",
        "parent": "Graph",
        "aliases": ["DAG", "Directed Acyclic Graph", "Đồ thị có hướng không chu trình"],
        "patterns": [r"\bdirected acyclic graph\b", r"\bdag\b"],
    },
    {
        "name": "Hash Function & Collision",
        "parent": "Hash Table",
        "aliases": ["Hash Function", "Hàm băm", "Collision", "Đụng độ"],
        "patterns": [r"\bhash function\b", r"hàm băm"],
    },
]

# Parent hierarchy map for previously missed 17 candidates (never equating parent as alias!)
PRIOR_MISSED_PARENTS: dict[str, str] = {
    "Disjoint Set / Union-Find": "Graph / Set Data Structures",
    "Shell Sort": "Sorting",
    "Bucket Sort": "Sorting",
    "Circular Linked List": "Linked List",
    "Adjacency Matrix": "Graph",
    "Adjacency List": "Graph",
    "Master Theorem": "Divide and Conquer / Complexity",
    "Memoization": "Dynamic Programming",
    "Knapsack": "Dynamic Programming",
    "Huffman Coding": "Greedy",
    "KMP / String Matching": "String Algorithms",
    "Rabin-Karp": "String Algorithms",
    "Strongly Connected Components": "Graph",
    "Eulerian Path / Circuit": "Graph",
    "Hamiltonian Path / Cycle": "Graph",
    "B+ Tree": "B Tree",
    "Kruskal": "Minimum Spanning Tree",
}


def main() -> int:
    chunks = [json.loads(l) for l in CHUNKS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    prior = json.loads(PRIOR_AUDIT_PATH.read_text(encoding="utf-8"))

    inventory: list[dict[str, Any]] = []

    # 1. Existing 65 extracted concepts with COMPLETE (non-truncated) chunk text
    # B9 fix: enrich Segment Tree (REF-EX-62) with Vietnamese alias 'cây quản lý đoạn' (1f4a77fb635316dd3faa0f34)
    # and Floyd Warshall (REF-EX-60) with eea9619dbc254af657276e4e
    extra_aliases_by_name: dict[str, tuple[list[str], list[str]]] = {
        "Segment Tree": (["Cây quản lý đoạn", "Cây phân đoạn"], ["1f4a77fb635316dd3faa0f34"]),
        "Floyd Warshall": (["Floyd-Warshall", "APSP"], ["eea9619dbc254af657276e4e"]),
    }
    for idx, c in enumerate(prior["extracted_concepts"], start=1):
        full_evs = []
        extra_al, extra_cids = extra_aliases_by_name.get(c["concept_name"], ([], []))
        combined_cids = list(c["supporting_chunk_ids"][:3])
        for ec in extra_cids:
            if ec in chunk_by_id and ec not in combined_cids:
                combined_cids.append(ec)
        for cid in combined_cids:
            ch = chunk_by_id[cid]
            full_evs.append({
                "chunk_id": cid,
                "filename": ch["filename"],
                "page": int(ch["page"]),
                "section": ch.get("section") or "",
                "full_text": ch["text"],
            })
        inventory.append({
            "inventory_id": f"REF-EX-{idx:02d}",
            "origin": "extracted_65",
            "canonical_id": c["canonical_id"],
            "concept_name": c["concept_name"],
            "parent_concept": "—",
            "bilingual_aliases": list(c.get("aliases") or []) + extra_al,
            "system_classification": c["classification_status"],
            "exact_chunk_hits": len(c["supporting_chunk_ids"]) + len(extra_cids),
            "exact_doc_hits": len({e["filename"] for e in full_evs}),
            "absence_scope_note": (
                f"Extracted from corpus; enriched with audit alias/evidence {extra_al} (B9/audit)."
                if extra_al
                else "Extracted from corpus; requires human verification of exact chunks and classification."
            ),
            "full_evidence": full_evs,
            "human_validated": False,
        })

    # 2. Prior 17 missed-concept candidates with COMPLETE chunk text & explicit absence distinction
    for idx, m in enumerate(prior["missed_candidates"], start=1):
        full_evs = []
        seen_docs: set[str] = set()
        for cid in m.get("all_hit_chunk_ids", []):
            ch = chunk_by_id[cid]
            if ch["filename"] in seen_docs and m["exact_doc_hits"] > 1:
                continue
            seen_docs.add(ch["filename"])
            full_evs.append({
                "chunk_id": cid,
                "filename": ch["filename"],
                "page": int(ch["page"]),
                "section": ch.get("section") or "",
                "full_text": ch["text"],
            })
            if len(full_evs) >= 3:
                break
        absent_note = (
            "KEYWORD/REGEX ABSENCE ONLY (0 hits for listed regexes; does NOT prove verified corpus absence in original PDF/DOCX without human check)."
            if m["exact_chunk_hits"] == 0
            else f"Found in {m['exact_chunk_hits']} chunks across {m['exact_doc_hits']} docs; parent concept is NOT an equivalent alias."
        )
        inventory.append({
            "inventory_id": f"REF-MC-{idx:02d}",
            "origin": "prior_missed_17",
            "canonical_id": f"missed_{idx:02d}",
            "concept_name": m["candidate_concept"],
            "parent_concept": PRIOR_MISSED_PARENTS.get(m["candidate_concept"], "DSA"),
            "bilingual_aliases": m["regex_patterns"],
            "system_classification": "not_extracted",
            "exact_chunk_hits": m["exact_chunk_hits"],
            "exact_doc_hits": m["exact_doc_hits"],
            "absence_scope_note": absent_note,
            "full_evidence": full_evs,
            "human_validated": False,
        })

    # 3. 20 Additional Independent Corpus-Discovered Concepts (outside 65+17!)
    for idx, spec in enumerate(INDEPENDENT_EXTRA_CONCEPTS, start=1):
        rx = re.compile("|".join(spec["patterns"]), re.I)
        hits = [c for c in chunks if rx.search(c["text"])]
        docs = sorted({c["filename"] for c in hits})
        full_evs = []
        seen_docs = set()
        # Prefer substantive non-TOC chunks first
        ranked_hits = sorted(hits, key=lambda ch: ("...." in ch["text"], -len(ch["text"])))
        for ch in ranked_hits:
            if ch["filename"] in seen_docs and len(docs) > 1:
                continue
            seen_docs.add(ch["filename"])
            full_evs.append({
                "chunk_id": ch["chunk_id"],
                "filename": ch["filename"],
                "page": int(ch["page"]),
                "section": ch.get("section") or "",
                "full_text": ch["text"],
            })
            if len(full_evs) >= 3:
                break
        absent_note = (
            "KEYWORD/REGEX ABSENCE ONLY (0 regex hits; not verified corpus absence)."
            if len(hits) == 0
            else f"Independently discovered in {len(hits)} chunks across {len(docs)} docs; not extracted as standalone concept in 65-item inventory."
        )
        inventory.append({
            "inventory_id": f"REF-IND-{idx:02d}",
            "origin": "independent_corpus_discovery",
            "canonical_id": f"independent_{idx:02d}",
            "concept_name": spec["name"],
            "parent_concept": spec["parent"],
            "bilingual_aliases": spec["aliases"],
            "system_classification": "not_extracted",
            "exact_chunk_hits": len(hits),
            "exact_doc_hits": len(docs),
            "absence_scope_note": absent_note,
            "full_evidence": full_evs,
            "human_validated": False,
        })

    out_json = OUT_DIR / "task6_independent_concept_inventory.json"
    out_csv = OUT_DIR / "STATE4_CONCEPT_INVENTORY_VALIDATION.csv"

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "provider_tokens_used": 0,
        "human_validated": False,
        "definitive_precision_recall_published": False,
        "counts": {
            "total_reference_candidates": len(inventory),
            "extracted_65": sum(1 for x in inventory if x["origin"] == "extracted_65"),
            "prior_missed_17": sum(1 for x in inventory if x["origin"] == "prior_missed_17"),
            "independent_corpus_discovery": sum(1 for x in inventory if x["origin"] == "independent_corpus_discovery"),
            "independent_with_hits": sum(1 for x in inventory if x["origin"] == "independent_corpus_discovery" and x["exact_chunk_hits"] > 0),
        },
        "inventory": inventory,
    }
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "inventory_id",
                "origin",
                "concept_name",
                "parent_concept",
                "bilingual_aliases",
                "system_classification",
                "exact_chunk_hits",
                "exact_doc_hits",
                "sample_chunk_ids",
                "human_ground_truth_label",
                "human_notes",
            ],
        )
        w.writeheader()
        for item in inventory:
            w.writerow({
                "inventory_id": item["inventory_id"],
                "origin": item["origin"],
                "concept_name": item["concept_name"],
                "parent_concept": item["parent_concept"],
                "bilingual_aliases": "; ".join(item["bilingual_aliases"]),
                "system_classification": item["system_classification"],
                "exact_chunk_hits": item["exact_chunk_hits"],
                "exact_doc_hits": item["exact_doc_hits"],
                "sample_chunk_ids": "; ".join(e["chunk_id"] for e in item["full_evidence"]),
                "human_ground_truth_label": "",
                "human_notes": "",
            })

    print("BUILT INDEPENDENT CONCEPT INVENTORY:", json.dumps(summary["counts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
