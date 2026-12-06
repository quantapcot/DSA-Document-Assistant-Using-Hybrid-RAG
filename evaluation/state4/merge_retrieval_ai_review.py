"""Merge the 87 preserved pilot rows + 10 blinded semantic shards into STATE4_RETRIEVAL_AI_REVIEW.csv
and verify 100% 1-to-1 integrity (2,219 rows, 0 missing, 0 duplicates, blank human columns).
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

S4_LOCAL = Path(r"D:\DSA-State2-Review\.local-qa\state4")
PILOT_CSV = Path(r"c:\Users\OS\Downloads\STATE4_RETRIEVAL_AI_REVIEW_PILOT.csv")
SHARDS_DIR = S4_LOCAL / "blind_shards"
OUT_CSV = S4_LOCAL / "STATE4_RETRIEVAL_AI_REVIEW.csv"


def main() -> int:
    base_rows = list(csv.DictReader(PILOT_CSV.open(encoding="utf-8-sig")))
    assert len(base_rows) == 2219, f"Expected 2219 base rows, got {len(base_rows)}"

    graded_map: dict[tuple[str, int], dict[str, str]] = {}
    for idx in range(1, 11):
        gp = SHARDS_DIR / f"graded_{idx:02d}.jsonl"
        assert gp.exists(), f"Missing shard output: {gp}"
        for ln_no, line in enumerate(gp.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            obj = json.loads(line)
            key = (str(obj["query_id"]), int(obj["blind_order"]))
            grade = str(obj["ai_proposed_grade"]).strip()
            assert grade in {"0", "1", "2", "3", "PENDING"}, f"Invalid grade in {gp.name}:{ln_no}: {grade}"
            graded_map[key] = {
                "chunk_id": str(obj.get("chunk_id") or "").strip(),
                "ai_proposed_grade": grade,
                "ai_review_notes": str(obj.get("ai_review_notes") or "").strip(),
            }

    merged: list[dict[str, str]] = []
    grade_counts = Counter()
    status_counts = Counter()
    seen_qc: set[tuple[str, str]] = set()
    missing_keys: list[tuple[str, int, str]] = []

    for r in base_rows:
        qid = r["query_id"]
        bo = int(r["blind_order"])
        cid = r["chunk_id"]
        assert (qid, cid) not in seen_qc, f"Duplicate (query_id, chunk_id): {(qid, cid)}"
        seen_qc.add((qid, cid))

        if r.get("ai_review_status") == "PILOT_REVIEWED":
            grade = str(r["ai_proposed_grade"]).strip()
            notes = str(r["ai_review_notes"]).strip()
            st = "PILOT_REVIEWED"
        else:
            m = graded_map.get((qid, bo))
            if m is None:
                missing_keys.append((qid, bo, cid))
                grade, notes, st = "PENDING", "Thiếu bản chấm shard; đánh dấu PENDING.", "MISSING_SHARD"
            else:
                if m["chunk_id"]:
                    assert m["chunk_id"] == cid, f"chunk_id mismatch for {(qid, bo)}: {m['chunk_id']} != {cid}"
                grade = m["ai_proposed_grade"]
                notes = m["ai_review_notes"]
                st = "AI_PROPOSED_BLINDED"

        grade_counts[grade] += 1
        status_counts[st] += 1
        merged.append({
            "query_id": qid,
            "split": r["split"],
            "blind_order": str(bo),
            "chunk_id": cid,
            "filename": r["filename"],
            "page": r["page"],
            "ai_proposed_grade": grade,
            "ai_review_notes": notes,
            "ai_review_status": st,
            "human_grade_0_1_2_3_or_PENDING": "",
            "human_notes": "",
        })

    assert not missing_keys, f"Missing {len(missing_keys)} rows: {missing_keys[:5]}"
    assert len(merged) == 2219

    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(merged[0].keys()))
        w.writeheader()
        w.writerows(merged)

    print(f"MERGED OK: {OUT_CSV} ({len(merged)} rows)")
    print("  status_counts:", dict(status_counts))
    print("  grade_counts :", dict(grade_counts))

    # Print summaries for GT and Concept Inventory CSVs too
    for fn, col in [
        ("STATE4_GROUND_TRUTH_AI_REVIEW.csv", "ai_proposed_verdict"),
        ("STATE4_CONCEPT_INVENTORY_AI_REVIEW.csv", "ai_proposed_label"),
    ]:
        rs = list(csv.DictReader((S4_LOCAL / fn).open(encoding="utf-8-sig")))
        print(f"  {fn} ({len(rs)} rows):", dict(Counter(x[col] for x in rs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
