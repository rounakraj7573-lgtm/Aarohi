# Aarohi independent audit tracker

Last audit: 2026-12-23 (UTC)
Repository: `rounakraj7573-lgtm/Aarohi`, branch `main`
Current HEAD: `5a25f988782a918fe9abebb9fd5b6fc128655ddd`
Backend: `srv-dbj1f23bc2fs73bj179g`
Frontend: `srv-dbk5bm0u01pc7393jgtg`
Budget constraint: ₹0 only. No billing change, paid dependency, paid provider call, secret value read/changed, or remote Python execution.

## Latest verification

- GitHub Actions run #399 (`51300123243`) for HEAD `5a25f98`: SUCCESS.
- Frontend Node behaviour tests: 24 passed, 0 skipped.
- Backend pytest suite: 150 passed.
- Backend compile and frontend JavaScript syntax checks: passed.
- Render backend deploy `dep-dclpdhnf3r2c73cf1i50`: LIVE for HEAD `5a25f98`.
- Render frontend deploy `dep-dclpdhnf3r2c73cf1ieg`: LIVE for HEAD `5a25f98`.
- Latest backend startup logs: application startup complete, Uvicorn listening on port 10000, internal HEAD / 200, GET / 200.
- The latest application source file `app.py` was not changed in commit `5a25f98`; that commit adds regression tests only. The latest production-code changes remain the earlier DNS-pinned website-reader implementation and charset correction.

## Feature ledger

| Area | Status | Evidence / limitation |
|---|---|---|
| GitHub CI | VERIFIED | Run #399 succeeded: 24 frontend tests and 150 backend tests, no skips. |
| Backend Render deployment | VERIFIED | Latest deploy LIVE; startup complete; internal root GET 200. |
| Frontend Render deployment | VERIFIED | Latest static-site deploy LIVE. |
| Homepage/mobile UI | PARTIAL | Automated behaviour/CSS checks exist; no real Android browser interaction in this audit. |
| Public API/health | PARTIAL | Unit tests cover health response; public URL fetch failed from audit environment; Render backend healthCheckPath is still blank. |
| AI provider chat | PARTIAL | Mocked tests/configuration only; no authenticated production provider call. |
| Memory/chat history | PARTIAL | Code and mocked tests exist; no production profile round-trip or cross-device restore. |
| Workspace/cloud storage | PARTIAL | Turso is configured by environment-variable names; no real production save/read/update/download/delete round-trip was demonstrated. Tests use mocked/in-memory storage. |
| Backup export/import | PARTIAL | Source and tests cover flows; no real browser download/import or second-device restore. |
| Calculator | PARTIAL | Safe arithmetic tests pass; no live deployed API smoke test. |
| World News/web search | PARTIAL | Synthetic/mocked tests only; no live article provenance, original URL, publication date and country-diversity audit. |
| Website Reader | PARTIAL | DNS-pinned transport, redirect revalidation, XHTML parser test, mixed public/private DNS rejection, TLS SNI and response-size regression tests pass. No live production fetch was verified. |
| Python | PARTIAL | Restricted evaluator tests pass. Full cloud Python is not enabled or verified; keep disabled until an independently confirmed ₹0 quota is available. |
| CORS/auth/rate limits | PARTIAL | Selected unit tests only; no production security/abuse test. Rate limiting is process-local. |
| Security | PARTIAL | URL validation/pinning, TLS hostname, response size and header tests exist; no independent security assessment. |
| Performance/errors | NOT TESTED | No sustained load, latency baseline or production error-rate review. |

## Website Reader regression coverage added in HEAD

Commit `5a25f988782a918fe9abebb9fd5b6fc128655ddd` adds tests for:
- DNS responses containing both public and private IPs (reject all).
- HTTPS socket connects to the pinned numeric IP while TLS SNI retains the original hostname.
- Response body read limit and rejection of oversized content.

Existing tests also cover private redirect rejection, XHTML content-type parsing, non-HTML responses and oversized declared content.

These are automated regression tests; they do not prove that arbitrary external publisher sites are reachable or readable in production.

## Outstanding blockers — do not mark complete

