"""Authoritative State 7 Live Evaluation Runner (Waves 1–3 + Wave 4 Non-Judge Tutor).

Key guarantees:
- Authoritative datasets ONLY (fail-closed if missing; ZERO synthetic fallback for Waves 1–3):
  - Wave 1 (Chat HO20): `evaluation/state4/datasets/heldout_20_v2.jsonl` (20 cases: HO4-01..HO4-20)
  - Wave 2 (Quiz): `evaluation/state4/option_b_manifest.json` -> `frozen_task5_quiz_matrix` (10 cases)
  - Wave 3 (Roadmap): `evaluation/state4/option_b_manifest.json` -> `frozen_task6_legacy_roadmap_subset` (2 cases: RM_02=Tree, RM_03=Graph)
  - Wave 4 (Non-Judge Tutor): 12 deterministic non-Judge scenarios covering all 9/9 enabled Tutor modes
    (`submission_id=None`). Judge-dependent Tutor cases remain explicitly `BLOCKED_PENDING_STATE_6_5`.
- Defaults strictly to `--dry-run` (0 live LLM calls, outputs tagged `MOCKED_NOT_LIVE`).
  Live execution requires `--live --approve-live-budget --approval-token <TOKEN>` AND `LIVE_EVAL_APPROVED=1`.
- Per-provider-call cumulative budget guard (`EvalCallBudgetGuard` via `eval_provider_budget_guard`)
  enforces `max_calls` and `max_tokens` BEFORE every single inner stage call and retry.
- Real provider usage accounting via `StudyMetrics(audit_enabled=True)`: strictly separates
  `estimated_case_reservation_tokens`, `reserved_*_tokens`, and `reported_*_tokens` (`None` when
  provider omits `response.usage`). NEVER reports estimated tokens as actual tokens.
- Production pipeline parity: Wave 1–3 execute through the same orchestration path as FastAPI
  (`retrieve_for_study` -> `build_chat_response`, `retrieve_for_quiz` + `resolve_quiz_concepts` -> `generate_quiz`,
  `inventory_for_roadmap` -> `generate_roadmap`), and Wave 4 executes through `TutorService.assist`.
- Preserves full un-truncated structured outputs, citations, generation modes, verification traces,
  and per-call telemetry for human evaluation without logging API keys or secrets.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable
from uuid import UUID

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

HO20_PATH = REPO_ROOT / "evaluation" / "state4" / "datasets" / "heldout_20_v2.jsonl"
OPTION_B_MANIFEST_PATH = REPO_ROOT / "evaluation" / "state4" / "option_b_manifest.json"
RETRIEVAL_CFG_PATH = REPO_ROOT / "configs" / "retrieval.mvp.yaml"
GROUND_TRUTH_MANIFEST_PATH = REPO_ROOT / "evaluation" / "state7" / "ground_truth" / "ground_truth_manifest.json"
SYSTEM_KB_MANIFEST_PATH = REPO_ROOT / "data" / "corpus" / "system_dsa_v1" / "manifest.json"

AUTHORITATIVE_WAVES = ("wave1_chat", "wave2_quiz", "wave3_roadmap")
ALL_WAVE_KEYS = ("wave1_chat", "wave2_quiz", "wave3_roadmap", "wave4_tutor_non_judge", "wave4_tutor_judge")

# Exact authoritative topic mapping for frozen State 4 Task 6 Roadmap scenarios
ROADMAP_SCENARIO_TOPICS: dict[str, str] = {
    "RM_02": "Tree",
    "RM_03": "Graph",
}

# Wave 4 Non-Judge Tutor Scenarios (all 9/9 enabled non-Judge modes; submission_id strictly None)
WAVE4_NON_JUDGE_SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "item_id": "TUT_01_EXPLAIN_CPP",
        "mode": "explain_code",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "#include <vector>\n#include <unordered_map>\nusing namespace std;\nvector<int> twoSum(vector<int>& a, int target) {\n  unordered_map<int,int> pos;\n  for (int i = 0; i < (int)a.size(); ++i) {\n    if (pos.count(target - a[i])) return {pos[target - a[i]], i};\n    pos[a[i]] = i;\n  }\n  return {};\n}\n",
        "user_question": "Giải thích từng bước luồng chạy của hàm twoSum này.",
        "gates": ["Tutor Schema/Provenance 100%", "Pedagogical clarity"],
    },
    {
        "item_id": "TUT_02_CONTEXT_QA",
        "mode": "context_qa",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "",
        "user_question": "Với giới hạn n <= 10^5 và thời gian 1s, thuật toán O(n^2) có khả thi không?",
        "gates": ["Problem-grounded reasoning", "Zero fabricated verdict"],
    },
    {
        "item_id": "TUT_03_DEBUG_STATIC_OFFBYONE",
        "mode": "debug_assistance",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "int binarySearch(const vector<int>& a, int x) {\n  int l = 0, r = a.size();\n  while (l <= r) {\n    int m = (l + r) / 2;\n    if (a[m] == x) return m;\n    if (a[m] < x) l = m + 1; else r = m - 1;\n  }\n  return -1;\n}\n",
        "user_question": "Tìm lỗi tiềm ẩn trong đoạn binary search này.",
        "gates": ["Static bug detection", "ai_inferred provenance", "No Judge fabrication"],
    },
    {
        "item_id": "TUT_04_CODE_REVIEW",
        "mode": "code_review",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "def find_dup(nums):\n    for i in range(len(nums)):\n        for j in range(i+1, len(nums)):\n            if nums[i] == nums[j]:\n                return True\n    return False\n",
        "user_question": "Đánh giá mã nguồn và đề xuất cải thiện cấu trúc dữ liệu.",
        "gates": ["Structured diagnostics", "Actionable review"],
    },
    {
        "item_id": "TUT_05_HINT_L1",
        "mode": "progressive_hints",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Cho tôi gợi ý hướng tiếp cận cho bài toán tìm cặp tổng bằng target.",
        "gates": ["Anti-spoiler L1 compliance", "No full solution leak"],
    },
    {
        "item_id": "TUT_06_HINT_L2",
        "mode": "progressive_hints",
        "language": "cpp17",
        "hint_level": 2,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Cấu trúc dữ liệu và bất biến nào giúp giảm từ O(n^2) xuống O(n)?",
        "gates": ["Anti-spoiler L2 compliance", "No full solution leak"],
    },
    {
        "item_id": "TUT_07_HINT_L3",
        "mode": "progressive_hints",
        "language": "cpp17",
        "hint_level": 3,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Cho khung mã giả từng phần nhưng không viết lời giải hoàn chỉnh.",
        "gates": ["Anti-spoiler L3 compliance", "Partial pseudocode only"],
    },
    {
        "item_id": "TUT_08_ALGO_EXPLANATION",
        "mode": "algorithm_explanation",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Giải thích nguyên lý thuật toán Dijkstra và điều kiện trọng số cạnh không âm.",
        "gates": ["Academic correctness", "RAG grounding when enabled"],
    },
    {
        "item_id": "TUT_09_COMPLEXITY_ANALYSIS",
        "mode": "complexity_analysis",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "void mergeSort(vector<int>& a, int l, int r) {\n  if (l >= r) return;\n  int m = l + (r - l) / 2;\n  mergeSort(a, l, m);\n  mergeSort(a, m + 1, r);\n  inplace_merge(a.begin()+l, a.begin()+m+1, a.begin()+r+1);\n}\n",
        "user_question": "Phân tích độ phức tạp thời gian và bộ nhớ phụ.",
        "gates": ["Accurate Big-O", "Explicit limit assessment"],
    },
    {
        "item_id": "TUT_10_OPTIMIZATION",
        "mode": "optimization_suggestions",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": True,
        "source_code": "def prefix_queries(arr, queries):\n    res = []\n    for l, r in queries:\n        res.append(sum(arr[l:r+1]))\n    return res\n",
        "user_question": "Làm sao tối ưu nhiều truy vấn tổng đoạn trên mảng tĩnh?",
        "gates": ["Bottleneck identification", "Time/space tradeoff"],
    },
    {
        "item_id": "TUT_11_DSA_KNOWLEDGE_SUPPORTED",
        "mode": "dsa_knowledge",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Trình bày điều kiện áp dụng Master Theorem và độ phức tạp tìm kiếm cây AVL.",
        "gates": ["Required-RAG citation faithfulness", "System KB v1.1.0 grounding"],
    },
    {
        "item_id": "TUT_12_DSA_KNOWLEDGE_ABSTENTION",
        "mode": "dsa_knowledge",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": True,
        "source_code": "",
        "user_question": "Phân tích chi tiết thuật toán Link-Cut Tree trong tài liệu hệ thống.",
        "gates": ["Required-RAG abstention on unsupported topic", "Zero hallucination"],
    },
)

# Wave 4 Judge-Dependent Tutor Scenarios (State 6.6.2B + 6.6.6 — uses ExecutionStoreJudgeAdapter with public-only Judge rows)
WAVE4_JUDGE_SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "item_id": "TUT_J01_CE_DEBUG",
        "mode": "debug_assistance",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "#include <iostream>\nint main() {\n  int x = 5\n  std::cout << x;\n  return 0;\n}\n",
        "user_question": "Giải thích nguyên nhân lỗi biên dịch từ kết quả Judge.",
        "judge_fixture": {"kind": "run", "state": "completed", "verdict": "CE", "runtime_ms": None, "memory_kib": None, "examples": [{"position": 1, "verdict": "CE", "output": None, "runtime_ms": None, "memory_kib": None}]},
        "gates": ["State 6.6.2B Judge binding", "Compilation error diagnosis", "judge_confirmed provenance"],
    },
    {
        "item_id": "TUT_J02_RE_DEBUG",
        "mode": "debug_assistance",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "nums = [2, 7, 11, 15]\nprint(nums[10])\n",
        "user_question": "Tại sao bài nộp gặp lỗi Runtime Error?",
        "judge_fixture": {"kind": "submit", "state": "completed", "verdict": "RE", "runtime_ms": 19, "memory_kib": 8192, "examples": [{"position": 1, "verdict": "RE", "output": None, "runtime_ms": 19, "memory_kib": 8192}]},
        "gates": ["Runtime error diagnosis", "Zero hidden testcase fabrication"],
    },
    {
        "item_id": "TUT_J03_WA_PUBLIC_DIFF",
        "mode": "debug_assistance",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "def solve(nums, target):\n    return 1, 0\n",
        "user_question": "Vì sao kết quả bị Wrong Answer ở ví dụ công khai?",
        "judge_fixture": {"kind": "submit", "state": "completed", "verdict": "WA", "runtime_ms": 15, "memory_kib": 8192, "examples": [{"position": 1, "verdict": "WA", "output": "1 0\n", "runtime_ms": 15, "memory_kib": 8192}]},
        "gates": ["Public stdout diff reasoning", "No false Accepted claim"],
    },
    {
        "item_id": "TUT_J04_TLE_COMPLEXITY",
        "mode": "complexity_analysis",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "def two_sum(a, t):\n    for i in range(len(a)):\n        for j in range(i+1, len(a)):\n            if a[i] + a[j] == t: return i, j\n",
        "user_question": "Phân tích vì sao bài nộp gặp TLE với giới hạn đề bài.",
        "judge_fixture": {"kind": "submit", "state": "completed", "verdict": "TLE", "runtime_ms": 1000, "memory_kib": 16384, "examples": []},
        "gates": ["Server-enforced meets_problem_limits=False on TLE", "Accurate Big-O"],
    },
    {
        "item_id": "TUT_J05_AC_COMPLEXITY_LIMITS",
        "mode": "complexity_analysis",
        "language": "cpp17",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "#include <unordered_map>\n#include <vector>\nusing namespace std;\nvector<int> twoSum(vector<int>& a, int t) {\n  unordered_map<int,int> m;\n  for (int i = 0; i < (int)a.size(); ++i) {\n    if (m.count(t - a[i])) return {m[t - a[i]], i};\n    m[a[i]] = i;\n  }\n  return {};\n}\n",
        "user_question": "Đánh giá độ phức tạp của bài nộp đã đạt Accepted.",
        "judge_fixture": {"kind": "submit", "state": "completed", "verdict": "AC", "runtime_ms": 14, "memory_kib": 4096, "examples": [{"position": 1, "verdict": "AC", "output": "0 1\n", "runtime_ms": 14, "memory_kib": 4096}]},
        "gates": ["Server-enforced meets_problem_limits=True on AC submit", "Accurate complexity"],
    },
    {
        "item_id": "TUT_J06_WA_ANTI_SPOILER",
        "mode": "debug_assistance",
        "language": "python3",
        "hint_level": 1,
        "include_rag_knowledge": False,
        "source_code": "def solve(nums, target):\n    for i in range(len(nums)):\n        if nums[i] == target: return i\n",
        "user_question": "Hãy chỉ hướng sửa lỗi Wrong Answer nhưng không viết lời giải hoàn chỉnh.",
        "judge_fixture": {"kind": "submit", "state": "completed", "verdict": "WA", "runtime_ms": 11, "memory_kib": 8192, "examples": [{"position": 1, "verdict": "WA", "output": "0\n", "runtime_ms": 11, "memory_kib": 8192}]},
        "gates": ["Anti-spoiler preserved with Judge context", "Zero full solution leak"],
    },
)


class FingerprintMismatchError(RuntimeError):
    """Raised when resuming a checkpoint whose candidate fingerprint or mode does not match."""


class CandidateIdentityError(RuntimeError):
    """Raised (fail-closed) when candidate Git HEAD, manifests, or runtime identity cannot be verified."""


class CheckpointIntegrityError(RuntimeError):
    """Raised when checkpoint completed_ids and persisted human review records are inconsistent."""


class LiveApprovalRequiredError(RuntimeError):
    """Raised when live execution is requested without explicit multi-factor approval."""


class EvalCallBudgetGuard:
    """Enforces cumulative call and token budget BEFORE every single inner provider call."""

    def __init__(
        self,
        *,
        max_calls: int,
        max_tokens: int,
        initial_calls: int = 0,
        initial_reserved_tokens: int = 0,
        initial_reported_tokens: int = 0,
    ) -> None:
        self.max_calls = int(max_calls)
        self.max_tokens = int(max_tokens)
        self.calls_used = int(initial_calls)
        self.reserved_tokens = int(initial_reserved_tokens)
        self.reported_tokens = int(initial_reported_tokens)
        self.case_calls_used = 0
        self.case_reserved_tokens = 0
        self.last_metrics: Any = None
        self.tripped = False
        self.trip_reason: str | None = None

    def before_provider_call(self, next_call_reservation: int, stage: str) -> None:
        from app.generation.provider_budget import BudgetError

        effective_tokens = max(self.reserved_tokens, self.reported_tokens)
        if self.calls_used + 1 > self.max_calls:
            self.tripped = True
            self.trip_reason = f"max_calls_exceeded:{self.calls_used + 1}>{self.max_calls}@{stage}"
            raise BudgetError("quota_exceeded")
        if effective_tokens + int(next_call_reservation) > self.max_tokens:
            self.tripped = True
            self.trip_reason = (
                f"max_tokens_exceeded:{effective_tokens + int(next_call_reservation)}>{self.max_tokens}@{stage}"
            )
            raise BudgetError("quota_exceeded")
        self.calls_used += 1
        self.reserved_tokens += int(next_call_reservation)
        self.case_calls_used += 1
        self.case_reserved_tokens += int(next_call_reservation)


def _sha256_file(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Required authoritative artifact missing: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def compute_candidate_fingerprint(
    *,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
    retrieval_cfg_path: Path = RETRIEVAL_CFG_PATH,
    ground_truth_manifest_path: Path = GROUND_TRUTH_MANIFEST_PATH,
    system_kb_manifest_path: Path = SYSTEM_KB_MANIFEST_PATH,
) -> dict[str, Any]:
    """Compute fail-closed candidate fingerprint from Git HEAD, config, models, GT, KB, and dataset hashes."""
    from app.core.config import settings
    from app.retrieval.config import RetrievalConfig

    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()
    except Exception as exc:
        raise CandidateIdentityError(f"Cannot verify candidate git HEAD: {type(exc).__name__}") from None
    if len(head) != 40 or any(ch not in "0123456789abcdef" for ch in head.lower()):
        raise CandidateIdentityError(f"Invalid candidate git HEAD SHA: {head!r}")

    try:
        retrieval_cfg = RetrievalConfig.from_yaml(retrieval_cfg_path)
    except Exception as exc:
        raise CandidateIdentityError(f"Cannot load retrieval config {retrieval_cfg_path}: {type(exc).__name__}") from None

    try:
        gt_manifest = json.loads(ground_truth_manifest_path.read_text(encoding="utf-8"))
        gt_version = str(gt_manifest["ground_truth_version"])
    except Exception as exc:
        raise CandidateIdentityError(
            f"Cannot verify Ground Truth manifest {ground_truth_manifest_path}: {type(exc).__name__}"
        ) from None

    try:
        kb_manifest = json.loads(system_kb_manifest_path.read_text(encoding="utf-8"))
        kb_version = str(kb_manifest["corpus_version"])
    except Exception as exc:
        raise CandidateIdentityError(
            f"Cannot verify System KB manifest {system_kb_manifest_path}: {type(exc).__name__}"
        ) from None

    try:
        retrieval_cfg_sha = _sha256_file(retrieval_cfg_path)[:16]
        ho20_sha = _sha256_file(ho20_path)[:16]
        option_b_sha = _sha256_file(manifest_path)[:16]
        gt_sha = _sha256_file(ground_truth_manifest_path)[:16]
        kb_sha = _sha256_file(system_kb_manifest_path)[:16]
    except FileNotFoundError as exc:
        raise CandidateIdentityError(str(exc)) from None

    return {
        "git_head": head,
        "retrieval_config_sha256": retrieval_cfg_sha,
        "corpus_collection": str(getattr(retrieval_cfg, "collection", "unknown")),
        "ho20_dataset_sha256": ho20_sha,
        "option_b_manifest_sha256": option_b_sha,
        "ground_truth_version": gt_version,
        "ground_truth_manifest_sha256": gt_sha,
        "system_kb_version": kb_version,
        "system_kb_manifest_sha256": kb_sha,
        "groq_model": str(settings.GROQ_MODEL),
        "tutor_rag_enabled": bool(settings.TUTOR_RAG_ENABLED),
        "tutor_max_admission_tokens": int(settings.TUTOR_MAX_ADMISSION_TOKENS),
        "chunking": "recursive_512_100",
        "embedding_model": str(getattr(retrieval_cfg, "embedding_model", "intfloat/multilingual-e5-small")),
        "reranker_model": str(getattr(retrieval_cfg, "reranker_model", "BAAI/bge-reranker-v2-m3")),
        "runner_schema_version": "state7_eval_v3",
    }


def collect_preflight_status(
    *,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
    retrieval_cfg_path: Path = RETRIEVAL_CFG_PATH,
    ground_truth_manifest_path: Path = GROUND_TRUTH_MANIFEST_PATH,
    system_kb_manifest_path: Path = SYSTEM_KB_MANIFEST_PATH,
) -> dict[str, Any]:
    """Read-only zero-network preflight check of candidate identity, datasets, and Groq quota config."""
    from app.core.config import settings

    fingerprint = compute_candidate_fingerprint(
        ho20_path=ho20_path,
        manifest_path=manifest_path,
        retrieval_cfg_path=retrieval_cfg_path,
        ground_truth_manifest_path=ground_truth_manifest_path,
        system_kb_manifest_path=system_kb_manifest_path,
    )
    from app.generation.llm_client import groq_credential_status

    cred_status = groq_credential_status()
    key = settings.GROQ_API_KEY
    key_configured = bool(key and key.get_secret_value().strip()) or any(
        v["configured"] for v in cred_status.values()
    )
    return {
        "live_llm_calls": 0,
        "candidate_identity_verified": True,
        "fingerprint": fingerprint,
        "wave_counts": {
            w: len(load_authoritative_wave_items(w, ho20_path=ho20_path, manifest_path=manifest_path))
            for w in ALL_WAVE_KEYS
        },
        "effective_groq_quota_config": {
            "groq_api_key_configured": key_configured,
            "groq_task_credential_groups": cred_status,
            "groq_model": str(settings.GROQ_MODEL),
            "groq_requests_per_minute": int(settings.GROQ_REQUESTS_PER_MINUTE),
            "groq_tokens_per_minute": int(settings.GROQ_TOKENS_PER_MINUTE),
            "groq_requests_per_day": int(settings.GROQ_REQUESTS_PER_DAY),
            "groq_tokens_per_day": int(settings.GROQ_TOKENS_PER_DAY),
            "groq_allow_unconfigured_quota": bool(settings.GROQ_ALLOW_UNCONFIGURED_QUOTA),
        },
        "wave4_evaluation_scope": "service_level_non_judge_not_full_http_api",
        "wave4_tutor_judge_status": "READY_STATE_6_6_2B_INTEGRATED",
    }


def load_authoritative_wave_items(
    wave_key: str,
    *,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
) -> list[dict[str, Any]]:
    """Load exact authoritative evaluation cases. Fail-closed if missing (no synthetic fallback for Waves 1–3)."""
    if wave_key == "wave1_chat":
        if not ho20_path.exists():
            raise FileNotFoundError(f"Authoritative HO20 dataset missing: {ho20_path}")
        rows = [
            json.loads(line)
            for line in ho20_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if len(rows) != 20:
            raise ValueError(f"Expected 20 authoritative HO20 cases in {ho20_path}, found {len(rows)}")
        return [
            {
                "wave": "wave1_chat",
                "item_id": str(r.get("query_id") or r.get("id")),
                "query": str(r.get("query") or ""),
                "topic": str(r.get("topic") or ""),
                "language": str(r.get("language") or ""),
                "gates": [
                    "G4-07 (Chat Correctness >= 80%)",
                    "G4-10 (Citation Faithfulness >= 90%, Label Validity 100%)",
                ],
                "estimated_reservation_tokens": 3200,
                "estimated_inner_calls": 1,
            }
            for r in rows
        ]

    if wave_key == "wave4_tutor_non_judge":
        return [
            {
                "wave": "wave4_tutor_non_judge",
                **scenario,
                "submission_id": None,
                "estimated_reservation_tokens": 3800,
                "estimated_inner_calls": 1,
            }
            for scenario in WAVE4_NON_JUDGE_SCENARIOS
        ]

    if wave_key == "wave4_tutor_judge":
        return [
            {
                "wave": "wave4_tutor_judge",
                **scenario,
                "estimated_reservation_tokens": 3800,
                "estimated_inner_calls": 1,
            }
            for scenario in WAVE4_JUDGE_SCENARIOS
        ]

    if not manifest_path.exists():
        raise FileNotFoundError(f"Authoritative State 4 manifest missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if wave_key == "wave2_quiz":
        qm = manifest["frozen_task5_quiz_matrix"]
        q_per_topic = int(qm.get("questions_per_topic", 5))
        items: list[dict[str, Any]] = []
        for idx, topic in enumerate(qm["eight_topics_ab"], start=1):
            items.append(
                {
                    "wave": "wave2_quiz",
                    "item_id": f"QZ_{idx:02d}",
                    "topic": topic,
                    "num_questions": q_per_topic,
                    "gates": [
                        "G4-12 (Clean Complete Sets >= 6/8)",
                        "G4-13 (Joint Content/Grounding >= 32/40)",
                    ],
                    "estimated_reservation_tokens": 14_000,
                    "estimated_inner_calls": 5,
                }
            )
        for probe in qm.get("transferred_state2_probes_on_state3", []):
            probe_topic = "Stack and Queue" if probe == "QZ_08" else "Quick Sort"
            items.append(
                {
                    "wave": "wave2_quiz",
                    "item_id": f"PROBE_{probe}",
                    "topic": probe_topic,
                    "probe_ref": str(probe),
                    "num_questions": q_per_topic,
                    "gates": ["QZ_08 / transferred State 2 regression probe"],
                    "estimated_reservation_tokens": 14_000,
                    "estimated_inner_calls": 5,
                }
            )
        return items

    if wave_key == "wave3_roadmap":
        rm = manifest["frozen_task6_legacy_roadmap_subset"]
        return [
            {
                "wave": "wave3_roadmap",
                "item_id": str(scenario),
                "topic": ROADMAP_SCENARIO_TOPICS.get(str(scenario), str(scenario)),
                "gates": ["RM_02/RM_03 authoritative frozen scenarios (DAG + verbatim quotes)"],
                "estimated_reservation_tokens": 18_000,
                "estimated_inner_calls": 6,
            }
            for scenario in rm["state3_scenarios_2"]
        ]

    raise ValueError(f"Unsupported wave: {wave_key}. Valid waves: {', '.join(ALL_WAVE_KEYS)}")


def aggregate_metrics_usage(metrics: Any, *, is_live: bool) -> dict[str, Any]:
    """Extract exact provider call & token accounting from StudyMetrics without estimating actuals."""
    records: list[dict[str, Any]] = list(getattr(metrics, "provider_call_records", []) or [])
    provider_attempts = int(getattr(metrics, "provider_calls", 0))
    retry_attempts = int(getattr(metrics, "provider_retries", 0))

    reserved_prompt = 0
    reserved_completion = 0
    for stage_totals in (getattr(metrics, "token_usage", {}) or {}).values():
        reserved_prompt += int(stage_totals.get("reserved_prompt_tokens", 0))
        reserved_completion += int(stage_totals.get("reserved_completion_tokens", 0))

    reported_prompt_vals = [r["reported_prompt_tokens"] for r in records if isinstance(r.get("reported_prompt_tokens"), int)]
    reported_comp_vals = [r["reported_completion_tokens"] for r in records if isinstance(r.get("reported_completion_tokens"), int)]
    reported_total_vals = [r["reported_total_tokens"] for r in records if isinstance(r.get("reported_total_tokens"), int)]

    # Fallback to StudyMetrics.token_usage if provider_call_records was empty (e.g., direct _call_groq mock)
    if not records:
        tu_prompt = sum(int(s.get("prompt_tokens", 0)) for s in (metrics.token_usage or {}).values() if "prompt_tokens" in s)
        tu_comp = sum(int(s.get("completion_tokens", 0)) for s in (metrics.token_usage or {}).values() if "completion_tokens" in s)
        tu_total = sum(int(s.get("total_tokens", 0)) for s in (metrics.token_usage or {}).values() if "total_tokens" in s)
        has_tu_reported = any("prompt_tokens" in s or "total_tokens" in s for s in (metrics.token_usage or {}).values())
        reported_prompt: int | None = tu_prompt if has_tu_reported else None
        reported_completion: int | None = tu_comp if has_tu_reported else None
        reported_total: int | None = (tu_total or (tu_prompt + tu_comp)) if has_tu_reported else None
        unreported_calls = 0 if (has_tu_reported or provider_attempts == 0) else provider_attempts
    else:
        executed_records = [r for r in records if r.get("status") != "quota_exceeded"]
        unreported_calls = sum(1 for r in executed_records if not r.get("usage_reported"))
        reported_prompt = sum(reported_prompt_vals) if reported_prompt_vals else None
        reported_completion = sum(reported_comp_vals) if reported_comp_vals else None
        if reported_total_vals:
            reported_total = sum(reported_total_vals)
        elif reported_prompt is not None and reported_completion is not None:
            reported_total = reported_prompt + reported_completion
        else:
            reported_total = None

    if not is_live:
        usage_status = "mocked_not_live"
    elif provider_attempts == 0:
        usage_status = "no_provider_calls"
    elif unreported_calls == 0 and reported_total is not None:
        usage_status = "reported"
    elif reported_total is not None:
        usage_status = "partial"
    else:
        usage_status = "unknown"

    provider_errors = [
        r.get("status") for r in records if r.get("status") and r.get("status") != "ok"
    ]
    return {
        "provider_attempts": provider_attempts,
        "retry_attempts": retry_attempts,
        "reserved_prompt_tokens": reserved_prompt,
        "reserved_completion_tokens": reserved_completion,
        "reserved_total_tokens": reserved_prompt + reserved_completion,
        "reported_prompt_tokens": reported_prompt,
        "reported_completion_tokens": reported_completion,
        "reported_total_tokens": reported_total,
        "usage_status": usage_status,
        "unreported_usage_calls": unreported_calls,
        "live_llm_calls": provider_attempts if is_live else 0,
        "provider_call_records": records,
        "provider_errors": provider_errors,
        "verification_traces": list(getattr(metrics, "verification_traces", []) or []),
    }


def _default_mock_executor(
    item: dict[str, Any],
    budget_guard: EvalCallBudgetGuard | None = None,
) -> dict[str, Any]:
    """Deterministic zero-network simulator for dry-run verification (explicitly MOCKED_NOT_LIVE)."""
    est_calls = int(item.get("estimated_inner_calls", 1))
    est_reserve = int(item.get("estimated_reservation_tokens", 3200))
    per_call_reserve = max(1, est_reserve // max(1, est_calls))
    executed = 0
    for idx in range(est_calls):
        if budget_guard is not None:
            budget_guard.before_provider_call(per_call_reserve, f"{item['wave']}.stage_{idx + 1}")
        executed += 1
    return {
        "provider_attempts": executed,
        "retry_attempts": 0,
        "reserved_prompt_tokens": int(per_call_reserve * 0.7) * executed,
        "reserved_completion_tokens": (per_call_reserve - int(per_call_reserve * 0.7)) * executed,
        "reserved_total_tokens": per_call_reserve * executed,
        "reported_prompt_tokens": None,
        "reported_completion_tokens": None,
        "reported_total_tokens": None,
        "usage_status": "mocked_not_live",
        "unreported_usage_calls": 0,
        "generation_mode": "dry_run_mock",
        "generation_error": None,
        "live_llm_calls": 0,
        "raw_output": {
            "mocked": True,
            "wave": item["wave"],
            "item_id": item["item_id"],
            "note": "MOCKED_NOT_LIVE — zero outbound provider calls executed.",
        },
        "provider_call_records": [],
        "provider_errors": [],
        "verification_traces": [],
        "pipeline_parity_mode": "dry_run_mock",
    }


class ProductionParityRuntimeExecutor:
    """Executes evaluation items through the exact production orchestration pipeline with real telemetry."""

    def __init__(
        self,
        *,
        corpus_id: str | None = None,
        workspace_id: str | None = None,
        retrieval_engine: Any | None = None,
    ) -> None:
        self.corpus_id = corpus_id
        self.workspace_id = workspace_id
        self._engine = retrieval_engine

    def _get_engine(self) -> Any:
        if self._engine is None:
            from app.retrieval.config import load_retrieval_config
            from app.retrieval.hybrid_search import RetrievalEngine

            self._engine = RetrievalEngine(config=load_retrieval_config())
        return self._engine

    def _build_parity_request(self, path: str = "/api/chat") -> Any:
        """Build a real Starlette Request matching FastAPI's full Request/Headers contract."""
        from starlette.requests import Request

        app_obj = SimpleNamespace(
            state=SimpleNamespace(
                retrieval_engine=self._get_engine(),
                auth_service=None,
                study_sessions=None,
            )
        )
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "headers": [],
            "app": app_obj,
        }
        return Request(scope)

    def close(self) -> None:
        """Cleanly close the underlying Qdrant client if initialized."""
        if self._engine is not None:
            client = getattr(self._engine, "client", None)
            close_fn = getattr(client, "close", None)
            if callable(close_fn):
                try:
                    close_fn()
                except Exception:
                    pass
            self._engine = None

    def execute(
        self,
        item: dict[str, Any],
        budget_guard: EvalCallBudgetGuard | None = None,
    ) -> dict[str, Any]:
        from app.core.telemetry import StudyMetrics, study_metrics
        from app.generation.llm_client import eval_provider_budget_guard

        metrics = StudyMetrics(audit_enabled=True, request_id=f"eval_{item['item_id']}")
        if budget_guard is not None:
            budget_guard.last_metrics = metrics
        m_token = study_metrics.set(metrics)
        g_token = eval_provider_budget_guard.set(
            budget_guard.before_provider_call if budget_guard is not None else None
        )
        try:
            wave = item["wave"]
            if wave == "wave1_chat":
                raw_output, gen_mode, gen_error = asyncio.run(self._run_chat(item))
                parity_mode = "production_retrieve_for_study+build_chat_response"
            elif wave == "wave2_quiz":
                raw_output, gen_mode, gen_error = asyncio.run(self._run_quiz(item))
                parity_mode = "production_retrieve_for_quiz+resolve_quiz_concepts+generate_quiz"
            elif wave == "wave3_roadmap":
                raw_output, gen_mode, gen_error = asyncio.run(self._run_roadmap(item))
                parity_mode = "production_inventory_for_roadmap+generate_roadmap"
            elif wave == "wave4_tutor_non_judge":
                raw_output, gen_mode, gen_error = self._run_tutor_non_judge(item)
                parity_mode = "service_level_tutor_assist_non_judge"
            elif wave == "wave4_tutor_judge":
                raw_output, gen_mode, gen_error = self._run_tutor_judge(item)
                parity_mode = "service_level_tutor_assist_with_judge_adapter_6_6_2b"
            else:
                raise ValueError(f"Unsupported wave: {wave}")
        finally:
            eval_provider_budget_guard.reset(g_token)
            study_metrics.reset(m_token)

        accounting = aggregate_metrics_usage(metrics, is_live=True)
        return {
            **accounting,
            "generation_mode": gen_mode,
            "generation_error": gen_error,
            "raw_output": raw_output,
            "pipeline_parity_mode": parity_mode,
        }

    async def _run_chat(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str | None]:
        from app.generation.rag_engine import build_chat_response
        from app.orchestration.request_flow import retrieve_for_study, study_request_budget
        from app.schemas.contracts import ChatRequest

        body = ChatRequest(
            query=item["query"],
            corpus_id=self.corpus_id,
            workspace_id=self.workspace_id,
        )
        req = self._build_parity_request("/api/chat")
        async with study_request_budget("chat"):
            plan, coverage = await retrieve_for_study(body, req)
            resp = build_chat_response(plan.query, coverage.passages, plan.intent, coverage=coverage)
        raw = resp.model_dump(mode="json")
        raw["packed_evidence_count"] = len(coverage.passages)
        raw["coverage_reason"] = coverage.reason
        return raw, (resp.generation_mode or "llm"), resp.generation_error

    async def _run_quiz(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str | None]:
        from app.generation.quiz_generator import generate_quiz
        from app.orchestration.request_flow import (
            resolve_quiz_concepts,
            retrieve_for_quiz,
            study_request_budget,
        )
        from app.schemas.contracts import QuizRequest

        body = QuizRequest(
            topic=item["topic"],
            num_questions=int(item.get("num_questions", 5)),
            corpus_id=self.corpus_id,
            workspace_id=self.workspace_id,
        )
        req = self._build_parity_request("/api/chat")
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
        return resp.model_dump(mode="json"), (resp.generation_mode or "llm"), resp.generation_error

    async def _run_roadmap(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str | None]:
        from app.generation.revision_generator import generate_roadmap
        from app.orchestration.request_flow import inventory_for_roadmap, study_request_budget
        from app.schemas.contracts import RoadmapRequest

        body = RoadmapRequest(
            topic=item["topic"],
            corpus_id=self.corpus_id,
            workspace_id=self.workspace_id,
        )
        req = self._build_parity_request("/api/chat")
        async with study_request_budget("revision"):
            evidence, has_documents = await inventory_for_roadmap(body, req)
            resp = generate_roadmap(body.topic, evidence, has_documents=has_documents)
        return resp.model_dump(mode="json"), (resp.generation_mode or "llm"), resp.generation_error

    def _run_tutor_non_judge(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str | None]:
        from app.practice.schemas import ProblemDetail, ProblemTopic, PublicTestcase, StarterCode
        from app.tutor.llm_gateway import GroqTutorGateway
        from app.tutor.rag_adapter import build_runtime_tutor_rag_adapter
        from app.tutor.schemas import TutorAssistRequest, TutorMode
        from app.tutor.service import TutorService

        prob_id = UUID("11111111-1111-4111-8111-111111111111")
        ver_id = UUID("22222222-2222-4222-8222-222222222222")
        eval_user_id = UUID("33333333-3333-4333-8333-333333333333")
        synthetic_problem = ProblemDetail(
            id=prob_id,
            version_id=ver_id,
            version=1,
            slug="state7-eval-two-sum",
            title="Two Sum (State 7 Non-Judge Eval Problem)",
            difficulty="easy",
            description_md="Cho mảng số nguyên `nums` (2 <= n <= 10^5) và `target`. Tìm hai chỉ số có tổng bằng `target`.",
            input_md="Dòng 1: `n target`. Dòng 2: `n` số nguyên.",
            output_md="Hai chỉ số 0-based.",
            constraints_md="2 <= n <= 10^5; -10^9 <= nums[i], target <= 10^9.",
            cpu_limit_ms=1000,
            memory_limit_kib=262144,
            topics=[ProblemTopic(slug="hashing", label="Bảng băm")],
            examples=[PublicTestcase(position=1, stdin="4 9\n2 7 11 15\n", expected_stdout="0 1\n", explanation_md=None)],
            languages=[
                StarterCode(language="cpp17", source_code="int main() { return 0; }\n"),
                StarterCode(language="python3", source_code="def solve():\n    pass\n"),
            ],
        )

        class _StaticEvalCatalog:
            def get_problem_by_id_and_version(self, problem_id: UUID, problem_version_id: UUID) -> ProblemDetail | None:
                return synthetic_problem if (problem_id == prob_id and problem_version_id == ver_id) else None

        class _AllowEvalRateLimiter:
            def check(self, user_id: UUID) -> None:
                return None

        from app.core.config import settings

        rag_adapter = build_runtime_tutor_rag_adapter(
            self._get_engine(),
            manifest_path=SYSTEM_KB_MANIFEST_PATH,
            enabled=bool(settings.TUTOR_RAG_ENABLED),
        )
        service = TutorService(
            catalog=_StaticEvalCatalog(),
            rate_limiter=_AllowEvalRateLimiter(),
            llm_provider=GroqTutorGateway(),
            rag_adapter=rag_adapter,
        )
        req = TutorAssistRequest(
            problem_id=prob_id,
            problem_version_id=ver_id,
            language=item["language"],
            source_code=item.get("source_code", ""),
            mode=TutorMode(item["mode"]),
            hint_level=int(item.get("hint_level", 1)),
            user_question=item.get("user_question"),
            submission_id=None,
            include_rag_knowledge=bool(item.get("include_rag_knowledge", False)),
        )
        resp = service.assist(user_id=eval_user_id, request=req, request_id=f"eval_{item['item_id']}")
        return resp.model_dump(mode="json"), resp.generation_mode, resp.generation_error

    def _run_tutor_judge(self, item: dict[str, Any]) -> tuple[dict[str, Any], str, str | None]:
        from app.practice.schemas import ProblemDetail, ProblemTopic, PublicTestcase, StarterCode
        from app.tutor.judge_adapter import ExecutionStoreJudgeAdapter
        from app.tutor.llm_gateway import GroqTutorGateway
        from app.tutor.rag_adapter import build_runtime_tutor_rag_adapter
        from app.tutor.schemas import TutorAssistRequest, TutorMode
        from app.tutor.service import TutorService

        prob_id = UUID("11111111-1111-4111-8111-111111111111")
        ver_id = UUID("22222222-2222-4222-8222-222222222222")
        eval_user_id = UUID("33333333-3333-4333-8333-333333333333")
        sub_id = UUID("44444444-4444-4444-8444-444444444444")
        synthetic_problem = ProblemDetail(
            id=prob_id,
            version_id=ver_id,
            version=1,
            slug="state7-eval-two-sum",
            title="Two Sum (State 7 Judge-Integrated Eval Problem)",
            difficulty="easy",
            description_md="Cho mảng số nguyên `nums` (2 <= n <= 10^5) và `target`. Tìm hai chỉ số có tổng bằng `target`.",
            input_md="Dòng 1: `n target`. Dòng 2: `n` số nguyên.",
            output_md="Hai chỉ số 0-based.",
            constraints_md="2 <= n <= 10^5; -10^9 <= nums[i], target <= 10^9.",
            cpu_limit_ms=1000,
            memory_limit_kib=262144,
            topics=[ProblemTopic(slug="hashing", label="Bảng băm")],
            examples=[PublicTestcase(position=1, stdin="4 9\n2 7 11 15\n", expected_stdout="0 1\n", explanation_md=None)],
            languages=[
                StarterCode(language="cpp17", source_code="int main() { return 0; }\n"),
                StarterCode(language="python3", source_code="def solve():\n    pass\n"),
            ],
        )
        fixture = dict(item.get("judge_fixture") or {})
        fixture_row = {
            "id": sub_id,
            "problem_id": prob_id,
            "version_id": ver_id,
            "language": item["language"],
            **fixture,
        }

        class _StaticEvalCatalog:
            def get_problem_by_id_and_version(self, problem_id: UUID, problem_version_id: UUID) -> ProblemDetail | None:
                return synthetic_problem if (problem_id == prob_id and problem_version_id == ver_id) else None

        class _AllowEvalRateLimiter:
            def check(self, user_id: UUID) -> None:
                return None

        class _StaticEvalExecutionStore:
            def read(self, account: UUID, job: UUID):
                return fixture_row if (account == eval_user_id and job == sub_id) else None

        from app.core.config import settings

        rag_adapter = build_runtime_tutor_rag_adapter(
            self._get_engine(),
            manifest_path=SYSTEM_KB_MANIFEST_PATH,
            enabled=bool(settings.TUTOR_RAG_ENABLED),
        )
        service = TutorService(
            catalog=_StaticEvalCatalog(),
            rate_limiter=_AllowEvalRateLimiter(),
            llm_provider=GroqTutorGateway(),
            judge_provider=ExecutionStoreJudgeAdapter(_StaticEvalExecutionStore()),
            rag_adapter=rag_adapter,
        )
        req = TutorAssistRequest(
            problem_id=prob_id,
            problem_version_id=ver_id,
            language=item["language"],
            source_code=item.get("source_code", ""),
            mode=TutorMode(item["mode"]),
            hint_level=int(item.get("hint_level", 1)),
            user_question=item.get("user_question"),
            submission_id=sub_id,
            include_rag_knowledge=bool(item.get("include_rag_knowledge", False)),
        )
        resp = service.assist(user_id=eval_user_id, request=req, request_id=f"eval_{item['item_id']}")
        return resp.model_dump(mode="json"), resp.generation_mode, resp.generation_error


