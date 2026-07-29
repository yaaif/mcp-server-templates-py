# AGENTS.md — YAAIF Python MCP Server Template

Canonical instructions for coding agents (Codex, Cursor, Gemini, Claude via `CLAUDE.md`).

This repository is a reusable FastMCP + Starlette scaffold for Streamable HTTP MCP servers on the [YAAIF platform](https://github.com/yaaif/yaaif-platform). Clone it, rename the package, replace sample tools, then integrate into `yaaif-platform`.

## Overview

- MCP endpoint: Streamable HTTP at `MCP_PATH` (default `/mcp`), via FastMCP (`stateless_http=True`)
- Health: `GET /healthz`
- Default listen: `0.0.0.0:8096`
- Sample tools: `template_ping`, `template_echo`
- Platform features: optional bearer auth, runtime credential middleware, OpenTelemetry spans, structured `ToolError`, optional `platform_oauth`

For stdio/desktop MCP servers, see `sap-gui-mcp-service` in yaaif-platform (different transport).

## Layout map

| Path | Role | Edit? |
|------|------|-------|
| `src/template_mcp_server/tools.py` | Tool handlers + registration | **Primary edit surface** |
| `src/template_mcp_server/config.py` | Settings / env loading | Yes |
| `src/template_mcp_server/middleware.py` | Auth, runtime credentials, logging | Yes for credential headers |
| `src/template_mcp_server/app.py` | FastMCP + Starlette assembly, path adapter | Careful — keep path adapter |
| `src/template_mcp_server/main.py` | Process entry (uvicorn) | Rarely |
| `src/template_mcp_server/errors.py` | Structured `ToolError` | Use for domain failures |
| `src/template_mcp_server/telemetry.py` | OTEL helpers (`start_span`) | Use from tools |
| `src/template_mcp_server/platform_oauth.py` | Optional S2S OAuth | Opt-in wiring |
| `tests/` | pytest suite | Yes when changing behavior |
| `.env.example` | Env contract for local + compose | Yes |
| `Dockerfile` | Slim image + console entrypoint | Yes when renaming entrypoint |
| `pyproject.toml` | Package, deps, console script | Yes when renaming |
| `docs/yaaif-compose.snippet.yml` | Copy-paste compose stub for platform | Reference when integrating |
| `README.md` | Human quick start | Keep aligned with this file |

**Do not** remove `_MCPHTTPPathAdapter` or introduce HTTP 307 redirects on `/mcp` / `/mcp/`.

## Naming conventions

| Concern | Convention | Example |
|---------|------------|---------|
| Repo / folder / compose service | kebab-case, suffix `-mcp-service` | `rbf-ranking-mcp-service` |
| Console script / entrypoint | kebab-case, suffix `-mcp-server` | `rbf-ranking-mcp-server` |
| Python package (`src/`) | snake_case | `rbf_ranking_mcp_server` |
| `pyproject.toml` project name | descriptive; keep script kebab-case | script: `rbf-ranking-mcp-server` |
| MCP tool names | `snake_case`, prefer `<domain>_<verb>` | `rbf_rank_videos` |
| Tool JSON / function args | `snake_case` | `include_timestamp` |
| Env vars | `SCREAMING_SNAKE_CASE` | `SERVICE_NAME`, `MCP_AUTH_BEARER_TOKEN` |
| Compose host port env | `<SERVICE_SNAKE>_HOST_PORT` | `RBF_RANKING_MCP_HOST_PORT` |
| Docker image tag (local) | `<service-folder>:local` | `rbf-ranking-mcp-service:local` |
| Log / OTEL fields | snake_case keys | `mcp.tool.name` |
| Structured response keys | snake_case | `tenant_id`, `timestamp` |

**Do not invent:** PascalCase or spaced tool names; env keys that collide with platform core keys without need.

## Coding standards

### Shared platform behavior

- Keep `/mcp` and `/healthz`; preserve trailing-slash and DELETE=200 behavior
- Respect agent context / auth: bearer on `/mcp`, `DEFAULT_TENANT_ID`, runtime API-key headers when configured
- Tool descriptions must be clear and action-oriented
- Prefer typed tool functions returning structured `dict` results
- Never commit `.env`, secrets, or `__pycache__` / egg-info
- Add/adjust pytest coverage when adding tools or changing auth/config
- Domain env keys use clear prefixes (`*_BASE_URL`, `*_AUTH_*`) rather than one-off shapes

### Python-specific

- Prefer editing: `tools.py`, `config.py`, middleware credential headers, `.env.example`
- Use type hints on public tool functions; keep `from __future__ import annotations` style
- Register tools via `register_tools`; wrap handlers with `start_span` and set `mcp.tool.name`
- Use `ToolError` (structured codes) for domain failures — do not leak raw stack traces to MCP clients
- Do not remove `_MCPHTTPPathAdapter` or add redirects that break Streamable HTTP clients
- Keep FastMCP `stateless_http` / JSON response behavior intact
- `platform_oauth` is opt-in for outbound YAAIF S2S calls; wire explicitly when needed
- Customize `RuntimeCredentialMiddleware.RUNTIME_CREDENTIAL_HEADERS` only when per-request API keys are required

## Customization checklist

When creating a new service from this template:

1. Clone/copy the repo, then run `./scripts/rename-service.sh <kebab-name>` (e.g. `rbf-ranking`) **or** rename manually:
   - package `src/template_mcp_server` → `src/<name>_mcp_server`
   - `pyproject.toml` project name + `[project.scripts]` (`<name>-mcp-server = "<pkg>.main:main"`)
   - `Dockerfile` `ENTRYPOINT`
   - `.env.example` `SERVICE_NAME`, `MCP_SERVER_NAME`, `OTEL_SERVICE_NAME`
2. Replace sample tools in `tools.py`; keep span wrapping and `ToolError` for domain failures
3. Extend `config.py` / env for domain settings
4. Outbound YAAIF calls: use the `PlatformOAuthTokenCache` wired in `app.py` / passed into `register_tools`
5. Customize runtime credential headers if needed
6. Update tests and `README.md`

## Runtime / env contract

Core keys (see `.env.example`):

- HTTP: `HTTP_HOST`, `PORT` (default `8096`)
- Identity: `SERVICE_NAME`, `SERVICE_VERSION`, `PLATFORM_VERSION`, `MCP_SERVER_NAME`, `MCP_SERVER_VERSION`
- MCP: `MCP_PATH`, `MCP_AUTH_BEARER_TOKEN`
- Context: `DEFAULT_TENANT_ID`
- Logging: `LOG_LEVEL`, `REDACT_SECRETS`, `SHUTDOWN_GRACE_SECONDS`
- OTEL: `OTEL_*`, `ENABLE_TRACING`
- OAuth outbound: `YAAIF_PLATFORM_S2S_OAUTH_*`, `AUTH_JWT_AUDIENCE`

`.env.example` is consumed by yaaif-platform `docker-compose.mcp.yml` via `env_file:` after the service is placed under `mcp-servers/`.

## Docker

```bash
docker build -t template-mcp-service-python:local .
docker run --rm -p 8096:8096 --env-file ./.env template-mcp-service-python:local
```

Notes:

- Multi-stage slim image; runtime entrypoint is the console script from `pyproject.toml`
- Exposes `8096`; update `ENTRYPOINT` when renaming
- Pick a non-conflicting host port when integrating into the platform (8090–8102 range is common)

## YAAIF platform integration

Compose, Helm, and Admin UI registration live in [yaaif-platform](https://github.com/yaaif/yaaif-platform), not in this template.

1. Place the service under `yaaif-platform/mcp-servers/<name>-mcp-service/`
2. Copy `.env.example` → `.env` in that folder
3. Add a service block to `docker-compose.mcp.yml` (see [`docs/yaaif-compose.snippet.yml`](docs/yaaif-compose.snippet.yml))
4. Choose an unused host port; expose via `<SERVICE_SNAKE>_HOST_PORT`
5. Rebuild with `scripts/mcp/rebuild-servers.sh` when applicable
6. Register/deploy via Admin UI **Deploy MCP Server** (image + tools)
7. Reference implementations:
   - HTTP FastMCP style: `mcp-servers/rbf-ranking-mcp-service`
   - Stdio/desktop: `mcp-servers/sap-gui-mcp-service`

Official pointers: `mcp-servers/README-TEMPLATES.md` in yaaif-platform.

## Working rules

- Prefer targeted changes inside tools/config/middleware headers
- Preserve path adapter and health/MCP contracts
- Do not commit `.env` or secrets
- Keep IDE instruction files (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor/rules`) aligned when changing conventions

## Validation commands

```bash
cp .env.example .env
uv sync
uv run template-mcp-server
uv sync --extra dev
uv run python -m pytest
docker build -t template-mcp-service-python:local .
```

After rename, substitute the new console script name and image tag.
