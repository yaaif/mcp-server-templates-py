FROM python:3.13-slim-bookworm AS builder
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_HTTP_TIMEOUT=180
WORKDIR /app
# Dependencies come from uv.lock, so every build gets the tested versions.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

# Used by CI and the YAA\F build worker (yaaif-mcp-build.json). A normal image build skips it.
FROM builder AS test
COPY tests ./tests
RUN uv sync --frozen --no-dev --group test && uv run --no-sync pytest -p no:cacheprovider

FROM python:3.13-slim-bookworm
ENV PATH=/app/.venv/bin:$PATH PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=builder /app/.venv /app/.venv
USER 65534:65534
EXPOSE 8096
ENTRYPOINT ["template-mcp-server"]
