"""State 8.3 Coding Workspace Content Expansion verification tests.

Covers:
1. Public Golden manifest invariants (18 problems, 18 topics, 8 rewritten v2 + 10 new v1).
2. Wrong-solution discrimination tests for all 10 new problems (when private bundle is present).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from app.practice.output_checker import matches_output
from app.practice.seed_manifest import _GOLDEN_MANIFEST, _PublicBank, load_golden_bank

ORIGINAL_8_SLUGS = (
    "two-sum",
    "binary-search",
    "valid-parentheses",
    "maximum-subarray",
    "binary-tree-inorder-traversal",
    "number-of-islands",
    "coin-change",
    "merge-intervals",
)

NEW_10_SLUGS = {
    "move-zeroes": ("easy", {"array", "two-pointers"}),
    "reverse-linked-list": ("easy", {"linked-list"}),
    "remove-duplicates-from-sorted-array": ("easy", {"array", "two-pointers"}),
    "implement-queue-using-stacks": ("easy", {"stack", "queue"}),
    "merge-sort": ("medium", {"sorting", "divide-and-conquer"}),
    "kth-largest-element": ("medium", {"heap", "array"}),
    "longest-substring-without-repeating-characters": ("medium", {"sliding-window", "string", "hash-table"}),
    "lowest-common-ancestor": ("medium", {"tree", "dfs"}),
    "shortest-path-dijkstra": ("medium", {"graph", "heap"}),
    "course-schedule": ("medium", {"graph", "topological-sort", "bfs"}),
}

LEGACY_STORY_PHRASES = (
    "Một thiết bị ghi lại các mức thay đổi năng lượng",
    "Các mã của một kho lưu trữ",
    "Một bộ đo ghi lãi hoặc lỗ",
    "Một máy thanh toán có các mệnh giá",
    "Một trạm ghi danh sách các khoảng",
)


def test_golden_manifest_has_18_problems_and_valid_schema():
    raw = _GOLDEN_MANIFEST.read_bytes()
    bank = _PublicBank.model_validate_json(raw)
    assert len(bank.problems) == 18
    assert len(bank.topics) == 18

    slugs = [p.slug for p in bank.problems]
    assert len(set(slugs)) == 18
    assert tuple(slugs[:8]) == ORIGINAL_8_SLUGS
    assert set(slugs[8:]) == set(NEW_10_SLUGS)

    by_slug = {p.slug: p for p in bank.problems}
    for slug in ORIGINAL_8_SLUGS:
        p = by_slug[slug]
        assert p.version == 2
        assert len(p.examples) >= 3
        for legacy in LEGACY_STORY_PHRASES:
            assert legacy not in p.description_md

    for slug, (diff, expected_topics) in NEW_10_SLUGS.items():
        p = by_slug[slug]
        assert p.version >= 1
        assert p.difficulty.value == diff
        assert set(p.topics) == expected_topics
        assert p.checker == "tokens"
        assert len(p.examples) >= 3
        assert p.starters.python3.strip()
        assert p.starters.cpp.strip()

    difficulties = [p.difficulty.value for p in bank.problems]
    assert difficulties.count("easy") == 8
    assert difficulties.count("medium") == 10
    assert difficulties.count("hard") == 0

    # Ensure no hidden testcases or reference solutions are stored in public manifest
    raw_dict = json.loads(raw)
    assert "hidden" not in raw_dict
    for item in raw_dict["problems"]:
        assert "hidden" not in item
        assert "references" not in item


# Realistic buggy implementations that MUST be rejected by public + hidden testcases
WRONG_SOLUTIONS_PY: dict[str, list[tuple[str, str]]] = {
    "move-zeroes": [
        (
            "breaks_relative_order_by_sorting",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\na=d[1:1+n]\nprint(*(sorted([x for x in a if x!=0])+[0]*a.count(0)))\n",
        ),
        (
            "drops_zeroes_instead_of_appending",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\na=d[1:1+n]\nprint(*[x for x in a if x!=0])\n",
        ),
    ],
    "reverse-linked-list": [
        (
            "returns_unreversed",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\nprint(*d[1:1+n])\n",
        ),
        (
            "drops_last_element",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\na=d[1:1+n]\nprint(*list(reversed(a))[:-1])\n",
        ),
    ],
    "remove-duplicates-from-sorted-array": [
        (
            "returns_all_elements_without_dedup",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\na=d[1:1+n]\nprint(n)\nif a: print(*a)\n",
        ),
        (
            "skips_negative_duplicates_bug",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\na=d[1:1+n]\nu=[x for x in sorted(set(a)) if x>=0]\nprint(len(u))\nif u: print(*u)\n",
        ),
    ],
    "implement-queue-using-stacks": [
        (
            "behaves_like_lifo_stack_not_fifo",
            "import sys\nlines=sys.stdin.read().splitlines()\nq=int(lines[0]); st=[]\nfor l in lines[1:1+q]:\n p=l.split()\n if p[0]=='PUSH': st.append(int(p[1]))\n elif p[0]=='POP': print(st.pop() if st else 'EMPTY')\n elif p[0]=='PEEK': print(st[-1] if st else 'EMPTY')\n elif p[0]=='EMPTY': print('YES' if not st else 'NO')\n",
        ),
    ],
    "merge-sort": [
        (
            "sorts_descending_instead_of_ascending",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\nprint(*sorted(d[1:1+n], reverse=True))\n",
        ),
        (
            "deduplicates_while_sorting",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn=d[0] if d else 0\nprint(*sorted(set(d[1:1+n])))\n",
        ),
    ],
    "kth-largest-element": [
        (
            "uses_distinct_set_instead_of_multiset",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn,k=d[:2]; a=sorted(set(d[2:2+n]), reverse=True)\nprint(a[min(k-1,len(a)-1)])\n",
        ),
        (
            "returns_kth_smallest",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn,k=d[:2]; a=sorted(d[2:2+n])\nprint(a[k-1])\n",
        ),
    ],
    "longest-substring-without-repeating-characters": [
        (
            "forgets_max_left_on_abba_bug",
            "import sys\ns=sys.stdin.readline().rstrip('\\r\\n')\nlast={}; left=0; best=0\nfor r,c in enumerate(s):\n if c in last: left=last[c]+1\n last[c]=r; best=max(best, r-left+1)\nprint(best)\n",
        ),
        (
            "counts_unique_chars_instead_of_substring",
            "import sys\ns=sys.stdin.readline().rstrip('\\r\\n')\nprint(len(set(s)))\n",
        ),
    ],
    "lowest-common-ancestor": [
        (
            "always_returns_root_0",
            "print(0)\n",
        ),
        (
            "ignores_self_ancestor_case",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn,u,v=d[:3]; ch=[(d[3+2*i],d[4+2*i]) for i in range(n)]\npar=[-1]*n; dep=[0]*n; st=[0]\nwhile st:\n x=st.pop()\n for c in ch[x]:\n  if c!=-1: par[c]=x; dep[c]=dep[x]+1; st.append(c)\nif u==v: print(0)\nelse:\n while dep[u]>dep[v]: u=par[u]\n while dep[v]>dep[u]: v=par[v]\n while u!=v: u=par[u]; v=par[v]\n print(par[u] if par[u]!=-1 else 0)\n",
        ),
    ],
    "shortest-path-dijkstra": [
        (
            "uses_32bit_overflow_truncation",
            "import heapq,sys\nd=list(map(int,sys.stdin.read().split()))\nn,m,s=d[:3]; adj=[[] for _ in range(n)]\nfor i in range(m): adj[d[3+3*i]].append((d[4+3*i],d[5+3*i]))\ndist=[-1]*n; dist[s]=0; h=[(0,s)]\nwhile h:\n du,u=heapq.heappop(h)\n if du!=dist[u]: continue\n for v,w in adj[u]:\n  nd=(du+w)%(1<<31)\n  if dist[v]==-1 or nd<dist[v]: dist[v]=nd; heapq.heappush(h,(nd,v))\nprint(*dist)\n",
        ),
        (
            "ignores_weights_uses_unweighted_bfs",
            "from collections import deque\nimport sys\nd=list(map(int,sys.stdin.read().split()))\nn,m,s=d[:3]; adj=[[] for _ in range(n)]\nfor i in range(m): adj[d[3+3*i]].append((d[4+3*i],d[5+3*i]))\ndist=[-1]*n; dist[s]=0; q=deque([s])\nwhile q:\n u=q.popleft()\n for v,w in adj[u]:\n  if dist[v]==-1: dist[v]=dist[u]+w; q.append(v)\nprint(*dist)\n",
        ),
    ],
    "course-schedule": [
        (
            "ignores_self_loop_and_only_checks_m_lt_n",
            "import sys\nd=list(map(int,sys.stdin.read().split()))\nn,m=d[:2]\nprint('YES' if m<n else 'NO')\n",
        ),
        (
            "always_prints_yes",
            "print('YES')\n",
        ),
    ],
}


def test_wrong_solutions_are_rejected_for_all_10_new_problems(tmp_path):
    bundle_env = os.getenv("PRACTICE_GOLDEN_PRIVATE_BUNDLE")
    if not bundle_env:
        pytest.skip("Set PRACTICE_GOLDEN_PRIVATE_BUNDLE to run hidden-case wrong-solution discrimination tests")
    bank = load_golden_bank(Path(bundle_env))
    by_slug = {p.public.slug: p for p in bank.problems}

    for slug, wrong_list in WRONG_SOLUTIONS_PY.items():
        problem = by_slug[slug]
        for bug_name, code in wrong_list:
            script = tmp_path / f"{slug}_{bug_name}.py"
            script.write_text(code, encoding="utf-8", newline="\n")
            rejected = False
            for case in problem.cases:
                res = subprocess.run(
                    [sys.executable, "-I", "-B", str(script)],
                    input=case.stdin.encode("utf-8"),
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                if res.returncode != 0 or not matches_output("tokens", res.stdout, case.expected_stdout):
                    rejected = True
                    break
            assert rejected, f"Buggy solution '{bug_name}' unexpectedly passed ALL cases of {slug}!"


def test_sandbox_output_limits_separate_internal_grading_from_public_display():
    from app.practice import judge0, judging

    assert judge0.OUTPUT_LIMIT == 2 * 1024 * 1024
    assert judge0.MAX_FILE_SIZE_KIB == 2048
    # Base64-encoded 2 MiB stdout (~2.67 MiB) + JSON envelope must fit inside RESPONSE_LIMIT
    assert judge0.RESPONSE_LIMIT >= (judge0.OUTPUT_LIMIT * 4) // 3 + 4096
    assert judging.PUBLIC_OUTPUT_DISPLAY_LIMIT == 64 * 1024

    capped = judging.public_output(b"A" * 200_000)
    assert len(capped.encode("utf-8")) == 64 * 1024
