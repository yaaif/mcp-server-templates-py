#!/usr/bin/env bash
# Rename this Python MCP template to a concrete YAAIF service.
#
# Usage (from repo root):
#   ./scripts/rename-service.sh rbf-ranking
#
# Produces names:
#   service folder / compose: rbf-ranking-mcp-service
#   package under src/:       rbf_ranking_mcp_server
#   console script:           rbf-ranking-mcp-server
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <kebab-name-without-mcp-service-suffix>" >&2
  echo "example: $0 rbf-ranking" >&2
  exit 1
fi

RAW="$(echo "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//')"
RAW="${RAW%-mcp-service}"
RAW="${RAW%-mcp-server}"
RAW="${RAW%-python}"
if [[ -z "$RAW" ]]; then
  echo "error: empty service name after normalization" >&2
  exit 1
fi

SERVICE="${RAW}-mcp-service"
BINARY="${RAW}-mcp-server"
PACKAGE="$(echo "${RAW}" | tr '-' '_')_mcp_server"
OLD_PACKAGE="template_mcp_server"
OLD_SERVICE_PYTHON="template-mcp-service-python"
OLD_SERVICE="template-mcp-service"
OLD_BINARY="template-mcp-server"
PROJECT_NAME="yaaif-${SERVICE}"

echo "Renaming template ->"
echo "  service: $SERVICE"
echo "  package: $PACKAGE"
echo "  script:  $BINARY"

if [[ ! -d "src/${OLD_PACKAGE}" ]]; then
  echo "error: src/${OLD_PACKAGE} not found (already renamed?)" >&2
  exit 1
fi

mv "src/${OLD_PACKAGE}" "src/${PACKAGE}"

while IFS= read -r -d '' file; do
  case "$file" in
    */.git/*|*/.idea/*|*/scripts/rename-service.sh|*/.venv/*|*/__pycache__/*) continue ;;
  esac
  if grep -qE 'template_mcp_server|template-mcp-server|template-mcp-service|yaaif-mcp-server-template-python' "$file" 2>/dev/null; then
    perl -pi -e \
      "s/yaaif-mcp-server-template-python/${PROJECT_NAME}/g; s/${OLD_PACKAGE}/${PACKAGE}/g; s/${OLD_BINARY}/${BINARY}/g; s/${OLD_SERVICE_PYTHON}/${SERVICE}/g; s/${OLD_SERVICE}/${SERVICE}/g" \
      "$file"
  fi
done < <(find . -type f \
  ! -path './.git/*' \
  ! -path './.idea/*' \
  ! -path './.venv/*' \
  ! -path '*/__pycache__/*' \
  ! -name 'uv.lock' \
  -print0)

echo "Done. Next steps:"
echo "  1. Review pyproject.toml, Dockerfile, .env.example, AGENTS.md"
echo "  2. uv sync --extra dev && uv run python -m pytest"
echo "  3. Place under yaaif-platform/mcp-servers/${SERVICE}/"
echo "  4. Add compose block from docs/yaaif-compose.snippet.yml"
echo "  5. Refresh uv.lock if you use locked installs: uv lock"
