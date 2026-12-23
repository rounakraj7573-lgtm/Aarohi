# Aarohi audit tracker

Last audit: 2026-12-23 (UTC)
Repository: `rounakraj7573-lgtm/Aarohi`, branch `main`
Audited source HEAD: `1adfb9c4b0facddf7e4ed51e0e77353186d4f5d4`
Backend service: `srv-dbj1f23bc2fs73bj179g`
Frontend service: `srv-dbk5bm0u01pc7393jgtg`
Cost constraint: ₹0 only. No billing, paid API, paid dependency, secret change, or quota assumption was made.

## Status summary

- VERIFIED: 3
- PARTIAL: 10
- FAIL: 0 evidenced production failures in this run
- NOT TESTED: 1

A PARTIAL result means source/unit/CI/deploy evidence exists but the feature has not been demonstrated end-to-end in authenticated production. It must not be interpreted as a working production feature.

## Feature ledger

| Area | Status | Evidence and limitation |
|---|---|---|
| GitHub CI | VERIFIED | Push workflow run `51250236693` for HEAD completed successfully on 2026-12-23. Job `158307575921`: compile backend, frontend JS syntax, frontend behaviour tests and backend tests all succeeded. |
| Backend Render deployment | VERIFIED | Deploy `dep-dcll52tbedkc73a8gpog` for HEAD reached `live`; build and deploy events succeeded. Startup logs show Uvicorn listening on port 10000 and internal GET / returned 200. |
| Frontend Render deployment | VERIFIED | Deploy `dep-dcll52tbedkc73a8gq20` for HEAD reached `live`; static build/upload succeeded. |
| Homepage and mobile UI | PARTIAL | CI tests assert homepage/assets/mobile menu, viewport safe areas, reduced motion and CSS breakpoints. No real browser/Android interaction was performed in this run. |
| Backend/API/health | PARTIAL | App startup and root GET 200 are in Render logs; unit tests cover /api/health and no-store/security headers. Public health endpoint could not be fetched from this audit environment. |
| AI provider configuration and chat | PARTIAL | Mocked unit tests cover configured provider allowlist, selected provider, chat identity and fallback. No authenticated production chat/provider call was made; provider secrets/quota were not inspected or changed. |
| Memory and chat history | PARTIAL | Tests/source assert local persistence and profile sync paths. No authenticated production profile round-trip or cross-device test. |
| Workspace create/list/read/update/delete/download and persistence | PARTIAL | Tests cover in-memory CRUD and mocked PostgreSQL CRUD/namespace separation. The durable database test replaces the database functions with an in-memory dictionary; it is not proof of real Turso persistence. No private workspace data was accessed. |
| Backup export/import and cross-workspace isolation | PARTIAL | Frontend source assertions cover archive export/import and workspace snapshot handling. No real browser download/import or authenticated production restore/isolation test. |
| Calculator | PARTIAL | Safe arithmetic and code-execution rejection have unit coverage. No deployed API calculator smoke request was performed. |
| Web search/world news | PARTIAL | Source and tests cover bounded multi-country search, deduplication and search intent. Tests use synthetic results; no live article set was verified for publisher, original URL, publication date and country diversity. |
| Website reader | PARTIAL | HEAD adds DNS-pinned HTTP requests and redirect handling; parser/URL validation tests exist. No live production fetch was verified. Latest test-only commit removed an obsolete HTTPX-transport XHTML test; equivalent coverage using the new pinned transport was not established by this audit. |
| Python cloud runner | PARTIAL | Tests verify the restricted evaluator and that Tensorlake requires explicit zero-cost confirmation. README says no full cloud run is verified. No remote execution was attempted; full Python is not established. |
| CORS/auth/rate limits | PARTIAL | Unit tests cover configured CORS preflight, workspace identity requirement and in-process rate-limit threshold. No production auth/CORS/rate-limit abuse test; limits are process-local. |
| Security | PARTIAL | Source/tests cover URL validation, pinned DNS, size limits, no-store/security headers and private route identity. No independent penetration test or production attack simulation. |
| Errors and performance | NOT TESTED | No sustained load, latency baseline, memory profile or production error-rate analysis was run. |

## Changed-but-not-production-verified code

- `8d5063114e53a2f5b5610957628a17deed60ac2f`: replaces HTTPX webpage fetching with DNS-pinned HTTP/HTTPS sockets and applies pinned requests to Google/Bing redirect resolution. It is security-motivated, but production live-fetch behaviour is not verified here.
- `b7bff5577417a0bfb6dbce4cb49a3311c5cd313b`: charset detection correction; production decoding not verified.
- `9f18fccc84a44b78a56caed9be975b113b1e5f1d` and `8a002fcd80ce2a4f297b1846f31b4f55dcd9edf2`: tests for pinned reader/network redirects. These are tests, not evidence of successful live publisher fetches.
- `220087abca275743551fb77ff3e60ddfd3e52fc6`: imports redirect helper in tests.
- `1adfb9c4b0facddf7e4ed51e0e77353186d4f5d4`: removes an obsolete XHTML test that patched the old HTTPX transport. This avoids a stale mock but leaves the XHTML path needing replacement coverage against the pinned transport.

No production-code defect was conclusively reproduced in this run, so no speculative code fix was applied. The only repository change for this run is this audit ledger.

## Deployment and runtime evidence

- Backend HEAD deploy: `dep-dcll52tbedkc73a8gpog`, live at 2026-12-23T04:49:04Z.
- Frontend HEAD deploy: `dep-dcll52tbedkc73a8gq20`, live at 2026-12-23T04:48:20Z.
- CI: run `51250236693`, success.
- Render backend startup log: application startup complete; Uvicorn on `0.0.0.0:10000`; internal `GET /` returned 200.
- Direct public HTTP smoke from the audit environment was blocked by DNS resolution failure; therefore no public endpoint response is claimed.

## Next priority

1. Replace the removed XHTML test with a pinned-transport test; add tests for redirect-to-private-IP rejection, mixed public/private DNS answers, response size truncation, and TLS hostname verification.
2. Run a safe public webpage-reader smoke test against a stable public HTML page after deploy and verify the returned final URL/title/content are live-fetch output.
3. With explicit authorized test credentials, run a disposable workspace save/read/update/delete and backup round-trip against the configured production cloud store, then verify persistence after a fresh session. Do not inspect user workspace contents.
4. Verify real search/news provenance and production chat/provider behaviour without enabling any paid service.
