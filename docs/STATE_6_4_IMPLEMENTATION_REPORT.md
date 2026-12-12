# State 6.4 — Coding Workspace

## Scope

Implemented on `feat/state-6-coding-workspace` in a separate worktree based on `df9cb3c`, the merge that includes State 6.3.6. The Coding Workspace is available at the existing `/practice/:slug` route. Practice still uses Account JWTs, the existing API client and the public catalog. The Problem Bank and backend API contracts are unchanged.

## Workspace and editor

- The workspace keeps the problem statement, input/output, constraints and public examples on the left. The right side contains Monaco and a testcase/results panel. Desktop users can resize both splits with a pointer or the arrow keys. The panels stack at tablet and mobile widths. The in-page expanded editor retains its model, and Escape restores the normal view.
- The toolbar offers Python 3, C++17, C++20 and C++23 according to the versions returned by the API. C++17 is preferred when available. Font size is adjustable from 12 to 24 px. Monaco follows the app theme and supports highlighting, line numbers, indentation, bracket matching, find and standard editor shortcuts.
- Verified npm packages are `@monaco-editor/react@4.7.0`, `monaco-editor@0.58.0` and `react-resizable-panels@4.27.2`. Both React packages declare React 19 support. Vite lazy-loads the editor, with local C++/Python grammar chunks and a same-origin editor worker. If the editor chunk fails, the UI offers to reload the page.
- `CodingWorkspace` coordinates layout, language and editor preferences. `ProblemStatement`, `WorkspaceToolbar`, `WorkspaceEditor` and `WorkspaceResults` manage their respective panels. The old read-only starter viewer was replaced. The copy action still copies the API starter.

## Drafts, execution and Tutor

- Drafts use `localStorage` keys containing account ID, problem ID, version ID and language. Values are saved on each editor change, including intentionally blank drafts. The frontend initializes the selected language from the corresponding draft or the API starter. Autosave sends no request.
- Each editor mount owns its scope. Unmount and account guards reject late callbacks. Confirmed reset also invalidates callbacks from the old model before clearing that language's draft and restoring its starter. Other drafts are untouched. If storage fails, the app shows a warning and holds the unsaved value or reset in memory for the current account session.
- Run and Submit are disabled, with no execution requests or fabricated results. The TypeScript contracts in `types/practiceWorkspace.ts` reserve Run for published public examples and omit custom stdin. Submit uses the version's testcase suite and fails fast in the planned State 6.5 judge. The future result separates execution status and verdict, with optional compile diagnostics and time/memory measurements. Case-level output and metadata cover only public examples.
- A future Tutor component can receive a React ref typed as `WorkspaceHandle` and call `getTutorContext()` when the user invokes Tutor. The snapshot includes problem ID, version ID, exact language, current source and the public statement, constraints, examples and limits. The result field is optional for State 6.5 integration. An inactive account or detached editor returns no snapshot. No Tutor UI, request or prompt is introduced here.

## PowerShell setup on this machine

The worktree's ignored `.env` files reuse State 6.3's local configuration. PostgreSQL at `127.0.0.1:55432` passed the read-only Auth revision and Practice reader checks and returned eight published Golden problems. Mailpit is available at `http://127.0.0.1:8025`. This implementation did not create or modify PostgreSQL roles, migrate or seed the existing DB, or recreate its volumes. Tests using the live Auth flow create test-account and mail records.

Open separate PowerShell terminals. Use this directory in each:

```powershell
Set-Location -LiteralPath 'D:\Project\DSA-Document-Assistant-Using-Hybrid-RAG\.venv\state-6-coding-workspace'
```

In the Docker terminal, open Docker Desktop if needed and reuse the existing project:

```powershell
$docker = 'C:\Users\USER\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe'
& $docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml start
& $docker compose -p dsa-auth-dev -f docker-compose.auth-dev.yml ps
```

In the Backend terminal, run the following with the Python and dependencies used for the local Workspace check:

```powershell
$python = 'C:\Program Files\Python313\python.exe'
$env:PYTHONPATH = @(
    (Resolve-Path -LiteralPath 'backend').Path
    (Resolve-Path -LiteralPath '../state63-push-deps').Path
    (Resolve-Path -LiteralPath '../state6-deps313').Path
) -join [IO.Path]::PathSeparator
& $python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In the Email Worker terminal, use the same `$python` and `$env:PYTHONPATH` setup from above, then run:

```powershell
& $python -m app.auth.email_worker
```

In the Frontend terminal:

```powershell
Set-Location frontend/web
npm.cmd ci
npm.cmd run dev
```

Open <http://127.0.0.1:5173/practice>. For an independent Python environment, follow [Member Quick Start](STATE_6_MEMBER_QUICKSTART.md) and activate the environment in both Python terminals. The paths above reuse packages already available on this machine for Auth and Practice.

## Manual review checklist

**PASS.** The project owner confirmed that all six checks below passed and approved State 6.4.

1. Open Practice while signed out. Verify the sign-in gate, then log in and open Binary Search.
2. Verify the statement and examples. Edit C++17, switch to C++20, C++23 and Python 3, and return to C++17. Check that the draft is retained by language. Refresh and repeat.
3. Open a different problem, then sign in as a different account and open Binary Search. Confirm that no previous account or problem draft appears.
4. Cancel **Khôi phục mã**, then confirm it. Check that the current language reverts to the API starter while other drafts remain. The standalone copy button should still copy the starter after editing.
5. Toggle light/dark, change font size, use Ctrl+F and undo, drag both desktop dividers and try the arrow keys with each divider focused. Try **Phóng to trình soạn thảo** and Escape. Check a narrow window for page overflow.
6. Open **Testcase mẫu** and **Kết quả**. Samples should be public, results should be empty, and Run/Submit should remain unavailable. Check Network while editing. Draft content should never appear in a request payload.

## Verification

| Check | Result |
| --- | --- |
| `npm.cmd test` | **67 passed**, 0 failed, 0 skipped. Includes draft scope, blank draft restore, reset confirmation, storage failures, late events, Tutor snapshot and the existing Auth/Learning regressions. |
| `npm.cmd run lint` | **PASS** for both TypeScript configurations. |
| `npm.cmd run build` | **PASS**. Vite emitted a lazy editor chunk, separate Python/C++ grammar chunks and the local `editor.worker-*.js` asset. The build emitted the large-chunk warning. The editor chunk is approximately 3.12 MB minified and 809 kB gzip. |
| `npm.cmd run test:e2e -- --workers=1` with Playwright mock and Edge | **18 passed** in 1.2 minutes. The Workspace case ran on desktop, tablet and mobile using Monaco, four language profiles, theme, font size, keyboard resize on desktop, expand, reload and reset. The test observed no draft payload or CDN requests. |
| Production preview with real FastAPI, PostgreSQL and Mailpit | **1 selected Practice test passed** in 8.4 seconds. The flow verified a test account via email, loaded eight Golden problems, checked public examples and starters, edited Python, reloaded its draft, and verified Practice errors with an unavailable test backend. The worker asset returned JavaScript with HTTP 200 from the same preview origin. |
| Manual workspace acceptance | **PASS.** The project owner confirmed every checklist item and approved the release of State 6.4 to the feature branch. |

The first production-smoke attempt used a visibility assertion on Monaco's internal EditContext, which Chromium exposes as a focusable textbox without visible dimensions. The final test waits for the editor's rendered text and checks that the textbox is attached. No runtime change was needed for that failure.

### Remaining limits

- Drafts are plaintext browser storage on the current origin. Account scoping protects what the app displays, and draft data is accessible to the owner of the browser profile through its developer tools. There is no cross-device synchronization.
- Monaco loads only on the detail page, but its first load is larger than the previous read-only viewer. The Vite size warning remains.
- The production smoke used Vite preview, local FastAPI and the existing Docker PostgreSQL/Mailpit services. It did not rebuild the full Docker/Nginx stack or exercise external model downloads, live Groq calls or a physical mobile device.

**State 6.4 is approved.** State 6.5 will start after its implementation plan is provided.
