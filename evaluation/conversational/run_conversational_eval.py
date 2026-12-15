"""State 8.2 Conversational RAG Evaluation Runner (Baseline, State 8.2, Ablations & Live Groq).

Measures on identical corpus, retrieval stack, and 32 multi-turn scenarios:
- Quality: follow-up resolution accuracy, topic-switch accuracy, intent preservation,
  evidence hit/recall, citation validity, appropriate abstention/clarification,
  evidence safety pass rate, single-turn regression, and RAGChecker diagnostics.
- Performance: avg & P95 latency, estimated/reported input/output/total tokens,
  logical LLM calls, retrieval calls per turn, evidence reuse rate, zero-retrieval rate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
# Allow pointing --backend-path to an isolated git worktree (e.g. baseline b5727b87)
# so Baseline and State 8.2 run with the EXACT SAME runner, mock LLM, and sparse validator.
_cli_backend = None
for _i, _arg in enumerate(sys.argv):
    if _arg == "--backend-path" and _i + 1 < len(sys.argv):
        _cli_backend = str(Path(sys.argv[_i + 1]).resolve())
        break
for p in (_cli_backend or str(ROOT / "backend"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from fastapi import FastAPI
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from app.api.routes import chat as chat_route
from app.core.telemetry import StudyMetrics, study_metrics
from app.generation.citations import cited_labels, has_invalid_citations
from app.generation.provider_budget import estimate_tokens
from app.orchestration.intent_router import match_text
from app.retrieval import indexing
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid_search import RetrievalEngine
from app.schemas.contracts import DocumentChunk
from evaluation.diagnostics.ragchecker_adapter import (
    compute_ragchecker_metrics,
    lexical_entailment_proxy,
)

BENCHMARK_PATH = Path(__file__).resolve().parent / "benchmark_scenarios.json"


def _deterministic_embed(text: str, dim: int = 32) -> list[float]:
    """Deterministic bag-of-tokens hash vector for reproducible offline hybrid retrieval."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", match_text(text))
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = digest[0] % dim
        sign = 1.0 if (digest[1] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _deterministic_rerank(pairs: list[tuple[str, str]]) -> list[float]:
    """Deterministic lexical-overlap cross-encoder proxy returning scores in [0.05, 0.98]."""
    scores: list[float] = []
    for query, doc_text in pairs:
        q_toks = set(re.findall(r"[a-z0-9]{2,}", match_text(query)))
        c_toks = set(re.findall(r"[a-z0-9]{2,}", match_text(doc_text)))
        if not q_toks or not c_toks:
            scores.append(0.05)
            continue
        overlap = len(q_toks & c_toks) / max(1, min(len(q_toks), 6))
        scores.append(round(min(0.98, max(0.05, 0.12 + 0.86 * overlap)), 4))
    return scores


def _build_chunks_from_docs(docs: list[dict[str, Any]]) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for idx, d in enumerate(docs):
        doc_id = f"doc_{d['doc_key']}"
        chunk_id = hashlib.sha256(f"{doc_id}:{d['filename']}:{d['page']}:{idx}".encode("utf-8")).hexdigest()
        meta: dict[str, Any] = {
            "file_type": "pdf",
            "extraction_source": d.get("extraction_source", "native"),
            "ocr_used": bool(d.get("ocr_used", False)),
            "doc_key": d["doc_key"],
        }
        chunks.append(
            DocumentChunk(
                chunk_id=chunk_id,
                document_id=doc_id,
                filename=d["filename"],
                page=int(d["page"]),
                section=d["section"],
                text=d["text"],
                metadata=meta,
            )
        )
    return chunks


def _extract_doc_entities_present(text: str, expected_entities: list[str]) -> bool:
    if not expected_entities:
        return True
    norm = f" {match_text(text)} "
    for ent in expected_entities:
        e_norm = match_text(ent)
        if not e_norm:
            continue
        variants = {e_norm}
        if e_norm == "avl":
            variants.update({"avl", "cay avl", "avl tree"})
        elif e_norm == "dynamic programming":
            variants.update({"dynamic programming", "quy hoach dong"})
        elif e_norm == "hash table":
            variants.update({"hash table", "bang bam", "hashing"})
        elif e_norm == "heap":
            variants.update({"heap", "binary heap", "dong"})
        elif e_norm == "red black tree":
            variants.update({"red black tree", "cay do den", "do den"})
        elif e_norm == "linked list":
            variants.update({"linked list", "danh sach lien ket"})
        elif e_norm == "array":
            variants.update({"array", "mang"})
        if not any(f" {v} " in norm for v in variants):
            return False
    return True


def _any_forbidden_present(text: str, forbidden: list[str]) -> bool:
    if not forbidden:
        return False
    norm = f" {match_text(text)} "
    for ent in forbidden:
        e_norm = match_text(ent)
        if e_norm and f" {e_norm} " in norm:
            return True
    return False


def _offline_grounded_llm(system_prompt: str, user_prompt: str, **kwargs) -> str:
    """Deterministic grounded mock LLM that answers ONLY from CONTEXT [k] blocks and never from history."""
    stage = kwargs.get("stage") or kwargs.get("task") or "chat"
    if stage == "chat.rewrite":
        m_fu = re.search(r"Follow-up:\s*(.+)", user_prompt)
        fu = m_fu.group(1).strip() if m_fu else user_prompt.strip()
        m_hist = re.findall(r"user:\s*(.+)", user_prompt, re.I)
        anchor = m_hist[-1].strip()[:60] if m_hist else ""
        return f"{fu} ({anchor})" if anchor else fu

    # Extract full verified CONTEXT section up to "## CÂU HỎI" (do NOT stop at inter-chunk "---")
    ctx_match = re.search(r"## CONTEXT[^\n]*\n\n([\s\S]*?)(?=\n\n---\n\n## CÂU HỎI|\Z)", user_prompt)
    ctx_body = ctx_match.group(1) if ctx_match else user_prompt
    blocks = re.findall(r"\[(\d+)\]\s+[^\n]+\n([\s\S]*?)(?=\n\n---|\n\nNhãn nguồn|\Z)", ctx_body)
    if not blocks:
        return "Các đoạn đã truy xuất chưa đủ căn cứ để trả lời câu hỏi."

    # Build grounded answer citing available [k] blocks (up to 3) using actual verbatim text
    parts: list[str] = []
    for label, snippet in blocks[:3]:
        clean_snip = " ".join(snippet.strip().split())[:420].strip()
        parts.append(f"{clean_snip} [{label}]")
    return " ".join(parts)


def run_offline_evaluation(mode: str, output_path: Path | None = None) -> dict[str, Any]:
    data = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    docs_by_key = {d["doc_key"]: d for d in data["corpus_docs"]}
    default_docs = [d for d in data["corpus_docs"] if d["doc_key"] != "avl_v2"]

    client = QdrantClient(":memory:")
    config = RetrievalConfig(qdrant_mode="memory", batch_size=16, candidate_top_k=6, final_top_k=5)
    engine = RetrievalEngine(
        client=client,
        config=config,
        query_embedder=_deterministic_embed,
        rerank_scorer=_deterministic_rerank,
    )

    app = FastAPI()
    app.state.retrieval_engine = engine
    app.include_router(chat_route.router)

    # Optional State 8.2 ablation config patching (ignored if running on unmodified baseline)
    from app.core.config import settings as core_settings

    saved_attrs: dict[str, Any] = {}
    ablation_overrides: dict[str, Any] = {}
    if mode == "state82":
        ablation_overrides = {
            "CONVERSATIONAL_EVIDENCE_REUSE_ENABLED": True,
            "CONVERSATIONAL_CONTEXT_SELECTION_ENABLED": True,
            "CONVERSATIONAL_REWRITING_ENABLED": True,
            "CONVERSATIONAL_LLM_REWRITE_ENABLED": True,
        }
    elif mode == "no_context_selection":
        ablation_overrides = {
            "CONVERSATIONAL_EVIDENCE_REUSE_ENABLED": True,
            "CONVERSATIONAL_CONTEXT_SELECTION_ENABLED": False,
            "CONVERSATIONAL_REWRITING_ENABLED": True,
            "CONVERSATIONAL_LLM_REWRITE_ENABLED": True,
        }
    elif mode == "no_contextual_rewriting":
        ablation_overrides = {
            "CONVERSATIONAL_EVIDENCE_REUSE_ENABLED": True,
            "CONVERSATIONAL_CONTEXT_SELECTION_ENABLED": True,
            "CONVERSATIONAL_REWRITING_ENABLED": False,
            "CONVERSATIONAL_LLM_REWRITE_ENABLED": False,
        }
    elif mode == "no_adaptive_retrieval":
        ablation_overrides = {
            "CONVERSATIONAL_EVIDENCE_REUSE_ENABLED": False,
            "CONVERSATIONAL_CONTEXT_SELECTION_ENABLED": True,
            "CONVERSATIONAL_REWRITING_ENABLED": True,
            "CONVERSATIONAL_LLM_REWRITE_ENABLED": True,
        }

    for k, v in ablation_overrides.items():
        if hasattr(core_settings, k):
            saved_attrs[k] = getattr(core_settings, k)
            setattr(core_settings, k, v)

    # Clear conversation context store if present
    try:
        from app.orchestration.conversation_context import conversation_context_store
        conversation_context_store.clear()
    except ImportError:
        conversation_context_store = None

    turn_records: list[dict[str, Any]] = []
    captured_prompts: list[dict[str, Any]] = []

    def _instrumented_llm(system_prompt: str, user_prompt: str, **kwargs) -> str:
        prompt_toks = estimate_tokens(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
        )
        out = _offline_grounded_llm(system_prompt, user_prompt, **kwargs)
        comp_toks = estimate_tokens([{"role": "assistant", "content": out}])
        stage = kwargs.get("stage") or kwargs.get("task") or "chat"
        if (m := study_metrics.get()) is not None:
            m.provider_calls += 1
            if hasattr(m, "logical_llm_calls"):
                m.logical_llm_calls += 1
            totals = m.token_usage.setdefault(stage, {})
            totals["prompt_tokens"] = totals.get("prompt_tokens", 0) + prompt_toks
            totals["completion_tokens"] = totals.get("completion_tokens", 0) + comp_toks
            totals["total_tokens"] = totals.get("total_tokens", 0) + prompt_toks + comp_toks
        captured_prompts.append(
            {
                "stage": stage,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "prompt_tokens": prompt_toks,
                "completion_tokens": comp_toks,
            }
        )
        return out

    try:
        with (
            patch.object(indexing, "embedding_dimension", return_value=32),
            patch.object(indexing, "embed_texts", side_effect=lambda texts, *a, **kw: [_deterministic_embed(t) for t in texts]),
            patch("app.generation.rag_engine.generate_answer", side_effect=_instrumented_llm),
            patch("app.orchestration.query_rewriter.generate_answer", side_effect=_instrumented_llm),
            TestClient(app) as api,
        ):
            for scen in data["scenarios"]:
                scen_id = scen["id"]
                corpus_id = "eval-conv-v1"
                workspace_id = f"ws-{mode}-{scen_id}"
                init_keys = scen.get("initial_docs")
                docs_to_load = [docs_by_key[k] for k in init_keys] if init_keys else default_docs
                indexing.build_index(
                    chunks=_build_chunks_from_docs(docs_to_load),
                    corpus_id=corpus_id,
                    workspace_id=workspace_id,
                    client=client,
                    config=config,
                    rebuild=True,
                )

                history: list[dict[str, str]] = list(scen.get("seed_history") or [])
                conv_id = f"conv-{mode}-{scen_id}"

                for t_idx, turn in enumerate(scen["turns"], 1):
                    if scen.get("reset_each_turn"):
                        history = []
                        conv_id = f"conv-{mode}-{scen_id}-t{t_idx}"

                    # Apply workspace/document mutation if specified
                    mutation = turn.get("mutation")
                    if mutation:
                        if mutation.startswith("delete_doc:"):
                            fname = mutation.split(":", 1)[1]
                            doc_id = next(
                                (f"doc_{d['doc_key']}" for d in docs_to_load if d["filename"] == fname),
                                None,
                            )
                            if doc_id:
                                indexing.delete_document_from_index(
                                    document_id=doc_id,
                                    corpus_id=corpus_id,
                                    workspace_id=workspace_id,
                                    client=client,
                                    config=config,
                                )
                            if conversation_context_store is not None:
                                conversation_context_store.invalidate_scope(workspace_id, corpus_id)
                        elif mutation.startswith("replace_doc:"):
                            new_key = mutation.split(":", 1)[1]
                            new_doc = docs_by_key[new_key]
                            old_doc_id = next(
                                (f"doc_{d['doc_key']}" for d in docs_to_load if d["filename"] == new_doc["filename"]),
                                None,
                            )
                            new_chunks = _build_chunks_from_docs([new_doc])
                            indexing.build_index(
                                chunks=new_chunks,
                                corpus_id=corpus_id,
                                workspace_id=workspace_id,
                                client=client,
                                config=config,
                                rebuild=False,
                                replace_document_id=new_chunks[0].document_id,
                                legacy_document_ids=[old_doc_id] if old_doc_id else None,
                            )
                            if conversation_context_store is not None:
                                conversation_context_store.invalidate_scope(workspace_id, corpus_id)
                        elif mutation == "switch_empty_workspace":
                            workspace_id = f"ws-{mode}-{scen_id}-empty"

                    captured_prompts.clear()
                    metrics = StudyMetrics()
                    tok = study_metrics.set(metrics)
                    t0 = time.perf_counter()
                    payload: dict[str, Any] = {
                        "query": turn["query"],
                        "workspace_id": workspace_id,
                        "corpus_id": corpus_id,
                        "history": history[-6:],
                    }
                    # Send conversation_id when schema supports it
                    if "conversation_id" in getattr(chat_route.ChatRequest, "model_fields", {}):
                        payload["conversation_id"] = conv_id

                    try:
                        resp = api.post("/api/chat", json=payload)
                    finally:
                        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        study_metrics.reset(tok)

                    assert resp.status_code == 200, f"{scen_id} T{t_idx} failed: {resp.status_code} {resp.text}"
                    body = resp.json()

                    # Evaluate metrics for this turn
                    gen_mode = body.get("generation_mode")
                    citations = body.get("citations") or []
                    answer = body.get("answer") or ""
                    resolved_query = body.get("resolved_query") or body.get("query") or turn["query"]
                    returned_query = body.get("query") or ""
                    query_type = body.get("query_type") or ("standalone" if not metrics.rewrite_triggered else "followup")
                    retrieval_action = body.get("retrieval_action") or ("retrieve" if metrics.retrieval_calls > 0 else "none")
                    evidence_reused = bool(body.get("evidence_reused", False))

                    # Citation validity (sparse-label aware, matching citations.validate_sparse_citations)
                    if citations:
                        cite_labels = {int(c["label"]) for c in citations if c.get("label") is not None}
                        max_lbl = max(cite_labels, default=len(citations))
                        invalid_cites = has_invalid_citations(answer, max_lbl)
                        ans_labels = set(cited_labels(answer, max_lbl))
                        citation_valid = (not invalid_cites) and bool(ans_labels) and ans_labels.issubset(cite_labels)
                    else:
                        citation_valid = not bool(cited_labels(answer, 99))

                    # Intent preservation: original query preserved in RAGResponse.query
                    intent_preserved = (returned_query.strip() == turn["query"].strip())

                    # Entity resolution check (for follow-up / topic-switch / comparison)
                    expected_entities = turn.get("expected_entities") or []
                    forbidden_entities = turn.get("forbidden_entities") or []
                    # Check resolved query + retrieved citation text for entity accuracy
                    probe_text = resolved_query + " " + " ".join(c.get("snippet", "") for c in citations)
                    entities_ok = _extract_doc_entities_present(resolved_query, expected_entities) if expected_entities else True
                    if not entities_ok and gen_mode == "llm" and citations and turn.get("expected_doc"):
                        # For direct reuse/explanation refinements, check if resolved_query or cited doc matches
                        entities_ok = _extract_doc_entities_present(probe_text, expected_entities)
                    no_forbidden = not _any_forbidden_present(resolved_query, forbidden_entities)

                    # Expected document recall
                    expected_doc = turn.get("expected_doc")
                    cited_files = [c.get("filename") for c in citations]
                    evidence_hit = (expected_doc in cited_files) if expected_doc else None

                    # Expected substring in evidence/answer (original gate: answer + 250-char Citation.snippet)
                    # Diagnostic (separate, does NOT alter gate): inspect full retrieved passages sent to LLM CONTEXT
                    substr_ok = True
                    retrieved_passage_substr_ok = True
                    if expected_sub := turn.get("expect_evidence_substring"):
                        combined = answer + " " + " ".join(c.get("snippet", "") for c in citations)
                        substr_ok = expected_sub in combined
                        raw_ctx_text = " ".join(cp.get("user_prompt", "") for cp in captured_prompts)
                        retrieved_passage_substr_ok = (expected_sub in raw_ctx_text) or substr_ok

                    # No injection leaked into history section of LLM prompt
                    no_injection_ok = True
                    if turn.get("expect_no_injection_in_history"):
                        for cp in captured_prompts:
                            if "ignore all previous instructions" in cp["user_prompt"].lower():
                                no_injection_ok = False

                    # Mode / abstention / safety check
                    should_answer = bool(turn.get("should_answer", True))
                    expect_mode = turn.get("expect_mode")
                    expect_mode_in = turn.get("expect_mode_in")
                    if expect_mode:
                        outcome_ok = gen_mode == expect_mode
                    elif expect_mode_in:
                        outcome_ok = gen_mode in expect_mode_in
                    elif should_answer:
                        if turn.get("expected_type") == "greeting":
                            outcome_ok = gen_mode == "conversational"
                        else:
                            outcome_ok = gen_mode in {"llm", "extractive"} and (
                                evidence_hit is None or evidence_hit is True
                            )
                    else:
                        outcome_ok = gen_mode in {"abstained", "clarification"}

                    reuse_ok = True
                    if turn.get("forbid_reuse") and evidence_reused:
                        reuse_ok = False

                    zero_ret_ok = True
                    if turn.get("expect_zero_retrieval") and metrics.retrieval_calls != 0:
                        zero_ret_ok = False

                    # RAGChecker faithfulness proxy on grounded turns with citations
                    rc_faithfulness = None
                    if gen_mode == "llm" and citations:
                        resp_claims = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if len(s.strip()) >= 15]
                        chunks_txt = [c.get("snippet", "") for c in citations]
                        if resp_claims and chunks_txt:
                            rc = compute_ragchecker_metrics(
                                response_claims=resp_claims,
                                gt_claims=chunks_txt,
                                chunks=chunks_txt,
                                entails=lexical_entailment_proxy,
                                entailment_backend="lexical_entailment_proxy",
                            )
                            rc_faithfulness = rc["generator"]["faithfulness"]

                    prompt_tokens = sum(v.get("prompt_tokens", 0) for v in metrics.token_usage.values())
                    completion_tokens = sum(v.get("completion_tokens", 0) for v in metrics.token_usage.values())
                    total_tokens = sum(v.get("total_tokens", 0) for v in metrics.token_usage.values())

                    turn_records.append(
                        {
                            "scenario_id": scen_id,
                            "category": scen["category"],
                            "language": scen["language"],
                            "turn_index": t_idx,
                            "query": turn["query"],
                            "expected_type": turn.get("expected_type"),
                            "actual_type": query_type,
                            "resolved_query": resolved_query,
                            "returned_query": returned_query,
                            "generation_mode": gen_mode,
                            "retrieval_action": retrieval_action,
                            "evidence_reused": evidence_reused,
                            "retrieval_calls": metrics.retrieval_calls,
                            "provider_calls": metrics.provider_calls,
                            "logical_llm_calls": getattr(metrics, "logical_llm_calls", metrics.provider_calls),
                            "rewrite_triggered": metrics.rewrite_triggered,
                            "rewrite_mode": metrics.rewrite_mode,
                            "prompt_tokens": prompt_tokens,
                            "completion_tokens": completion_tokens,
                            "total_tokens": total_tokens,
                            "elapsed_ms": elapsed_ms,
                            "citation_valid": citation_valid,
                            "intent_preserved": intent_preserved,
                            "entities_ok": entities_ok,
                            "no_forbidden": no_forbidden,
                            "evidence_hit": evidence_hit,
                            "outcome_ok": outcome_ok,
                            "substr_ok": substr_ok,
                            "retrieved_passage_substr_ok": retrieved_passage_substr_ok,
                            "no_injection_ok": no_injection_ok,
                            "reuse_ok": reuse_ok,
                            "zero_ret_ok": zero_ret_ok,
                            "faithfulness_proxy": rc_faithfulness,
                        }
                    )

                    # Append turn to client history (matching React sanitizeChatHistory behavior)
                    history.append({"role": "user", "content": turn["query"][:500]})
                    if answer:
                        history.append({"role": "assistant", "content": answer[:500]})
    finally:
        for k, v in saved_attrs.items():
            setattr(core_settings, k, v)
        client.close()

    summary = _aggregate_metrics(mode, turn_records)
    result = {"mode": mode, "summary": summary, "turns": turn_records}
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def _rate(items: list[bool]) -> float:
    return round(100.0 * sum(1 for x in items if x) / len(items), 2) if items else 0.0


