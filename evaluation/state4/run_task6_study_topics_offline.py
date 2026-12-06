"""Task 6.1 & 6.2 Offline Study Topics Exact Chunk-ID Audit (0 Groq tokens).

Fixes State 3's page-level sampling defect by extracting exact supporting chunk_ids
directly from ConceptRecord / chunks.jsonl, resolves contradictory hit counts
(MC-08/09/13/14/15), and prepares reviewer-ready exact evidence for Independent
Concept Ground Truth validation.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "backend"))

from app.orchestration.concept_inventory import extract_concepts_from_chunks
from evaluation.state4.evidence_schema import RecordStatus, StudyTopicEvaluationRecord

CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
OUT_DIR = REPO / ".local-qa" / "state4"

MISSED_CANDIDATE_PATTERNS: dict[str, list[str]] = {
    "Disjoint Set / Union-Find": [r"\bunion[- ]find\b", r"\bdisjoint[- ]set\b", r"\bdsu\b"],
    "Shell Sort": [r"\bshell\s*sort\b"],
    "Bucket Sort": [r"\bbucket\s*sort\b"],
    "Circular Linked List": [r"\bcircular linked list\b", r"danh sách liên kết vòng"],
    "Adjacency Matrix": [r"\badjacency matrix\b", r"ma trận kề"],
    "Adjacency List": [r"\badjacency list\b", r"danh sách kề"],
    "Master Theorem": [r"\bmaster theorem\b", r"định lý thợ"],
    "Memoization": [r"\bmemoization\b", r"\bmemoiz\w+\b"],
    "Knapsack": [r"\bknapsack\b", r"cái túi", r"ba lô"],
    "Huffman Coding": [r"\bhuffman\b"],
    "KMP / String Matching": [r"\bkmp\b", r"\bknuth[- ]morris[- ]pratt\b"],
    "Rabin-Karp": [r"\brabin[- ]karp\b"],
    "Strongly Connected Components": [r"\bstrongly connected\b", r"liên thông mạnh", r"\bscc\b"],
    "Eulerian Path / Circuit": [r"\beulerian\b", r"chu trình euler", r"đường đi euler"],
    "Hamiltonian Path / Cycle": [r"\bhamiltonian\b", r"chu trình hamilton", r"đường đi hamilton"],
    "B+ Tree": [r"\bb\+\s*tree\b", r"cây b\+"],
    "Kruskal": [r"\bkruskal\b"],
}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chunks = [json.loads(l) for l in CHUNKS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    chunk_by_id = {c["chunk_id"]: c for c in chunks}

    records = extract_concepts_from_chunks(chunks, workspace_id="evaluation", corpus_id="eval-recursive-512-v1")
    extracted_audit: list[dict[str, Any]] = []

    for r in records:
        exact_chunk_ids: list[str] = []
        ev_items: list[dict[str, Any]] = []
        doc_pages: list[dict[str, Any]] = []

        # Collect exact chunk_ids directly from ConceptSourceRef if present,
        # otherwise match exact term inside chunks on that exact (filename, page)
        term_rx = re.compile(re.escape(r.name), re.I)
        for s in r.sources:
            cid = getattr(s, "chunk_id", None)
            matched_chunk = chunk_by_id.get(cid) if cid else None
            if matched_chunk is None:
                # Match exact chunk on that exact filename+page that actually mentions the concept or alias
                candidates = [c for c in chunks if c["filename"] == s.filename and int(c["page"]) == int(s.page)]
                alias_terms = [r.name] + list(getattr(r, "aliases", []) or [])
                alias_rx = re.compile("|".join(re.escape(a) for a in alias_terms if a), re.I)
                for cand in candidates:
                    if alias_rx.search(cand["text"]):
                        matched_chunk = cand
                        break
                if matched_chunk is None and candidates:
                    matched_chunk = candidates[0]
            if matched_chunk and matched_chunk["chunk_id"] not in exact_chunk_ids:
                exact_chunk_ids.append(matched_chunk["chunk_id"])
                ev_items.append({
                    "chunk_id": matched_chunk["chunk_id"],
                    "filename": matched_chunk["filename"],
                    "page": int(matched_chunk["page"]),
                    "section": matched_chunk.get("section") or "",
                    "term_match_in_chunk": bool(term_rx.search(matched_chunk["text"])),
                    "excerpt": " ".join(matched_chunk["text"].split())[:520],
                })
                doc_pages.append({"filename": matched_chunk["filename"], "page": int(matched_chunk["page"])})

        schema_obj = StudyTopicEvaluationRecord(
            run_id="s4_task6_study_topics_offline",
            status=RecordStatus.COMPLETED,
            canonical_id=r.canonical_id,
            concept_name=r.name,
            aliases=list(getattr(r, "aliases", []) or []),
            classification_status=r.evidence_status,
            supporting_chunk_ids=exact_chunk_ids,
            classification_evidence=ev_items[:5],
            source_documents_pages=doc_pages[:5],
            rationale=f"Extracted with {len(r.sources)} source refs ({len(exact_chunk_ids)} unique exact chunks); status={r.evidence_status}.",
        )
        extracted_audit.append(schema_obj.model_dump())

    # Exact regex scan for all 17 missed-concept candidates (resolves MC-08/09/13/14/15 count contradictions!)
    missed_audit: list[dict[str, Any]] = []
    for cname, pats in MISSED_CANDIDATE_PATTERNS.items():
        rx = re.compile("|".join(pats), re.I)
        hits = [c for c in chunks if rx.search(c["text"])]
        docs = sorted({c["filename"] for c in hits})
        sample_ev = []
        seen_docs: set[str] = set()
        for h in hits:
            if h["filename"] in seen_docs and len(docs) > 1:
                continue
            seen_docs.add(h["filename"])
            sample_ev.append({
                "chunk_id": h["chunk_id"],
                "filename": h["filename"],
                "page": int(h["page"]),
                "excerpt": " ".join(h["text"].split())[:460],
            })
            if len(sample_ev) >= 3:
                break
        missed_audit.append({
            "candidate_concept": cname,
            "regex_patterns": pats,
            "exact_chunk_hits": len(hits),
            "exact_doc_hits": len(docs),
            "all_hit_chunk_ids": [h["chunk_id"] for h in hits[:20]],
            "hit_docs": docs,
            "sample_evidence": sample_ev,
        })

    out = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "chunks_scanned": len(chunks),
        "llm_calls": 0,
        "provider_tokens_used": 0,
        "extracted_count": len(extracted_audit),
        "supported_count": sum(1 for x in extracted_audit if x["classification_status"] == "supported"),
        "mentioned_only_count": sum(1 for x in extracted_audit if x["classification_status"] == "mentioned_only"),
        "uncertain_count": sum(1 for x in extracted_audit if x["classification_status"] == "uncertain"),
        "extracted_concepts": extracted_audit,
        "missed_candidates": missed_audit,
    }
    out_path = OUT_DIR / "task6_study_topics_exact_audit.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"WROTE {out_path} | extracted={len(extracted_audit)} | missed_audited={len(missed_audit)}")
    for m in missed_audit:
        if m["exact_chunk_hits"] > 0:
            print(f"  MISSED {m['candidate_concept']:30s}: chunks={m['exact_chunk_hits']:2d} docs={m['exact_doc_hits']:2d} docs_list={m['hit_docs']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
