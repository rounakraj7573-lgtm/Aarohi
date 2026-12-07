# Aarohi project status

Last audited: 2026-12-07  
Code revision under audit: `eebabdb0423c1a1e373e87874bb4523a0cbb825c` (tracker-only revision; application code deployed unchanged)

Status meanings:
- **VERIFIED** — supported by a repeatable automated test or a current platform/runtime check.
- **PARTIAL** — some evidence exists, but end-to-end behavior or important cases remain unverified.
- **NOT TESTED** — no reliable verification evidence yet.

| Area | Status | Evidence and remaining work |
|---|---|---|
| Backend deployment | VERIFIED | Application revision `9e556e1` and tracker revision `af7e976` were deployed successfully on 2026-12-03. Latest backend build succeeded; the application revision logs show startup complete, Uvicorn on port 10000, and Render root `HEAD /` plus `GET /` returning 200. |
| Frontend deployment | VERIFIED | Static-site deployment for tracker revision `af7e976` reached `live` on 2026-12-03. Real browser and Android interaction testing is still outstanding. |
| Backend health | PARTIAL | CI TestClient `/api/health` passes and the route is public; latest Render logs on 2026-12-02 show application startup complete, Uvicorn listening on port 10000, and root `HEAD /` plus `GET /` 200. External curl/web fetches of `/api/health` and the frontend root failed DNS resolution in this audit runtime. Render's configured healthCheckPath remains empty, so the live external health endpoint is not independently verified. |
| Frontend/mobile UI | PARTIAL | JavaScript syntax, mobile viewport/safe-area/reduced-motion source checks, and 4 executable frontend routing behavior tests pass. No real Android/browser interaction session or accessibility audit yet. |
| AI providers | PARTIAL | Provider allowlist/configuration checks and mocked provider chat tests pass. Live provider responses, current free quotas, and provider-specific failure/retry behavior are not verified. No paid calls were made. |
| Chat | PARTIAL | Chat route and Aarohi identity behavior have mocked tests. A live model conversation has not been verified in this audit. |
| Web research and recent news | PARTIAL | Broad world-news mode queries 12 named countries across six continent buckets using local Google News editions plus Bing RSS/DDGS, carries the user's explicit subject into each country query, and requires topic matches when a topic is supplied. A new regression investigation found that the detailed test prompt extracted the common conjunction `or` as its only topic, causing every regional query to require an unrelated `or` match. Added `or` to generic prompt terms and two regression tests: detailed formatting instructions add no subject, while an explicit AI subject is preserved. Targeted Python assertions pass. Live deployed article dates, publisher URLs, and 8-country coverage remain unverified. |
| Website reader | PARTIAL | Direct HTML extraction and a separate search-snippet fallback are implemented; fallback output explicitly says it is snippets, not fetched page content. No new deployed live-page read was performed. |
| Cloud Python sandbox | NOT TESTED | Tensorlake integration exists, but no actual safe deployed execution or verified zero-cost allowance has been established. Do not enable paid usage. |
| Workspace files/downloads | PARTIAL | Node behavior tests execute browser-local save/list/read/delete and file-size validation; browser storage remains device-local. Backend workspace files are temporary in-memory storage. Real Android/browser download flow remains unverified. |
| Chat export/import | PARTIAL | Five Node behavior tests cover HTML export/import round-trip, legacy backup workspace preservation, invalid-data rejection, storage-failure rollback, and workspace CRUD. Actual Android/browser file-picker and download interaction remains unverified. |
| Access, CORS, rate limits, SSRF and security | PARTIAL | Access-code enforcement, CORS preflight, rate limits, filename validation, public-URL checks and redirect-hop validation have automated coverage. This is not a security certification; DNS rebinding and broader abuse cases still need review. |
| Performance and error handling | PARTIAL | Timeouts, bounded concurrency, rate limits and error responses have source/tests. Recent-news requests skip GDELT because its seen timestamp is not a verified publisher date. Render static-site build logs also show root-level backend dependencies (including LiteLLM and Tensorlake) being installed even though the frontend service has an empty build command and publishes `static`; this appears to be avoidable build work, but no Render service-setting change was made. No load test, latency benchmark, or Android performance measurement yet. |
| Continuous integration | VERIFIED | Latest GitHub Actions push run [#46923836734](https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/46923836734) passed on `9e556e1`: backend compile, frontend JavaScript syntax check, **13 Node behavior tests**, and **81 pytest tests** all succeeded. |

## Current audit evidence (2026-11-29)

- Found and fixed a concrete topical-search bug in worldwide news mode: country searches previously used only the country name and date window, discarding a subject such as AI, climate, economy, or technology. Country-specific searches now preserve extracted subject terms, and result validation requires both a country match and at least one requested topic match when a subject exists.
- Kept generic request framing (for example “important”, “different countries”, “in the last 7 days”, and prepositions) out of topic extraction so general worldwide-news prompts do not accidentally acquire a false subject. “Technology” and “tech” remain usable topic terms.
- Added four regression tests for topic propagation across all country targets, rejection of country-only off-topic stories, technology topic preservation, and no invented topic for a general world-news request.
- The first CI run exposed two test failures caused by the preposition “in” being misclassified as a subject; this was corrected in follow-up commit `d48d64c`. Final GitHub Actions workflow #46222940778 passed: **61 tests passed in 3.93s**, backend compilation passed, and frontend JavaScript syntax validation passed.
- Render backend and frontend deployments for `d48d64c` both reached live on 2026-11-29. Backend logs show Uvicorn startup complete and Render's root HEAD/GET probes returned 200; frontend logs report the static site live.
- A direct public fetch of backend `/api/health` and frontend root was attempted but blocked by DNS/network access in this audit runtime. The health TestClient test passes; no fresh external `/api/health` response is claimed.
- No live world-news query or live AI-provider call was made because external HTTP access was unavailable and provider quotas/costs cannot be assumed. Global-news quality therefore remains PARTIAL.
- No secrets or environment variables were changed, no paid dependency or API call was added, and the backend Render service remains on its Free plan.

## Current audit evidence (2026-11-30)

- Reproduced the exact detailed global-news prompt used in the previous test against the current topic extractor. Before the fix, the extracted subject list was exactly `["or"]` because the instruction phrase "undated articles, or future dates" left the conjunction `or` outside the generic-term set. The regional search therefore queried each country for an unrelated `or` topic and then rejected articles that did not contain it.
- Added `or` to `_WORLD_NEWS_GENERIC_TERMS`. Added two regression tests to `tests/test_world_news.py`: the detailed formatting prompt must extract no subject, and the same prompt with "about AI" must preserve only `ai`.
- Targeted Python assertions passed for both cases after the code change. The full GitHub Actions check status for the new commit was not exposed by the connected status endpoint; the previous 61-test run is retained as historical evidence only, not claimed for the new revision.
- Code fix commit: `1f6ae6bdcaa63d81224d6dc624ddc10999fef741`. Regression test commit and current code/test revision: `12ed3f54099a819a7eb15a8c9ae6a32fea9879ba`.
- Render backend and frontend both deployed revision `12ed3f5` successfully on 2026-11-30. Backend logs show application startup complete, Uvicorn listening on port 10000, Render's `HEAD /` returned 200, and Render's `GET /` returned 200. The frontend static-site deployment event also ended successfully.
- Direct public fetches of `https://aarohi-rbub.onrender.com/api/health` and the frontend root failed DNS resolution from this audit runtime. The live `/api/health` endpoint is therefore not independently verified; only the backend TestClient health test and Render root probes are available.
- Backend request logs contained no requests after the previous deployment during the inspected window, so no live news query or live provider call was observed. Actual article quality, dates, publisher names, original URLs, and 8-country coverage remain PARTIAL.
- Frontend static-site build logs show Render installing the repository-root Python requirements (including LiteLLM and Tensorlake) even though the service publishes only `static` and has an empty build command. This is recorded as a likely build-time inefficiency; no service setting was changed because the available Render connector exposes no safe static-site update operation.
- Backend service configuration still reports the Render Free plan. No secrets or environment variables were changed, no paid dependencies were added, and no paid API/sandbox call was made.

## Previous audit evidence (2026-11-28)

- Fixed a concrete global-news routing gap: the previous worldwide mode searched six broad topics and could return ten results dominated by a small number of countries.
- Worldwide mode now searches 12 country targets across Asia, Europe, Africa, North America, South America, and Oceania using each target's local Google News edition plus Bing RSS/DDGS. It returns no more than one result per country query; if fewer than ten countries return valid dated articles, Aarohi returns fewer rather than padding with duplicates.
- Added country_query and continent_query metadata through the research endpoint and Agent. The Agent is instructed that these are query buckets, not proof of publisher origin or event location, and to disclose when fewer than eight country buckets are present.
- Recent-news searches now skip GDELT: its seendate is an indexing/seen timestamp, not the publisher's original publication timestamp, and the strict filter rejected those candidates as undated. GDELT remains available for non-news research.
- Added three regression tests for country-balanced routing, no duplicate-country padding when results are missing, and API metadata preservation.
- GitHub Actions workflow #46103494928 passed on code commit 404c098: **57 tests passed in 2.84s**, backend compilation passed, and frontend JavaScript syntax validation passed.
- Render backend and frontend deployments for 404c098 both reached live. Backend logs show Uvicorn startup complete and Render's root HEAD/GET probes returned 200; frontend logs report the site live.
- A direct public fetch of the backend /api/health and frontend root could not be completed from this audit runtime because DNS/network resolution was unavailable. The /api/health TestClient test passed; this is not a live external HTTP verification.
- No live world-news query or live AI-provider call was made, because external fetch was unavailable and configured provider quotas/costs cannot be assumed. Global news quality remains PARTIAL.
- No secret or environment variable was changed, no paid dependency or API call was added, and the backend Render service remains on its Free plan.

## Previous audit evidence (2026-11-27)

- Tightened agent search routing so bare “search engine” topics no longer count as a request to browse, while “search for X” and “search X” remain supported.
- Expanded negative-intent handling for “web search is not needed”, “no search”, “without browsing”, “don't search”, and Hinglish “bina web search”.
- Added 16 parametrized regression cases in `tests/test_search_intent.py` covering positive research intent, normal explanatory questions, search-engine topics, and explicit no-search instructions.
- GitHub Actions workflow #45932678581 passed: **54 tests passed in 3.75 seconds**, plus backend compile and frontend JavaScript syntax check.
- Render backend and frontend both built and deployed revision `8e3fe6e` successfully. Backend logs show Uvicorn startup complete and Render's root HEAD/GET probes returned 200.
- Render service configuration reports both services on the Free plan. No secrets were read or changed, no new runtime dependency was added, and no paid API/service was used.
- A direct public HTTP probe from this audit environment was unavailable; the endpoint response itself was not independently fetched during this run.

## Current audit evidence (2026-12-02)

- Reviewed current main branch, backend/frontend source, test suite, GitHub Actions history, both Render services, deployment events, and application/request logs.
- The prior main commit 7918289 had a failing CI run #46623739257. Its backend test step reported 72 passed and one failed: a brittle source-string assertion expected two literal backslashes for a JavaScript regex that correctly contains one. The six existing Node frontend backup tests passed.
- The same review exposed a genuine frontend routing defect in chooseRoute: isolated words such as search, web, internet, research, news, latest, today, current, and recent could send conceptual questions such as “What is a search engine?” and “Explain how web search works” to the research agent.
- Reworked frontend routing to require an explicit research command or a time-sensitive term paired with a relevant information topic. Added a concept-question exception for search-engine explanations. Preserved direct URL, Python/code, math, and action routing.
- Added tests/frontend_routing.test.cjs with four executable Node behavior tests covering explicit search commands, conceptual search questions, current/time-sensitive information, and ordinary chat/math/Python/action routing. The tests exercise 27 prompt examples. Removed the brittle Python source-string assertion and changed CI to run every tests/*.test.cjs file.
- Manually evaluated the exact chooseRoute function against all 27 prompt examples: 27/27 expected routes matched.
- GitHub Actions run [#46803020479](https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/46803020479) passed on code revision 7897a9b: backend compilation, frontend JavaScript syntax, **10 Node tests**, and **72 pytest tests** all passed. Non-blocking Node/punycode and GitHub Actions Node 20 deprecation warnings appeared.
- Render backend and frontend both deployed revision 7897a9b successfully on 2026-12-02. Backend logs show startup complete, Uvicorn on port 10000, root HEAD / 200, root GET / 200, and a successful live deployment event. Frontend static-site deployment also ended successfully.
- Render backend service remains on the Free plan. No secrets or environment variables were changed, no paid dependency was added, and no paid provider or sandbox call was made.
- External HTTP probes of https://aarohi-rbub.onrender.com/api/health and https://aarohi-home.onrender.com failed DNS resolution from this audit runtime. The health endpoint passes TestClient tests, but a live external response is not claimed. Render's configured healthCheckPath is empty. No live user request appeared in the inspected post-deploy request logs.
- No live global-news query, live AI-provider response, website fetch, or Python sandbox execution was performed. Those features remain PARTIAL or NOT TESTED; no provider free quota or sandbox allowance is assumed.
- Application code commit: 7897a9bac2bc31709cc7e99ea1350211c24e45a4. Documentation-only tracker commit: 9185b0eb4cc71f6079267d527bb9dfe5fb23ea9f. Tracker commit CI run #46803273394 passed, and both Render services deployed that tracker commit successfully.


## Zero-cost guardrails

- Keep total project cost at ₹0. Do not add paid hosting, databases, subscriptions, API calls, upgrades, or billing changes.
- A provider key or sandbox integration is not proof of a free quota. Confirm cost/quota conditions before any live use.
- Keep cloud Python execution marked NOT TESTED until a safe run succeeds under a verified zero-cost allowance.
- Do not make live AI-provider or sandbox calls solely for testing when their remaining free quota/cost is unknown.

## Next priorities

1. Run a deployed multi-country news search and inspect actual article count, publication dates, publisher names, original URLs, and country spread. Do not mark global news complete until the 8-country requirement is evidenced.
2. Verify live chat/provider connectivity only where the user's existing configured free quota is known to be sufficient.
3. Complete real browser/Android flows for chat, mobile layout, workspace files/downloads, and chat export/import.
4. Decide whether workspace files should remain explicitly browser-local or be moved to a genuinely durable zero-cost store; the current in-memory API is temporary.
5. Complete consolidated end-to-end testing before calling Aarohi production-ready.


## Current audit evidence (2026-12-01)

- Reviewed the latest main branch, current tests, recent commits, both Render service configurations, deployment events, and backend application/request logs.
- Found a data-integrity gap in `importAarohiBackup`: chat sessions and saved memory were changed before the workspace write was confirmed. If browser storage rejected the workspace write (for example, quota exhaustion), the user could be left with a partially restored backup.
- Changed backup restore to stage the next chats, memory, and workspace; persist and verify each section before changing in-memory UI state; and attempt to restore all previous localStorage values if any persistence step fails.
- Added `tests/frontend_backup.test.cjs` with five executable Node tests covering HTML export/import round-trip (chats, memory, workspace), legacy JSON backup workspace preservation, invalid workspace rejection before state changes, rollback after a simulated storage quota failure, and browser-local workspace CRUD/file-size validation.
- Updated GitHub Actions to run the frontend behavior tests in addition to Python tests. Two intermediate runs exposed issues in the new test harness (regex escaping and omitted injected workspace constants); both were corrected. Final workflow run #46571874802 passed: **5 Node tests and 67 pytest tests**, plus backend compilation and frontend JavaScript syntax checks.
- Tested code revision: `6209830123949130a6508f7ce45f7cc4fcb2c2dc`; current main HEAD: `b665c7cc8e82ea6bcc4263a963cae63e6b963ff3` (tracker-only commit after the tested code). Both Render services deployed `b665c7c` successfully on 2026-12-01. Backend logs show Uvicorn startup complete, Render `HEAD /` returned 200, and Render `GET /` returned 200. Frontend deployment event ended successfully.
- Public HTTP fetches of `https://aarohi-rbub.onrender.com/api/health` and `https://aarohi-home.onrender.com` were attempted but inaccessible from this audit runtime. No API request logs appeared after deployment, so no live news/provider/sandbox request was observed. `/api/health` is verified through TestClient only, not an external live probe.
- Backend Render configuration still reports the Free plan. No secrets or environment variables were changed, no paid dependency or provider call was added, and no Tensorlake execution was attempted because a zero-cost allowance cannot be confirmed.
- Feature status remains: backend/frontend deployment VERIFIED; CI VERIFIED; backend health, mobile UI, AI providers, chat, web research, webpage reader, workspace/download, backup restore, security, and performance PARTIAL; cloud Python sandbox NOT TESTED. Browser-local workspace/chat data is not cloud-synced; backend workspace API remains temporary in-memory storage.
- The latest tests establish frontend backup and local-workspace behavior in a Node VM harness, not in a real browser or Android device. They do not establish live news quality, publisher dates/URLs, live AI-provider availability, or sandbox availability.

## Current audit evidence (2026-12-03)

- Re-read current main application code, all test-file inventory, world-news/date validation, website reader, public GitHub reader, health route, and frontend routing/backup behavior.
- Current application revision is 9e556e1654f94496cb674134e128ded09685a12e. The last application commits add a read-only public GitHub repository reader, tests for its file-read and host restriction behavior, and fixes to the GitHub URL matcher. No new application-code change was justified by the current evidence in this audit.
- Latest GitHub Actions push run #46923836734 completed successfully. Backend compilation, frontend JavaScript syntax, frontend behavior tests, and backend tests all passed. Logs show 13 Node tests passed and 81 pytest tests passed in 4.71s. Non-blocking Node punycode and GitHub Actions Node 20 deprecation warnings remain.
- Render backend and frontend latest deploys both report revision 9e556e1 as live on 2026-12-02. Backend logs show application startup complete, Uvicorn listening on port 10000, Render root HEAD / returned 200, and Render root GET / returned 200. Frontend static-site deployment ended successfully.
- The frontend Render build still installs repository-root Python requirements (including LiteLLM and Tensorlake) even though it publishes only static and has an empty build command. This is avoidable build work; no service configuration was changed because a safe static-site settings write is not available in the current connected controls.
- Public external fetches of backend /api/health and the frontend root remain inaccessible from this audit runtime due to DNS/network resolution. The health route passes its TestClient test, but no external live health response is claimed. No user API request was visible in the inspected post-deploy backend log window.
- Website reader evidence is limited to mocked tests: HTML/XHTML content-type handling, semantic article extraction, void-tag scope handling, public URL validation, and a clearly separated search-snippet fallback. No live third-party webpage fetch was performed, so live-page reader behavior remains PARTIAL.
- The new GitHub reader is read-only and restricted to github.com URLs, uses GitHub public API without credentials, and limits file size/content plus directory entries. Its current tests cover a mocked text-file read and rejection of a non-GitHub host; directory, API-rate-limit, and oversized-file cases could use further test coverage.
- Global news remains PARTIAL: no live multi-country search was performed, so article publication dates, publisher-original URLs, and eight-country coverage are not proven. AI provider/live chat behavior remains PARTIAL; no live provider call was made because free quota/cost was not confirmed. Cloud Python sandbox remains NOT TESTED for the same zero-cost reason.
- Workspace remains PARTIAL: browser-local data is device-local; backend workspace storage is temporary in-memory unless database configuration exists. Chat backup logic has executable Node tests, but actual Android/browser file-picker and download flows remain unverified.
- No secrets or environment variables were changed, no dependencies were added, no paid provider or sandbox call was made, and no billing or plan change was requested.

## Current audit evidence (2026-12-04)

- Re-read current `main` source, test inventory, Python runner, workspace/profile persistence routes, website/GitHub readers, search validation, frontend backup tests, CI workflow, README, and Render service configuration.
- Current main commit before this audit: `a1b7e304bec39ec8e1abcf94f20c6cfb7cc97999` (README-only commit, 2026-12-03). Its GitHub Actions push run #254 completed successfully (run ID 47084108318). No new application-code failure was reproduced in this read-only review.
- Found a zero-cost safety gap: `/api/code/run` selected the paid-capable remote Tensorlake path solely because `TENSORLAKE_API_KEY` existed. An API key is not evidence of a free quota. Added an explicit opt-in gate: remote execution now requires both the key and `TENSORLAKE_ZERO_COST_CONFIRMED=true`; otherwise the route uses the clearly labeled restricted AST evaluator. The direct Tensorlake runner also refuses to execute without this confirmation.
- Added regression tests proving that a key alone cannot enable the remote runner and that explicit confirmation is required. Existing mocked remote-runner tests now set the confirmation flag explicitly; no real provider call is made by CI.
- Updated `.env.example` and README to remove the blanket claim that the Tensorlake plan is permanently free. Pricing and quotas are provider-controlled and must be verified by the deployment owner; the application defaults remote execution to disabled.
- Render service configuration inspection: backend service remains on the Free plan, auto-deploys from `main`, and is not suspended. Its live `healthCheckPath` is empty even though `render.yaml` declares `/api/health`; this mismatch is recorded as a deployment-configuration PARTIAL because the connected Render controls available in this run did not expose a safe service-settings update action. Frontend is a static site publishing `static`, auto-deploying from `main`, with no configured build command.
- Backend request logs for 2026-12-03 onward contained no user API requests. App logs show a successful Uvicorn startup and Render root HEAD/GET probes returning 200 on 2026-12-03. No current-day request was observed.
- External opens of `https://aarohi-rbub.onrender.com/api/health` and `https://aarohi-home.onrender.com` were inaccessible from this audit environment. The health route remains verified by TestClient only; no public external HTTP response is claimed.
- Current code includes PostgreSQL-backed workspace and profile paths when `DATABASE_URL` exists, with temporary in-memory workspace fallback when it does not. Whether the production service has a usable zero-cost database is not verified; durable cross-device workspace/memory therefore remains PARTIAL.
- Global news, live AI provider responses, live third-party webpage reading, and real Android/browser flows were not executed. Search/news, provider/chat, and webpage-reader status remain PARTIAL. Cloud Python sandbox remains NOT TESTED; this change adds a default-off zero-cost guard, not proof of provider availability.
- No secrets, environment variables, Render plans, or billing settings were changed. No paid API or sandbox call was made, and no dependency was added.


### Follow-up verification — 2026-12-04

- Added `_tensorlake_zero_cost_enabled()`: the remote Tensorlake path now requires both a server-side API key and `TENSORLAKE_ZERO_COST_CONFIRMED=true`. A key by itself no longer authorizes remote execution.
- Updated `/api/health` so `python_runner_configured` and `python_mode` report the same gated state used by the execution route. This avoids reporting cloud Python as ready when the explicit zero-cost confirmation is absent.
- Added tests for key-only denial, explicit confirmation, and truthful health reporting. Existing mocked sandbox tests set the confirmation flag; CI does not make provider calls.
- GitHub Actions run #261 for final code/test commit `434e2d0f004d90a6915ca3444c9c129bc852a8b5` completed successfully. Backend compilation, frontend syntax, frontend behavior tests, and pytest all passed. [Run #261](https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/47259225294).
- Render auto-deploy is enabled on both services, but this run did not obtain a verifiable deployment record for the new 2026-12-04 commits. Do not treat the zero-cost gate as live until the backend deployment is confirmed. Previous service configuration showed backend Free plan, auto-deploy from main, and an empty live healthCheckPath despite `render.yaml` specifying `/api/health`.
- External public URL checks for backend `/api/health` and frontend root were inaccessible from this audit environment. Current-day backend request logs showed no requests. Live provider/news/sandbox behavior remains unverified.
- No secret, Render environment variable, service plan, or billing setting was changed. No live Tensorlake/provider call was made and no dependency was added.

## Current audit evidence (2026-12-05)

- Re-read current main application source (app.py, 98 KB), frontend bundle (static/app.js), all test-file inventory, CI workflow, render.yaml, .env.example, and the database/cache test coverage. Current application/deployment revision is 75c36d67431822cf3fb0935ba9324e24624e5ef7 (commit: Test explicit Neon URL environment configuration).
- GitHub Actions push run #278 for 75c36d6 completed successfully on 2026-12-04. All workflow steps passed: dependency installation, backend compilation, frontend JavaScript syntax, frontend behavior tests, and backend pytest. The fetched job metadata did not expose individual pytest/Node test counts; no count is inferred. https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/47363419755
- Both Render services are confirmed on latest revision 75c36d6: backend deploy dep-dc9djlm8hq8s73dg2or0 and frontend deploy dep-dc9djlmmhmes738cfmo0, both status live; deploy-ended events report succeeded on 2026-12-04. Backend service is Free, active, auto-deploys from main; frontend is an active static site publishing static, auto-deploys from main.
- Backend application logs after latest deploy show startup complete, Uvicorn listening on port 10000, and Render HEAD / and GET / probes returning 200. The Render logs service returned a temporary Loki 503 when frontend logs were requested, so no frontend request-log claim is made.
- Deployment configuration mismatch remains: Render backend live healthCheckPath is empty while repository render.yaml declares /api/health. No safe service-settings update action is exposed by available Render controls, so this was recorded rather than changed. Backend /api/health passes its FastAPI TestClient test; public external requests to backend /api/health and frontend root were not accessible from this audit runtime, so external HTTP health remains PARTIAL.
- Latest database code accepts either DATABASE_URL or NEON_DATABASE_URL for PostgreSQL-backed workspace/profile persistence. Latest commit specifically tests explicit Neon URL configuration. Actual production database connectivity, whether the service has a configured zero-cost database, and cross-device persistence were not verified; no database values or secrets were read or changed. In-memory workspace fallback remains non-durable when no database URL is configured.
- Existing test coverage includes profile memory/chat round-trip, empty cloud-memory authority, missing access/database behavior, website-reader parsing and mocked fetch, GitHub public text-file reading/host rejection, Tensorlake zero-cost opt-in guard, and Turso cache behavior. These are CI/mocked tests, not live external provider or real-device checks.
- Live multi-country news quality, publication-date/original-publisher URL correctness, live AI provider responses, real third-party webpage retrieval, real Android/browser flows, and actual cloud Python execution were not run. Tensorlake execution remains disabled unless both the server-side key and explicit TENSORLAKE_ZERO_COST_CONFIRMED=true are configured; no provider quota was assumed free.
- Current feature status: backend deployment VERIFIED; frontend deployment VERIFIED; CI VERIFIED; backend external health PARTIAL; mobile PARTIAL; AI providers/chat PARTIAL; research/global news PARTIAL; live webpage reader PARTIAL (mocked parser/fetch coverage only); public GitHub reader PARTIAL; cloud Python sandbox NOT TESTED; workspace/profile persistence PARTIAL pending production DB connectivity and cross-device verification; backup/export-import PARTIAL; security/CORS/rate limits and performance PARTIAL.
- Cost/safety: both Render services remain on Free/static service configurations; no secrets, environment variables, plans, or billing settings were changed; no paid dependencies, provider calls, or sandbox execution were added.


## Current audit evidence (2026-12-06)

- Re-inspected current main application source, health tests, world-news tests, PostgreSQL URL fallback tests, test inventory, and permanent tracker. The latest application revision is `af26e42fd8657a863cc12815ce57ffb75bae45f3` ("Test fallback between explicit Neon and standard PostgreSQL URLs"). No new application-code defect was reproduced in this audit; no speculative code changes were made.
- GitHub Actions push workflow run #289 for `af26e42` completed with conclusion `success` (run ID 47481043954). This confirms the repository CI workflow passed on the deployed application revision. Individual test counts were not independently retrieved in this audit, so no new count is claimed. [CI run #289](https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/47481043954).
- Render backend latest deploy `dep-dc9phrf3idrs7383au7g` and frontend latest deploy `dep-dc9php8jp5vs739ph8kg` both report status `live`, running revision `af26e42`; deploy-ended events report succeeded on 2026-12-05. Backend service is active, auto-deploys from `main`, and remains on the Free plan. Frontend is active static-site service publishing `static` and auto-deploys from `main`.
- Backend Render logs show successful image build, Uvicorn startup complete on port 10000, Render `HEAD /` returned 200, and the service reported live. This confirms startup/root probes, not the health endpoint or authenticated API flows. No live application requests to news, providers, workspace, or sandbox were observed in the retrieved log window.
- Render backend service settings still show an empty live `healthCheckPath`, while repository `render.yaml` declares `/api/health`. This deployment configuration mismatch remains PARTIAL; no service setting was changed because the available controls in this audit did not expose a safe service-settings update action.
- Direct external opens of `https://aarohi-rbub.onrender.com/api/health` and `https://aarohi-home.onrender.com` were attempted through the available web fetch and returned inaccessible/network errors. Therefore external HTTP health is not claimed. `/api/health` has FastAPI TestClient coverage only.
- Current tests include health response behavior, safe database diagnostic redaction, PostgreSQL fallback from explicit Neon URL to standard `DATABASE_URL`, world-news prompt topic extraction, six-continent target configuration, localized-country-context trust, publisher metadata preservation, and syndicated-URL deduplication. These tests use mocks/TestClient; they do not prove live database connectivity, live search result quality, or third-party service availability.
- Live production PostgreSQL connection and cross-device workspace/profile persistence remain unverified. The code prefers `NEON_DATABASE_URL` and falls back to `DATABASE_URL`; if both are absent, workspace storage is in-memory and non-durable. No database values or secrets were read or changed.
- Live multi-country news quality, article publication-date/original-publisher URL correctness, live AI provider responses, live third-party webpage retrieval, real Android/browser interactions, and actual cloud Python execution were not run. Tensorlake remote execution remains guarded by both a server-side key and explicit `TENSORLAKE_ZERO_COST_CONFIRMED=true`; no quota was assumed free and no remote execution was attempted.
- Feature status: backend deployment VERIFIED; frontend deployment VERIFIED; CI VERIFIED; backend external health PARTIAL; mobile/Android PARTIAL; AI providers and live chat PARTIAL; global research/news PARTIAL; live webpage reader PARTIAL (mocked parser/fetch coverage only); public GitHub reader PARTIAL; cloud Python sandbox NOT TESTED; workspace/profile persistence PARTIAL; chat backup/export-import PARTIAL; security/CORS/rate limits and performance PARTIAL.
- Cost/safety: backend remains on Render Free and frontend remains a static site. No secrets, environment variables, plans, billing settings, or dependencies were changed; no paid provider call or sandbox execution was made.


## Current audit evidence (2026-12-07)

- Re-read the live `main` tree, service configuration, deployment history, recent Render logs, and CI for the latest tracker revision. The tracker had fallen behind the actual repository state: its header still said last audited 2026-12-03 and cited an older code revision. This entry supersedes that stale header evidence.
- Current main HEAD before this tracker-only update was `eebabdb0423c1a1e373e87874bb4523a0cbb825c` (2026-12-06 tracker commit). GitHub Actions push run [#47602430513](https://github.com/rounakraj7573-lgtm/Aarohi/actions/runs/47602430513), run number 290, completed successfully.
- Render's latest deploy history shows both services deployed `eebabdb` successfully on 2026-12-06: backend deploy `dep-dcad783tqb8s73fv2660` and frontend deploy `dep-dcad78btqb8s73fv26m0`. Both services are configured for automatic deploys from `main`; backend remains on the Free plan.
- Backend logs show Uvicorn startup complete on port 10000, Render's root `HEAD /` and `GET /` probes returned 200, and a real Render request to `GET /api/health` returned HTTP 200 on 2026-12-06. However, the same application log records `Aarohi Neon health check failed: ProgrammingError` with the sanitized hint that the driver rejected a connection option or connection-string parameter. Thus the HTTP route responds, but the configured PostgreSQL/Neon connection is NOT healthy. The URL/value was not read or exposed. Do not infer that durable cloud memory/workspace is working from the HTTP 200.
- Render backend service configuration still has an empty live `healthCheckPath`, despite `render.yaml` declaring `/api/health`. The Blueprint file does not automatically prove that the existing service setting was applied. No service setting was changed during this audit.
- Frontend deployment succeeded, but its build logs unexpectedly show Python package installation (including backend dependencies) before the empty build command is skipped. This is unnecessary work for a static site publishing `static`; it remains a build-efficiency issue. No Render static-site settings were changed.
- Independent browser/web fetches of the public backend health URL and frontend URL were attempted from this audit runtime but were inaccessible. The Render request log is the available live evidence for `/api/health`; no independent client response is claimed.
- No new application-code defect could be safely reproduced in this run. In particular, the Neon failure appears tied to the configured connection string/options; without exposing or inspecting secret values, changing connection-string parameters blindly would risk breaking the deployment. No code change, secret change, environment-variable change, provider call, or sandbox execution was made.
- Current status correction: backend and frontend deployments are VERIFIED at revision `eebabdb`; CI is VERIFIED at run #290; backend HTTP health route is VERIFIED as returning 200 in Render request logs, but database connectivity is PARTIAL/FAILED; durable PostgreSQL memory/workspace remains PARTIAL and must not be described as working until `neon_connection=connected` is observed.
- Cost guardrails remain intact: backend Render plan is Free; no paid upgrades, paid dependencies, paid API calls, or sandbox runs were initiated.

## Updated next priorities (2026-12-07)

1. Resolve the PostgreSQL connection failure safely by checking the configured Neon connection-string format in the hosting dashboard without copying credentials into chat or logs; then verify a successful `SELECT 1` health check and profile/workspace read-after-write.
2. Apply or deliberately configure the backend service's health-check path only after verifying the intended live service setting; `render.yaml` alone is not proof.
3. Remove unnecessary Python dependency installation from the static-site build using the actual Render static-site build configuration, if the service supports a safe configuration update.
4. Verify a deployed global-news query with original publisher URLs, actual publication dates, and at least eight country buckets; mocked tests do not satisfy this.
5. Continue live webpage-reader, AI-provider, browser/mobile backup/download, and zero-cost Python sandbox verification. Do not infer provider free quota or enable remote sandbox execution without current $0 confirmation.
