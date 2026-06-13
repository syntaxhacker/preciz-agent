#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# ── Config ──────────────────────────────────────────────────────────────────
API_PORT="${API_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
API_LOG="/tmp/redisum-api.log"
FRONTEND_LOG="/tmp/redisum-frontend.log"
API_PID="/tmp/redisum-api.pid"
FRONTEND_PID="/tmp/redisum-frontend.pid"

# ── Prerequisites ───────────────────────────────────────────────────────────
check_prereqs() {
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
    echo "  Create it: docker run -d --name searxng -p 4000:8080 searxng/searxng"
  fi
}

# ── PID helpers ──────────────────────────────────────────────────────────────
is_running() {
  [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null
}

# ── Service management ──────────────────────────────────────────────────────
stop_port() {
  local port="$1" pids="" attempts=0
  while [ $attempts -lt 5 ]; do
    pids=""
    pids="$(lsof -ti:"${port}" 2>/dev/null || true)"
    if [ -z "$pids" ] && command -v fuser >/dev/null 2>&1; then
      pids="$(fuser "${port}/tcp" 2>/dev/null || true)"
    fi
    if [ -z "$pids" ] && command -v ss >/dev/null 2>&1; then
      pids="$(ss -tlnp "sport = :${port}" 2>/dev/null | grep -o "pid=[0-9]*" | cut -d= -f2 || true)"
    fi
    [ -n "$pids" ] || break
    echo "  Killing process(es) on port $port: $pids"
    if [ $attempts -ge 3 ]; then
      kill -9 $pids 2>/dev/null || true
    else
      kill $pids 2>/dev/null || true
    fi
    sleep 1
    attempts=$((attempts + 1))
  done
}

stop_service() {
  local name="$1" port="$2" pid_file="$3"
  stop_port "$port"
  if [ -f "$pid_file" ]; then
    local pid
    pid="$(cat "$pid_file")"
    kill "$pid" 2>/dev/null || true
    rm -f "$pid_file"
  fi
}

start_backend() {
  if is_running "$API_PID"; then
    echo "Backend already running (PID $(cat "$API_PID"))"
    return
  fi
  echo "Starting backend (port $API_PORT)..."
  setsid ./venv/bin/uvicorn api_server:app --host 0.0.0.0 --port "$API_PORT" >> "$API_LOG" 2>&1 &
  echo $! > "$API_PID"
  sleep 2
  if is_running "$API_PID"; then
    echo "  Backend started (PID $(cat "$API_PID"))"
  else
    echo "  ERROR: Backend failed to start. Check $API_LOG"
    rm -f "$API_PID"
  fi
}

start_frontend() {
  if is_running "$FRONTEND_PID"; then
    echo "Frontend already running (PID $(cat "$FRONTEND_PID"))"
    return
  fi
  # Clear any previously orphaned listeners
  stop_port "$FRONTEND_PORT"
  echo "Starting frontend (port $FRONTEND_PORT)..."
  cd frontend
  npx next dev -p "$FRONTEND_PORT" >> "$FRONTEND_LOG" 2>&1 &
  echo $! > "$FRONTEND_PID"
  cd ..
  sleep 5
  if is_running "$FRONTEND_PID"; then
    echo "  Frontend started (PID $(cat "$FRONTEND_PID"))"
  else
    echo "  ERROR: Frontend failed to start. Check $FRONTEND_LOG"
    rm -f "$FRONTEND_PID"
  fi
}

start_backend_dev() {
  if is_running "$API_PID"; then
    echo "Backend already running (PID $(cat "$API_PID")). Stop first."
    return
  fi
  echo "Starting backend in dev mode (--reload, port $API_PORT)..."
  setsid ./venv/bin/uvicorn api_server:app --host 0.0.0.0 --port "$API_PORT" --reload >> "$API_LOG" 2>&1 &
  echo $! > "$API_PID"
  sleep 2
  if is_running "$API_PID"; then
    echo "  Backend dev started (PID $(cat "$API_PID"))"
  else
    echo "  ERROR: Backend failed to start. Check $API_LOG"
    rm -f "$API_PID"
  fi
}

# ── Status ───────────────────────────────────────────────────────────────────
show_status() {
  local all_ok=true
  echo "── Preciz Services ──"
  if is_running "$API_PID"; then
    echo "  Backend:  RUNNING (PID $(cat "$API_PID")) → http://localhost:$API_PORT"
  else
    echo "  Backend:  STOPPED"
    all_ok=false
  fi
  if is_running "$FRONTEND_PID"; then
    echo "  Frontend: RUNNING (PID $(cat "$FRONTEND_PID")) → http://localhost:$FRONTEND_PORT"
  else
    echo "  Frontend: STOPPED"
    all_ok=false
  fi
  $all_ok && echo "  Status:   ✓ All services running"
}

# ── Commands ─────────────────────────────────────────────────────────────────
check_prereqs

case "${1:-status}" in
  start)
    start_backend
    start_frontend
    show_status
    ;;
  stop)
    echo "Stopping services..."
    stop_service "frontend" "$FRONTEND_PORT" "$FRONTEND_PID"
    stop_service "backend" "$API_PORT" "$API_PID"
    echo "All services stopped."
    ;;
  restart)
    stop_service "frontend" "$FRONTEND_PORT" "$FRONTEND_PID"
    stop_service "backend" "$API_PORT" "$API_PID"
    sleep 1
    start_backend
    start_frontend
    show_status
    ;;
  dev)
    start_backend_dev
    start_frontend
    show_status
    ;;
  status)
    show_status
    ;;
  backend)
    start_backend
    ;;
  frontend)
    start_frontend
    ;;
  test)
    echo "Starting test environment with auth disabled..."
    export PRECIZ_DATA_DIR="/tmp/preciz-test-data-$$"
    export PRECIZ_AUTH_DISABLED=1
    export PRECIZ_DEFAULT_USER=qa
    if [ "$PRECIZ_DATA_DIR" = "$(dirname "$(readlink -f "$0")")" ]; then
      echo "ERROR: PRECIZ_DATA_DIR same as project root! Aborting."
      exit 1
    fi
    mkdir -p "$PRECIZ_DATA_DIR"/data/qa/{sessions,routines,memory,reddit_creds,indmoney_tokens}
    echo "  Test data: $PRECIZ_DATA_DIR (user: qa)"
    # Ensure nothing is running on the ports
    stop_port "$FRONTEND_PORT"
    stop_port "$API_PORT"
    rm -f "$FRONTEND_PID" "$API_PID"
    start_backend
    # Register test user
    sleep 1
    curl -sf -X POST http://localhost:8000/api/register \
      -H "Content-Type: application/json" \
      -d '{"username":"qa","password":"testing123"}' > /dev/null || true
    start_frontend
    shift 1
    cd frontend
    npx playwright test "$@" || true
    rc=$?
    cd ..
    stop_service "frontend" "$FRONTEND_PORT" "$FRONTEND_PID"
    stop_service "backend" "$API_PORT" "$API_PID"
    rm -rf "$PRECIZ_DATA_DIR"
    echo "Test environment cleaned up."
    exit $rc
    ;;
  docker)
    echo "Starting with Docker Compose..."
    docker compose up -d --build
    echo "Services:"
    echo "  Frontend: http://localhost:3000"
    echo "  Backend:  http://localhost:8000"
    echo "  SearXNG:  http://localhost:4000"
    ;;
  *)
    echo "Usage: $0 {start|stop|restart|dev|status|backend|frontend|test|docker}"
    exit 1
    ;;
esac
