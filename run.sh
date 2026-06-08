#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "ERROR: .env file not found. Copy .env.example to .env and fill in your credentials."
  echo "  cp .env.example .env"
  exit 1
fi

if [ ! -d venv ]; then
  echo "Setting up virtual environment..."
  python3 -m venv venv
  ./venv/bin/pip install -q -r requirements.txt
fi

if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -q '^searxng$'; then
  if ! docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^searxng$'; then
    echo "Starting SearXNG..."
    docker start searxng
  fi
else
  echo "WARNING: SearXNG container not found. Web search will fail."
  echo "  Create it: docker run -d --name searxng -p 4000:8080 -v ~/searxng/settings.yml:/etc/searxng/settings.yml:ro searxng/searxng"
fi

kill_port() {
  local port="$1"
  local pids=""

  if command -v lsof >/dev/null 2>&1; then
    pids="$(lsof -tiTCP:"${port}" -sTCP:LISTEN 2>/dev/null || true)"
  fi

  if [ -z "$pids" ] && command -v fuser >/dev/null 2>&1; then
    pids="$(fuser "${port}/tcp" 2>/dev/null || true)"
  fi

  if [ -z "$pids" ] && command -v ss >/dev/null 2>&1; then
    pids="$(ss -ltnp "sport = :${port}" 2>/dev/null | grep -o "pid=[0-9]*" | cut -d= -f2 || true)"
  fi

  if [ -z "$pids" ]; then
    return
  fi

  echo "Port ${port} is in use. Killing PID(s): ${pids}"
  kill $pids 2>/dev/null || true
  sleep 1
}

MODE="${1:-streamlit}"

if [ "$MODE" = "api" ]; then
  echo "Starting Preciz API server... (logs → /tmp/redisum-api.log)"
  kill_port "${API_PORT:-8000}"
  exec ./venv/bin/uvicorn api_server:app --host 0.0.0.0 --port "${API_PORT:-8000}" --reload >> /tmp/redisum-api.log 2>&1
elif [ "$MODE" = "frontend" ]; then
  echo "Starting Preciz frontend (Next.js)... (logs → /tmp/redisum-frontend.log)"
  kill_port 3000
  cd frontend
  exec npx next dev >> /tmp/redisum-frontend.log 2>&1
elif [ "$MODE" = "streamlit" ]; then
  echo "Starting Preciz Streamlit UI..."
  exec ./venv/bin/streamlit run main.py
else
  echo "Usage: $0 [streamlit|api|frontend]"
  exit 1
fi
