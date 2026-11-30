# Aarohi project status

Last audited: 2026-11-30  
Code revision under audit: `12ed3f54099a819a7eb15a8c9ae6a32fea9879ba`

Status meanings:
- **VERIFIED** — supported by a repeatable automated test or a current platform/runtime check.
- **PARTIAL** — some evidence exists, but end-to-end behavior or important cases remain unverified.
- **NOT TESTED** — no reliable verification evidence yet.

| Area | Status | Evidence and remaining work |
|---|---|---|
| Backend deployment | VERIFIED | Render reports latest main revision `12ed3f5` live on 2026-11-30. Build and deploy succeeded; Uvicorn startup completed and Render recorded `HEAD /` 200 plus `GET /` 200. |
| Frontend deployment | VERIFIED | Render reports static-site deploy for latest main revision `12ed3f5` live on 2026-11-30. Real browser and Android interaction testing is still outstanding. |
| Backend health | PARTIAL | CI TestClient `/api/health` and homepage checks pass; Render's 2026-11-29 deployment probes returned root `HEAD /` and `GET /` 200. A direct public `/api/health` fetch was blocked by DNS/network access in this audit runtime, so the live health endpoint itself is not independently verified. |
| Frontend/mobile UI | PARTIAL | Frontend JavaScript syntax check passes; responsive layout and mobile-menu source checks exist. No real Android/browser interaction session or accessibility audit yet. |
| AI providers | PARTIAL | Provider allowlist/configuration checks and mocked provider chat tests pass. Live provider responses, current free quotas, and provider-specific failure/retry behavior are not verified. No paid calls were made. |
| Chat | PARTIAL | Chat route and Aarohi identity behavior have mocked tests. A live model conversation has not been verified in this audit. |
| Web research and recent news | PARTIAL | Broad world-news mode queries 12 named countries across six continent buckets using local Google News editions plus Bing RSS/DDGS, carries the user's explicit subject into each country query, and requires topic matches when a topic is supplied. A new regression investigation found that the detailed test prompt extracted the common conjunction `or` as its only topic, causing every regional query to require an unrelated `or` match. Added `or` to generic prompt terms and two regression tests: detailed formatting instructions add no subject, while an explicit AI subject is preserved. Targeted Python assertions pass. Live deployed article dates, publisher URLs, and 8-country coverage remain unverified. |
| Website reader | PARTIAL | Direct HTML extraction and a separate search-snippet fallback are implemented; fallback output explicitly says it is snippets, not fetched page content. No new deployed live-page read was performed. |
| Cloud Python sandbox | NOT TESTED | Tensorlake integration exists, but no actual safe deployed execution or verified zero-cost allowance has been established. Do not enable paid usage. |
| Workspace files/downloads | PARTIAL | Browser files are localStorage-only; backend workspace files are temporary in-memory storage and are not durable cloud sync. Full save/read/list/delete/download round-trip remains unverified in a real browser. |
| Chat export/import | PARTIAL | Browser-side HTML/JSON backup code exists; complete export-then-import round-trip has not been verified in a real browser. |
| Access, CORS, rate limits, SSRF and security | PARTIAL | Access-code enforcement, CORS preflight, rate limits, filename validation, public-URL checks and redirect-hop validation have automated coverage. This is not a security certification; DNS rebinding and broader abuse cases still need review. |
| Performance and error handling | PARTIAL | Timeouts, bounded concurrency, rate limits and error responses have source/tests. Recent-news requests skip GDELT because its seen timestamp is not a verified publisher date. Render static-site build logs also show root-level backend dependencies (including LiteLLM and Tensorlake) being installed even though the frontend service has an empty build command and publishes `static`; this appears to be avoidable build work, but no Render service-setting change was made. No load test, latency benchmark, or Android performance measurement yet. |
| Continuous integration | PARTIAL | Previous GitHub Actions run #46222940778 passed 61 tests on `d48d64c`. Two new regression tests were committed on `12ed3f5`; their targeted Python assertions pass, but the connected GitHub status endpoint returned no check statuses for the new commit, so the full latest pytest run is not claimed. |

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