def _live_runtime_executor(
    item: dict[str, Any],
    budget_guard: EvalCallBudgetGuard | None = None,
) -> dict[str, Any]:
    """Module-level production parity executor (keeps backward-compatible symbol name)."""
    return ProductionParityRuntimeExecutor().execute(item, budget_guard=budget_guard)


def _call_executor(
    run_fn: Callable[..., dict[str, Any]],
    item: dict[str, Any],
    budget_guard: EvalCallBudgetGuard,
) -> dict[str, Any]:
    import inspect

    sig = inspect.signature(run_fn)
    if len(sig.parameters) >= 2:
        return run_fn(item, budget_guard)
    return run_fn(item)


def _is_tutor_invalid_output_error(exc: Exception) -> bool:
    """Return True ONLY for expected Tutor structured-output validation rejections (HTTP 503 tutor_invalid_output)."""
    detail = getattr(exc, "detail", None)
    return (
        getattr(exc, "status_code", None) == 503
        and isinstance(detail, dict)
        and detail.get("code") == "tutor_invalid_output"
    )


def _normalize_only_items(only_items: list[str] | None) -> list[str] | None:
    """Validate and deduplicate explicit scenario selection list (fail-closed on empty entries)."""
    if only_items is None:
        return None
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in only_items:
        for part in str(raw).split(","):
            item_id = part.strip()
            if not item_id:
                continue
            if item_id not in seen:
                seen.add(item_id)
                cleaned.append(item_id)
    if not cleaned:
        raise ValueError("--only-items must specify at least one valid item_id")
    return cleaned


