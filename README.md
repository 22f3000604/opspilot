# OpsPilot

OpsPilot monitors HTTP endpoints for a team. Two consecutive failed checks open one incident. Further failures stay grouped until a successful response verifies recovery. Each incident stores the triggering samples, a diagnostic suggestion and an optional administrator review.

## Verified Docker demo

If port 5000 is occupied, run `export PORTAL_HOST_PORT=5001` before starting the stack and running the verification script. Open http://127.0.0.1:5001 in your browser. The monitor still uses `http://portal:5000`. If port 8000 is occupied, export `API_HOST_PORT=8001` and open http://127.0.0.1:8001. Both settings can also be saved in the generated .local/stack.env.

Use this option for a separate test PostgreSQL volume with host port 55439. It needs the sibling examination portal described below. Keep the generated .local/stack.env private and retain it across restarts. The root .env supplies optional OpenAI settings. Run only one installation at a time because services share host ports.

```bash
./scripts/stack up -d --build
./scripts/stack ps
```

Open [registration](http://127.0.0.1:8000/register), sign in and add `http://portal:5000` with path `/health` at a five-second interval. Use `./scripts/stack stop portal` to simulate an outage. Allow 30–45 seconds for detection and signal retrieval, then expand the incident. Use `./scripts/stack start portal` to restore it. Run `./scripts/stack stop` when done and `./scripts/stack start` to resume. After changing AI settings run `./scripts/stack up -d api`.

[Open incident](docs/screenshots/incident.png) · [Verified recovery](docs/screenshots/recovery.png)

## Local demo

Use Python 3.14 and Node 22. From the repository root on Linux, install dependencies once.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
(cd frontend && npm ci)
```

Build and start the demo from the repository root.

```bash
(cd frontend && npm run build)
(cd backend && ../.venv/bin/python demo.py)
```

1. Visit [Register](http://127.0.0.1:8000/register), create an organization and sign in.
2. Register an application named Demo at `http://127.0.0.1:8100`. Add a monitor on `/health` with a five-second interval.
3. Wait for Healthy. Click **Simulate outage**. The local test service now returns HTTP 503. Allow about 15 seconds for two checks and a dashboard refresh.
4. Expand the incident. Inspect both samples and approve or reject the suggestion. Reviews record the administrator and time. No commands run.
5. Click **Restore service**. A successful HTTP 200 resolves the incident. Repeat to see a new incident.

The simulator is shared across accounts on this machine. Use one demo operator. SQLite stores demo data in backend/demo.sqlite3. Restarting signs users out and resets the simulator. The demo is independent of your examination portal.

## PostgreSQL development

Create a root .env with POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, POSTGRES_PORT and JWT_SECRET_KEY. Generate separate random secrets locally. Set MONITOR_TARGETS to a comma-separated list of exact trusted, read-only health URLs. Each URL must match the application's base URL without its trailing slash plus the monitor path. Only allow endpoints safe for all organizations to check. Redirects are disabled.

```bash
docker compose up -d postgres
source .venv/bin/activate
cd backend
alembic upgrade head
uvicorn app.main:app
```

In separate terminals from the repository root run `(cd backend && ../.venv/bin/python -m app.worker)` and `(cd frontend && npm run dev)`. Use the Vite URL for the UI and [Swagger](http://127.0.0.1:8000/docs) for the API. Run `python -m pytest -q` from backend with a migrated test database. Run `npm run lint && npm run build` from frontend.

## Full local stack with the examination portal

Use Docker Compose v2 or later. Keep the Flask repository in the sibling folder `../Examination-management-application` with its app.py, templates and static directory. These mounts are read-only. The launcher adds a database-backed GET /health and uses a separate disposable SQLite database. No existing student records are mounted.

Keep your existing root .env. For a fresh clone copy .env.example to .env and fill POSTGRES_PASSWORD and JWT_SECRET_KEY with different random values. Run `openssl rand -hex 32` twice to generate them. Leave OpenAI settings blank for the first run. Compose migrates the configured database at startup. Use a development database.

```bash
docker compose -f docker-compose.yml -f compose.app.yml up -d --build
docker compose -f docker-compose.yml -f compose.app.yml ps
```

1. Open [OpsPilot](http://127.0.0.1:8000/register) and sign in. Register **Exam portal** with base URL `http://portal:5000` (Docker DNS). Add a monitor at `/health` every 5 seconds. Open the [portal](http://127.0.0.1:5000) separately.
2. Check [Grafana](http://127.0.0.1:3000/d/opspilot) for the provisioned dashboard. Set a new local Grafana admin password on first login. [Prometheus](http://127.0.0.1:9090) collects probe metrics, Loki receives health events and Tempo stores spans. Use the incident trace ID in Grafana Explore with Tempo.
3. Stop **only the disposable portal** with `docker compose -f docker-compose.yml -f compose.app.yml stop portal`. The next two failed checks should open one incident. Inspect the evidence. [Temporal](http://127.0.0.1:8233) schedules a diagnostic workflow after ingestion delay. The read-only MCP tools run in process. Redis caches successful summaries for 60 seconds. Use Refresh telemetry to retry missing signals.
4. Run `docker compose -f docker-compose.yml -f compose.app.yml start portal`. A successful probe resolves the incident. Approval and rejection are recorded simulations, never machine commands.
5. Stop services with `docker compose -f docker-compose.yml -f compose.app.yml down`. PostgreSQL data persists in its named volume. The portal demo database is ephemeral.

For host development, run the base compose file alone, set the host variables in .env.example, then start `python -m app.worker`, `python -m app.workflows` and `uvicorn app.main:app` in separate backend terminals. Run `python portal.py ../../Examination-management-application/app.py` for Flask. Use the host URL `http://127.0.0.1:5000` in this mode.

## Optional OpenAI analysis

After registration, expand Account settings on Overview. Put that administrator's UUID in OPENAI_USER_ID in the root .env. Add OPENAI_API_KEY from [API keys](https://platform.openai.com/api-keys) and an available Responses API model ID in OPENAI_MODEL. [Billing](https://platform.openai.com/settings/organization/billing/overview) is separate from ChatGPT. Recreate the API with `docker compose -f docker-compose.yml -f compose.app.yml up -d api` or restart your host API. Keep .env private.

Expanding an incident and confirming Analyze with OpenAI makes a paid request. LangGraph collects the evidence first. Only probe error categories, timings and signal summaries go into the prompt. No raw log lines, URLs, credentials or trace IDs are needed. Responses use store=false. Treat the output as a hypothesis. Analysis is retained locally per incident. With cloud settings empty, an installed OLLAMA_MODEL on the host is also supported for a host-run API.

## Limits

Designed for a trusted local development machine. Services bind to loopback. Grafana covers all applications on this installation. The scheduler checks monitors serially. Detection uses consecutive synthetic failures or probes exceeding LATENCY_LIMIT_MS (default 2000). The graphs show probe and Flask request telemetry. For the designated portal only, Prometheus additionally evaluates a five-minute 5xx rate above 5% and p95 above 2000 ms after at least 20 estimated business requests. Two consecutive evaluations trigger an incident. Low traffic falls back to synthetic health. Traffic baselines, production remediation and hardening are outside this implementation. Deleting a monitor or application deletes associated reviews and evidence. Use disposable test data.

## Verify the stack

After at least 30 seconds of active monitoring, run `.venv/bin/python scripts/check_stack.py` from the host. It checks each local service and looks for real samples in Prometheus, Loki and Tempo. It makes no model calls. For logs use `docker compose -f docker-compose.yml -f compose.app.yml logs --tail=50 collector workflows`.

### Local AI in the Docker demo

After the first demo startup, set these values in the private `.local/stack.env`. Leave the OpenAI key empty in the shell too, since exported variables override Compose env files.

```dotenv
COMPOSE_PROFILES=local-ai
OLLAMA_MODEL=qwen2.5:0.5b
OPENAI_API_KEY=
```

```bash
./scripts/stack up -d ollama
./scripts/stack exec ollama ollama pull qwen2.5:0.5b
./scripts/stack up -d --build --no-deps api
```

Expand an incident without a saved analysis and select **Investigate with local AI**. Each investigation loads the model on demand and asks Ollama to unload it immediately afterward. This reduces idle memory use and adds startup time. Monitoring and recovery work without AI. The model is stored in a Docker volume and Ollama has no published host port. Treat the output as a hypothesis.

### Test a database outage in the sandbox

For dashboard controls, put the designated administrator UUID from Account settings in `SANDBOX_ADMIN_ID` in `.local/stack.env`. Run `./scripts/stack up -d --build` after setup. Use the Docker portal monitor with expected status 200. This simulation affects every user of the shared test portal.

1. From a healthy monitor select **Simulate database outage**. This triggers the first probe. Click **Run now** for the second or wait one interval.
2. Expand the open incident. Allow 15–30 seconds for Temporal to retrieve telemetry. Click **Investigate with local AI** for a constrained classification. The assessment labels disagreements and uses the matching portal log as evidence. HTTP 503 alone does not establish a database failure.
3. **Approve and restore** authorizes one specific action. Temporal checks the admin, monitor, trace evidence and marker ownership, clears the simulation, and requests a fresh probe. A passing check closes the incident. AI output never executes commands. **Reject** leaves the outage active until **End simulation manually** is selected.
4. If the monitor was deleted or the simulation was interrupted, the local operator can clear the dashboard marker with `./scripts/stack exec api rm -f /sandbox/offline`. The volume persists across restarts. Regular suggestion reviews do not execute any action.

For a separate terminal-only test, start with a healthy portal monitor. Run `./scripts/stack exec portal touch /tmp/portal-db-offline` to simulate a failed SQLite connection while Flask stays running. After two failed probes, allow another 15–30 seconds for Temporal to collect evidence. Expand the new incident and look under **Investigation**. Run `./scripts/stack exec portal rm -f /tmp/portal-db-offline` to restore access.

The portal records fixed error categories for SQLite connection failures, failed health queries and unhandled request errors. OpsPilot uses the triggering health request's trace ID and time window to select matching portal errors from Loki. Only the category description enters the incident and AI input. Older incidents without matching logs cannot be diagnosed retroactively.
