#!/usr/bin/env bash
# =============================================================================
# Googly — Local Development Launcher
# Starts the FastAPI backend (port 8000) and Next.js frontend (port 3000)
# with clean signal handling and unified shutdown.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKEND_DIR="${ROOT_DIR}/backend"
FRONTEND_DIR="${ROOT_DIR}/frontend"

BACKEND_HOST="${BACKEND_HOST:-0.0.0.0}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

# Load root .env if present
if [[ -f "${ROOT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi

# Resolve default seed directory cleanly if not explicitly set
if [[ -z "${DEVFEST_SEED_DIR:-}" && -z "${SEED_SOURCE_DIR:-}" ]]; then
  if [[ -d "${ROOT_DIR}/../devfest-nepal-2026" ]]; then
    export DEVFEST_SEED_DIR
    DEVFEST_SEED_DIR="$(cd "${ROOT_DIR}/../devfest-nepal-2026" && pwd)"
  fi
fi

export NEXT_PUBLIC_API_URL="${NEXT_PUBLIC_API_URL:-http://localhost:${BACKEND_PORT}}"

# Locate Python / Uvicorn executable
if [[ -x "${BACKEND_DIR}/.venv/bin/uvicorn" ]]; then
  UVICORN_BIN="${BACKEND_DIR}/.venv/bin/uvicorn"
elif command -v uvicorn >/dev/null 2>&1; then
  UVICORN_BIN="$(command -v uvicorn)"
else
  echo "Error: uvicorn not found." >&2
  echo "Set up the backend virtualenv first:" >&2
  echo "  cd ${BACKEND_DIR} && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

# Verify frontend dependencies
if ! command -v npm >/dev/null 2>&1; then
  echo "Error: npm is not installed or not on PATH." >&2
  exit 1
fi

if [[ ! -d "${FRONTEND_DIR}/node_modules" ]]; then
  echo "Error: frontend/node_modules not found." >&2
  echo "Install frontend dependencies first:" >&2
  echo "  cd ${FRONTEND_DIR} && npm install" >&2
  exit 1
fi

BACKEND_PID=""
FRONTEND_PID=""
CLEANED_UP=0

cleanup() {
  if [[ "${CLEANED_UP}" -eq 1 ]]; then
    return
  fi
  CLEANED_UP=1
  echo ""
  echo "Shutting down Googly local services..."

  for pid in "${FRONTEND_PID}" "${BACKEND_PID}"; do
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
      # Kill child processes first if any, then the main process
      pkill -TERM -P "${pid}" 2>/dev/null || true
      kill -TERM "${pid}" 2>/dev/null || true
    fi
  done

  # Wait briefly for graceful termination
  for pid in "${FRONTEND_PID}" "${BACKEND_PID}"; do
    if [[ -n "${pid}" ]]; then
      wait "${pid}" 2>/dev/null || true
    fi
  done

  echo "Googly stopped cleanly."
}

trap cleanup INT TERM EXIT

echo "=================================================================="
echo "  Googly — GDG Kathmandu Community AI Workspace (Local Dev)"
echo "=================================================================="
echo "  Web Workspace  : http://localhost:${FRONTEND_PORT}"
echo "  Backend API    : http://localhost:${BACKEND_PORT}"
echo "  Swagger Docs   : http://localhost:${BACKEND_PORT}/docs"
echo "  Health Check   : http://localhost:${BACKEND_PORT}/api/v1/health"
echo "  Googly MCP     : http://localhost:${BACKEND_PORT}/mcp"
echo "=================================================================="
echo "  Press Ctrl+C to stop both services."
echo ""

(
  cd "${BACKEND_DIR}"
  exec "${UVICORN_BIN}" app.main:app \
    --host "${BACKEND_HOST}" \
    --port "${BACKEND_PORT}" \
    --reload
) &
BACKEND_PID=$!

(
  cd "${FRONTEND_DIR}"
  exec npm run dev -- --port "${FRONTEND_PORT}"
) &
FRONTEND_PID=$!

# Exit as soon as either process terminates unexpectedly
set +e
wait -n "${BACKEND_PID}" "${FRONTEND_PID}"
EXIT_CODE=$?
set -e

exit "${EXIT_CODE}"
