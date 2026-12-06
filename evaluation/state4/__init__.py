"""State 4 Comprehensive Re-evaluation Infrastructure.

Provides standardized, reproducible evaluation utilities for DSA-Document-Assistant:
- Six-layer citation validation using actual citation-label sets and evidence mappings.
- Strict full-evidence persistence schemas with explicit completion statuses.
- Atomic, resume-safe State 4 persistent budget ledger (650k tokens / 320 calls / 80k UTC daily).
- Run manifests, SHA-256 artifact integrity checks, and model/index isolation guards.
"""

from evaluation.state4.budget_ledger import BudgetCapError, State4BudgetLedger
from evaluation.state4.citation_validator import (
    CitationValidationReport,
    validate_citations,
)
from evaluation.state4.evidence_schema import (
    ChatEvaluationRecord,
    QuizEvaluationRecord,
    QuizQuestionRecord,
    RAGCheckerEvaluationRecord,
    RecordStatus,
    RoadmapEvaluationRecord,
    StudyTopicEvaluationRecord,
    sanitize_secrets,
)
from evaluation.state4.run_manifest import (
    IndexCompatibilityError,
    RunManifest,
    compute_config_hash,
    compute_file_sha256,
    validate_index_compatibility,
)

__all__ = [
    "BudgetCapError",
    "ChatEvaluationRecord",
    "CitationValidationReport",
    "IndexCompatibilityError",
    "QuizEvaluationRecord",
    "QuizQuestionRecord",
    "RAGCheckerEvaluationRecord",
    "RecordStatus",
    "RoadmapEvaluationRecord",
    "RunManifest",
    "State4BudgetLedger",
    "StudyTopicEvaluationRecord",
    "compute_config_hash",
    "compute_file_sha256",
    "sanitize_secrets",
    "validate_citations",
    "validate_index_compatibility",
]
