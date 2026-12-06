"""Six-layer citation validation using actual citation-label sets and evidence mappings.

Never uses len(citations) or an arbitrary fallback maximum (e.g. 10) as proof of validity.
Separately validates:
1. Citation syntax.
2. Citation-label existence (against actual returned citation labels, supporting non-contiguous labels).
3. Citation-to-passage mapping (every cited label maps cleanly to a packed passage ID).
4. Document and page provenance (filename, page >= 1, chunk_id).
5. Citation relevance (recorded separately; never auto-passed without evidence/judgment).
6. Claim-level entailment (detects evidence that exists but does not support the claim).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Matches bracketed numeric citation markers like [1], [2], [12]
_VALID_MARKER_RE = re.compile(r"\[(\d+)\]")
# Matches malformed bracketed citation attempts like [], [0], [-1], [1, 2], [a1]
_MALFORMED_MARKER_RE = re.compile(r"\[(?:\s*|0|-\d+|\d+\s*,\s*\d+|[a-zA-Z]+\d+)\]")


@dataclass
class CitationValidationReport:
    status: str  # "valid", "invalid", "not_applicable_abstention", "missing_citations"
    syntax_valid: bool
    label_existence_valid: bool
    passage_mapping_valid: bool
    provenance_valid: bool
    relevance_status: str  # "verified_relevant", "irrelevant", "unverified", "not_applicable"
    entailment_status: str  # "supported", "unsupported", "contradicted", "unverified", "not_applicable"
    overall_label_valid: bool
    overall_grounded_valid: bool
    cited_labels: list[int] = field(default_factory=list)
    available_labels: list[int] = field(default_factory=list)
    missing_labels: list[int] = field(default_factory=list)
    duplicate_citation_labels: list[int] = field(default_factory=list)
    unmapped_labels: list[int] = field(default_factory=list)
    provenance_errors: list[str] = field(default_factory=list)
    defects: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "syntax_valid": self.syntax_valid,
            "label_existence_valid": self.label_existence_valid,
            "passage_mapping_valid": self.passage_mapping_valid,
            "provenance_valid": self.provenance_valid,
            "relevance_status": self.relevance_status,
            "entailment_status": self.entailment_status,
            "overall_label_valid": self.overall_label_valid,
            "overall_grounded_valid": self.overall_grounded_valid,
            "cited_labels": self.cited_labels,
            "available_labels": self.available_labels,
            "missing_labels": self.missing_labels,
            "duplicate_citation_labels": self.duplicate_citation_labels,
            "unmapped_labels": self.unmapped_labels,
            "provenance_errors": self.provenance_errors,
            "defects": self.defects,
        }


def validate_citations(
    *,
    answer: str,
    generation_mode: str,
    citations: list[dict[str, Any]] | None,
    packed_passage_ids: list[str] | None = None,
    citation_to_passage_map: dict[int, str] | None = None,
    relevance_judgments: dict[int, bool] | None = None,
    claim_entailment_results: list[dict[str, Any]] | None = None,
) -> CitationValidationReport:
    """Validate citations across all six independent dimensions."""
    text = answer or ""
    cits = citations or []
    defects: list[str] = []

    # 1. Citation syntax extraction
    raw_nums = [int(m) for m in _VALID_MARKER_RE.findall(text)]
    cited_labels = sorted(set(raw_nums))
    malformed = _MALFORMED_MARKER_RE.findall(text)
    syntax_valid = (len(malformed) == 0) and all(n >= 1 for n in cited_labels)
    if malformed:
        defects.append(f"malformed_citation_syntax:{malformed}")
    if any(n < 1 for n in cited_labels):
        defects.append("non_positive_citation_label")

    # Handle abstention explicitly (must NEVER be counted as a valid grounded answer)
    if generation_mode == "abstained":
        if cited_labels:
            defects.append("abstained_response_contains_citations")
            return CitationValidationReport(
                status="invalid",
                syntax_valid=syntax_valid,
                label_existence_valid=False,
                passage_mapping_valid=False,
                provenance_valid=False,
                relevance_status="not_applicable",
                entailment_status="not_applicable",
                overall_label_valid=False,
                overall_grounded_valid=False,
                cited_labels=cited_labels,
                defects=defects,
            )
        return CitationValidationReport(
            status="not_applicable_abstention",
            syntax_valid=syntax_valid,
            label_existence_valid=True,
            passage_mapping_valid=True,
            provenance_valid=True,
            relevance_status="not_applicable",
            entailment_status="not_applicable",
            overall_label_valid=True,
            overall_grounded_valid=False,  # Abstention is NOT a grounded answer
            cited_labels=[],
            available_labels=[],
            defects=[],
        )

    # Non-abstained response with zero citations -> FAIL (not automatically valid!)
    if not cited_labels:
        defects.append("no_citations_in_non_abstained_answer")
        return CitationValidationReport(
            status="missing_citations",
            syntax_valid=syntax_valid,
            label_existence_valid=False,
            passage_mapping_valid=False,
            provenance_valid=False,
            relevance_status="unverified",
            entailment_status="unverified",
            overall_label_valid=False,
            overall_grounded_valid=False,
            cited_labels=[],
            available_labels=sorted({int(c["label"]) for c in cits if isinstance(c.get("label"), int)}),
            defects=defects,
        )

    # 2. Citation-label existence (using ACTUAL label set; detect duplicates in returned citations)
    label_counts: dict[int, int] = {}
    cit_by_label: dict[int, dict[str, Any]] = {}
    for c in cits:
        lbl = c.get("label")
        if isinstance(lbl, int) and lbl >= 1:
            label_counts[lbl] = label_counts.get(lbl, 0) + 1
            if lbl not in cit_by_label:
                cit_by_label[lbl] = c
        else:
            defects.append(f"citation_object_missing_valid_label:{lbl}")

    duplicate_labels = sorted(lbl for lbl, cnt in label_counts.items() if cnt > 1)
    if duplicate_labels:
        defects.append(f"duplicate_citation_labels:{duplicate_labels}")

    available_labels = sorted(cit_by_label.keys())
    missing_labels = sorted(lbl for lbl in cited_labels if lbl not in cit_by_label)
    if missing_labels:
        defects.append(f"missing_or_out_of_range_labels:{missing_labels}")

    label_existence_valid = (len(missing_labels) == 0) and (len(duplicate_labels) == 0)

    # 3. Citation-to-passage mapping
    unmapped_labels: list[int] = []
    packed_set = set(packed_passage_ids) if packed_passage_ids is not None else None
    for lbl in cited_labels:
        mapped_pid: str | None = None
        if citation_to_passage_map is not None and lbl in citation_to_passage_map:
            mapped_pid = citation_to_passage_map[lbl]
        elif lbl in cit_by_label:
            mapped_pid = cit_by_label[lbl].get("chunk_id") or cit_by_label[lbl].get("passage_id")

        if not mapped_pid:
            unmapped_labels.append(lbl)
        elif packed_set is not None and mapped_pid not in packed_set:
            unmapped_labels.append(lbl)
            defects.append(f"citation_label_{lbl}_mapped_to_unpacked_passage:{mapped_pid}")

    if unmapped_labels:
        defects.append(f"unmapped_citation_labels:{sorted(set(unmapped_labels))}")
    passage_mapping_valid = len(unmapped_labels) == 0

    # 4. Document and page provenance
    provenance_errors: list[str] = []
    for lbl in cited_labels:
        c = cit_by_label.get(lbl)
        if not c:
            provenance_errors.append(f"label_{lbl}:missing_citation_record")
            continue
        fn = str(c.get("filename") or "").strip()
        pg = c.get("page")
        snip = str(c.get("snippet") or c.get("excerpt") or "").strip()
        if not fn:
            provenance_errors.append(f"label_{lbl}:missing_filename")
        if not isinstance(pg, int) or pg < 1:
            provenance_errors.append(f"label_{lbl}:invalid_page_{pg}")
        if not snip:
            provenance_errors.append(f"label_{lbl}:missing_excerpt")
    if provenance_errors:
        defects.append(f"provenance_errors:{provenance_errors}")
    provenance_valid = len(provenance_errors) == 0

    # 5. Citation relevance
    if relevance_judgments is None:
        relevance_status = "unverified"
    else:
        rel_vals = [relevance_judgments.get(lbl) for lbl in cited_labels]
        if any(v is False for v in rel_vals):
            relevance_status = "irrelevant"
            defects.append("irrelevant_cited_passage")
        elif all(v is True for v in rel_vals):
            relevance_status = "verified_relevant"
        else:
            relevance_status = "unverified"

    # 6. Claim-level entailment (detects evidence that exists but does not support the claim)
    if not claim_entailment_results:
        entailment_status = "unverified"
    else:
        verdicts = {str(r.get("verdict", "")).lower() for r in claim_entailment_results}
        if "contradicted" in verdicts:
            entailment_status = "contradicted"
            defects.append("claim_contradicted_by_evidence")
        elif "unsupported" in verdicts or "not_entailed" in verdicts:
            entailment_status = "unsupported"
            defects.append("claim_unsupported_by_existing_evidence")
        elif verdicts == {"supported"} or verdicts == {"entailed"}:
            entailment_status = "supported"
        else:
            entailment_status = "unverified"

    overall_label_valid = syntax_valid and label_existence_valid and passage_mapping_valid and provenance_valid
    overall_grounded_valid = (
        overall_label_valid
        and relevance_status == "verified_relevant"
        and entailment_status == "supported"
    )
    status = "valid" if (overall_label_valid and entailment_status not in {"unsupported", "contradicted"} and relevance_status != "irrelevant") else "invalid"

    return CitationValidationReport(
        status=status,
        syntax_valid=syntax_valid,
        label_existence_valid=label_existence_valid,
        passage_mapping_valid=passage_mapping_valid,
        provenance_valid=provenance_valid,
        relevance_status=relevance_status,
        entailment_status=entailment_status,
        overall_label_valid=overall_label_valid,
        overall_grounded_valid=overall_grounded_valid,
        cited_labels=cited_labels,
        available_labels=available_labels,
        missing_labels=missing_labels,
        duplicate_citation_labels=duplicate_labels,
        unmapped_labels=sorted(set(unmapped_labels)),
        provenance_errors=provenance_errors,
        defects=defects,
    )