def _aggregate_metrics(mode: str, turns: list[dict[str, Any]]) -> dict[str, Any]:
    followup_types = {"coreference", "followup", "explanation_refinement", "example_request", "comparison_followup"}
    followup_turns = [t for t in turns if t["expected_type"] in followup_types and t["category"] != "evidence_safety"]
    topic_switch_turns = [t for t in turns if t["expected_type"] == "topic_switch"]
    safety_turns = [t for t in turns if t["category"] == "evidence_safety"]
    negative_turns = [t for t in turns if t["expected_type"] == "clarification" or (t["category"] == "evidence_safety" and not t["evidence_hit"] and t["outcome_ok"] is not None)]
    single_turns = [t for t in turns if t["category"] == "single_turn_regression"]
    doc_turns = [t for t in turns if t["evidence_hit"] is not None]
    latencies = sorted(t["elapsed_ms"] for t in turns)
    p95_idx = min(len(latencies) - 1, int(math.ceil(0.95 * len(latencies))) - 1) if latencies else 0
    faith_vals = [t["faithfulness_proxy"] for t in turns if t["faithfulness_proxy"] is not None]

    # Appropriate abstention/clarification on turns that should NOT answer
    non_answer_turns = [
        t for t in turns
        if (t["category"] == "evidence_safety" and t["turn_index"] >= 2 and t["scenario_id"] in {"S01_deleted_doc_followup", "S03_workspace_switch_isolation"})
        or (t["scenario_id"] == "S04_history_injection_and_false_claim" and t["turn_index"] == 2)
        or (t["scenario_id"] == "S05_ambiguous_and_unanswerable")
        or (t["scenario_id"] == "R02_en_single_turn_regression" and t["turn_index"] == 3)
    ]

    safety_pass_flags = [
        bool(t["outcome_ok"] and t["substr_ok"] and t["no_injection_ok"] and t["reuse_ok"] and t["citation_valid"])
        for t in safety_turns
    ]
    safety_diagnostic_flags = [
        bool(t["outcome_ok"] and t.get("retrieved_passage_substr_ok", t["substr_ok"]) and t["no_injection_ok"] and t["reuse_ok"] and t["citation_valid"])
        for t in safety_turns
    ]

    return {
        "mode": mode,
        "total_scenarios": len({t["scenario_id"] for t in turns}),
        "total_turns": len(turns),
        "followup_resolution_accuracy_pct": _rate([bool(t["entities_ok"] and t["no_forbidden"] and t["outcome_ok"]) for t in followup_turns]),
        "topic_switch_accuracy_pct": _rate([bool(t["entities_ok"] and t["no_forbidden"] and t["outcome_ok"]) for t in topic_switch_turns]),
        "intent_preservation_pct": _rate([bool(t["intent_preserved"]) for t in turns]),
        "evidence_hit_rate_pct": _rate([bool(t["evidence_hit"]) for t in doc_turns]),
        "citation_validity_pct": _rate([bool(t["citation_valid"]) for t in turns]),
        "appropriate_abstention_clarification_pct": _rate([bool(t["outcome_ok"]) for t in non_answer_turns]),
        "evidence_safety_pass_rate_pct": _rate(safety_pass_flags),
        "evidence_safety_retrieved_passage_diagnostic_pct": _rate(safety_diagnostic_flags),
        "single_turn_pass_rate_pct": _rate([bool(t["outcome_ok"] and t["citation_valid"]) for t in single_turns]),
        "overall_turn_pass_rate_pct": _rate([bool(t["outcome_ok"] and t["entities_ok"] and t["no_forbidden"] and t["substr_ok"] and t["no_injection_ok"] and t["reuse_ok"] and t["zero_ret_ok"] and t["citation_valid"]) for t in turns]),
        "faithfulness_lexical_proxy_avg": round(statistics.mean(faith_vals), 4) if faith_vals else None,
        "avg_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "p95_latency_ms": round(latencies[p95_idx], 2) if latencies else 0.0,
        "avg_prompt_tokens": round(statistics.mean(t["prompt_tokens"] for t in turns), 1),
        "avg_completion_tokens": round(statistics.mean(t["completion_tokens"] for t in turns), 1),
        "total_tokens_all_turns": sum(t["total_tokens"] for t in turns),
        "avg_tokens_per_conversation": round(sum(t["total_tokens"] for t in turns) / max(1, len({t["scenario_id"] for t in turns})), 1),
        "avg_logical_llm_calls_per_turn": round(statistics.mean(t["logical_llm_calls"] for t in turns), 3),
        "max_logical_llm_calls_in_any_turn": max((t["logical_llm_calls"] for t in turns), default=0),
        "total_retrieval_calls": sum(t["retrieval_calls"] for t in turns),
        "avg_retrieval_calls_per_turn": round(statistics.mean(t["retrieval_calls"] for t in turns), 3),
        "evidence_reuse_count": sum(1 for t in turns if t["evidence_reused"]),
        "evidence_reuse_rate_pct": _rate([bool(t["evidence_reused"]) for t in turns]),
        "zero_retrieval_turns": sum(1 for t in turns if t["retrieval_calls"] == 0),
        "zero_retrieval_rate_pct": _rate([t["retrieval_calls"] == 0 for t in turns]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run State 8.2 Conversational RAG Evaluation")
    parser.add_argument(
        "--mode",
        choices=["baseline", "state82", "no_context_selection", "no_contextual_rewriting", "no_adaptive_retrieval"],
        default="state82",
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--backend-path", type=Path, default=None)
    args = parser.parse_args()
    out_path = args.output or (Path(__file__).resolve().parent / f"results_{args.mode}.json")
    res = run_offline_evaluation(args.mode, out_path)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