1. Public endpoint reachability and `GET /api/health` response remain unverified; the audit network could not resolve/open the Render public URLs.
2. Render backend `healthCheckPath` is blank despite `render.yaml` specifying `/api/health`. The available connected Render controls do not expose a supported safe service-settings update. Do not recreate the production service just to change this.
3. Real authenticated Turso save/read/update/delete and fresh-session persistence need an authorized disposable test workspace; no user workspace data should be inspected.
4. Cross-device profile/memory and backup restore need a second browser/device.
5. Live provider chat, live multi-country news provenance, live webpage reader, and real Android download/import remain unverified.
6. Full remote Python remains disabled until a genuine zero-cost allowance is independently confirmed.
7. Load/performance and broader production security testing remain outstanding.

## Safety and cost

- Render Free plan retained.
- No secrets or secret values read/changed.
- No user workspace contents accessed.
- No destructive production data operation.
- No paid API, paid dependency, billing upgrade, paid quota, or remote sandbox execution.
- A CI pass or LIVE deployment is not evidence that every product feature works end-to-end.


## Rerun evidence — 2026-12-24 11:18 IST

- Current main HEAD is `e3af1e8cb031541697a8d2ad0556778e670cd3b9` (commit message: documentation/status update). It supersedes the earlier HEAD recorded above. Intervening commits: `8251de4` added the 2026-12-24 audit note; `692544d` updated README authorization documentation. The latest runtime-affecting change remains the website-reader work/tests at `5a25f98`; no application runtime feature code changed in the commits after that.
- GitHub Actions push run #403, ID `51504007862`, for HEAD `e3af1e8`: SUCCESS. Its job completed all substantive steps successfully: dependency install, backend compile, frontend JavaScript syntax, frontend behaviour tests, and backend tests. The connector exposed one job and step statuses but no test-count summary; no counts are inferred.
- Render backend latest deploy `dep-dcm9dgr9eibc73aa524g` for `e3af1e8`: LIVE, completed 2026-12-24 03:53:06Z. Latest logs show app startup complete, Uvicorn on `0.0.0.0:10000`, internal `HEAD /` 200 and `GET /` 200. Service remains Free, branch main, auto-deploy on. Live `healthCheckPath` is still empty although `render.yaml` declares `/api/health`.
- Render frontend latest deploy `dep-dcm9dgp7lnhs73cqhqrg` for `e3af1e8`: LIVE, completed 2026-12-24 03:51:38Z. Static site publish path remains `static`, with empty build command.
- Fresh public probes this run: browser fetch of backend `/api/health` and frontend root could not be opened by the audit web runtime. Render logs show internal backend root success, not public frontend/browser success. Public HTTP health therefore remains PARTIAL.
- The previously stored `audits/2026-12-24.md` snapshot incorrectly calls `692544d` the latest main HEAD and lists its deploys as latest. This rerun establishes the corrected current HEAD and deploys above. Treat the feature limitations below as still open; documentation-only commits do not resolve them.
- Status ledger remains: VERIFIED 3 (CI, backend deployment/startup, frontend deployment); PARTIAL 13 (homepage/mobile, public API/health, AI provider/chat, memory, workspace CRUD/persistence, backup export/import, calculator, world news/search, website reader live fetch, GitHub reader, CORS/auth/rate limits, security, performance/error handling); FAIL 0; NOT TESTED 2 (cross-device restore, remote cloud Python). The earlier tracker groups some of these rows; these counts are feature-level audit areas, not a claim that all subfeatures are verified.
- Changed-but-not-working / gaps: no new runtime code is evidenced as broken in this commit range. Main known configuration mismatch is Render's blank live `healthCheckPath` versus `render.yaml` `/api/health` (severity: medium; fix appears safe only through a supported Render service-settings update, which is not exposed by the current connected controls). Test suites are predominantly mocks/in-memory for provider, Turso, news and reader integration; this creates false confidence if CI is treated as end-to-end proof. No authenticated production workspace data was accessed to test these paths.
- No production data changes, secret reads/updates, paid services/APIs/dependencies, billing changes, or remote Python execution. No source bug was patched because this run did not reproduce an application-code defect safely. ₹0 constraint preserved.

## Next priorities

1. Resolve public endpoint reachability and validate `GET /api/health` JSON; keep status PARTIAL until a real public response is captured.
2. Safely set Render HTTP health-check path to `/api/health` only if a supported service-settings operation becomes available; do not recreate the service.
3. Use an explicitly authorized disposable test workspace for authenticated Turso profile and file CRUD/read-after-write/download plus namespace-isolation tests.
4. Run live, provenance-aware news and direct-page reader checks; record live fetch versus snippet fallback distinctly.
5. Validate real Android file-picker backup/import and second-device restore; keep remote Python disabled absent account-specific confirmed ₹0 allowance.