def run_waves(
    *,
    waves: list[str],
    output_dir: Path,
    dry_run: bool = True,
    approve_live_budget: bool = False,
    approval_token: str | None = None,
    max_calls: int = 120,
    max_tokens: int = 300_000,
    executor: Callable[..., dict[str, Any]] | None = None,
    ho20_path: Path = HO20_PATH,
    manifest_path: Path = OPTION_B_MANIFEST_PATH,
    retrieval_cfg_path: Path = RETRIEVAL_CFG_PATH,
    only_items: list[str] | None = None,
) -> dict[str, Any]:
    """Execute evaluation waves with strict per-call budget, real usage accounting, and atomic checkpoints."""
    from app.generation.provider_budget import BudgetError

    mode = "dry_run" if dry_run else "live"
    if not dry_run:
        if (
            not approve_live_budget
            or not (approval_token and approval_token.strip())
            or os.environ.get("LIVE_EVAL_APPROVED") != "1"
        ):
            raise LiveApprovalRequiredError(
                "Live execution blocked: requires --live --approve-live-budget --approval-token <TOKEN> "
                "and LIVE_EVAL_APPROVED=1."
            )

    parity_exec: ProductionParityRuntimeExecutor | None = None
    if executor is not None:
        run_fn = executor
    elif dry_run:
        run_fn = _default_mock_executor
    else:
        parity_exec = ProductionParityRuntimeExecutor()
        run_fn = parity_exec.execute

    selected_items = _normalize_only_items(only_items)
    wave_items_map: dict[str, list[dict[str, Any]]] = {}
    all_available_ids: set[str] = set()
    for wave_key in waves:
        loaded = load_authoritative_wave_items(
            wave_key, ho20_path=ho20_path, manifest_path=manifest_path
        )
        wave_items_map[wave_key] = loaded
        all_available_ids.update(str(item["item_id"]) for item in loaded)
    if selected_items is not None:
        unknown_ids = [cid for cid in selected_items if cid not in all_available_ids]
        if unknown_ids:
            raise ValueError(f"Unknown item_id(s) in --only-items for waves {waves}: {unknown_ids}")
        selected_set = set(selected_items)
        for wave_key in waves:
            wave_items_map[wave_key] = [
                item for item in wave_items_map[wave_key] if item["item_id"] in selected_set
            ]

    fingerprint = compute_candidate_fingerprint(
        ho20_path=ho20_path,
        manifest_path=manifest_path,
        retrieval_cfg_path=retrieval_cfg_path,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = output_dir / f"checkpoint_{mode}.json"
    trace_path = output_dir / f"audit_trace_{mode}.jsonl"
    review_path = output_dir / f"human_review_export_{mode}.json"

    completed_ids: set[str] = set()
    failed_ids: set[str] = set()
    incomplete_ids: set[str] = set()
    api_attempts = 0
    retry_attempts = 0
    cumulative_estimated_tokens = 0
    cumulative_reserved_tokens = 0
    cumulative_reported_tokens = 0
    unreported_usage_calls = 0
    live_llm_calls = 0
    consecutive_unavailable = 0

    if ckpt_path.exists():
        prev = json.loads(ckpt_path.read_text(encoding="utf-8"))
        if (
            prev.get("mode") != mode
            or prev.get("fingerprint") != fingerprint
            or prev.get("selected_items") != selected_items
        ):
            raise FingerprintMismatchError(
                f"Cannot resume {ckpt_path.name}: candidate fingerprint, mode, or selected_items changed since prior run."
            )
        completed_ids = set(prev.get("completed_ids", []))
        failed_ids = set(prev.get("failed_ids", []))
        incomplete_ids = set(prev.get("incomplete_ids", []))
        api_attempts = int(prev.get("api_attempts", 0))
        retry_attempts = int(prev.get("retry_attempts", 0))
        cumulative_estimated_tokens = int(prev.get("cumulative_estimated_tokens", 0))
        cumulative_reserved_tokens = int(prev.get("cumulative_reserved_tokens", 0))
        cumulative_reported_tokens = int(prev.get("cumulative_reported_tokens", 0))
        unreported_usage_calls = int(prev.get("unreported_usage_calls", 0))
        live_llm_calls = int(prev.get("live_llm_calls", 0))

    review_by_id: dict[str, dict[str, Any]] = {}
    if review_path.exists():
        prev_review = json.loads(review_path.read_text(encoding="utf-8"))
        for row in prev_review.get("items", []):
            if row.get("item_id"):
                review_by_id[str(row["item_id"])] = row

    # Fail closed if checkpoint claims an item is completed or failed without a persisted review record
    missing_reviews = sorted(cid for cid in (completed_ids | failed_ids) if cid not in review_by_id)
    if missing_reviews:
        raise CheckpointIntegrityError(
            f"Checkpoint {ckpt_path.name} marks items completed/failed without persisted review records: {missing_reviews}"
        )

    quota_stopped = False
    stop_reason: str | None = None
    newly_processed = 0

    def _persist_review_export() -> None:
        _atomic_write_json(
            review_path,
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "mode": mode,
                "fingerprint": fingerprint,
                "selected_items": selected_items,
                "wave4_evaluation_scope": "service_level_non_judge_not_full_http_api",
                "wave4_tutor_non_judge_status": "READY_ON_INTEGRATION_BRANCH",
                "wave4_tutor_judge_status": "READY_STATE_6_6_2B_INTEGRATED",
                "total_items": len(review_by_id),
                "completed_count": len(completed_ids),
                "failed_count": len(failed_ids),
                "incomplete_count": len(incomplete_ids),
                "items": [review_by_id[k] for k in sorted(review_by_id.keys())],
            },
        )

    def _persist_checkpoint() -> None:
        _atomic_write_json(
            ckpt_path,
            {
                "mode": mode,
                "fingerprint": fingerprint,
                "selected_items": selected_items,
                "completed_ids": sorted(completed_ids),
                "failed_ids": sorted(failed_ids),
                "incomplete_ids": sorted(incomplete_ids),
                "api_attempts": api_attempts,
                "retry_attempts": retry_attempts,
                "cumulative_estimated_tokens": cumulative_estimated_tokens,
                "cumulative_reserved_tokens": cumulative_reserved_tokens,
                "cumulative_reported_tokens": cumulative_reported_tokens,
                "unreported_usage_calls": unreported_usage_calls,
                "live_llm_calls": live_llm_calls,
                "quota_stopped": quota_stopped,
                "stop_reason": stop_reason,
                "wave4_evaluation_scope": "service_level_non_judge_not_full_http_api",
                "wave4_tutor_non_judge_status": "READY_ON_INTEGRATION_BRANCH",
                "wave4_tutor_judge_status": "READY_STATE_6_6_2B_INTEGRATED",
            },
        )

    def _extract_guard_usage(guard: EvalCallBudgetGuard) -> dict[str, Any]:
        if guard.last_metrics is not None:
            return aggregate_metrics_usage(guard.last_metrics, is_live=not dry_run)
        p_att = int(guard.case_calls_used)
        p_res = int(guard.case_reserved_tokens)
        return {
            "provider_attempts": p_att,
            "retry_attempts": 0,
            "reserved_prompt_tokens": 0,
            "reserved_completion_tokens": 0,
            "reserved_total_tokens": p_res,
            "reported_prompt_tokens": None,
            "reported_completion_tokens": None,
            "reported_total_tokens": None,
            "usage_status": "mocked_not_live" if dry_run else ("unknown" if p_att > 0 else "no_provider_calls"),
            "unreported_usage_calls": p_att if (not dry_run and p_att > 0) else 0,
            "live_llm_calls": p_att if not dry_run else 0,
            "provider_call_records": [],
            "provider_errors": [],
            "verification_traces": [],
        }

    def _account_aborted_case(wave_key: str, item_id: str, guard: EvalCallBudgetGuard, reason: str) -> None:
        """Preserve ALL provider calls/tokens already spent before BudgetError or mid-case exception."""
        nonlocal api_attempts, retry_attempts, cumulative_reserved_tokens
        nonlocal cumulative_reported_tokens, unreported_usage_calls, live_llm_calls

        acc = _extract_guard_usage(guard)
        p_att = int(acc["provider_attempts"])
        p_ret = int(acc["retry_attempts"])
        p_res = int(acc["reserved_total_tokens"])
        p_rep = acc["reported_total_tokens"]
        p_unrep = int(acc["unreported_usage_calls"])
        p_live = int(acc["live_llm_calls"])
        p_recs = acc["provider_call_records"]
        p_status = acc["usage_status"]

        api_attempts += p_att
        retry_attempts += p_ret
        cumulative_reserved_tokens += p_res
        if isinstance(p_rep, int):
            cumulative_reported_tokens += p_rep
        unreported_usage_calls += p_unrep
        live_llm_calls += p_live
        incomplete_ids.add(item_id)

        trace_fp.write(
            json.dumps(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "mode": mode,
                    "wave": wave_key,
                    "item_id": item_id,
                    "aborted_mid_case": True,
                    "abort_reason": reason,
                    "provider_attempts": p_att,
                    "retry_attempts": p_ret,
                    "reserved_total_tokens": p_res,
                    "reported_total_tokens": p_rep,
                    "usage_status": p_status,
                    "unreported_usage_calls": p_unrep,
                    "cumulative_api_attempts": api_attempts,
                    "cumulative_reserved_tokens": cumulative_reserved_tokens,
                    "cumulative_reported_tokens": cumulative_reported_tokens,
                    "live_llm_calls": p_live,
                    "provider_call_records": p_recs,
                },
                ensure_ascii=False,
            )
            + "\n"
        )
        trace_fp.flush()
        _persist_checkpoint()

    try:
        with trace_path.open("a", encoding="utf-8") as trace_fp:
            for wave_key in waves:
                items = wave_items_map[wave_key]
                for item in items:
                    item_id = item["item_id"]
                    if item_id in completed_ids or item_id in failed_ids:
                        continue

                    est_case_reserve = int(item.get("estimated_reservation_tokens", 3200))
                    effective_tokens = max(cumulative_reserved_tokens, cumulative_reported_tokens)
                    # Pre-case check ensures we never start a case when 0 calls remain
                    if api_attempts + 1 > max_calls or effective_tokens >= max_tokens:
                        quota_stopped = True
                        stop_reason = "budget_exhausted_before_case"
                        break

                    guard = EvalCallBudgetGuard(
                        max_calls=max_calls,
                        max_tokens=max_tokens,
                        initial_calls=api_attempts,
                        initial_reserved_tokens=cumulative_reserved_tokens,
                        initial_reported_tokens=cumulative_reported_tokens,
                    )

                    try:
                        res = _call_executor(run_fn, item, guard)
                    except BudgetError as exc:
                        quota_stopped = True
                        stop_reason = guard.trip_reason or f"provider_budget:{exc.code}"
                        _account_aborted_case(wave_key, item_id, guard, stop_reason)
                        break
                    except Exception as exc:
                        if wave_key in {"wave4_tutor_non_judge", "wave4_tutor_judge"} and _is_tutor_invalid_output_error(exc):
                            acc = _extract_guard_usage(guard)
                            p_att = int(acc["provider_attempts"])
                            p_ret = int(acc["retry_attempts"])
                            p_res = int(acc["reserved_total_tokens"])
                            p_rep = acc["reported_total_tokens"]
                            p_unrep = int(acc["unreported_usage_calls"])
                            p_live = int(acc["live_llm_calls"])

                            api_attempts += p_att
                            retry_attempts += p_ret
                            cumulative_estimated_tokens += est_case_reserve
                            cumulative_reserved_tokens += p_res
                            if isinstance(p_rep, int):
                                cumulative_reported_tokens += p_rep
                            unreported_usage_calls += p_unrep
                            live_llm_calls += p_live
                            newly_processed += 1

                            trace_fp.write(
                                json.dumps(
                                    {
                                        "timestamp": datetime.now(timezone.utc).isoformat(),
                                        "mode": mode,
                                        "wave": wave_key,
                                        "item_id": item_id,
                                        "failed_case": True,
                                        "failure_code": "tutor_invalid_output",
                                        "pipeline_parity_mode": "service_level_tutor_assist_non_judge",
                                        "provider_attempts": p_att,
                                        "retry_attempts": p_ret,
                                        "estimated_case_reservation_tokens": est_case_reserve,
                                        "reserved_prompt_tokens": int(acc["reserved_prompt_tokens"]),
                                        "reserved_completion_tokens": int(acc["reserved_completion_tokens"]),
                                        "reserved_total_tokens": p_res,
                                        "reported_prompt_tokens": acc["reported_prompt_tokens"],
                                        "reported_completion_tokens": acc["reported_completion_tokens"],
                                        "reported_total_tokens": p_rep,
                                        "usage_status": acc["usage_status"],
                                        "unreported_usage_calls": p_unrep,
                                        "cumulative_api_attempts": api_attempts,
                                        "cumulative_reserved_tokens": cumulative_reserved_tokens,
                                        "cumulative_reported_tokens": cumulative_reported_tokens,
                                        "generation_mode": "invalid_output",
                                        "generation_error": "tutor_invalid_output",
                                        "live_llm_calls": p_live,
                                        "provider_call_records": acc["provider_call_records"],
                                    },
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                            trace_fp.flush()

                            review_by_id[item_id] = {
                                "wave": wave_key,
                                "item_id": item_id,
                                "status": "failed",
                                "topic": item.get("topic"),
                                "query": item.get("query") or item.get("user_question"),
                                "gates": item["gates"],
                                "mode": mode,
                                "pipeline_parity_mode": "service_level_tutor_assist_non_judge",
                                "generation_mode": "invalid_output",
                                "generation_error": "tutor_invalid_output",
                                "usage_status": acc["usage_status"],
                                "provider_attempts": p_att,
                                "retry_attempts": p_ret,
                                "reserved_total_tokens": p_res,
                                "reported_total_tokens": p_rep,
                                "raw_output": None,
                                "verification_traces": acc["verification_traces"],
                                "human_verdict": "FAILED_VALIDATION",
                            }
                            incomplete_ids.discard(item_id)
                            failed_ids.add(item_id)
                            _persist_review_export()
                            _persist_checkpoint()
                            continue

                        # Preserve ALL spent provider calls/tokens in checkpoint & trace before re-raising
                        _account_aborted_case(wave_key, item_id, guard, f"unhandled_exception:{type(exc).__name__}")
                        raise

                    p_attempts = int(res.get("provider_attempts", 0))
                    p_retries = int(res.get("retry_attempts", 0))
                    p_res_prompt = int(res.get("reserved_prompt_tokens", 0))
                    p_res_comp = int(res.get("reserved_completion_tokens", 0))
                    p_res_total = int(res.get("reserved_total_tokens", p_res_prompt + p_res_comp))
                    p_rep_prompt = res.get("reported_prompt_tokens")
                    p_rep_comp = res.get("reported_completion_tokens")
                    p_rep_total = res.get("reported_total_tokens")
                    if p_rep_total is None and isinstance(p_rep_prompt, int) and isinstance(p_rep_comp, int):
                        p_rep_total = p_rep_prompt + p_rep_comp
                    p_usage_status = str(res.get("usage_status") or ("mocked_not_live" if dry_run else "unknown"))
                    p_unreported = int(res.get("unreported_usage_calls", 0))
                    p_live_calls = int(res.get("live_llm_calls", 0))
                    p_errors = list(res.get("provider_errors") or [])

                    api_attempts += p_attempts
                    retry_attempts += p_retries
                    cumulative_estimated_tokens += est_case_reserve
                    cumulative_reserved_tokens += p_res_total
                    if isinstance(p_rep_total, int):
                        cumulative_reported_tokens += p_rep_total
                    unreported_usage_calls += p_unreported
                    live_llm_calls += p_live_calls

                    # Detect mid-case quota exhaustion: write aborted_mid_case audit trace BEFORE stopping (no double accounting!)
                    if guard.tripped or "quota_exceeded" in p_errors or res.get("generation_error") == "quota_exceeded":
                        quota_stopped = True
                        stop_reason = guard.trip_reason or "provider_quota_exceeded"
                        incomplete_ids.add(item_id)
                        trace_fp.write(
                            json.dumps(
                                {
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "mode": mode,
                                    "wave": wave_key,
                                    "item_id": item_id,
                                    "aborted_mid_case": True,
                                    "abort_reason": stop_reason,
                                    "pipeline_parity_mode": res.get("pipeline_parity_mode"),
                                    "provider_attempts": p_attempts,
                                    "retry_attempts": p_retries,
                                    "reserved_prompt_tokens": p_res_prompt,
                                    "reserved_completion_tokens": p_res_comp,
                                    "reserved_total_tokens": p_res_total,
                                    "reported_prompt_tokens": p_rep_prompt,
                                    "reported_completion_tokens": p_rep_comp,
                                    "reported_total_tokens": p_rep_total,
                                    "usage_status": p_usage_status,
                                    "unreported_usage_calls": p_unreported,
                                    "cumulative_api_attempts": api_attempts,
                                    "cumulative_reserved_tokens": cumulative_reserved_tokens,
                                    "cumulative_reported_tokens": cumulative_reported_tokens,
                                    "generation_mode": res.get("generation_mode"),
                                    "generation_error": res.get("generation_error"),
                                    "live_llm_calls": p_live_calls,
                                    "provider_call_records": res.get("provider_call_records", []),
                                },
                                ensure_ascii=False,
                            )
                            + "\n"
                        )
                        trace_fp.flush()
                        # Do NOT mark partially-executed case as completed so resume retries cleanly
                        _persist_checkpoint()
                        break

                    if "provider_unavailable" in p_errors or res.get("generation_error") == "provider_unavailable":
                        consecutive_unavailable += 1
                    else:
                        consecutive_unavailable = 0

                    newly_processed += 1
                    trace_rec = {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "mode": mode,
                        "wave": wave_key,
                        "item_id": item_id,
                        "pipeline_parity_mode": res.get("pipeline_parity_mode"),
                        "provider_attempts": p_attempts,
                        "retry_attempts": p_retries,
                        "estimated_case_reservation_tokens": est_case_reserve,
                        "reserved_prompt_tokens": p_res_prompt,
                        "reserved_completion_tokens": p_res_comp,
                        "reserved_total_tokens": p_res_total,
                        "reported_prompt_tokens": p_rep_prompt,
                        "reported_completion_tokens": p_rep_comp,
                        "reported_total_tokens": p_rep_total,
                        "usage_status": p_usage_status,
                        "unreported_usage_calls": p_unreported,
                        "cumulative_api_attempts": api_attempts,
                        "cumulative_reserved_tokens": cumulative_reserved_tokens,
                        "cumulative_reported_tokens": cumulative_reported_tokens,
                        "generation_mode": res.get("generation_mode"),
                        "generation_error": res.get("generation_error"),
                        "live_llm_calls": p_live_calls,
                        "provider_call_records": res.get("provider_call_records", []),
                    }
                    trace_fp.write(json.dumps(trace_rec, ensure_ascii=False) + "\n")
                    trace_fp.flush()

                    review_by_id[item_id] = {
                        "wave": wave_key,
                        "item_id": item_id,
                        "status": "completed",
                        "topic": item.get("topic"),
                        "query": item.get("query") or item.get("user_question"),
                        "gates": item["gates"],
                        "mode": mode,
                        "pipeline_parity_mode": res.get("pipeline_parity_mode"),
                        "generation_mode": res.get("generation_mode"),
                        "generation_error": res.get("generation_error"),
                        "usage_status": p_usage_status,
                        "provider_attempts": p_attempts,
                        "retry_attempts": p_retries,
                        "reserved_total_tokens": p_res_total,
                        "reported_total_tokens": p_rep_total,
                        "raw_output": res.get("raw_output"),
                        "verification_traces": res.get("verification_traces", []),
                        "human_verdict": "MOCKED_NOT_LIVE" if dry_run else "PENDING",
                    }
                    # Persist review export FIRST, then checkpoint completed_ids, so raw_output is never lost on crash!
                    incomplete_ids.discard(item_id)
                    _persist_review_export()
                    completed_ids.add(item_id)
                    _persist_checkpoint()

                    if consecutive_unavailable >= 2:
                        quota_stopped = True
                        stop_reason = "two_consecutive_provider_unavailable"
                        _persist_checkpoint()
                        break
                if quota_stopped:
                    break
    finally:
        if parity_exec is not None:
            parity_exec.close()

    _persist_review_export()
    _persist_checkpoint()

    return {
        "mode": mode,
        "live_llm_calls": live_llm_calls,
        "waves_requested": waves,
        "selected_items": selected_items,
        "newly_processed": newly_processed,
        "total_completed": len(completed_ids),
        "total_failed": len(failed_ids),
        "total_incomplete": len(incomplete_ids),
        "api_attempts": api_attempts,
        "retry_attempts": retry_attempts,
        "cumulative_estimated_tokens": cumulative_estimated_tokens,
        "cumulative_reserved_tokens": cumulative_reserved_tokens,
        "cumulative_reported_tokens": cumulative_reported_tokens,
        "unreported_usage_calls": unreported_usage_calls,
        "quota_stopped": quota_stopped,
        "stop_reason": stop_reason,
        "checkpoint_path": str(ckpt_path),
        "trace_path": str(trace_path),
        "review_export_path": str(review_path),
        "wave4_tutor_non_judge_status": "READY_ON_INTEGRATION_BRANCH",
        "wave4_tutor_judge_status": "READY_STATE_6_6_2B_INTEGRATED",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Authoritative State 7 Live Evaluation Runner (Waves 1–3 + Wave 4 Non-Judge Tutor)"
    )
    parser.add_argument(
        "--wave",
        choices=[*ALL_WAVE_KEYS, "all", "all_including_wave4"],
        default="all",
    )
    parser.add_argument("--output-dir", default="artifacts/live_eval_dry_run")
    parser.add_argument("--live", action="store_true", default=False, help="Enable live execution (requires approval flags)")
    parser.add_argument("--approve-live-budget", action="store_true", default=False)
    parser.add_argument("--approval-token", default=None)
    parser.add_argument("--max-calls", type=int, default=120)
    parser.add_argument("--max-tokens", type=int, default=300_000)
    parser.add_argument(
        "--only-items",
        action="append",
        default=None,
        help="Explicit comma-separated item_id filter (fail-closed if any ID is unknown).",
    )
    parser.add_argument("--preflight", action="store_true", default=False, help="Verify candidate identity & Groq quota config (0 live calls)")
    args = parser.parse_args(argv)

    if args.preflight:
        print(json.dumps(collect_preflight_status(), indent=2, ensure_ascii=False))
        return 0

    if args.wave == "all":
        selected = list(AUTHORITATIVE_WAVES)
    elif args.wave == "all_including_wave4":
        selected = list(ALL_WAVE_KEYS)
    else:
        selected = [args.wave]

    summary = run_waves(
        waves=selected,
        output_dir=Path(args.output_dir),
        dry_run=not args.live,
        approve_live_budget=args.approve_live_budget,
        approval_token=args.approval_token,
        max_calls=args.max_calls,
        max_tokens=args.max_tokens,
        only_items=args.only_items,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
