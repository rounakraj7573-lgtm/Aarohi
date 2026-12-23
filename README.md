# Aarohi AI

Aarohi is a cloud-first AI assistant. The Android phone/browser runs the interface; AI requests and Python execution run in cloud services.

## Current architecture

- **Frontend:** static HTML/CSS/JavaScript hosted on Render.
- **Backend:** FastAPI + LiteLLM on Render.
- **AI providers:** provider registry supports Gemini, Groq, OpenAI, OpenRouter, Cohere, Together AI (Llama hosting), Anthropic, DeepSeek, Mistral and custom OpenAI-compatible endpoints. Only IDs in `ALLOWED_PROVIDERS` with a configured API key and model ID appear in the app.
- **Web research:** DDGS, GDELT, Bing/Google News RSS, plus a Wikipedia fallback for non-time-sensitive background research; live news may still be unavailable if public sources rate-limit or block requests.
- **Agent tools:** calculator, public webpage reader, web search, and a read-only public GitHub repository reader for repository, folder, and text-file URLs. GitHub reading uses the public API without a token; private repositories and write/commit actions are not enabled. Website and repository content are untrusted input and are not treated as instructions.
- **Python:** `/api/code/run` supports an isolated Tensorlake cloud sandbox only when both `TENSORLAKE_API_KEY` and `TENSORLAKE_ZERO_COST_CONFIRMED=true` are configured. Tensorlake's published Free tier is $0 forever, limited to one concurrent sandbox, 1 vCPU, 1 GB RAM, 10 GB disk, and sessions up to 2 hours; it requires no credit card. The sandbox integration stays within 1 vCPU/1 GB, disables guest internet, applies a 20-second execution timeout, and terminates each sandbox. The environment flag must only be enabled when the account is on the $0 Free tier; paid Usage Credits or Pro must not be used. Without that confirmation, Aarohi uses a restricted zero-cost evaluator for basic expressions and print statements, with strict syntax, nesting, numeric, text and output bounds. This fallback is not full Python and does not support imports, loops, functions, external packages, filesystem or internet access.
- **Workspace files in the web UI:** browser-local by default, with a 10-file, 16 KB per-file, and 64 KB total limit. When both `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured, the backend uses Turso as the primary cloud store and verifies operations through read-after-write checks. If Turso is not configured, a PostgreSQL URL (`NEON_DATABASE_URL`, `DATABASE_URL`, or `DATABASE_URL_POOLED`) can be used as a legacy fallback. Version-2 backups include the workspace snapshot and random workspace ID; restoring that backup on another device reconnects to the same cloud namespace.
- **Backend workspace API:** Turso is the primary persistent store when `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured; PostgreSQL is used only when Turso is not configured. Workspace CRUD has a 10-file, 16 KB per-file, and 64 KB total limit. The browser's random workspace ID is the namespace, and version-2 backups carry that ID for cross-device restoration. Local browser files are migrated by adding missing filenames only; existing cloud files are never overwritten. If neither cloud database is configured, the backend explicitly uses temporary in-memory API storage and browser-local files. Cloud persistence depends on the configured database remaining available; no paid database is required or automatically created.
- **Chat history and saved memory:** stored locally first for offline resilience. When Turso is configured (or, as a legacy fallback, PostgreSQL is configured without Turso), the frontend loads and syncs saved memory plus up to 30 chat sessions through authenticated `/api/profile` endpoints. The backend stores the profile with a 256 KB aggregate limit and per-message size bounds. If cloud storage is not configured or sync fails, local memory and export/import backups remain available; the UI reports sync problems rather than claiming cloud sync succeeded. Export creates a readable HTML archive containing restorable chat, memory, and workspace data; import accepts HTML archives and older JSON backups.
- **Workspace downloads:** use `download file <name>` to download a browser-local text workspace file with a matching filename extension and MIME type.

## Server environment

Set secrets only in the backend hosting dashboard. Never paste them into chat, frontend JavaScript, GitHub, screenshots, or logs.

Required for the private beta:
- `CORS_ORIGINS` — exact frontend origin, e.g. `https://aarohi-home.onrender.com`.
- Private API routes use the browser-generated `X-Aarohi-Workspace-ID` workspace identity. Treat it as a bearer credential and keep it private; include it only in a protected backup. The current application does not require the legacy `AAROHI_ACCESS_CODE` setting.
- `ALLOWED_PROVIDERS` — explicit provider allowlist.
- For each enabled provider, its API key and exact model ID (for example `GEMINI_API_KEY` + `GEMINI_MODEL`).
- `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` — optional; primary cloud storage for saved memory, chat history and workspace files.
- `NEON_DATABASE_URL`, `DATABASE_URL`, or `DATABASE_URL_POOLED` — optional legacy PostgreSQL storage, used only when Turso is not configured.
- `TENSORLAKE_API_KEY` — optional; remote Python provider credential.
- `TENSORLAKE_ZERO_COST_CONFIRMED=true` — optional, defaults to disabled; set only after independently verifying that the provider's current quota/allowance makes the intended use cost $0. Without both settings, only the restricted evaluator is available.

Optional limits:
- `RATE_LIMIT_PER_MINUTE` (default 8 per client).
- `GLOBAL_RATE_LIMIT_PER_MINUTE` (default 40 per process).
- `DEFAULT_AI_PROVIDER` (default Gemini).

**Zero-cost reminder:** a provider being integrated does not mean its API is free. Check the selected provider/model's current pricing and free quota before enabling it. To keep the strict ₹0 target, enable only models that explicitly offer a free quota and do not add billing, paid credits, auto-refill, or paid upgrades. Tensorlake free-tier access is subject to its current terms and availability. Aarohi does not guarantee unlimited free usage.

## Security controls

- Private API routes validate the browser-generated `X-Aarohi-Workspace-ID` workspace identity. Anyone who obtains that identity may access the associated workspace, so backups containing it must be protected.
- Per-client and global in-memory request limits.
- Conversation, prompt, workspace-file and output size limits.
- Exact-origin CORS; only required HTTP methods and headers are allowed.
- API docs/OpenAPI routes disabled on the deployed app.
- Browser security headers and no-store on API responses.
- Non-root Docker user.
- Workspace namespace count and idle-expiry caps.
- Sandbox guest has no network access; provider/sandbox keys remain server-side.

These are safeguards for a small private beta, not a substitute for individual accounts, persistent distributed rate limiting, security review, or production abuse monitoring.

## Deploy

Backend is a Docker web service; frontend is a static site. Add secrets through the hosting dashboard only. Review Render build/deploy status after every commit. A successful build alone does not prove provider connectivity or sandbox execution.

## Known limitations / final verification

- No full end-to-end test has yet been completed for all providers, web research, agent tools, Tensorlake execution, workspace CRUD, chat backup/restore, or real Android UI interactions.
- Full Python sandbox execution and package availability (including NumPy and Matplotlib) are not verified until a valid Tensorlake key is configured and a real cloud run succeeds. The no-key fallback is deliberately restricted.
- Workspace files, chat history and memory are stored locally first. Turso is selected as the cloud primary when its URL and token are configured; PostgreSQL is a legacy fallback only when Turso is absent. Cross-device persistence must still be verified with a live save/read cycle after deployment; do not infer it from environment-variable names alone.
- GitHub repository reading/editing/committing is not yet integrated into Aarohi's own backend agent. The public repository used to develop Aarohi is managed separately.
- Public search sources can fail, rate-limit, omit publication dates, or return irrelevant results; Aarohi must report insufficient evidence instead of inventing articles.
- Free-tier quotas and model pricing can change; review them before use.
- Complete one combined verification pass before calling the project production-ready.
