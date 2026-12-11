# State 6.3.5 Implementation Report — Coding Practice Problem Bank Frontend

## 1. Overview

State 6.3.5 integrates the **Coding Practice Problem Bank** directly into the existing React 19 / TypeScript / Vite / Tailwind CSS v4 frontend (`frontend/web/`) on branch `feat/state-6-coding-practice`, starting from backend commit `107f15c` (State 6.3.4 Problem Catalog APIs).

Authenticated users can browse the Golden DSA Problem Bank, search by title or slug, filter by difficulty and backend-driven topic counts, paginate results, inspect problem statements rendered with sanitized Markdown + KaTeX math, review ordered public examples, select among Python 3 / C++17 / C++20 / C++23, and copy language-specific starter code—all without depending on an anonymous Study Session.

## 2. Implemented Pages and Routes

| Route | Component | Purpose |
| --- | --- | --- |
| `/practice` | `PracticeBankPage` (`frontend/web/src/pages/PracticeBankPage.tsx`) | Problem Bank with URL-synced search, difficulty filter, dynamic topic filter, pagination, and auth gating. |
| `/practice/:slug` | `PracticeProblemPage` (`frontend/web/src/pages/PracticeProblemPage.tsx`) | Problem Detail with metadata header, Markdown statement sections, public examples, language tabs, and starter code viewer. |

Navigation integration:
- Added **Luyện Code** (`Code2` icon from `lucide-react`) to `NAV_ITEMS` in `frontend/web/src/components/shared/AppShell.tsx`.
- Exempted `/practice` and `/practice/*` from Study Session deleted/error overlays in `AppShell.tsx` (`bypassStudySessionOverlay = isAccountPage || isPracticePage`), ensuring Coding Practice remains accessible via Account Authentication even when the anonymous Study Session is unavailable or deleted.

## 3. UI Functionality

### Problem Bank (`/practice`)
- **Problem List:** Displays each problem's title, monospace slug, difficulty badge (`Dễ` / `Trung bình` / `Khó`), topic tags, and direct links to `/practice/:slug`.
- **Search (`q`):** Debounced (`250ms`) search input (max 100 chars) matching title or slug, plus Enter/button immediate trigger and a one-click clear button. Synced to URL query parameters.
- **Difficulty Filter:** Interactive filter buttons (`Tất cả`, `Dễ`, `Trung bình`, `Khó`) with `aria-pressed` state.
- **Dynamic Topic Filter:** Fetches live topics and `problem_count` badges from `GET /api/practice/topics` (no hardcoded topic list).
- **Pagination:** Uses `page`, `page_size` (20), and `total` with `Trang trước` / `Trang sau` controls and visible range summary. Any search, difficulty, or topic change resets pagination to page 1.
- **State Preservation:** Opening a problem passes `location.search` via router state (`fromSearch`) so navigating back restores prior filters and page.
- **States:** Loading skeletons, empty results (`EmptyState` with reset filters button), retryable API errors (`ErrorBanner`), and auth-required states (`PracticeAuthGate`).

### Problem Detail (`/practice/:slug`)
- **Header:** Title, difficulty badge, version badge (`v{version}`), slug, CPU limit (`cpu_limit_ms`), memory limit (`memory_limit_kib` formatted in MB/KiB), and topic tags.
- **Statement:** Reuses `MarkdownContent` (GFM, KaTeX math, `rehype-highlight`, `rehype-sanitize`) for `description_md`, `input_md`, `output_md`, and `constraints_md`.
- **Public Examples (`ExampleCaseList.tsx`):** Preserves backend example order (`position`), renders whitespace-preserving `stdin` and `expected_stdout` with copy-to-clipboard buttons, gracefully labels empty/blank-only inputs (`Rỗng` / `Dòng trống`), and renders `explanation_md` via `MarkdownContent` when present.
- **Language Selection & Starter Code (`StarterCodeViewer.tsx`):** Supports `Python 3` (`python3`), `C++17` (`cpp17`), `C++20` (`cpp20`), and `C++23` (`cpp23`). Defaults to `C++17` when available. Highlights source code using `highlight.js/lib/core` (`python` and `cpp` grammars), provides copy-to-clipboard of the exact unmodified `source_code`, handles long lines with internal horizontal scrolling (`overflow-x-auto`), and explicitly notes that code execution and submission are not yet enabled.
- **Error Handling:** Dedicated `404 problem_not_found` empty state with back link, plus `ErrorBanner` with retry for `503` / `403` / network / timeout errors.

## 4. Practice API Integration

