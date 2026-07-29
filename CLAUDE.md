# CLAUDE.md — YAAIF Python MCP Server Template

@AGENTS.md

Follow `AGENTS.md` for layout, naming conventions, coding standards, Docker, and yaaif-platform integration.

Quick reminders for Claude Code:

- Primary edit surface: `src/*/tools.py`, then `config.py` and middleware credential headers
- Do not remove `_MCPHTTPPathAdapter` or introduce 307 redirects on `/mcp`
- Tool names: `snake_case` `<domain>_<verb>`; use `ToolError` + `start_span`
- Validate with `uv run python -m pytest` before finishing tool or config changes
