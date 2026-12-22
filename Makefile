.PHONY: run test lint image image-test
run:
	uv run template-mcp-server
test:
	uv run pytest
lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
image-test:
	docker build --target test .
image:
	docker build -t template-mcp-service:local .
