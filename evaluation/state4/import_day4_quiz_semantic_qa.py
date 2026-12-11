"""Offline import and reconciliation of the 33 Day 4 Quiz semantic QA proposals.

Strict guarantees:
- Zero Groq calls, zero live reruns, zero ledger mutations.
- Verifies exact source package size (128686 bytes) and SHA-256 before importing.
- Resolves all 33 numbered headings (01..33) to unique composite identities.
- Evaluates semantic correctness and semantic grounding independently.
- Appends exactly 33 new unique quiz records to STATE4_CONSOLIDATED_QA.jsonl
  (166 -> 199 units: 34 human_direct_confirmed, 148 ai_assisted_authorized, 17 pending).
- Never relabels AI-assisted proposals as independent human judgments.
- Preserves historical NOT_PERSISTED trace fields and 4 original blind retrieval PENDING rows.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_DIR = REPO / ".local-qa" / "state4"
PKG_PATH = S4_DIR / "STATE4_DAY4_QUIZ_SEMANTIC_QA_PACKAGE.md"
CONSOLIDATED_PATH = S4_DIR / "STATE4_CONSOLIDATED_QA.jsonl"
CTX_RETR_PATH = S4_DIR / "STATE4_CONTEXTUAL_RETRIEVAL_ADJUDICATIONS.json"
LEDGER_PATH = S4_DIR / "state4_budget_ledger.json"
RECON_OUT = S4_DIR / "day4_quiz_semantic_qa_reconciliation.json"
PAIRED_MD = S4_DIR / "STATE4_PAIRED_S2_VS_S3_COMPARISON.md"
BACKLOG_MD = S4_DIR / "STATE4_ROOT_CAUSE_BACKLOG.md"

EXPECTED_SIZE = 128686
EXPECTED_SHA256 = "6fc382ace346da7cd3de69a144590bcb1f47290ada77e75329841f09ab89884f"

CORRECTNESS_FAIL = {2, 3, 5, 10, 15, 23, 27, 28}
GROUNDING_FAIL = {2, 5, 10, 11, 13, 15, 18, 19, 21, 22, 23, 27, 31, 33}

RATIONALES: dict[int, str] = {
    2: "Heap type unspecified; binary and Fibonacci heap complexities differ.",
    3: "Options A and C are simultaneously correct at initialization.",
    5: "Ordinary BFS visits an isolated vertex if that vertex is the source.",
    10: "Inserting 60 compares against 50 and 70, not against the newly inserted key itself.",
    11: "Randomized Treap priority mechanism is not established by the cited chunks.",
    13: "Cited complexity concerns ordinary BST rather than AVL operations.",
    15: "Explanation confuses base-two logarithm with squared logarithm.",
    18: "The cited chunks do not sufficiently establish the claimed extremal-pivot mechanism.",
    19: "Median-of-three behavior is not supported by cited evidence. Content PASS assumes conventional partitioning and distinct ascending keys.",
    21: "Nonnegative-weight condition is not established by cited chunks.",
    22: "Evidence does not establish Dijkstra's negative-weight limitation.",
    23: "General DFS complexity is conflated with the single-source reachability variant.",
    27: "Insufficient assumptions about query distribution, load distribution, and other buckets.",
    28: "Average-case option A and worst-case option D are both valid statements; the question fails to specify the complexity regime.",
    31: "Cited Sequence AVL Tree passage does not establish worst-case search complexity.",
    33: "Cited chunks do not establish the AVL height bound.",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_package_ordinals(pkg_text: str) -> list[dict[str, Any]]:
    pattern = re.compile(r"^####\s+(\d{2})\.\s+`([^`]+)`\s*$", re.MULTILINE)
    matches = pattern.findall(pkg_text)
    assert len(matches) == 33, f"Expected 33 numbered headings in package, found {len(matches)}"
    items: list[dict[str, Any]] = []
    seen_comp: set[str] = set()
    for idx_str, comp_id in matches:
        ord_num = int(idx_str)
        parts = comp_id.split("::")
        assert len(parts) == 3, f"Unexpected composite ID format: {comp_id}"
        arm, case_id, q_id = parts
        assert comp_id not in seen_comp, f"Duplicate composite ID: {comp_id}"
        seen_comp.add(comp_id)
        if 1 <= ord_num <= 7:
            group = "Group A"
        elif 8 <= ord_num <= 29:
            group = "Group B"
        else:
            group = "Group C"
        items.append({
            "ordinal": ord_num,
            "group": group,
            "composite_id": comp_id,
            "system_arm": arm,
            "raw_case_id": case_id,
            "question_id": q_id,
            "consolidated_case_id": f"{case_id}.{q_id}",
        })
    assert [it["ordinal"] for it in items] == list(range(1, 34)), "Ordinals must be 01..33 in order"
    return items


def main() -> None:
    # 1. Verify source package identity
    raw_bytes = PKG_PATH.read_bytes()
    actual_size = len(raw_bytes)
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    assert actual_size == EXPECTED_SIZE, f"Size mismatch: {actual_size} != {EXPECTED_SIZE}"
    assert actual_sha == EXPECTED_SHA256, f"SHA-256 mismatch: {actual_sha} != {EXPECTED_SHA256}"

    # Verify untouched ledger
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    assert ledger["committed_tokens"] == 526394, f"Unexpected committed_tokens: {ledger['committed_tokens']}"
    assert ledger["committed_calls"] == 164, f"Unexpected committed_calls: {ledger['committed_calls']}"

    items = parse_package_ordinals(raw_bytes.decode("utf-8"))
    now_iso = datetime.now(timezone.utc).isoformat()

    # 2. Build 33 independent semantic QA records
    new_records: list[dict[str, Any]] = []
    resolved_table: list[dict[str, Any]] = []
    for it in items:
        o = it["ordinal"]
        corr = "FAIL" if o in CORRECTNESS_FAIL else "PASS"
        grd = "FAIL" if o in GROUNDING_FAIL else "PASS"
        joint = "PASS" if (corr == "PASS" and grd == "PASS") else "FAIL"
        specific = RATIONALES.get(o)
        base_note = (
            f"Day 4 Quiz Semantic QA (ordinal {o:02d}, {it['group']}): "
            f"Content={corr}, Semantic Grounding={grd}; "
            f"structural_check=PASS, citation_presence=PASS; "
            f"historical verification/solver trace NOT_PERSISTED (not reconstructed)."
        )
        rationale = f"{base_note} Rationale: {specific}" if specific else base_note

        rec = {
            "case_id": it["consolidated_case_id"],
            "system_arm": it["system_arm"],
            "evaluation_dimension": "quiz",
            "direct_human_verdict": "NOT_REVIEWED",
            "ai_assisted_proposal": corr,
            "review_provenance": "ai_assisted_authorized",
            "grounding_verdict": grd,
            "automated_citation_status": "N/A",
            "rationale": rationale,
            "reviewer_id": None,
            "reviewed_utc": now_iso,
        }
        new_records.append(rec)
        resolved_table.append({
            "ordinal": f"{o:02d}",
            "group": it["group"],
            "composite_id": it["composite_id"],
            "consolidated_case_id": it["consolidated_case_id"],
            "system_arm": it["system_arm"],
            "correctness": corr,
            "grounding": grd,
            "joint": joint,
            "rationale": specific or "Correctness PASS, Grounding PASS.",
        })

    # 3. Reconcile Day 4 group counts
    def tally(subset: list[dict[str, Any]]) -> dict[str, int]:
        return {
            "total": len(subset),
            "correctness_pass": sum(1 for r in subset if r["correctness"] == "PASS"),
            "grounding_pass": sum(1 for r in subset if r["grounding"] == "PASS"),
            "joint_pass": sum(1 for r in subset if r["joint"] == "PASS"),
        }

    ga = tally([r for r in resolved_table if r["group"] == "Group A"])
    gb = tally([r for r in resolved_table if r["group"] == "Group B"])
    gc = tally([r for r in resolved_table if r["group"] == "Group C"])
    d4_tot = tally(resolved_table)

    assert ga == {"total": 7, "correctness_pass": 4, "grounding_pass": 5, "joint_pass": 4}, f"Group A mismatch: {ga}"
    assert gb == {"total": 22, "correctness_pass": 17, "grounding_pass": 12, "joint_pass": 11}, f"Group B mismatch: {gb}"
    assert gc == {"total": 4, "correctness_pass": 4, "grounding_pass": 2, "joint_pass": 2}, f"Group C mismatch: {gc}"
    assert d4_tot == {"total": 33, "correctness_pass": 25, "grounding_pass": 19, "joint_pass": 17}, f"Day 4 total mismatch: {d4_tot}"

    # 4. Load existing 166 consolidated QA rows and verify preservation
    existing = load_jsonl(CONSOLIDATED_PATH)
    # Idempotency guard: if already 199, verify existing 166 + 33 match; else must be exactly 166
    if len(existing) == 166:
        existing_keys = {(r["system_arm"], r["case_id"], r["evaluation_dimension"]) for r in existing}
        for nr in new_records:
            k = (nr["system_arm"], nr["case_id"], nr["evaluation_dimension"])
            assert k not in existing_keys, f"Duplicate key on append: {k}"
        merged = existing + new_records
        CONSOLIDATED_PATH.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in merged) + "\n",
            encoding="utf-8",
        )
    elif len(existing) == 199:
        merged = existing
    else:
        raise AssertionError(f"Unexpected existing row count in STATE4_CONSOLIDATED_QA.jsonl: {len(existing)}")

    # Verify exact 199-unit counts and unique keys
    all_keys = {(r["system_arm"], r["case_id"], r["evaluation_dimension"]) for r in merged}
    assert len(merged) == 199 and len(all_keys) == 199, f"Expected 199 unique keys, got {len(merged)}/{len(all_keys)}"

    prov_counts = Counter(r["review_provenance"] for r in merged)
    assert prov_counts["human_direct_confirmed"] == 34, f"human_direct_confirmed mismatch: {prov_counts}"
    assert prov_counts["ai_assisted_authorized"] == 148, f"ai_assisted_authorized mismatch: {prov_counts}"
    assert prov_counts["pending"] == 17, f"pending mismatch: {prov_counts}"

    # Verify combined 48 quiz records & primary 8-topic A/B (excluding probes)
    quiz_all = [r for r in merged if r["evaluation_dimension"] == "quiz"]
    assert len(quiz_all) == 48, f"Expected 48 quiz records, got {len(quiz_all)}"
    comb_corr = sum(1 for r in quiz_all if r["ai_assisted_proposal"] == "PASS")
    comb_grd = sum(1 for r in quiz_all if r["grounding_verdict"] == "PASS")
    comb_joint = sum(1 for r in quiz_all if r["ai_assisted_proposal"] == "PASS" and r["grounding_verdict"] == "PASS")
    assert (comb_corr, comb_grd, comb_joint) == (38, 28, 26), f"Combined 48 mismatch: {(comb_corr, comb_grd, comb_joint)}"

    s3_primary = [r for r in quiz_all if r["system_arm"] == "state3_e5_frozen" and not r["case_id"].startswith("QZ_03_RAW_VALIDATION")]
    s2_primary = [r for r in quiz_all if r["system_arm"] == "state2_minilm_frozen"]
    assert len(s3_primary) == 22 and len(s2_primary) == 22

    s3_ab = {
        "planned_denominator": 40,
        "accepted": len(s3_primary),
        "correctness_pass": sum(1 for r in s3_primary if r["ai_assisted_proposal"] == "PASS"),
        "grounding_pass": sum(1 for r in s3_primary if r["grounding_verdict"] == "PASS"),
        "joint_pass": sum(1 for r in s3_primary if r["ai_assisted_proposal"] == "PASS" and r["grounding_verdict"] == "PASS"),
    }
    s2_ab = {
        "planned_denominator": 40,
        "accepted": len(s2_primary),
        "correctness_pass": sum(1 for r in s2_primary if r["ai_assisted_proposal"] == "PASS"),
        "grounding_pass": sum(1 for r in s2_primary if r["grounding_verdict"] == "PASS"),
        "joint_pass": sum(1 for r in s2_primary if r["ai_assisted_proposal"] == "PASS" and r["grounding_verdict"] == "PASS"),
    }
    assert (s3_ab["correctness_pass"], s3_ab["grounding_pass"], s3_ab["joint_pass"]) == (17, 14, 13)
    assert (s2_ab["correctness_pass"], s2_ab["grounding_pass"], s2_ab["joint_pass"]) == (17, 12, 11)

    # Verify separate contextual retrieval adjudications preserved
    ctx_adj = json.loads(CTX_RETR_PATH.read_text(encoding="utf-8"))
    ctx_count = len(ctx_adj.get("adjudications", ctx_adj if isinstance(ctx_adj, list) else []))
    assert ctx_count == 4, f"Expected 4 separate contextual retrieval adjudications, got {ctx_count}"

    reconciliation = {
        "imported_utc": now_iso,
        "source_package": {
            "path": str(PKG_PATH),
            "size_bytes": actual_size,
            "sha256": actual_sha,
        },
        "day4_tally": {"group_a": ga, "group_b": gb, "group_c": gc, "total": d4_tot},
        "combined_48_quiz": {
            "total": 48,
            "correctness_pass": comb_corr,
            "grounding_pass": comb_grd,
            "joint_pass": comb_joint,
        },
        "primary_8_topic_ab_excluding_probes": {
            "state3_e5_frozen": s3_ab,
            "state2_minilm_frozen": s2_ab,
        },
        "consolidated_qa_199": {
            "total_units": len(merged),
            "unique_keys": len(all_keys),
            "provenance_counts": dict(prov_counts),
            "separate_contextual_retrieval_adjudications": ctx_count,
        },
        "ledger_preserved": {
            "committed_tokens": ledger["committed_tokens"],
            "committed_calls": ledger["committed_calls"],
            "halted_reason": ledger.get("halted_reason"),
        },
        "resolved_33_items": resolved_table,
    }
    RECON_OUT.write_text(json.dumps(reconciliation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 5. Append Day 4 Quiz A/B semantic QA update to local paired comparison & root-cause backlog (idempotent)
    marker_paired = "## Day 4 Update — Primary 8-Topic Quiz A/B Semantic QA (AI-Assisted)"
    if PAIRED_MD.exists() and marker_paired not in PAIRED_MD.read_text(encoding="utf-8"):
        addition = (
            f"\n\n---\n\n{marker_paired}\n\n"
            f"*Source:* `STATE4_DAY4_QUIZ_SEMANTIC_QA_PACKAGE.md` (SHA-256 `{EXPECTED_SHA256}`, `128,686` bytes) + preserved `15` Day 3 proposals. "
            f"All verdicts below are **AI-assisted authorized proposals** (NOT independent direct human judgments); historical verification traces remain `NOT_PERSISTED`.\n\n"
            f"| Primary Arm (8 Topics, excl. Probes) | Planned Denom | Accepted | Correctness PASS | Grounding PASS | Joint PASS | Clean `5/5` Sets |\n"
            f"|---|---:|---:|---:|---:|---:|---:|\n"
            f"| **`state3_e5_frozen`** (Hybrid Det+LLM) | `40` | `22/40` (`55.0%`) | `17/22` (`42.5%` of 40) | `14/22` (`35.0%` of 40) | `13/22` (`32.5%` of 40) | `1/8` (`FAIL`) |\n"
            f"| **`state2_minilm_frozen`** (LLM-only) | `40` | `22/40` (`55.0%`) | `17/22` (`42.5%` of 40) | `12/22` (`30.0%` of 40) | `11/22` (`27.5%` of 40) | `1/8` (`FAIL`) |\n\n"
            f"- **Combined 48 accepted questions (incl. 4 from `QZ_03_RAW_VALIDATION`):** Correctness PASS `38/48` (`79.17%`), Grounding PASS `28/48` (`58.33%`), Joint PASS `26/48` (`54.17%`).\n"
            f"- **Gates:** `G4-12` = **FAIL** (`1/8 < 6/8`), `G4-13` = **FAIL** (`13/40` Joint PASS & `22/40` accepted `< 32/40`), `R4-01` = **NOT MET** (`< 30%`).\n"
        )
        PAIRED_MD.write_text(PAIRED_MD.read_text(encoding="utf-8") + addition, encoding="utf-8")

    marker_backlog = "## Day 4 Quiz Semantic QA — Proposed State 6 Improvement Items"
    if BACKLOG_MD.exists() and marker_backlog not in BACKLOG_MD.read_text(encoding="utf-8"):
        addition = (
            f"\n\n---\n\n{marker_backlog}\n\n"
            f"Derived from the 33 Day 4 Quiz semantic QA proposals (`25/33` Correctness PASS, `19/33` Grounding PASS, `17/33` Joint PASS) and 15 preserved Day 3 proposals:\n\n"
            f"1. **Duplicate / Simultaneously Correct Options:** Enforce strict mutual-exclusivity and complexity-regime disambiguation in `quiz.checker` (e.g., `#03` Dijkstra initialization options A & C both true; `#28` average-case vs worst-case options A & D both valid).\n"
            f"2. **Missing Algorithm Preconditions & Assumptions:** Require explicit statement of heap type (`#02` binary vs Fibonacci), BFS source-vertex reachability (`#05`), single-source vs general DFS scope (`#23`), hash bucket/query/load assumptions (`#27`), and partitioning/distinct-key conventions (`#19`).\n"
            f"3. **Incorrect Computational & Algorithmic Explanations:** Add numeric/step verification for trace and formula explanations (`#10` BST insert comparison against newly inserted key 60; `#15` confusing `log2(n)` with `log^2(n)`).\n"
            f"4. **Insufficient Grounding / Off-Target Citations:** Tighten `quiz.explanation` and `quiz.quote` entailment checks so citations actually establish the claimed mechanism/bound (`#11` Treap priority, `#13` BST vs AVL complexity, `#18`/`#19` Quick Sort pivot mechanisms, `#21`/`#22` Dijkstra non-negative weight condition, `#31`/`#33` Sequence AVL search/height bounds).\n"
            f"5. **Missing Verification & Solver Execution Traces (`NOT_PERSISTED`):** Persist structured `deterministic_problem_spec`, step-by-step solver execution traces, and `llm_verification_result` payloads in production/eval telemetry so future audits can verify deterministic and LLM checks directly without post-hoc inference.\n"
        )
        BACKLOG_MD.write_text(BACKLOG_MD.read_text(encoding="utf-8") + addition, encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "source_size": actual_size,
        "source_sha256": actual_sha,
        "day4_tally": reconciliation["day4_tally"],
        "combined_48_quiz": reconciliation["combined_48_quiz"],
        "primary_8_topic_ab": reconciliation["primary_8_topic_ab_excluding_probes"],
        "consolidated_qa_199": reconciliation["consolidated_qa_199"],
        "ledger_preserved": reconciliation["ledger_preserved"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
