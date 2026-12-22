# YAA\F MCP server template (Python)

A starting point for MCP servers that YAA\F agents call over HTTP. It serves the
same tools over Streamable HTTP (`/mcp`) and SSE (`/sse`).

Other templates: [Go](https://github.com/yaaif/mcp-server-templates-go) for HTTP
servers, and
[desktop](https://github.com/yaaif/mcp-server-templates-desktop) for stdio tools that
run on a user's computer.

## Start a new service

You need [uv](https://docs.astral.sh/uv/) and, for the image, Docker.

```bash
git clone https://github.com/yaaif/mcp-server-templates-py.git my-domain-mcp-service
cd my-domain-mcp-service
./scripts/rename-service.sh my-domain
cp .env.example .env
uv run my-domain-mcp-server
```

The server listens on port 8096. Try it with the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector --cli http://localhost:8096/mcp --transport http --method tools/list
```

## Write a tool

Tools live in `src/template_mcp_server/tools.py`. A tool is a typed function; its input
and output schemas come from the annotations, and arguments are validated before it runs.

```python
@server.tool(title="Get order", annotations=READ_ONLY)
async def sales_get_order(
    order_id: Annotated[str, Field(description="order number, for example 4500012345")],
) -> Order:
    """Read one sales order. Use sales_list_orders when the number is unknown."""
    order = await orders.get(current_caller().tenant_id, order_id)
    if order is None:
        raise CodedToolError(ErrorCode.NOT_FOUND, f"order {order_id} does not exist")
    return order
```

`ToolCallMiddleware` gives every tool a deadline and a log line; the MCP SDK adds a
trace span.

- **Errors:** the model sees the message of a `CodedToolError`. Any other exception is
  logged in full, and the model only learns that the tool failed.
- **Blocking code:** use `def` instead of `async def` for a blocking library, and the SDK
  runs it in a thread. The deadline cannot stop a thread, so also set the library's own
  timeout.
- **Writes:** set `destructive_hint`, and accept an idempotency key where a repeated call
  would do damage. Models and networks both retry.
- **Lists:** return pages, like `template_list_items`. Large results cost tokens.

## What the platform sends

`current_caller()` returns the values of the current request:

| Header | Field |
|---|---|
| `X-Tenant-ID` | `tenant_id` |
| `X-User-ID`, `X-User-Email` | `user_id`, `user_email` |
| `X-Session-ID`, `X-Session-Channel` | `session_id`, `session_channel` |
| `X-Agent-ID`, `X-Skill-ID` | `agent_id`, `skill_id` |
| `X-Request-ID`, `X-Tool-Call-ID` | `request_id`, `tool_call_id` |
| `X-Upstream-Authorization` | `user_token` (empty in ambient runs) |
| `X-YAAIF-Platform-Key` | `platform_key` |

Trust them only when `MCP_AUTH_BEARER_TOKEN` is set. The inbound `Authorization` header
is checked and then dropped; it is never sent to another service.

## Layout

All under `src/template_mcp_server`:

| File | Purpose |
|---|---|
| `tools.py`, `items.py` | Your tools and their domain. Most work happens here |
| `upstream.py` | Client for the service your tools call |
| `config.py` | Settings |
| `app.py`, `main.py` | Transports, routes, startup |
| `caller.py`, `instrumentation.py`, `errors.py` | Caller, tool wrapper, error codes |
| `middleware.py`, `logs.py`, `telemetry.py` | Authentication, request logs, tracing |

## Check and deploy

```bash
make lint test
make image && scripts/smoke-image.sh template-mcp-service:local 8096
```

[docs/deploy.md](docs/deploy.md) covers deployment settings and credentials.
`.env.example` documents every setting. Coding agents read [AGENTS.md](AGENTS.md).

## Upgrading from the first version of this template

- The first version stopped working with version 2 of the MCP SDK, which removed
  `FastMCP`. To keep an old service running, pin `mcp<2`; to upgrade it, use `MCPServer`.
- Images are built from `uv.lock`, so a new SDK release cannot break a build.
- `platform_oauth` and `YAAIF_PLATFORM_S2S_*` are gone. Use a tenant API key
  (`YAAIF_MCP_PLATFORM_API_KEY`).
- The inbound `Authorization` header is no longer forwarded upstream.
- `MCP_SERVER_NAME` and `MCP_SERVER_VERSION` are gone; `SERVICE_NAME` and
  `SERVICE_VERSION` are used instead.
