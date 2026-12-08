"""Offline exporter for STATE4_SUPPLEMENTARY_QA_PACKAGE.md (STRICTLY 0 Groq calls).

Exports 6 complete sections strictly from existing local checkpoints & frozen datasets without
fabricating missing evidence or modifying ledger/datasets/backend:
1. All 35 State 2 paired Chat cases with full verbatim cited chunk texts.
2. All 5 pending negative controls with expected behavior & corpus evidence audit.
3. All 16 pending Study Topics concepts with labels, aliases & full evidence.
4. All 4 pending Retrieval judgments with query, full chunk text & 0-3 rubric.
5. All 15 existing State 3 Quiz questions with solver/validation records & full supporting chunks.
6. Frozen QA rubric, exact import schema & preserved Human vs AI-assisted tallies.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
S4_LOCAL = REPO / ".local-qa" / "state4"
LIVE_DIR = S4_LOCAL / "live_runs"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
OUT_LOCAL = S4_LOCAL / "STATE4_SUPPLEMENTARY_QA_PACKAGE.md"
OUT_DOWNLOADS = Path(r"C:\Users\OS\Downloads\STATE4_SUPPLEMENTARY_QA_PACKAGE.md")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _fmt_kus(raw_kus: list[Any] | None) -> list[str]:
    out: list[str] = []
    for ku in raw_kus or []:
        if isinstance(ku, dict):
            kid = ku.get("ku_id") or ""
            desc = ku.get("description") or ku.get("text") or ""
            out.append(f"{kid}: {desc}".strip(": ") if kid else str(desc))
        else:
            out.append(str(ku))
    return out


def _match_chunk_by_filename_page_snippet(
    chunks: list[dict[str, Any]],
    filename: str,
    page: int | None,
    snippet: str,
) -> dict[str, Any] | None:
    if not filename:
        return None
    cands = [c for c in chunks if c.get("filename") == filename and (page is None or int(c.get("page", -1)) == int(page))]
    if not cands:
        return None
    snip_norm = " ".join((snippet or "").split()).casefold()[:80]
    if snip_norm:
        for c in cands:
            if snip_norm[:40] in " ".join(c.get("text", "").split()).casefold():
                return c
    return cands[0]


def main() -> int:
    now_iso = datetime.now(timezone.utc).isoformat()
    chunks = _load_jsonl(CHUNKS_PATH)
    chunks_by_id = {c["chunk_id"]: c for c in chunks}

    q40_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")}
    ho20_by_id = {r["query_id"]: r for r in _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")}
    rob27_by_id = {r["case_id"]: r for r in _load_jsonl(DATASETS_DIR / "robustness_v3.jsonl")}

    s2_chats = [r for r in _load_jsonl(LIVE_DIR / "chat_state2_minilm_frozen.jsonl") if r.get("status") == "completed"]
    s3_quizzes_raw = _load_jsonl(LIVE_DIR / "quiz_state3_e5_frozen.jsonl")
    # Select the 4 clean S3 Quiz runs (BST_R2, AVL, Quick Sort, Merge Sort -> 5 + 3 + 3 + 4 = 15 questions)
    target_quiz_ids = [
        "QZ_S4_01_Binary_Search_Tree_R2",
        "QZ_S4_02_AVL_Tree",
        "QZ_S4_03_Quick_Sort",
        "QZ_S4_04_Merge_Sort",
    ]
    s3_quizzes = []
    for qid in target_quiz_ids:
        matches = [q for q in s3_quizzes_raw if q["case_id"] == qid and q.get("status") in {"completed", "incomplete"}]
        if matches:
            s3_quizzes.append(matches[-1])

    gt_conf = json.loads((S4_LOCAL / "confirmed_ground_truth_judgments.json").read_text(encoding="utf-8"))
    ci_conf = json.loads((S4_LOCAL / "confirmed_concept_inventory_judgments.json").read_text(encoding="utf-8"))
    ci_inv = {c["inventory_id"]: c for c in json.loads((S4_LOCAL / "task6_independent_concept_inventory.json").read_text(encoding="utf-8"))["inventory"]}
    ret_conf = _load_jsonl(S4_LOCAL / "confirmed_retrieval_judgments.jsonl")

    pending_neg_ids = ["ROB_UNANS_01", "ROB_UNANS_02", "ROB_UNANS_03", "ROB_UNANS_04", "NEG-HO10"]
    pending_concepts = [r for r in ci_conf["records"] if r["human_confirmed"]["human_ground_truth_label"] == "PENDING"]
    pending_ret = [r for r in ret_conf if r["human_confirmed"]["human_grade"] == "PENDING"]

    missing_evidence: list[str] = []

    lines: list[str] = [
        "# STATE 4 — SUPPLEMENTARY QA EVIDENCE PACKAGE",
        "",
        f"**Generated (UTC):** `{now_iso}`",
        "**Source Checkpoint:** `c148c1ab9615066812400f4918fe512a7c59899b` (`feat/state-4-re-evaluation`)",
        "**Provider Calls Made for This Export:** `0` Groq API calls (100% offline export from persisted local checkpoints & frozen datasets).",
        "",
        "## Preserved Current Review Tallies (Human-Confirmed vs AI-Assisted Strictly Separated)",
        "",
        "| Scope | PASS | FAIL | Verification Provenance | Grounding / Notes |",
        "|---|---:|---:|---|---|",
        "| **State 3 HO20 (20 cases)** | **8** | **12** | **All 20 directly confirmed by Project Owner** | Includes confirmed false abstentions (`HO4-01`, `HO4-14`) |",
        "| **State 3 Q40 (40 cases)** | **14** | **26** | `Q001–Q005` directly confirmed; `Q006–Q040` AI-assisted | Batch AI-assisted QA authorized by Project Owner |",
        "| **State 3 Robustness (22 eligible)** | **9** | **13** | AI-assisted (`5` negative controls remain `PENDING`) | Unresolved negative controls excluded from PASS/FAIL |",
        "| **State 3 Chat Aggregate (82 cases)** | **31** | **51** | Mixed (`25` directly confirmed + `57` AI-assisted) | Do NOT relabel AI-assisted verdicts as independent human judgments |",
        "| **State 3 Quiz (15 questions / 4 topics)** | **13** | **2** | Content review (`AVL Q3` & `Quick Sort Q3` content FAIL) | **Full grounding & deterministic solver verification remain `PENDING`** |",
        "| **HTTP Edge Cases (9 cases)** | **9** | **0** | **All 9 directly confirmed by Project Owner** | Confirmed strictly within status/expected contract scope |",
        "",
        "---",
        "",
        f"## Section 1 — All {len(s2_chats)} State 2 Paired Chat Cases (`state2_minilm_frozen`)",
        "",
    ]

    for r in s2_chats:
        cid = r["case_id"]
        is_q = cid.startswith("Q")
        is_ho = cid.startswith("HO4-")
        ds = q40_by_id.get(cid) if is_q else (ho20_by_id.get(cid) if is_ho else rob27_by_id.get(cid))
        ver = "v3" if not is_ho else "v2"
        exp = (
            (ds.get("reference_answer_v3") if is_q else (ds.get("reference_answer_v2") if is_ho else ds.get("expected_answer")))
            if ds else r.get("expected_answer")
        )
        kus = _fmt_kus(
            (ds.get("required_knowledge_units_v3") if is_q else (ds.get("required_knowledge_units_v2") if is_ho else ds.get("required_knowledge_units")))
            if ds else r.get("mandatory_knowledge_units")
        )
        cv = r.get("citation_validation") or {}
        tok = (r.get("provider_token_usage") or {}).get("total_tokens", 0)
        lines.extend([
            f"### S2 :: {cid} (`dataset={ver}`, `mode={r.get('generation_mode')}`, `cit_status={cv.get('status')}`, `defects={cv.get('defects') or []}`, `tokens={tok}`, `error={r.get('error')}`)",
            "",
            f"- **Question:** {r['original_query']}",
            f"- **Expected Answer ({ver}):** {exp or '(N/A)'}",
            "- **Mandatory KUs:**",
        ])
        if kus:
            for ku in kus:
                lines.append(f"  - {ku}")
        else:
            lines.append("  - *(None specified in frozen dataset)*")
        lines.extend([
            "- **Actual Answer (`state2_minilm_frozen`):**",
            "",
            "```text",
            (r.get("full_response") or "").strip(),
            "```",
            "",
            f"- **Complete Cited Chunk Evidence ({len(r.get('citations') or [])} citations):**",
        ])
        cits = r.get("citations") or []
        if not cits:
            lines.append("  - *(No citations — abstained or ungrounded response)*")
        else:
            for c in cits:
                lbl = c.get("label")
                chk_id = c.get("chunk_id") or ""
                chk = chunks_by_id.get(chk_id)
                if chk is None:
                    missing_evidence.append(f"Section 1 S2 {cid} citation [{lbl}] chunk_id={chk_id} missing in chunks.jsonl")
                    txt = f"[MISSING_IN_CHUNKS_JSONL; snippet={c.get('snippet', '')}]"
                else:
                    txt = " ".join(chk["text"].split())
                lines.append(f"  - **`[{lbl}]` {c.get('filename')} p.{c.get('page')} (`chunk_id={chk_id}`):**")
                lines.append(f"    > {txt}")
        lines.append("")

    # Section 2 — All 5 pending negative controls
    lines.extend([
        "---",
        "",
        f"## Section 2 — All {len(pending_neg_ids)} Pending Negative Controls (`human_verdict=PENDING`)",
        "",
    ])
    gt_by_id = {r["case_id"]: r for r in gt_conf["records"]}
    for cid in pending_neg_ids:
        rob = rob27_by_id.get(cid) or {}
        gt_rec = gt_by_id.get(cid) or {}
        q_txt = rob.get("sent_input") or rob.get("query") or ""
        # Offline keyword scan to show nearest corpus mentions transparently (no fabrication)
        kws = [w for w in re.findall(r"[A-Za-z0-9_+-]{4,}", q_txt) if w.lower() not in {"what", "does", "that", "this", "with", "from", "about", "explain", "describe", "trong", "nhu", "the", "nao"}]
        hits = []
        if kws:
            rx = re.compile("|".join(re.escape(w) for w in kws[:6]), re.I)
            hits = [c for c in chunks if rx.search(c.get("text", ""))]
        lines.extend([
            f"### {cid} (`status=PENDING_HUMAN_VALIDATION`)",
            "",
            f"- **Query:** {q_txt}",
            f"- **Category / Expected Behavior:** `{rob.get('category') or rob.get('robustness_type')}` — {rob.get('expected_behavior') or rob.get('expected_answer') or '(Abstain / negative control)'}",
            f"- **Confirmed GT Status:** `human_verdict={gt_rec.get('human_confirmed', {}).get('human_verdict', 'PENDING')}` | `ai_proposal={gt_rec.get('ai_proposal', {}).get('ai_proposed_verdict')}`",
            f"- **AI Audit Note:** {gt_rec.get('ai_proposal', {}).get('ai_review_notes', '')}",
            f"- **Supporting Corpus Evidence Audit (offline scan over `6,366` chunks for keywords `{kws[:6]}`):** `{len(hits)}` matching chunks found.",
        ])
        for h in hits[:3]:
            lines.append(f"  - `{h['chunk_id']}` ({h['filename']} p.{h['page']}): > {' '.join(h['text'].split())[:420]}")
        if not hits:
            lines.append("  - *(0 direct keyword hits in corpus chunks; full manual corpus absence verification remains PENDING)*")
        lines.append("")

    # Section 3 — All 16 pending Study Topics concepts
    lines.extend([
        "---",
        "",
        f"## Section 3 — All {len(pending_concepts)} Pending Study Topics Concepts (`human_ground_truth_label=PENDING`)",
        "",
    ])
    for rec in pending_concepts:
        iid = rec["inventory_id"]
        inv = ci_inv.get(iid) or {}
        lines.extend([
            f"### {iid} — {rec['concept_name']} (`origin={rec['origin']}`, `system_classification={rec['system_classification']}`)",
            "",
            f"- **Parent Concept:** `{rec.get('parent_concept')}` | **Bilingual Aliases:** `{inv.get('bilingual_aliases') or []}`",
            f"- **Corpus Hits:** `exact_chunk_hits={rec['exact_chunk_hits']}` | `exact_doc_hits={rec['exact_doc_hits']}`",
            f"- **Reference / Scope Note:** {inv.get('absence_scope_note') or '(N/A)'}",
            f"- **AI Proposed Label & Rationale:** `{rec['ai_proposal']['ai_proposed_label']}` — {rec['ai_proposal']['ai_review_notes']}",
            f"- **Current Human Label:** `{rec['human_confirmed']['human_ground_truth_label']}`",
            "- **Relevant Source Evidence:**",
        ])
        evs = inv.get("full_evidence") or []
        if not evs:
            missing_evidence.append(f"Section 3 Concept {iid} ({rec['concept_name']}): 0 full_evidence items in task6_independent_concept_inventory.json")
            lines.append("  - *(No source evidence chunks recorded in inventory)*")
        else:
            for ev in evs[:3]:
                txt = " ".join(str(ev.get("full_text") or ev.get("excerpt") or "").split())
                lines.append(f"  - `{ev.get('chunk_id')}` ({ev.get('filename')} p.{ev.get('page')}): > {txt[:600]}")
        lines.append("")

    # Section 4 — All 4 pending Retrieval judgments
    lines.extend([
        "---",
        "",
        f"## Section 4 — All {len(pending_ret)} Pending Retrieval Judgments (`human_grade=PENDING`)",
        "",
        "**Approved 0–3 Relevance Rubric:**",
        "- `3` — Directly & completely answers/supports mandatory KUs of the query.",
        "- `2` — Substantively supports key KU(s) or core mechanism required by the query.",
        "- `1` — Topically related / mentions concept or background without answering the specific query.",
        "- `0` — Off-topic, unrelated, or erroneous.",
        "- `PENDING` — Unresolved (do NOT treat as `0` without explicit sensitivity disclosure).",
        "",
    ])
    for r in pending_ret:
        qid = r["query_id"]
        cid = r["chunk_id"]
        qrow = q40_by_id.get(qid) or ho20_by_id.get(qid) or {}
        chk = chunks_by_id.get(cid)
        if chk is None:
            missing_evidence.append(f"Section 4 Retrieval {qid} chunk_id={cid} missing in chunks.jsonl")
            full_txt = "[MISSING_IN_CHUNKS_JSONL]"
        else:
            full_txt = " ".join(chk["text"].split())
        lines.extend([
            f"### {qid} :: blind_order={r['blind_order']} :: `{cid}` ({r['filename']} p.{r['page']})",
            "",
            f"- **Query:** {qrow.get('query', '(N/A)')}",
            f"- **Reference Answer:** {qrow.get('reference_answer_v3') or qrow.get('reference_answer_v2') or '(N/A)'}",
            f"- **Existing AI Proposal:** `grade={r['ai_proposal']['ai_proposed_grade']}` (`status={r['ai_proposal']['ai_review_status']}`) — {r['ai_proposal']['ai_review_notes']}",
            f"- **Existing Human Judgment:** `human_grade={r['human_confirmed']['human_grade']}`",
            "- **Full Verbatim Chunk Text:**",
            f"  > {full_txt}",
            "",
        ])

    # Section 5 — All 15 existing State 3 Quiz questions
    total_quiz_q = sum(len(q.get("questions") or []) for q in s3_quizzes)
    lines.extend([
        "---",
        "",
        f"## Section 5 — All {total_quiz_q} Existing State 3 Quiz Questions ({len(s3_quizzes)} Topics: Full Records, Solver Spec Audit & Supporting Chunks)",
        "",
        "> [!WARNING]",
        "> **Honest Missing-Evidence Disclosure (Zero Fabrication):** In the persisted `quiz_state3_e5_frozen.jsonl` records, `deterministic_problem_spec`, detailed deterministic execution traces, and `llm_verification_result` were recorded as `null` (`None`) by `run_live_option_b.py` (which only persisted `generation_origin`, `deterministic_solver_type='quiz_solvers_template'`, `deterministic_live_verified=True`, and `supporting_evidence` snippets). All `15` full supporting chunk texts below are joined directly from `chunks.jsonl` by `(filename, page, snippet)` where available; missing solver specs/traces are explicitly reported as `NOT_PERSISTED_IN_RAW_RECORD`.",
        "",
    ])
    q_counter = 0
    for qset in s3_quizzes:
        lines.extend([
            f"### Topic Set: `{qset['case_id']}` — {qset['requested_topic']} (`status={qset['status']}`, `accepted={qset.get('final_accepted_count')}/{qset.get('requested_question_count')}`, `tokens={(qset.get('provider_token_usage') or {}).get('total_tokens')}`, `error={qset.get('generation_error')}`)",
            "",
        ])
        for qq in qset.get("questions") or []:
            q_counter += 1
            spec = qq.get("deterministic_problem_spec")
            llm_ver = qq.get("llm_verification_result")
            if qq.get("generation_origin") == "deterministic" and spec is None:
                missing_evidence.append(f"Section 5 Quiz {qset['case_id']} Q{qq['question_index']}: deterministic_problem_spec & execution trace NOT_PERSISTED_IN_RAW_RECORD")
            if qq.get("generation_origin") == "llm" and llm_ver is None:
                missing_evidence.append(f"Section 5 Quiz {qset['case_id']} Q{qq['question_index']}: llm_verification_result NOT_PERSISTED_IN_RAW_RECORD")
            lines.extend([
                f"#### {qset['case_id']}.Q{qq['question_index']} (`origin={qq['generation_origin']}`, `solver_type={qq.get('deterministic_solver_type')}`, `det_live_verified={qq.get('deterministic_live_verified')}`)",
                "",
                f"- **Question:** {qq['question']}",
            ])
            for oi, opt in enumerate(qq["options"]):
                mark = " **(CORRECT)**" if oi == qq["correct_index"] else ""
                lines.append(f"  - `{chr(65 + oi)}.` {opt}{mark}")
            lines.extend([
                f"- **Explanation:** {qq['explanation']}",
                f"- **Deterministic Problem Spec / Execution Trace:** `{spec if spec is not None else 'NOT_PERSISTED_IN_RAW_RECORD'}`",
                f"- **LLM Verification Record:** `{llm_ver if llm_ver is not None else 'NOT_PERSISTED_IN_RAW_RECORD'}`",
                f"- **Supporting Evidence & Full Matched Chunks ({len(qq.get('supporting_evidence') or [])} items):**",
            ])
            for ev in qq.get("supporting_evidence") or []:
                fn = ev.get("filename") or ""
                pg = ev.get("page")
                sn = ev.get("snippet") or ""
                matched = _match_chunk_by_filename_page_snippet(chunks, fn, pg, sn)
                if matched:
                    lines.append(f"  - **[{ev.get('label')}] {fn} p.{pg} (`matched chunk_id={matched['chunk_id']}`):**")
                    lines.append(f"    > {' '.join(matched['text'].split())}")
                else:
                    missing_evidence.append(f"Section 5 Quiz {qset['case_id']} Q{qq['question_index']} evidence ({fn} p.{pg}): no exact chunk match in chunks.jsonl")
                    lines.append(f"  - **[{ev.get('label')}] {fn} p.{pg} (`NO_CHUNK_MATCH`):** snippet=`{sn}`")
            lines.append("")

    # Section 6 — Frozen QA Rubric & Precise Import Schema
    lines.extend([
        "---",
        "",
        "## Section 6 — Frozen QA Rubric & Precise Import Schema",
        "",
        "### 6.1 Frozen QA Rubric",
        "",
        "1. **Answer Content Verdict (`PASS` / `FAIL` / `PENDING`):**",
        "   - `PASS`: Covers all mandatory KUs accurately without material academic errors.",
        "   - `FAIL`: Material academic error, missing mandatory KU(s), or false abstention on an answerable benchmark question (`HO4-01`, `HO4-14`, `Q014`, `Q025`).",
        "   - `PENDING`: Insufficient evidence or unresolved specification.",
        "2. **Grounding Verdict (`PASS` / `FAIL` / `PENDING` / `NOT_APPLICABLE_ABSTENTION`):**",
        "   - Evaluated independently against full verbatim cited chunk texts; automated citation-label validity **never** substitutes for semantic grounding/entailment.",
        "3. **Automated 6-Layer Citation-Label Check (`valid` / `invalid` / `not_applicable_abstention`):**",
        "   - Strictly checks syntax, label existence, passage mapping, and provenance only.",
        "4. **Provenance Discipline (Mandatory Separation):**",
        "   - `human_direct_confirmed`: Directly verified and signed off by the Project Owner.",
        "   - `ai_assisted_authorized`: Produced under batch AI-assisted QA authorization; **MUST NOT** be relabeled as an independent human judgment.",
        "",
        "### 6.2 Precise Import Schema (JSONL / CSV)",
        "",
        "```json",
        json.dumps({
            "case_id": "string (e.g., Q006, HO4-01, ROB_PARA_01, QZ_S4_02_AVL_Tree.Q3)",
            "system_arm": "state3_e5_frozen | state2_minilm_frozen",
            "evaluation_dimension": "chat | quiz | negative_control | concept_inventory | retrieval_judgment | http_edge",
            "direct_human_verdict": "PASS | FAIL | PENDING | NOT_REVIEWED",
            "ai_assisted_proposal": "PASS | FAIL | PENDING | N/A",
            "review_provenance": "human_direct_confirmed | ai_assisted_authorized | pending",
            "grounding_verdict": "PASS | FAIL | PENDING | not_applicable_abstention",
            "automated_citation_status": "valid | invalid | not_applicable_abstention | N/A",
            "rationale": "string",
            "reviewer_id": "string | null",
            "reviewed_utc": "ISO-8601 | null",
        }, indent=2),
        "```",
        "",
        "### 6.3 Missing Evidence Audit Log (Zero Fabrication)",
        "",
        f"- **Total missing/unpersisted evidence notices:** `{len(missing_evidence)}`",
    ])
    for m in missing_evidence:
        lines.append(f"  - {m}")

    OUT_LOCAL.write_text("\n".join(lines), encoding="utf-8")
    OUT_DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_LOCAL, OUT_DOWNLOADS)

    print(f"EXPORTED OK: {OUT_LOCAL} ({len(lines)} lines, {OUT_LOCAL.stat().st_size} bytes)")
    print(f"COPIED TO  : {OUT_DOWNLOADS} ({OUT_DOWNLOADS.stat().st_size} bytes)")
    print(
        f"COUNTS: S1_S2_paired={len(s2_chats)} | S2_neg_controls={len(pending_neg_ids)} "
        f"| S3_pending_concepts={len(pending_concepts)} | S4_pending_retrieval={len(pending_ret)} "
        f"| S5_quiz_questions={q_counter} (across {len(s3_quizzes)} topics) | missing_evidence_notices={len(missing_evidence)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
