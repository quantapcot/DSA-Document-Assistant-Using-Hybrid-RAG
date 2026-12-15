"""Execute a bounded Chat plan and keep evidence coverage per subject."""
from dataclasses import dataclass
from collections import Counter
import logging
import re
from typing import Any

from app.generation.abstention import SCORE_THRESHOLDS, evidence_score
from .intent_router import ChatQueryPlan, MAX_CHAT_RETRIEVALS, SearchTarget, concept_targets, match_text

logger = logging.getLogger(__name__)
_GRAPH_CONTEXT = re.compile(
    r"\b(?:vertices|edges?|arcs?|adjacency|dinh|canh|nut|duyet|bfs|dfs|ma tran ke|danh sach lan can)\b"
)
_FACT = re.compile(
    r"\b(?:is|are|uses?|consists? of|requires?|works?|visits?|stores?|contains?|divides?|merges?|"
    r"represents?|selects?|partitions?|sorts?|traverses?|inserts?|deletes?|searches?|balances?|hashes?|"
    r"la|gom|bao gom|su dung|chia|ghep|duyet|chon|thoi gian|do phuc tap)\b"
)
_COMPLEXITY = re.compile(
    r"\b(?:complexity|running time|time complexity|space complexity|do phuc tap|thoi gian tinh)\b|"
    r"\b[OΘΩ]\s*\(", re.I
)
_TIME_FACET = re.compile(
    r"\b(?:time complexity|running time|execution time|runtime|(?:worst|average|best)[- ]case time|"
    r"do phuc tap thoi gian|thoi gian chay|thoi gian thuc hien|thoi gian tinh)\b", re.I
)
_SPACE_FACET = re.compile(
    r"\b(?:space complexity|auxiliary space|auxiliary memory|memory complexity|extra space|memory usage|"
    r"in[- ]place|do phuc tap khong gian|khong gian phu|bo nho phu|tai cho)\b", re.I
)
_COMPLEXITY_VALUE = re.compile(
    r"(?:\b[OΘΩ]\s*\([^)]+\)|\b(?:constant|linear|logarithmic|quadratic|cubic|exponential|polynomial|"
    r"in[- ]place|auxiliary array|extra array|recursion stack|call stack|"
    r"hang so|tuyen tinh|logarit|bac hai|tai cho|mang phu|ngan xep de quy)\b)", re.I
)
_COMPLEXITY_NEGATION = re.compile(
    r"\b(?:does not|do not|doesn't|don't|never|omit(?:s|ted)?|not (?:cover|discuss|mention|include|specify|state|analyze)|"
    r"without (?:analyzing|discussing|mentioning)|khong (?:de cap|neu|phan tich|trinh bay|xet))\b", re.I
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_TOC = re.compile(r"^(?:(?:chapter|chuong)\s*\d+|contents|muc luc)\b")


@dataclass(frozen=True)
class ChatEvidence:
    passages: list[dict]
    covered: dict[str, tuple[int, ...]]
    missing: tuple[str, ...]
    unsearched: tuple[str, ...]
    reason: str | None
    calls: int
    workspace_empty: bool = False
    missing_facets: tuple[str, ...] = ()
    conversational_context: Any = None


def merge_cached_and_fresh_evidence(
    fresh: ChatEvidence,
    cached_passages: tuple[dict[str, Any], ...] | list[dict[str, Any]],
    *,
    workspace: str,
    corpus: str,
    max_context_tokens: int = 2560,
    max_passages: int = 15,
) -> ChatEvidence:
    """Pack fresh evidence FIRST within context budget, then supplement with non-duplicate cached passages.

    Guarantees:
    - Cached passages can NEVER displace fresh passages when budget is tight.
    - Citation labels in ``covered`` are strictly remapped to exact indices in ``merged_passages``
      (never falling back to stale pre-merge indices).
    - ``missing`` targets and ``reason`` are recomputed if any previously covered passage is dropped.
    """
    from app.generation.citations import format_evidence_for_prompt
    from app.generation.provider_budget import _count_text_tokens

    scoped_cached = [
        dict(p) for p in cached_passages
        if p.get("workspace_id", workspace) == workspace
        and p.get("corpus_id", corpus) == corpus
        and p.get("filename")
        and isinstance(p.get("text"), str)
        and p["text"].strip()
    ]
    if not scoped_cached:
        return fresh
    if not fresh.passages:
        # Never rescue a totally off-topic/absent fresh query using stale unrelated cached passages
        return fresh

    limit_passages = max(1, int(max_passages))
    selected: list[dict[str, Any]] = []
    seen_ids: set[Any] = set()
    seen_text: set[str] = set()
    seen_word_sets: list[set[str]] = []

    def _try_admit(item: dict[str, Any]) -> None:
        if len(selected) >= limit_passages:
            return
        identifier, norm_txt = _key(item), match_text(item["text"])
        if identifier in seen_ids or norm_txt in seen_text or _near_duplicate(norm_txt, seen_word_sets):
            return
        candidate = [*selected, item]
        if max_context_tokens is not None:
            formatted_ctx = format_evidence_for_prompt(candidate, max_chunks=len(candidate))
            if _count_text_tokens(formatted_ctx) > max_context_tokens:
                return
        selected.append(item)
        seen_ids.add(identifier)
        seen_text.add(norm_txt)
        seen_word_sets.append(set(norm_txt.split()))

    # Phase 1: Pack ALL fresh passages first (strict priority over cached passages)
    for item in fresh.passages:
        _try_admit(item)

    # Phase 2: Only fill remaining budget with scope-verified, non-duplicate cached passages
    for item in scoped_cached:
        if len(selected) >= limit_passages:
            break
        _try_admit(item)

    # Phase 3: Exact label remapping (never fall back to stale fresh.covered indices)
    key_to_label = {_key(p): idx for idx, p in enumerate(selected, 1)}
    text_to_label = {match_text(p["text"]): idx for idx, p in enumerate(selected, 1)}
    new_covered: dict[str, tuple[int, ...]] = {}
    dropped_subjects: list[str] = []

    for subj, old_labels in fresh.covered.items():
        remapped: list[int] = []
        for old_lbl in old_labels:
            if 1 <= old_lbl <= len(fresh.passages):
                orig = fresh.passages[old_lbl - 1]
                new_lbl = key_to_label.get(_key(orig)) or text_to_label.get(match_text(orig["text"]))
                if new_lbl is not None and new_lbl not in remapped:
                    remapped.append(new_lbl)
        if remapped:
            new_covered[subj] = tuple(remapped)
        else:
            dropped_subjects.append(subj)

    new_missing = tuple(dict.fromkeys((*fresh.missing, *dropped_subjects)))
    new_reason = fresh.reason
    if not selected:
        new_reason = "weak_evidence"
    return ChatEvidence(
        passages=selected,
        covered=new_covered,
        missing=new_missing,
        unsearched=fresh.unsearched,
        reason=new_reason,
        calls=fresh.calls,
        workspace_empty=fresh.workspace_empty,
        missing_facets=fresh.missing_facets,
        conversational_context=fresh.conversational_context,
    )


def _contains(text, aliases):
    padded = f" {text} "
    for alias in aliases:
        if not alias:
            continue
        if f" {alias} " in padded:
            return True
        last = alias.rsplit(" ", 1)[-1]
        if last.isascii() and len(last) >= 4 and last.isalpha():
            if last.endswith("s") and f" {alias[:-1]} " in padded:
                return True
            if f" {alias}s " in padded or f" {alias}es " in padded:
                return True
    return False


_BST_PHRASE = re.compile(r"\b(?:binary search trees?|cay (?:nhi phan tim kiem|tim kiem nhi phan))\b")


def _matches_body(text, target):
    candidate = _BST_PHRASE.sub(" ", text) if target.name == "Binary Search" else text
    if _contains(candidate, target.aliases):
        return True
    # Some Vietnamese PDFs join "đồ thị" to the following word or vertex name.
    return target.name == "Graph" and bool(re.search(r"\bdothi\w*\b", text))


_SEMANTIC_SYNONYMS: dict[str, tuple[str, ...]] = {
    "Dynamic Array": ("table doubling", "amortized", "resizing", "shrink", "doubling", "capacity", "realloc"),
    "Hash Table": ("hash function", "collision", "bucket", "load factor", "chaining", "probing"),
    "AVL": ("balance factor", "rotation", "self balancing", "he so can bang", "phep xoay"),
    "Amortized Analysis": ("aggregate method", "accounting method", "potential method", "table doubling"),
}


def _anchors(item: dict, target: SearchTarget, plan: ChatQueryPlan) -> bool:
    raw = item.get("text", "")
    body = match_text(raw)
    if len(body.split()) < 7:
        return False
    # A contents page can name algorithms without teaching either one.
    if _TOC.match(body) and not _FACT.search(body):
        return False
    lexical_ok = _matches_body(body, target)
    if not lexical_ok:
        # Conditional semantic evidence for paraphrased queries on known concepts ONLY:
        # requires high reranker confidence + substantive domain synonyms, and NEVER bypasses
        # Binary Search vs BST guard or unregistered specific entities (e.g. Ukkonen / Suffix Tree).
        score = evidence_score(item)
        syns = _SEMANTIC_SYNONYMS.get(target.name, ())
        if not (
            target.alternate
            and syns
            and score is not None
            and score >= 0.70
            and sum(1 for s in syns if f" {s} " in f" {body} ") >= 2
        ):
            return False
    if target.name == "Graph" and not _GRAPH_CONTEXT.search(body):
        return False
    if plan.complexity and not (_COMPLEXITY.search(body) or _COMPLEXITY.search(raw) or _FACT.search(body)):
        return False
    return True


def _confirmed(hit, target, plan, method):
    raw = hit["text"]
    body = match_text(raw)
    score = evidence_score(hit)
    if score is not None and score >= SCORE_THRESHOLDS[method]:
        return True
    # A low reranker score is not enough to reject a passage that explicitly
    # teaches the requested concept. Require both a focused anchor and substance.
    lead = " ".join(body.split()[:9])
    section = match_text(hit.get("section") or "")
    focused = _matches_body(lead, target) or _matches_body(section, target)
    return focused and bool(_FACT.search(body) or _COMPLEXITY.search(raw))


def _supports_complexity_facet(text: str, target: SearchTarget, facet: str | None) -> bool:
    """Verify substantive, non-negated complexity evidence about the target algorithm."""
    active_subject: set[str] | None = None
    for raw_sentence in _SENTENCE_SPLIT.split(text):
        sentence = raw_sentence.strip()
        if not sentence:
            continue
        norm = match_text(sentence)
        mentioned = {c.name for c in concept_targets(sentence) if c.name != "Complexity"}
        if mentioned:
            active_subject = mentioned
        if _COMPLEXITY_NEGATION.search(sentence) or _COMPLEXITY_NEGATION.search(norm):
            continue
        if active_subject and target.name not in active_subject and not _matches_body(norm, target):
            continue
        has_value = bool(_COMPLEXITY_VALUE.search(sentence) or _COMPLEXITY_VALUE.search(norm))
        if not has_value:
            continue
        if facet == "time":
            if _TIME_FACET.search(sentence) or _TIME_FACET.search(norm):
                return True
        elif facet == "space":
            if _SPACE_FACET.search(sentence) or _SPACE_FACET.search(norm):
                return True
        else:
            if _COMPLEXITY.search(sentence) or _COMPLEXITY.search(norm):
                return True
    return False
def _key(item):
    return item.get("chunk_id") or (item["filename"], item.get("page"), match_text(item["text"]))


def _near_duplicate(norm_text: str, seen_word_sets: list[set[str]], threshold: float = 0.75) -> bool:
    """Detect near-duplicate chunks via symmetric Jaccard similarity (P0-02).

    Symmetric Jaccard avoids falsely dropping longer complementary chunks that
    merely share >=80% of a shorter chunk's vocabulary while still filtering
    overlapping or mirrored PDF chunks.
    """
    words = set(norm_text.casefold().split())
    if len(words) < 6:
        return False
    for prev in seen_word_sets:
        if not prev:
            continue
        union = len(words | prev)
        if union > 0 and (len(words & prev) / union) >= threshold:
            return True
    return False


def _pack(groups, *, max_context_tokens: int | None = 2560, max_passages: int = 15):
    """Pack multi-concept evidence with duplicate/overlap removal and exact formatted token budget (P0-02 / C50 / C55)."""
    from app.generation.citations import format_evidence_for_prompt
    from app.generation.provider_budget import _count_text_tokens

    selected, seen_ids, seen_text, seen_word_sets = [], set(), set(), []
    limit_passages = max(1, max_passages)
    for rank in range(max(map(len, groups.values()), default=0)):
        for candidates in groups.values():
            if rank >= len(candidates):
                continue
            item = candidates[rank]
            identifier, text = _key(item), match_text(item["text"])
            if identifier in seen_ids or text in seen_text or _near_duplicate(text, seen_word_sets):
                continue
            candidate_selected = [*selected, item]
            if max_context_tokens is not None:
                formatted_ctx = format_evidence_for_prompt(
                    candidate_selected, max_chunks=len(candidate_selected)
                )
                if _count_text_tokens(formatted_ctx) > max_context_tokens:
                    continue
            selected = candidate_selected
            seen_ids.add(identifier)
            seen_text.add(text)
            seen_word_sets.append(set(text.split()))
            if len(selected) >= limit_passages:
                return selected
    return selected


async def retrieve_chat_evidence(plan: ChatQueryPlan, retrieve, workspace, corpus) -> ChatEvidence:
    groups, attempted = {}, set()
    had_hits = had_anchors = False
    best_score = None
    trace = Counter()

    async def search(target, query):
        nonlocal had_hits, had_anchors, best_score
        normalized = match_text(query)
        if normalized in attempted or len(attempted) >= MAX_CHAT_RETRIEVALS:
            return []
        attempted.add(normalized)
        hits, method = await retrieve(query)
        trace["initial_hits"] += len(hits)
        accepted = []
        semantic_supplements = []
        for hit in hits:
            if hit.get("workspace_id", workspace) != workspace or hit.get("corpus_id", corpus) != corpus:
                trace["scope_rejected"] += 1
                continue
            trace["scoped_hits"] += 1
            had_hits = True
            if (score := evidence_score(hit)) is not None:
                best_score = score if best_score is None else max(best_score, score)
            if not hit.get("filename") or not isinstance(hit.get("text"), str) or not hit["text"].strip():
                trace["metadata_rejected"] += 1
                continue
            if not _anchors(hit, target, plan):
                trace["anchor_rejected"] += 1
                # Retain high-confidence cross-encoder semantic hits for paraphrases/follow-ups
                # ONLY when the target already has at least one anchored hit and the candidate
                # is a non-TOC DSA passage (never admits irrelevant noise or absent/off-topic targets).
                if (
                    plan.intent != "comparison"
                    and method == "hybrid_rerank"
                    and len(match_text(plan.query).split()) >= 10
                    and (score := evidence_score(hit)) is not None
                    and score >= 0.70
                    and not _TOC.search(match_text(hit["text"]))
                    and bool(concept_targets(hit["text"]))
                ):
                    semantic_supplements.append({**hit, "retrieval_method": method})
                continue
            had_anchors = True
            if _confirmed(hit, target, plan, method):
                accepted.append({**hit, "retrieval_method": method})
            else:
                trace["score_rejected"] += 1
        if accepted and len(accepted) < 3 and semantic_supplements:
            accepted.extend(semantic_supplements[: 3 - len(accepted)])
        return accepted

    for target in plan.targets:
        hits = await search(target, target.query)
        if not hits and target.alternate and plan.intent != "comparison":
            hits = await search(target, target.alternate)
        groups[target.name] = hits
    for target in plan.followups:
        pooled = (item for hits in groups.values() for item in hits)
        if not any(_anchors(item, target, plan) for item in pooled):
            groups[target.name] = await search(target, target.query)

    passages = _pack(groups)
    trace["accepted_hits"] = sum(map(len, groups.values()))
    trace["duplicates"] = trace["accepted_hits"] - len({_key(item) for group in groups.values() for item in group})
    covered = {}
    for name, candidates in groups.items():
        ids = {_key(item) for item in candidates}
        texts = {match_text(item["text"]) for item in candidates}
        labels = tuple(index for index, item in enumerate(passages, 1)
                       if _key(item) in ids or match_text(item["text"]) in texts)
        if labels:
            covered[name] = labels
    missing = tuple(target.name for target in plan.targets if target.name not in covered)
    reason = None
    if not passages:
        reason = "weak_evidence" if had_anchors else "off_topic" if had_hits else "no_results"
    logger.info("chat retrieval intent=%s searches=%d passages=%d covered=%d missing=%d reason=%s best_score=%s",
                plan.intent, len(attempted), len(passages), len(covered), len(missing), reason, best_score)
    logger.info("chat evidence trace=%s labels=%s", dict(trace), list(covered.values()))
    targets_by_name = {target.name: target for target in (*plan.targets, *plan.followups)}
    missing_list = []
    if plan.complexity:
        requested_facets = ("time", "space") if plan.complexity_facet == "both" else (plan.complexity_facet,)
        for name, labels in covered.items():
            target = targets_by_name.get(name, SearchTarget(name, name, (match_text(name),)))
            for facet in requested_facets:
                if not any(_supports_complexity_facet(passages[label - 1]["text"], target, facet) for label in labels):
                    suffix = {"time": " (thời gian)", "space": " (không gian)", None: ""}[facet]
                    missing_list.append(f"độ phức tạp của {name}{suffix}")
    missing_facets = tuple(missing_list)
    return ChatEvidence(passages, covered, missing, plan.unsearched, reason, len(attempted),
                        missing_facets=missing_facets)
