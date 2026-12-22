# AGENTS.md

Instructions for coding agents. This repository is a template for Python MCP servers that
run on YAA\F. [README.md](README.md) explains tools and headers;
[docs/deploy.md](docs/deploy.md) explains deployment.

## Where to change what

All under `src/template_mcp_server`:

- Tools: `tools.py`. Clients: `upstream.py`. Settings: `config.py` and `.env.example`
  together. Split `tools.py` into a package when it grows.
- `app.py` and `main.py` only wire things up.
- Change `caller.py`, `instrumentation.py` and `middleware.py` only to fix something every
  tool needs.

For a new service, run `./scripts/rename-service.sh <kebab-name>` first, then replace the
`template_*` tools and the sample item store.

## Names

| Thing | Form | Example |
|---|---|---|
| Folder, image | `<name>-mcp-service` | `attendance-mcp-service` |
| Command | `<name>-mcp-server` | `attendance-mcp-server` |
| Package | `<name>_mcp_server` | `attendance_mcp_server` |
| Tool | `<domain>_<verb>_<noun>`, snake_case | `attendance_list_records` |
| Arguments and result keys | snake_case | `next_cursor` |

Skills refer to tools by name, so renaming a published tool breaks them.

## Rules

- Register tools in `register_tools` with `@server.tool`. Return a Pydantic model, so the
  tool gets an output schema.
- Every tool needs a docstring that says when to use it, a `Field(description=...)` on each
  argument, and annotations that match what it does.
- Raise `CodedToolError` for failures the model can act on. Never put upstream bodies,
  stack traces or credentials in the message.
- Read identity from `current_caller()`, never from a tool argument.
- Do not log arguments, results or tokens.
- Never forward the inbound `Authorization` header, and never use `YAAIF_PLATFORM_S2S_*`.
- Never block the event loop: use an async client, or a plain `def` tool with its own timeout.
- Do not use Starlette's `BaseHTTPMiddleware`; it breaks long-lived event streams.
- Change dependencies with `uv add`, and commit `uv.lock`.
- Write files only under `/tmp`; the root filesystem is read-only when deployed.
- Keep domain data in YAA\F's context store, not in a local database.
- Do not commit `.env` or secrets.

## Before you finish

```bash
make lint test
```

Test tools through a real client, as `tests/test_server.py` does. If you changed
the Dockerfile or startup, also run `make image` and `scripts/smoke-image.sh`.
