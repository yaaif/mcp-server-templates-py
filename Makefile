.PHONY: run test lint image
run:
	uv run template-mcp-server
test:
	uv run pytest
lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
image:
	docker build -t template-mcp-service:local .
