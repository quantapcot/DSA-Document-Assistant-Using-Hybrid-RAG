# State 6.3.3 implementation report

## 1. Overview

State 6.3.3 implements the first eight Golden problems and an operator CLI to validate and seed them into the existing PostgreSQL catalog. The starting commit was **d54163b**, the State 6.3.2 implementation report. The seed uses the existing Alembic revision **6a03** and the catalog's publication rules.

## 2. Golden problems

| Slug | Difficulty | Topics | Semantics |
| --- | --- | --- | --- |
| two-sum | Easy | array, hash-table | Return the unique pair of distinct zero-based indices in ascending order. |
| binary-search | Easy | searching, array | Return the first matching index in a nondecreasing array, or −1. |
| valid-parentheses | Easy | stack, string | Check nesting of all three bracket types. An empty string is valid. |
| maximum-subarray | Medium | array, dynamic-programming | Maximize the sum of a nonempty contiguous segment. |
| binary-tree-inorder-traversal | Easy | tree, dfs | Traverse indexed nodes in inorder, with node 0 as root when present. |
| number-of-islands | Medium | graph, bfs, dfs | Count land components using four-directional adjacency. |
| coin-change | Medium | dynamic-programming | Find the minimum number of coins with unlimited reuse, or return −1. |
| merge-intervals | Medium | sorting, array | Merge overlapping closed intervals, including shared endpoints, and return sorted disjoint intervals. |

## 3. Topics and difficulty

The bank contains four Easy problems, four Medium problems and 11 distinct topics. All eight statements were written in Vietnamese for standalone stdin/stdout programs and include constraints, resource limits and explained public examples.

## 4. Language and starter coverage

Each problem has four language records for Python 3, C++17, C++20 and C++23, for **32 records** total. The starter code parses input, defines the algorithm entry point and formats output. The TODO body returns a placeholder. The three C++ profiles share C++17-compatible source.

## 5. Reference solutions

The reference implementations use hash lookup, lower-bound search, a stack, Kadane's algorithm, iterative inorder traversal, iterative graph traversal, coin-change dynamic programming and a sort-and-scan interval merge. They use the Python and C++ standard libraries. Each reference is stored in the restricted database column for its language record.

The public tracked manifest is at `backend/app/practice/seed_data/golden.json`. Because the GitHub repository is public, the hidden cases and references live in a separate private seed artifact. The CLI verifies the artifact's exact bytes using the SHA-256 value pinned in the tracked manifest before parsing or executing it. The local handoff file is `.venv/state633-golden-private/golden-private.json` under the original workspace root. That path is outside the feature worktree and ignored by Git. Distribute the artifact privately to content maintainers who need to seed another checkout or environment. [GitHub repository](https://github.com/quantapcot/DSA-Document-Assistant-Using-Hybrid-RAG).

## 6. Testcase coverage

Each problem has three public examples and eight hidden cases. The bank contains **24 public and 64 hidden cases**, using the `tokens` checker throughout. Each visibility group has its own one-based positions. Public examples carry Vietnamese explanations. Cases include empty or minimal inputs where allowed, duplicates, negative values, endpoint behavior and stress inputs up to the documented maximum sizes.

## 7. Seeding and idempotency

Run the following from `backend/`. Supply `AUTH_MIGRATION_DATABASE_URL` through the existing secure configuration for the Migration/Content login. Set `$bundle` to the trusted private artifact and `$cxx` to the local compiler executable.

```powershell
python -m app.practice.seed --validate --private-bundle $bundle --cxx $cxx
python -m app.practice.seed --dry-run --private-bundle $bundle --cxx $cxx
python -m app.practice.seed --apply --private-bundle $bundle --cxx $cxx
```

The CLI defaults to a read-only dry run and shows creates, skips, conflicts and planned counts. Apply validates the reference cases before beginning the write transaction. The transaction takes a PostgreSQL advisory lock, recomputes the plan, inserts draft versions and their child records, then publishes the validated drafts and updates their pointers. An identical active published version is skipped. A conflicting slug, version, topic label or published payload stops the batch. A write failure rolls back the batch.

## 8. Database roles and security

The CLI requires the Migration/Content login that owns the Practice schema. It obtains the connection from `AUTH_MIGRATION_DATABASE_URL`. The existing PostgreSQL grants isolate reference and hidden content from public catalog reads. Separate-login tests verify that the API sees only the public view, the worker can read hidden testcase data needed for judging, and both runtime roles are denied reads of reference source. The API role is also denied direct hidden testcase reads. Runtime roles cannot run the seed.

## 9. Reference solution validation

Local validation used Python 3.13.13 and GCC 16.2.0 (MSYS2 UCRT64). Each C++ reference compiled separately with `-std=c++17`, `-std=c++20` and `-std=c++23`. Each profile passed 88 cases, for **352 passing reference runs** across four profiles. The separate starter smoke test compiled the C++ starters and successfully ran a public input in each profile, for **32 passing starter runs**. The validator uses temporary build directories and process timeouts. Output comparisons split stdout and the expected result on whitespace and compare the tokens exactly.

## 10. Test commands and results

The commands ran in the feature worktree using PostgreSQL 16.16 and `psql` 16.16. In these commands, `$python` is `C:/Program Files/Python313/python.exe`, `$venv` is the original workspace's ignored `.venv` directory, and `$scratch` is its `state633-tests` subdirectory. The runs used the isolated test DSN in `AUTH_TEST_POSTGRES_URL`, the client in `PRACTICE_TEST_PSQL`, the pinned bundle in `PRACTICE_GOLDEN_PRIVATE_BUNDLE`, and the compiler in `PRACTICE_GOLDEN_CXX`. The standalone CLI also used the repository's `backend` on `PYTHONPATH`.

```powershell
& $python -m app.practice.seed --validate --private-bundle (Join-Path $venv 'state633-golden-private/golden-private.json') --cxx 'C:/msys64/ucrt64/bin/g++.exe'
& $python -m pytest -q --tb=short -rs tests/auth/test_practice_seed.py --basetemp (Join-Path $scratch 'seed')
& $python -m pytest -q --tb=short -rs tests/practice tests/auth tests/integration/test_study_sessions.py --ignore=tests/auth/test_practice_seed.py --basetemp (Join-Path $scratch 'regression')
```

| Run | Passed | Failed | Skipped | Duration |
| --- | ---: | ---: | ---: | ---: |
| Seed integration and program validation | 6 | 0 | 0 | 74.58 s |
| Practice, Auth and Study Sessions regression | 66 | 0 | 0 | 107.07 s |

The standalone validator exited successfully after 352 runs. The seed suite covered the trusted bundle digest, full reference and starter validation, the CLI's read-only preview and explicit apply, eight published versions, repeatability, role restrictions, conflicts and rollback after a database error partway through a batch. The two pytest commands exercised disjoint sets for **72 passing tests** total. The regression run emitted 15 existing dependency and Windows path deprecation warnings.

## 11. Known limitations

The deployment database requires an explicit import by its Migration/Content owner with the trusted private artifact. The verification databases are disposable. A checkout without the private artifact cannot validate or apply the Golden bank. The catalog API and editor remain future work. Judge0 qualification, sandbox resource enforcement and submission judging belong to State 6.5.

## 12. Conclusion

**PASS. State 6.3.3 is ready for review before State 6.3.4.** All eight problems seeded successfully on the isolated database and passed the reference, starter, data integrity and privilege checks.
