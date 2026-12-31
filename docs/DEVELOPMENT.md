# Developing Elio

The [README](../README.md) describes current capabilities; the [product plan](../ELIO_PRODUCT_PLAN.md) describes planned work.

## Prerequisites and configuration

- Docker with Docker Compose for PostgreSQL, Redis, and Jaeger.
- For host API/worker development: Python 3.11+ and a virtual environment.
- For host UI development: Node.js 22 and npm (Compose also uses Node 22).
- Ollama for default local chat/embedding models, or configured provider credentials. OpenRouter defaults to semantic memory off and needs no local model. See [connections](CONNECTIONS.md).

Copy configuration before starting:

```bash
cp .env.example .env
```

For default Ollama configuration, pull the models on the host:

```bash
ollama pull qwen2.5:7b
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

These names match `.env.example`; they are configuration defaults rather than a current model recommendation. Configure provider/model names and credentials in `.env` or Settings. `OPENAI_BASE_URL` supports an OpenAI-compatible endpoint.

Set `ORCHESTRATOR_API_TOKEN` to enable the optional API gate, and enter the same token in the UI's Settings. An empty value leaves the local demo API open. This gate is not multi-user authentication or workspace isolation.

## Container development stack

## Host development: macOS/Linux

From the repository root:

```bash
docker compose up -d
```

Compose mounts source and installs Python/npm dependencies on startup. This is a development setup.

| Service | Host address |
|---------|--------------|
| UI | http://localhost:5174 |
| API / API docs | http://localhost:8000 / http://localhost:8000/docs |
| Jaeger | http://localhost:16686 |
| PostgreSQL | localhost:5432 |
| Redis | localhost:6379 |

The container API/worker use `host.docker.internal:11434` for host Ollama.

### Sign-in return URLs

Compose publishes UI port 5174 and sets `FRONTEND_PUBLIC_URL` to `http://localhost:5174` on API and worker. For another origin, update both services. Service `environment` values override `env_file`; editing `.env` alone is insufficient.

The OpenRouter callback is `http://localhost:8000/oauth/openrouter/callback`. GitHub device sign-in requires no callback; the legacy OAuth callback remains `http://localhost:8000/oauth/github/callback`. Keep the browser hostname consistent with configured return/callback URLs.

## Connection messages

The frontend and API are separate processes. The UI can remain open while the API is stopped or restarting. It retries failed core requests automatically, updates the online indicator, and reloads workspace details after reconnecting. Connection notices do not change saved task statuses. A successful reply remains completed even if its conversation's latest follow-up failed; Recents labels that case “last reply failed.”

If a connection notice persists, check that the API is listening on the configured `VITE_API_BASE` (normally port 8000), along with its database and Redis. Authentication failures point to Settings. Optional details that fail to load appear in Settings rather than as chat failures. Refresh an older open tab once after updating the frontend code.

From the repository root:

```bash
docker compose up -d postgres redis jaeger
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Start each process in a separate terminal. API/worker terminals should use the repository root and virtual environment.

API:

```bash
source .venv/bin/activate
export PYTHONPATH=src
uvicorn orchestrator.main:app --reload --app-dir src --port 8000
```

Worker:

```bash
source .venv/bin/activate
export PYTHONPATH=src
celery -A orchestrator.worker.celery_app worker --loglevel=INFO
```

UI:

```bash
cd web
npm install
npm run dev
```

The host UI runs at http://localhost:5173. Align `FRONTEND_PUBLIC_URL` with the actual browser origin for OAuth. Avoid running full Compose API/worker/UI services alongside host processes on the same ports.

## Studio (code-made reels)

Studio turns a prompt into a vertical MP4: storyboard (configured model) → voiceover → HyperFrames composition → render → review. See the [Studio plan](STUDIO_PLAN.md).

Prerequisites on the machine that runs the **worker**:

- Node.js 22.19+ (provides `npx`, which runs the pinned HyperFrames CLI).
- FFmpeg including `ffprobe` on `PATH`, or `HYPERFRAMES_FFMPEG_PATH` / `HYPERFRAMES_FFPROBE_PATH`.
- Rendering uses HyperFrames' own headless browser when it has been downloaded (`npx hyperframes@0.10.57 browser ensure`), then installed Google Chrome. Chrome can leave the bottom 88px of some reels black. `HYPERFRAMES_BROWSER_PATH` overrides both.
- Voice: macOS `say` by default; elsewhere reels render silent with captions (`STUDIO_VOICE`).
- Optional: an Anthropic API key (Settings or `ANTHROPIC_API_KEY`) turns on the Claude Agent SDK scene builder. The agent may only edit files in the reel's folder and run HyperFrames check/snapshot commands; if it fails or leaves `check` failing, the template version is kept. `STUDIO_AGENT_MAX_BUDGET_USD` caps spend per reel.

`GET /v1/studio/doctor` (and the banner on the Studio page) lists anything missing. Reel projects and renders are written under `data/studio/<reel id>/`.

On macOS and Windows the worker now defaults to Celery's threads pool, because the default prefork pool fails with Python's `spawn` start method. `--pool` still overrides it.

## Windows PowerShell

From the repository root:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
docker compose up -d postgres redis jaeger
```

