"""Step 4: Bounded Live Execution Runner for State 4 under Option B.

Strictly enforces:
- Auditable partial confirmed eligibility gate (allow_partial_confirmed_eligibility=True):
  NEVER bypasses HumanValidationGateError globally; excludes all 5 unresolved PENDING GT cases
  (ROB_UNANS_01..04, NEG-HO10) with status=PENDING and 0 provider tokens.
- State4BudgetLedger hard caps:
  * 650,000 total tokens (610,000 operational + 40,000 locked reserve)
  * 320 max provider calls
  * 80,000 max tokens per UTC day
  * 1 concurrent live worker
- Priority order:
  0. 1 minimal Groq quota preflight probe (accounted in ledger)
  1. 9 HTTP edge cases (HTTP-01..HTTP-09, 0 Groq tokens)
  2. Candidate state3_e5_frozen Chat on ALL 20 Held-out (HO4-01..HO4-20)
  3. Candidate state3_e5_frozen Quiz on ALL 8 Option B topics (5 questions each)
  4. Candidate state3_e5_frozen Chat on Benchmark 40 (Q001..Q040) + Robustness 27 (22 eligible + 5 PENDING)
  Cleanly halts at the exact 80,000 UTC daily cap with atomic resume-safe checkpoints!
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "backend"))

from dotenv import load_dotenv

load_dotenv(REPO / "backend" / ".env")
load_dotenv(REPO / ".env")

import openai
import app.generation.quiz_generator as _quiz_gen_mod
from app.core.config import settings
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation.quiz_generator import generate_quiz
from app.generation.rag_engine import build_chat_response
from app.generation.revision_generator import generate_roadmap
from app.orchestration.request_flow import (
    inventory_for_roadmap,
    resolve_quiz_concepts,
    retrieve_for_quiz,
    retrieve_for_study,
    study_request_budget,
)
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid_search import RetrievalEngine
from app.schemas.contracts import ChatRequest, ChatTurn, QuizRequest, RoadmapRequest

from evaluation.state4.budget_ledger import BudgetCapError, State4BudgetLedger
from evaluation.state4.live_eval_runner import State4EvaluationRunner

S4_LOCAL = REPO / ".local-qa" / "state4"
LIVE_OUT = S4_LOCAL / "live_runs"
LEDGER_PATH = S4_LOCAL / "state4_budget_ledger.json"
MANIFEST_PATH = REPO / "evaluation" / "state4" / "datasets" / "dataset_manifest_v4.json"
OPTION_B_PATH = REPO / "evaluation" / "state4" / "option_b_manifest.json"
DATASETS_DIR = REPO / "evaluation" / "state4" / "datasets"

E5_QDRANT_DIR = REPO / ".local-qa" / "state3" / "qdrant_e5_small_recursive_512"
E5_COLLECTION = "eval_e5_small_recursive_512"
E5_WORKSPACE = "eval_state3"
E5_CORPUS = "e5_small_recursive_512"
S3_CODE_SHA = "58ee069e35382efc26edaf1f773bad3ba2990bb6"
S3_DOC_SHA = "2f32ff8bdf2d5d51c3d7e8cb9126a0161845e9de"

MINILM_QDRANT_DIR = REPO / ".local-qa" / "round3" / "qdrant_eval_reconstructed"
MINILM_COLLECTION = "eval_dsa_chunks_v1"
MINILM_WORKSPACE = "evaluation"
MINILM_CORPUS = "eval-recursive-512-v1"
S2_CODE_SHA = "23f96bea87c89ba6358a6efd32849e44ef9046d6"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _format_kus(raw_kus: list[Any] | None) -> list[str]:
    out: list[str] = []
    for ku in raw_kus or []:
        if isinstance(ku, dict):
            kid = ku.get("ku_id") or ""
            desc = ku.get("description") or ku.get("text") or ""
            out.append(f"{kid}: {desc}".strip(": ") if kid else str(desc))
        else:
            out.append(str(ku))
    return out


def _sum_token_usage(token_usage: dict[str, dict[str, int]]) -> dict[str, int]:
    prompt = sum(int(v.get("prompt_tokens", 0)) for v in token_usage.values())
    comp = sum(int(v.get("completion_tokens", 0)) for v in token_usage.values())
    total = sum(int(v.get("total_tokens", 0)) for v in token_usage.values())
    return {"prompt_tokens": prompt, "completion_tokens": comp, "total_tokens": total}


def run_preflight_probe(ledger: State4BudgetLedger) -> dict[str, Any]:
    cid = "preflight::groq_quota_probe_2026_12_06"
    if ledger.is_case_done(cid):
        return {"skipped": True, "reason": "already_completed"}
    api_key = os.environ.get("GROQ_API_KEY") or settings.GROQ_API_KEY
    assert api_key, "GROQ_API_KEY missing"
    model = os.environ.get("GROQ_MODEL") or settings.LLM_MODEL or "openai/gpt-oss-120b"
    res_id = ledger.reserve(task_bucket="task4", stage="preflight_probe", estimated_tokens=100, case_id=cid)
    t0 = time.perf_counter()
    try:
        with openai.OpenAI(api_key=api_key, timeout=20, max_retries=0, base_url=settings.GROQ_BASE_URL) as client:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Reply with OK"}],
                max_completion_tokens=16,
                temperature=0.0,
                extra_body={"reasoning_effort": "low"},
            )
        usage = resp.usage
        total = int(getattr(usage, "total_tokens", 0) or 0)
        ledger.commit(res_id, actual_tokens=total, http_status=200)
        ledger.mark_case_done(cid)
        return {
            "ok": True,
            "model": model,
            "total_tokens": total,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }
    except Exception as exc:
        ledger.commit(res_id, actual_tokens=None, http_status=None, error=str(exc))
        raise


def run_http_edge_cases() -> dict[str, Any]:
    """Run 9 HTTP contract/validation edge cases (0 Groq tokens) via FastAPI TestClient (skip if already passed)."""
    out_path = LIVE_OUT / "http_edge_cases_9.json"
    if out_path.exists():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        if prev.get("passed") == 9 and prev.get("total") == 9:
            return {"skipped": True, "total": 9, "passed": 9, "path": str(out_path)}
    from fastapi.testclient import TestClient
    from app.main import app

    results = []
    # Use a minimal dummy retrieval_engine if needed without calling Groq
    client = TestClient(app, raise_server_exceptions=False)
    specs = [
        ("HTTP-01", "GET", "/health", None, {200}),
        ("HTTP-02", "POST", "/api/chat", {"query": "   "}, {400, 422}),
        ("HTTP-03", "POST", "/api/chat", {"query": "A" * 2500}, {422}),
        ("HTTP-04", "POST", "/api/chat", {"query": "BST?", "history": [{"role": "invalid", "content": "x"}]}, {422}),
        ("HTTP-05", "POST", "/api/quiz", {"topic": "   ", "num_questions": 5}, {422}),
        ("HTTP-06", "POST", "/api/quiz", {"topic": "BST", "num_questions": 99}, {422}),
        ("HTTP-07", "POST", "/api/quiz", {"topic": "Bubble Sort, Dijkstra, Cooking Pho", "num_questions": 3}, {422}),
        ("HTTP-08", "POST", "/api/roadmap", {"topic": "   "}, {422}),
        ("HTTP-09", "GET", "/api/nonexistent-endpoint-s4", None, {404}),
    ]
    for cid, method, url, payload, expected in specs:
        r = client.request(method, url, json=payload) if payload is not None else client.request(method, url)
        results.append({
            "case_id": cid,
            "method": method,
            "url": url,
            "http_status": r.status_code,
            "expected_statuses": sorted(expected),
            "passed": r.status_code in expected,
            "response_excerpt": r.text[:220],
        })
    out_path = LIVE_OUT / "http_edge_cases_9.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"total": len(results), "passed": sum(1 for x in results if x["passed"]), "cases": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"total": len(results), "passed": sum(1 for x in results if x["passed"]), "path": str(out_path)}


def build_e5_engine() -> RetrievalEngine:
    cfg = RetrievalConfig(
        embedding_model="intfloat/multilingual-e5-small",
        reranker_model="BAAI/bge-reranker-v2-m3",
        collection=E5_COLLECTION,
        qdrant_mode="local",
        qdrant_path=str(E5_QDRANT_DIR),
        candidate_top_k=20,
        final_top_k=5,
        embedding_device="cpu",
        reranker_device="cpu",
    )
    return RetrievalEngine(config=cfg)


def build_minilm_engine() -> RetrievalEngine:
    cfg = RetrievalConfig(
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        reranker_model="BAAI/bge-reranker-v2-m3",
        collection=MINILM_COLLECTION,
        qdrant_mode="local",
        qdrant_path=str(MINILM_QDRANT_DIR),
        candidate_top_k=30,
        final_top_k=5,
        reranker_max_length=512,
        embedding_device="cpu",
        reranker_device="cpu",
    )
    return RetrievalEngine(config=cfg)


def _make_fake_request(engine: RetrievalEngine) -> Any:
    app_state = SimpleNamespace(retrieval_engine=engine)
    return SimpleNamespace(app=SimpleNamespace(state=app_state), headers={})


def invoke_state3_chat(
    engine: RetrievalEngine,
    case: dict[str, Any],
    *,
    workspace_id: str = E5_WORKSPACE,
    corpus_id: str = E5_CORPUS,
) -> dict[str, Any]:
    req = _make_fake_request(engine)
    hist_raw = case.get("conversation_history") or []
    turns = [ChatTurn(role=t["role"], content=t["content"]) for t in hist_raw]
    body = ChatRequest(
        query=case["query"],
        workspace_id=workspace_id,
        corpus_id=corpus_id,
        history=turns,
    )
    metrics = StudyMetrics()
    tok = study_metrics.set(metrics)

    async def _run():
        async with study_request_budget("chat"):
            plan, coverage = await retrieve_for_study(body, req)
            resp = build_chat_response(plan.query, coverage.passages, plan.intent, coverage=coverage)
            return plan, coverage, resp

    try:
        plan, coverage, resp = asyncio.run(_run())
    finally:
        study_metrics.reset(tok)

    packed_ids: list[str] = []
    cit_map: dict[int, str] = {}
    retrieved_chunks: list[dict[str, Any]] = []
    for idx, p in enumerate(coverage.passages, start=1):
        cid = str(p.get("chunk_id") or f"p_{idx}")
        packed_ids.append(cid)
        cit_map[idx] = cid
        retrieved_chunks.append({
            "chunk_id": cid,
            "rank": idx,
            "retrieval_score": p.get("rrf_score") or p.get("score"),
            "reranker_score": p.get("reranker_score"),
            "filename": str(p.get("filename") or ""),
            "page": int(p.get("page") or 0),
            "packed": True,
            "excerpt": " ".join(str(p.get("text") or "").split())[:500],
        })

    cits = []
    ev_excerpts = []
    for c in resp.citations:
        cd = c.model_dump()
        lbl = cd.get("label")
        if lbl is not None and int(lbl) in cit_map:
            cd["chunk_id"] = cit_map[int(lbl)]
        cits.append(cd)
        ev_excerpts.append({"label": lbl, "filename": cd.get("filename"), "page": cd.get("page"), "snippet": cd.get("snippet")})

    tok_sum = _sum_token_usage(metrics.token_usage)
    if tok_sum["total_tokens"] > 0:
        time.sleep(22.0)
    return {
        "http_status": 200,
        "rewritten_query": plan.query if plan.query != case["query"] else None,
        "generation_mode": resp.generation_mode or "llm",
        "full_response": resp.answer,
        "citations": cits,
        "packed_passage_ids": packed_ids,
        "citation_to_passage_map": cit_map,
        "retrieved_chunks": retrieved_chunks,
        "evidence_excerpts": ev_excerpts,
        "error": resp.generation_error,
        "provider_token_usage": tok_sum,
    }


def invoke_state3_quiz(
    engine: RetrievalEngine,
    case: dict[str, Any],
    *,
    workspace_id: str = E5_WORKSPACE,
    corpus_id: str = E5_CORPUS,
    disable_deterministic: bool = False,
) -> dict[str, Any]:
    req = _make_fake_request(engine)
    body = QuizRequest(
        topic=case["topic"],
        num_questions=int(case.get("num_questions", 5)),
        workspace_id=workspace_id,
        corpus_id=corpus_id,
    )
    metrics = StudyMetrics()
    tok = study_metrics.set(metrics)

    async def _run():
        async with study_request_budget("quiz"):
            topic, evidence, empty = await retrieve_for_quiz(body, req)
            concept_names = await resolve_quiz_concepts(body, req) if evidence and not empty else []
            resp = generate_quiz(
                topic,
                evidence,
                num_questions=body.num_questions,
                workspace_empty=empty,
                concept_names=concept_names or None,
            )
            return resp

    orig_det = _quiz_gen_mod.build_deterministic_questions
    if disable_deterministic:
        _quiz_gen_mod.build_deterministic_questions = lambda *a, **kw: []
    try:
        resp = asyncio.run(_run())
    finally:
        _quiz_gen_mod.build_deterministic_questions = orig_det
        study_metrics.reset(tok)

    q_list = []
    for idx, q in enumerate(resp.questions, start=1):
        qd = q.model_dump()
        is_det = idx <= int(metrics.deterministic_verified)
        ev_list = qd.get("evidence") or [{"label": s, "source": "topic_evidence"} for s in (qd.get("sources") or [1])]
        q_list.append({
            "question_index": idx,
            "question": qd["question"],
            "options": qd["options"],
            "correct_index": qd["correct_index"],
            "explanation": qd["explanation"],
            "supporting_evidence": ev_list,
            "citations": ev_list,
            "generation_origin": "deterministic" if is_det else "llm",
            "deterministic_solver_type": "quiz_solvers_template" if is_det else None,
            "deterministic_live_verified": True if is_det else None,
        })

    tok_sum = _sum_token_usage(metrics.token_usage)
    if tok_sum["total_tokens"] > 0:
        time.sleep(22.0)
    return {
        "http_status": 200,
        "questions": q_list,
        "rejected_questions": [],
        "refill_attempts": int(metrics.content_retries),
        "generation_error": resp.generation_error,
        "provider_calls": max(1, int(metrics.provider_calls)) if tok_sum["total_tokens"] > 0 else 0,
        "provider_token_usage": tok_sum,
    }


def invoke_state3_roadmap(
    engine: RetrievalEngine,
    case: dict[str, Any],
    *,
    workspace_id: str = E5_WORKSPACE,
    corpus_id: str = E5_CORPUS,
) -> dict[str, Any]:
    req = _make_fake_request(engine)
    body = RoadmapRequest(
        topic=case["goal"],
        workspace_id=workspace_id,
        corpus_id=corpus_id,
    )
    metrics = StudyMetrics()
    tok = study_metrics.set(metrics)

    async def _run():
        async with study_request_budget("revision"):
            evidence, has_documents = await inventory_for_roadmap(body, req)
            return generate_roadmap(body.topic, evidence, has_documents=has_documents)

    try:
        resp = asyncio.run(_run())
    finally:
        study_metrics.reset(tok)

    tok_sum = _sum_token_usage(metrics.token_usage)
    if tok_sum["total_tokens"] > 0:
        time.sleep(22.0)
    return {
        "http_status": 200,
        "items": [it.model_dump(mode="json") for it in (resp.items or [])],
        "citations": [c.model_dump(mode="json") for c in (resp.citations or [])],
        "warnings": list(resp.warnings or []),
        "uncovered_topics": list(resp.uncovered_topics or []),
        "generation_mode": resp.generation_mode or "llm",
        "generation_error": resp.generation_error,
        "provider_calls": max(1, int(metrics.provider_calls)) if tok_sum["total_tokens"] > 0 else 0,
        "provider_token_usage": tok_sum,
    }


def invoke_ragchecker_llm(case: dict[str, Any]) -> dict[str, Any]:
    """Claim-level LLM entailment judge (openai/gpt-oss-120b, temperature=0.0) for RAGChecker 12-case sample."""
    api_key = os.environ.get("GROQ_API_KEY") or settings.GROQ_API_KEY
    model = os.environ.get("GROQ_MODEL") or settings.LLM_MODEL or "openai/gpt-oss-120b"
    sys_prompt = (
        "You are a strict RAG faithfulness and ground-truth recall evaluator. "
        "Decompose the candidate answer into atomic factual claims (3-8 claims). "
        "For each claim, judge whether it is strictly entailed by the provided retrieved passages "
        "(entailment_verdict: 'entailed', 'neutral', or 'contradicted') and whether it aligns with/covers "
        "the reference ground truth (ground_truth_covered: true/false). "
        "Return ONLY valid JSON with keys: claims (list of {claim_id, claim_text, relevant_context_chunk_ids, "
        "entailment_verdict, ground_truth_covered, judge_rationale}), faithfulness_score (0..1), ground_truth_recall_score (0..1)."
    )
    user_payload = json.dumps({
        "case_id": case["case_id"],
        "query": case["query"],
        "reference_answer": case["reference_answer"],
        "candidate_answer": case["candidate_answer"],
        "retrieved_passages": case["retrieved_passages"],
    }, ensure_ascii=False)
    with openai.OpenAI(api_key=api_key, timeout=60, max_retries=0, base_url=settings.GROQ_BASE_URL) as client:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_payload},
            ],
            temperature=0.0,
            max_completion_tokens=2048,
            response_format={"type": "json_object"},
            extra_body={"reasoning_effort": "low"},
        )
    usage = resp.usage
    tok_usage = {
        "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
        "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
        "total_tokens": int(getattr(usage, "total_tokens", 0) or 0),
    }
    parsed = json.loads(resp.choices[0].message.content or "{}")
    raw_claims = parsed.get("claims") or []
    clean_claims = []
    for i, cl in enumerate(raw_claims, start=1):
        verdict = str(cl.get("entailment_verdict") or "unverified").strip().lower()
        if verdict not in {"entailed", "neutral", "contradicted", "unverified"}:
            verdict = "unverified"
        clean_claims.append({
            "claim_id": str(cl.get("claim_id") or f"C{i}"),
            "claim_text": str(cl.get("claim_text") or "N/A").strip() or "N/A",
            "relevant_context_chunk_ids": [str(x) for x in (cl.get("relevant_context_chunk_ids") or [])],
            "entailment_verdict": verdict,
            "ground_truth_covered": bool(cl.get("ground_truth_covered")) if cl.get("ground_truth_covered") is not None else None,
            "judge_rationale": str(cl.get("judge_rationale") or "").strip(),
        })
    if not clean_claims:
        clean_claims = [{
            "claim_id": "C1",
            "claim_text": "Candidate abstained or produced no verifiable factual claims.",
            "relevant_context_chunk_ids": [],
            "entailment_verdict": "unverified",
            "ground_truth_covered": False,
            "judge_rationale": "Empty claim list returned by judge.",
        }]
    entailed_n = sum(1 for c in clean_claims if c["entailment_verdict"] == "entailed")
    faith = float(parsed.get("faithfulness_score")) if parsed.get("faithfulness_score") is not None else round(entailed_n / len(clean_claims), 4)
    gt_rec = float(parsed.get("ground_truth_recall_score")) if parsed.get("ground_truth_recall_score") is not None else 0.0
    time.sleep(22.0)
    return {
        "judge_model": model,
        "judge_config": {"temperature": 0.0, "reasoning_effort": "low"},
        "claims": clean_claims,
        "faithfulness_score": max(0.0, min(1.0, faith)),
        "ground_truth_recall_score": max(0.0, min(1.0, gt_rec)),
        "provider_token_usage": tok_usage,
    }


def main() -> int:
    LIVE_OUT.mkdir(parents=True, exist_ok=True)
    opt_b_cfg = json.loads(OPTION_B_PATH.read_text(encoding="utf-8"))
    hb = opt_b_cfg["hard_budget_limits"]
    ledger = State4BudgetLedger(
        LEDGER_PATH,
        max_total_tokens=int(hb["total_tokens_including_reserve"]),
        max_total_calls=int(hb["max_provider_calls"]),
        daily_utc_token_cap=int(hb["max_daily_utc_tokens"]),
        task_caps=dict(hb["task_caps"]),
        max_concurrent_workers=int(hb["max_concurrent_workers"]),
    )

    print("=== 0. PREFLIGHT GROQ QUOTA PROBE ===", flush=True)
    probe = run_preflight_probe(ledger)
    print("  Preflight:", probe, flush=True)

    print("=== 1. HTTP EDGE CASES (0 GROQ TOKENS) ===", flush=True)
    http_res = run_http_edge_cases()
    print("  HTTP Edge:", http_res, flush=True)

    print("=== 2. LOADING FROZEN STATE 3 E5-SMALL + BGE-RERANKER ENGINE ===", flush=True)
    engine = build_e5_engine()
    runner = State4EvaluationRunner(
        run_id="s4_live_optb_s3_20261206",
        system_arm="state3_e5_frozen",
        executable_code_sha=S3_CODE_SHA,
        doc_commit_sha=S3_DOC_SHA,
        retrieval_config={
            "embedding": "intfloat/multilingual-e5-small",
            "reranker": "BAAI/bge-reranker-v2-m3",
            "collection": E5_COLLECTION,
            "workspace_id": E5_WORKSPACE,
            "corpus_id": E5_CORPUS,
            "chunking": "recursive_512_100",
        },
        output_dir=LIVE_OUT,
        ledger=ledger,
        dataset_manifest_path=MANIFEST_PATH,
        allow_mock_unvalidated=False,
        allow_partial_confirmed_eligibility=True,
    )

    # Load datasets
    ho20_raw = _load_jsonl(DATASETS_DIR / "heldout_20_v2.jsonl")
    q40_raw = _load_jsonl(DATASETS_DIR / "benchmark_40_v3.jsonl")
    rob27_raw = _load_jsonl(DATASETS_DIR / "robustness_v3.jsonl")
    opt_b = json.loads(OPTION_B_PATH.read_text(encoding="utf-8"))

    ho20_cases = [
        {
            "case_id": r["query_id"],
            "query": r["query"],
            "expected_answer": r.get("reference_answer_v2"),
            "mandatory_knowledge_units": _format_kus(r.get("required_knowledge_units_v2") or r.get("required_knowledge_units")),
        }
        for r in ho20_raw
    ]
    q40_cases = [
        {
            "case_id": r["query_id"],
            "query": r["query"],
            "expected_answer": r.get("reference_answer_v3"),
            "mandatory_knowledge_units": _format_kus(r.get("required_knowledge_units_v3") or r.get("required_knowledge_units")),
        }
        for r in q40_raw
    ]
    rob27_cases = [
        {
            "case_id": r["case_id"],
            "query": r.get("sent_input") or r.get("query"),
            "conversation_history": r.get("conversation_history") or [],
            "expected_answer": r.get("expected_answer"),
            "mandatory_knowledge_units": _format_kus(r.get("required_knowledge_units")),
        }
        for r in rob27_raw
    ]
    quiz_cases = [
        {
            "case_id": f"QZ_S4_{i:02d}_{t.replace(' ', '_')}" + ("_R2" if i == 1 else ""),
            "topic": t,
            "num_questions": 5,
        }
        for i, t in enumerate(opt_b["frozen_task5_quiz_matrix"]["eight_topics_ab"], start=1)
    ]

    print("=== 3. PRIORITY 1: STATE 3 HELD-OUT 20Q CHAT (HO4-01..HO4-20) ===", flush=True)
    r_ho = runner.run_chat_cases(
        ho20_cases,
        invoke_chat=lambda c: invoke_state3_chat(engine, c),
        estimated_tokens_per_case=2500,
    )
    print("  HO20 result:", r_ho, flush=True)
    print("  Ledger snap:", ledger.snapshot(), flush=True)

    print("=== 4. PRIORITY 2: STATE 3 BENCHMARK 40Q (Q002..Q040) + ROBUSTNESS 27 (UNTIL 80k UTC CAP) ===", flush=True)
    r_q40 = runner.run_chat_cases(
        q40_cases + rob27_cases,
        invoke_chat=lambda c: invoke_state3_chat(engine, c),
        estimated_tokens_per_case=2500,
    )
    print("  Q40+Rob result:", r_q40, flush=True)
    print("  Ledger snap:", ledger.snapshot(), flush=True)

    if not r_q40["halted"]:
        print("=== 4B. PRIORITY 2B: STATE 2 PAIRED SUBSET (35 CASES, state2_minilm_frozen) ===", flush=True)
        s2_spec = opt_b["frozen_state2_paired_subset_35"]
        s2_ids = list(s2_spec["heldout_20"]) + list(s2_spec["benchmark_40_subset_10"]) + list(s2_spec["robustness_subset_5"])
        all_cases_by_id = {c["case_id"]: c for c in (ho20_cases + q40_cases + rob27_cases)}
        s2_cases = [all_cases_by_id[cid] for cid in s2_ids if cid in all_cases_by_id]
        s2_engine = build_minilm_engine()
        s2_runner = State4EvaluationRunner(
            run_id="s4_live_optb_s2_paired_20261208",
            system_arm="state2_minilm_frozen",
            executable_code_sha=S2_CODE_SHA,
            doc_commit_sha=S2_CODE_SHA,
            retrieval_config={
                "embedding": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                "reranker": "BAAI/bge-reranker-v2-m3",
                "collection": MINILM_COLLECTION,
                "workspace_id": MINILM_WORKSPACE,
                "corpus_id": MINILM_CORPUS,
                "candidate_top_k": 30,
                "reranker_max_length": 512,
                "chunking": "recursive_512_100",
            },
            output_dir=LIVE_OUT,
            ledger=ledger,
            dataset_manifest_path=MANIFEST_PATH,
            allow_mock_unvalidated=False,
            allow_partial_confirmed_eligibility=True,
        )
        r_s2 = s2_runner.run_chat_cases(
            s2_cases,
            invoke_chat=lambda c: invoke_state3_chat(s2_engine, c, workspace_id=MINILM_WORKSPACE, corpus_id=MINILM_CORPUS),
            estimated_tokens_per_case=2500,
        )
        print("  S2 Paired 35 result:", r_s2, flush=True)
        print("  Ledger snap:", ledger.snapshot(), flush=True)

        if not r_s2["halted"]:
            print("=== 4C. PRIORITY 2C: RAGCHECKER 12-CASE SAMPLE (state3_e5_frozen) ===", flush=True)
            rc_spec = opt_b["frozen_ragchecker_sample_12"]
            rc_ids = list(rc_spec["benchmark_40_8"]) + list(rc_spec["heldout_20_4"])
            s3_chat_rows = {
                r["case_id"]: r
                for r in _load_jsonl(LIVE_OUT / "chat_state3_e5_frozen.jsonl")
                if r.get("status") == "completed"
            }
            rc_cases = []
            for cid in rc_ids:
                cr = s3_chat_rows.get(cid)
                if not cr:
                    continue
                rc_cases.append({
                    "case_id": cid,
                    "query": cr["original_query"],
                    "reference_answer": cr.get("expected_answer") or "",
                    "candidate_answer": cr.get("full_response") or "",
                    "retrieved_passages": [
                        {"chunk_id": ch["chunk_id"], "excerpt": ch["excerpt"]}
                        for ch in (cr.get("retrieved_chunks") or [])[:6]
                    ],
                })
            try:
                r_rc = runner.run_ragchecker_cases(
                    rc_cases,
                    invoke_judge=invoke_ragchecker_llm,
                    estimated_tokens_per_case=3500,
                )
                print("  RAGChecker 12 result:", r_rc, flush=True)
            except BudgetCapError as exc:
                print(f"  RAGChecker halted cleanly on budget cap: {exc}", flush=True)
            print("  Ledger snap:", ledger.snapshot(), flush=True)

    print("=== 5. PRIORITY 3: STATE 3 8-TOPIC HYBRID QUIZ ===", flush=True)
    r_qz = runner.run_quiz_cases(
        quiz_cases,
        invoke_quiz=lambda c: invoke_state3_quiz(engine, c),
        estimated_tokens_per_case=19000,
    )
    print("  Quiz S3 result:", r_qz, flush=True)
    print("  Ledger snap:", ledger.snapshot(), flush=True)

    provider_halted = bool(
        r_qz.get("halt_reason")
        and ("provider_quota_exceeded" in str(r_qz["halt_reason"]) or "provider_authentication" in str(r_qz["halt_reason"]))
    )

    r_s2_qz: dict[str, Any] = {"halted": True, "halt_reason": r_qz.get("halt_reason")}
    if not r_qz["halted"]:
        print("=== 5B. PRIORITY 3B: STATE 2 8-TOPIC PAIRED QUIZ (LLM-ONLY, state2_minilm_frozen) ===", flush=True)
        s2_quiz_cases = [
            {
                "case_id": f"QZ_S4_{i:02d}_{t.replace(' ', '_')}",
                "topic": t,
                "num_questions": 5,
            }
            for i, t in enumerate(opt_b["frozen_task5_quiz_matrix"]["eight_topics_ab"], start=1)
        ]
        r_s2_qz = s2_runner.run_quiz_cases(
            s2_quiz_cases,
            invoke_quiz=lambda c: invoke_state3_quiz(
                s2_engine,
                c,
                workspace_id=MINILM_WORKSPACE,
                corpus_id=MINILM_CORPUS,
                disable_deterministic=True,
            ),
            estimated_tokens_per_case=19000,
        )
        print("  Quiz S2 result:", r_s2_qz, flush=True)
        print("  Ledger snap:", ledger.snapshot(), flush=True)
        if r_s2_qz.get("halt_reason") and (
            "provider_quota_exceeded" in str(r_s2_qz["halt_reason"])
            or "provider_authentication" in str(r_s2_qz["halt_reason"])
        ):
            provider_halted = True

    r_probes: dict[str, Any] = {"halted": True, "halt_reason": r_s2_qz.get("halt_reason")}
    if not r_qz["halted"] and not r_s2_qz["halted"]:
        print("=== 5C. PRIORITY 3C: STATE 3 TRANSFERRED QUIZ PROBES (QZ_08, QZ_03_RAW_VALIDATION) ===", flush=True)
        probe_quiz_cases = [
            {"case_id": "QZ_08", "topic": "Algorithm Design Techniques", "num_questions": 5},
            {"case_id": "QZ_03_RAW_VALIDATION", "topic": "Tree, BST & AVL", "num_questions": 5},
        ]
        r_probes = runner.run_quiz_cases(
            probe_quiz_cases,
            invoke_quiz=lambda c: invoke_state3_quiz(engine, c),
            estimated_tokens_per_case=19000,
        )
        print("  Quiz Probes result:", r_probes, flush=True)
        print("  Ledger snap:", ledger.snapshot(), flush=True)
        if r_probes.get("halt_reason") and (
            "provider_quota_exceeded" in str(r_probes["halt_reason"])
            or "provider_authentication" in str(r_probes["halt_reason"])
        ):
            provider_halted = True

    if not provider_halted:
        print("=== 6. PRIORITY 4: LEGACY ROADMAP SCENARIOS (RM_02, RM_03 on state3_e5_frozen) ===", flush=True)
        roadmap_cases = [
            {"scenario_id": "RM_02", "goal": "Ôn cây: binary tree, BST, AVL, heap"},
            {"scenario_id": "RM_03", "goal": "Ôn đồ thị: biểu diễn, BFS, DFS, đường đi ngắn nhất"},
        ]
        try:
            r_rm = runner.run_roadmap_cases(
                roadmap_cases,
                invoke_roadmap=lambda c: invoke_state3_roadmap(engine, c),
                estimated_tokens_per_case=19000,
            )
            print("  Roadmap S3 result:", r_rm, flush=True)
        except BudgetCapError as exc:
            print(f"  Roadmap halted cleanly on budget cap: {exc}", flush=True)

    print("  Final Ledger snap:", json.dumps(ledger.snapshot(), ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