- **Types (`frontend/web/src/types/practice.ts`):** Defines `Difficulty`, `SupportedLanguage`, `ProblemTopic`, `TopicSummary`, `ProblemListItem`, `ProblemPage`, `StarterCode`, `PublicExample`, `ProblemDetail`, and `ProblemListParams` matching `backend/app/practice/schemas.py`.
- **Client (`frontend/web/src/api/practice.ts`):** Implements `createPracticeApi(auth, base)` exposing:
  - `listProblems(params?, signal?)` → `GET /api/practice/problems`
  - `getProblem(slug, signal?)` → `GET /api/practice/problems/{slug}`
  - `listTopics(signal?)` → `GET /api/practice/topics`
- **Transport & Security:** Uses `API_BASE_URL`, `credentials: "omit"`, `cache: "no-store"`, `Authorization: Bearer <Account JWT>`, `AbortSignal` forwarding + 15s timeout, strict response schema parsing, and typed `PracticeApiError` mapping `401`, `403`, `404`, `422`, `503`, `timeout`, `aborted`, `network_error`, and `invalid_response` to Vietnamese user messages.
- **Isolation from `DsaApiClient`:** Does not call `DsaApiClient`, ensuring Practice `401` errors never reset the anonymous Study Session.

## 5. Account JWT Integration

- `PracticeAuthGate` (`frontend/web/src/components/practice/PracticeAuthGate.tsx`) consumes `useAuth()` and handles all four states:
  - `loading`: Accessible status message and `Skeleton` placeholders.
  - `anonymous`: `EmptyState` explaining the account requirement with links to `/login` and `/register`.
  - `unavailable`: `ErrorBanner` displaying `error.message` with retry calling `auth.refresh()`.
  - `authenticated`: Renders Practice content for the authenticated `Account`.
- Raw JWTs are never exposed on `AuthSnapshot` / `useAuth()` and are never persisted in `localStorage` or `sessionStorage`.

## 6. AuthStore Changes

Modified `frontend/web/src/auth/store.ts`:
- Extended `private withAccess<T>` with an optional `unauthorized: (error: unknown) => boolean` predicate so callers using domain-specific API errors (such as `PracticeApiError` with `status === 401`) reuse the exact same proactive expiry check, single-flight refresh, account-identity check, and retry-once behavior.
- Added public `requestWithAccess<T>(request, unauthorized?)` enforcing `this.mutations === 0`, session `epoch` checks, account-ID consistency after completion, and clearing auth state only on unrecoverable `401` errors while leaving non-`401` errors (e.g., `404`, `503`, `aborted`) intact.
- Updated `mutate` / `login` so `this.mutations` is decremented before `this.accept(session)` publishes the authenticated snapshot to `useSyncExternalStore` subscribers, eliminating a race condition where newly mounted authenticated components called `requestWithAccess` while `this.mutations` was still `1`.

## 7. React Query Cache Isolation

- All Practice queries include the authenticated `user.id` in their query keys:
  - `["practice", "topics", user.id]`
  - `["practice", "problems", user.id, queryParams]`
  - `["practice", "problem", user.id, slug]`
- Added `PracticeAuthCacheSync` in `frontend/web/src/App.tsx` (inside `QueryClientProvider` and `AuthProvider`) to call `queryClient.removeQueries({ queryKey: ["practice"] })` whenever `user?.id` transitions (logout or account switch), preventing stale Practice data from persisting across accounts.

## 8. Responsive Design

- Reuses existing CSS custom properties (`--surface`, `--border`, `--code-bg`, etc.), light/dark theming, and `Card`/`Badge`/`Button`/`Input`/`Tabs`/`Skeleton` primitives.
- Problem Detail uses a 12-column responsive grid (`lg:grid-cols-12`, sticky starter code pane on desktop, stacked vertical layout on tablet/mobile).
- All code blocks, example I/O panes, and Markdown/KaTeX containers apply `min-w-0` and `overflow-x-auto` to prevent horizontal overflow at `1366px`, `768px`, and `390px`.

## 9. Files Created and Modified

