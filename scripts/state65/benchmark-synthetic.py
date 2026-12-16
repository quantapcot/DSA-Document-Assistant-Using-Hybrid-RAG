"""Measure the legacy eight-problem Golden capacity profiles with generated inputs and source only.

Historical State 6.5.7 benchmark: kept unchanged for reproducibility on the 8-problem catalog
snapshot (do not use for Final 18-problem operational verification).
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from time import monotonic, sleep

from app.practice.judge0 import Judge0, Judge0Deletion

PUBLIC_MANIFEST = Path(__file__).resolve().parents[2] / "backend/app/practice/seed_data/golden.json"
HIDDEN_FIXTURES_PER_PROFILE = 8
SOURCES = {
    "python3": "print(2 * int(input()))",
    "cpp17": "#include <iostream>\nint main(){long long x; std::cin >> x; std::cout << 2*x;}",
}


def run_profile(judge, deletion, profile, language):
    count = len(profile["examples"]) + HIDDEN_FIXTURES_PER_PROFILE
    begin = monotonic()
    for value in range(1, count + 1):
        token = judge.create(language, SOURCES[language], f"{value}\n",
                             cpu_ms=profile["cpu_limit_ms"], memory_kib=profile["memory_limit_kib"])
        stop = monotonic() + 20
        while monotonic() < stop:
            result = judge.poll(token, stdout=True, metrics=False)
            if result.status > 2:
                deletion.delete(token)
                if result.status != 3 or result.stdout.strip() != str(2 * value).encode("ascii"):
                    raise RuntimeError("Synthetic runtime or checker case failed")
                break
            sleep(0.2)
        else:
            raise RuntimeError("Synthetic benchmark case was not confirmed terminal")
    return {"profile": profile["slug"], "language": language, "cases": count,
            "wall_seconds": round(monotonic() - begin, 2)}


def main():
    origin = os.environ["PRACTICE_JUDGE0_URL"]
    auth = os.environ["PRACTICE_JUDGE0_AUTH_TOKEN"]
    judge = Judge0(origin, auth)
    deletion = Judge0Deletion(origin, auth, os.environ["PRACTICE_JUDGE0_DELETE_TOKEN"])
    judge.check()
    deletion.check()
    profiles = json.loads(PUBLIC_MANIFEST.read_text(encoding="utf-8"))["problems"]
    if len(profiles) != 8:
        raise RuntimeError("Expected all eight profiles")

    def language_run(language):
        return [run_profile(judge, deletion, profile, language) for profile in profiles]

    with ThreadPoolExecutor(max_workers=2) as pool:
        for rows in pool.map(language_run, SOURCES):
            for row in rows:
                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()

