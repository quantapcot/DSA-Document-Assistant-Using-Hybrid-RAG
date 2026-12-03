"""Deterministic, read-only State 2 probes. No model/index/provider access."""
from dataclasses import asdict
import json
from pathlib import Path
import sys
import importlib
import subprocess
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
if "--baseline" in sys.argv:
    # Execute the exact committed source in isolated module objects; no checkout,
    # reset, branch mutation or artifact rewrite is involved.
    for name in ("app.orchestration.intent_router", "app.orchestration.study_evidence", "app.generation.study_planner"):
        importlib.import_module(name.rpartition(".")[0])
        path = "backend/" + name.replace(".", "/") + ".py"
        original = subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT).decode("utf-8")
        module = ModuleType(name)
        module.__file__ = str(ROOT / path)
        module.__package__ = name.rpartition(".")[0]
        sys.modules[name] = module
        exec(compile(original, str(ROOT / path), "exec"), module.__dict__)
from app.orchestration.intent_router import plan_chat_query
from app.orchestration.study_evidence import quiz_topic_filter, roadmap_topic_filter
from app.generation.study_planner import build_curriculum
from app.schemas.contracts import QuizRequest
from pydantic import ValidationError


def read(path):
    return [json.loads(line) for line in (ROOT / path).read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    # Synthetic teaching passages, not new ground truth or benchmark labels.
    texts = [
        "A dynamic array stores elements contiguously and doubles capacity when full.",
        "A linked list stores nodes connected by pointers to the next node.",
        "A stack uses LIFO ordering and supports push and pop operations.",
        "A queue uses FIFO ordering and supports enqueue and dequeue operations.",
        "A binary tree contains at most two children for every node.",
        "A binary search tree stores smaller keys in the left subtree.",
        "An AVL tree is a balanced binary search tree and uses rotations.",
        "A heap stores a complete binary tree and implements a priority queue.",
        "A graph represents vertices and edges using an adjacency list or matrix.",
        "BFS uses a queue to visit vertices in order of distance.",
        "DFS uses a stack to visit graph vertices before backtracking.",
        "Dijkstra computes shortest paths in a graph with nonnegative edge weights.",
        "Merge sort divides the array and merges sorted halves in order.",
        "Time complexity measures running time as a function of input size.",
        "Dynamic programming stores solutions of overlapping subproblems in a table.",
        "A hash table maps keys to buckets and handles collisions by chaining.",
    ]
    evidence = [dict(filename=f"lesson{i}.pdf", page=1, chunk_id=str(i), text=text) for i, text in enumerate(texts)]
    result = {"mode": "deterministic_probe_not_live_acceptance", "chat": [], "quiz": [], "roadmap": []}
    for row in read("evaluation/datasets/questions_40.jsonl"):
        result["chat"].append({"id": row["query_id"], **asdict(plan_chat_query(row["query"]))})
    for row in read("evaluation/results/study_features/live_http/http_quiz.jsonl"):
        topic = row.get("sent_topic") or row.get("topic") or row.get("request_topic")
        if topic is None:
            continue
        try:
            QuizRequest(topic=topic)
        except ValidationError:
            result["quiz"].append({"topic": topic, "expected_http_status": 422, "matched": []})
            continue
        search, matches = quiz_topic_filter(topic)
        result["quiz"].append({"topic": topic, "search": search, "matched": [i for i, item in enumerate(evidence) if matches(item)]})
    for row in read("evaluation/results/study_features/live_http/http_roadmap.jsonl"):
        topic = row["goal"]
        matches = roadmap_topic_filter(topic)
        catalog, _ = build_curriculum(evidence, topic)
        result["roadmap"].append({"id": row["scenario_id"], "goal": topic,
            "matched": [i for i, item in enumerate(evidence) if matches(item["text"])],
            "catalog": [asdict(entry) for entry in catalog]})
    Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