### Created
- `frontend/web/src/types/practice.ts` — Practice TypeScript types matching backend schemas.
- `frontend/web/src/api/practice.ts` — Dedicated Account-JWT Practice API client and typed error mapping.
- `frontend/web/src/components/practice/practiceDisplay.tsx` — Difficulty badges, language metadata, default `cpp17` helper, and limit formatters.
- `frontend/web/src/components/practice/PracticeAuthGate.tsx` — Shared auth state gate (`loading`, `anonymous`, `unavailable`, `authenticated`).
- `frontend/web/src/components/practice/ExampleCaseList.tsx` — Ordered public example renderer with copy and empty-input handling.
- `frontend/web/src/components/practice/StarterCodeViewer.tsx` — Syntax-highlighted (`highlight.js`) starter code viewer with copy button and read-only notice.
- `frontend/web/src/pages/PracticeBankPage.tsx` — Problem Bank page (`/practice`).
- `frontend/web/src/pages/PracticeProblemPage.tsx` — Problem Detail page (`/practice/:slug`).
- `frontend/web/src/test/practice-handlers.ts` — Test-only MSW handlers and Golden bank fixtures.
- `frontend/web/src/test/practice.test.tsx` — Vitest + Testing Library + MSW tests for Practice API, auth/cache isolation, Problem Bank, and Problem Detail.
- `docs/STATE_6_3_5_IMPLEMENTATION_REPORT.md` — This implementation report.

### Modified
- `frontend/web/src/auth/store.ts` — Added `requestWithAccess`, customizable unauthorized predicate in `withAccess`, and race-free `login` snapshot publication.
- `frontend/web/src/App.tsx` — Registered `/practice` and `/practice/:slug`, added `PracticeAuthCacheSync`, and optional `authStore` prop on `AppProviders`.
- `frontend/web/src/components/shared/AppShell.tsx` — Added **Luyện Code** navigation item (`Code2` icon) and exempted Practice routes from Study Session overlays.
- `frontend/web/src/mocks/server.ts` — Registered `practiceHandlers` for Vitest MSW server (browser `src/mocks/browser.ts` remains unchanged).
- `frontend/web/src/test/auth.test.tsx` — Added unit tests for `AuthStore.requestWithAccess`.
- `frontend/web/e2e/app.spec.ts` — Added responsive E2E test covering `/practice` and `/practice/two-sum` across desktop, tablet, and mobile viewports.
- `frontend/web/playwright.config.ts` — Added optional `PLAYWRIGHT_CHANNEL` environment variable support (no behavior change when unset).

## 10. Tests and Actual Results

All commands were executed in `frontend/web/`:

| Check | Command | Result |
| --- | --- | --- |
| TypeScript lint | `npm run lint` | **PASS** (exit code 0, `tsconfig.app.json` + `tsconfig.node.json`) |
| Production build | `npm run build` | **PASS** (exit code 0, `tsc -b && vite build`, 2501 modules transformed in 23.07s) |
| Unit & Integration tests (Vitest) | `npm test -- --maxWorkers=1` | **PASS** — **8/8 test files passed, 62/62 tests passed** (20 new Practice tests, 16 Auth tests including `requestWithAccess`, plus all existing Chat, Quiz, Study Topics, Documents/Session, API Client, and Validation suites) |
| Browser E2E & Responsive Layout (Playwright) | `$env:PLAYWRIGHT_CHANNEL='msedge'; npm run test:e2e -- --workers=2` | **PASS** — **18/18 tests passed** across `desktop` (`1366x860`), `tablet` (`768x1024`), and `mobile` (`390x844`), including zero horizontal overflow checks on `/practice` and `/practice/two-sum` |

Notes on test execution:
- Running `npm run test:e2e` with default Playwright bundled Chromium reported missing local binary `chromium_headless_shell-1255`; running via the installed Microsoft Edge Chromium channel (`PLAYWRIGHT_CHANNEL=msedge`) executed all 18 tests cleanly.
- Real-stack Playwright (`e2e/auth.real.spec.ts`) was not run because no live PostgreSQL + FastAPI + Mailpit stack was started in this session.

## 11. Known Limitations

- Code editing (Monaco Editor), code execution (`Run`), submission judging (`Submit`), Judge0/Worker integration, and AI Code Tutor are intentionally out of scope for State 6.3.5 and belong to later states.
- `src/mocks/browser.ts` retains study-only MSW handlers; browsing Coding Practice interactively requires a running Backend with Account Auth + seeded Golden Problem Bank (or route mocking as used in E2E).
- Existing Vite bundle size warning (>500 kB chunk due to KaTeX/Markdown/Highlight dependencies) remains unchanged from prior states.

## 12. Screenshots

No manual screenshots were committed; layout, responsive stacking, KaTeX rendering, starter code syntax highlighting, and zero horizontal overflow were verified automatically in real Chromium (Microsoft Edge) at `1366x860`, `768x1024`, and `390x844` via Playwright (`frontend/web/e2e/app.spec.ts`).

## 13. Conclusion

**PASS.** State 6.3.5 is complete, validated across TypeScript lint, production build, 62 Vitest unit/integration tests, and 18 Playwright responsive E2E tests with zero regressions, and is ready for review before State 6.3.6.