API terminal:

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\uvicorn orchestrator.main:app --reload --app-dir src --port 8000
```

Worker terminal (use Celery's solo pool on Windows):

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\celery -A orchestrator.worker.celery_app worker --loglevel=INFO --pool=solo
```

UI terminal:

```powershell
cd web
npm install
npm run dev
```

The existing `scripts/dev.ps1` prints host development commands after environment setup.

## Verification

With the virtual environment active, PostgreSQL/Redis running, and the repository root as the working directory:

```bash
python -m pytest
python -m evals.run_evals
```

The suite uses stub and mocked provider responses. It covers GitHub device authorization, OpenRouter sign-in, streaming, retries, conversation history, and connector behavior, but does not establish real model quality or live account authorization. Each run creates its own temporary PostgreSQL database (`elio_test_<pid>`) and claims an empty Redis database (3 to 15), then removes both, so tests never touch your chats, settings, tokens or job queue (`tests/isolation.py`). The session fixture requires PostgreSQL/Redis and skips tests when unavailable, including tool tests. Check for skips before treating a run as successful validation.

The evaluation harness also needs runtime dependencies and infrastructure; “stub” does not mean infrastructure-free. It writes its report under `data/`.

UI build and type checking, from `web/`:

```bash
npm run build
npx tsc --noEmit
```

The build script runs Vite; TypeScript checking is separate.

Use `/health` to inspect database, Redis, and provider information. Its top-level `ok` alone is not an end-to-end readiness check.

The 22 October documentation refresh was checked against source and local links. The application stack, provider calls, and integrations were not started or validated during that update.

### Release verification: 21 December 2026

- All 52 backend tests passed with no skips against isolated PostgreSQL 16 and Redis 7.4 containers. The suite also passed against SQLite and a Redis-compatible test server.
- Both stub workflow evaluation cases passed against PostgreSQL/Redis.
- A clean `npm ci --ignore-scripts --no-audit --no-fund`, TypeScript checking, the Vite production build, and Compose configuration validation passed.
- A browser smoke test exercised the real API and Celery worker with isolated SQLite/Redis-compatible storage and the stub model: submission, completion, rendered Markdown, follow-ups, and restored history after reload. GitHub's unconfigured state and OpenRouter settings were also checked.
- A cold page load during an API outage exposed a missing history retry. The UI now loads earlier turns when the task becomes available and after reconnection; a repeated outage/restart check restored both turns automatically with their completed state intact.
- The public OpenRouter catalog confirmed zero text prices and compatible parameters for the refreshed three-model pool. This did not perform authenticated model inference.
- Documentation links, Python parsing, whitespace checks, and a credential-pattern scan passed. No real model keys, local backup notes, or test databases are included in the changes.

GitHub Actions now repeats the backend tests/evaluations using PostgreSQL/Redis and the frontend clean install/type check/build. The infrastructure preflight fails explicitly rather than allowing an unavailable service to turn the whole suite into skips.

Live GitHub consent still needs the deployment's own public client ID. Hosted inference needs a user-owned provider key; this verification did not create or use one. Gmail and Google Calendar remain planned in the PRD.
