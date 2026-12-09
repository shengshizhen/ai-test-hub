#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="${AITESTHUB_REPO_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd -P)}"
TEST_MODE="${AITESTHUB_DEV_TEST_MODE:-0}"

BACKEND_BIND_HOST="0.0.0.0"
BACKEND_LOCAL_HOST="127.0.0.1"
BACKEND_PORT="8000"
FRONTEND_BIND_HOST="0.0.0.0"
FRONTEND_LOCAL_HOST="127.0.0.1"
FRONTEND_PORT="5173"

BACKEND_PID=""
FRONTEND_PID=""

print_menu() {
  cat <<'EOF'
请选择启动方式：
  1) 仅启动前端
  2) 仅启动后端
  3) 同时启动前后端
  q) 退出
EOF
}

fail() {
  echo "$1" >&2
  exit 1
}

cleanup() {
  local pids=()
  if [[ -n "${BACKEND_PID}" ]]; then
    pids+=("${BACKEND_PID}")
  fi
  if [[ -n "${FRONTEND_PID}" ]]; then
    pids+=("${FRONTEND_PID}")
  fi

  if [[ ${#pids[@]} -gt 0 ]]; then
    kill "${pids[@]}" 2>/dev/null || true
    wait "${pids[@]}" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

require_env_file() {
  [[ -f "$REPO_ROOT/.env" ]] || fail "缺少 .env，请先在仓库根目录创建并配置环境变量。"
}

require_backend_ready() {
  [[ -x "$REPO_ROOT/backend/.venv/bin/uvicorn" ]] || fail "后端依赖未就绪：缺少 backend/.venv/bin/uvicorn，请先安装后端依赖。"
  [[ -x "$REPO_ROOT/backend/.venv/bin/python" ]] || fail "后端依赖未就绪：缺少 backend/.venv/bin/python，请先创建后端虚拟环境。"
  "$REPO_ROOT/backend/.venv/bin/python" -c "import aiomysql" >/dev/null 2>&1 \
    || fail "后端依赖未就绪：缺少 aiomysql，请先执行 backend/.venv/bin/pip install -r backend/requirements.txt"
}

require_frontend_ready() {
  [[ -x "$REPO_ROOT/frontend/node_modules/.bin/vite" ]] || fail "前端依赖未就绪：缺少 frontend/node_modules/.bin/vite，请先安装前端依赖。"
}

start_backend() {
  require_backend_ready
  if [[ "$TEST_MODE" == "1" ]]; then
    echo "[test-mode] backend -> http://${BACKEND_LOCAL_HOST}:${BACKEND_PORT}/api/health"
    return
  fi

  (
    cd "$REPO_ROOT"
    exec backend/.venv/bin/uvicorn app.main:app --reload --app-dir backend --host "$BACKEND_BIND_HOST" --port "$BACKEND_PORT"
  ) &
  BACKEND_PID=$!
}

start_frontend() {
  require_frontend_ready
  if [[ "$TEST_MODE" == "1" ]]; then
    echo "[test-mode] frontend -> http://${FRONTEND_LOCAL_HOST}:${FRONTEND_PORT}"
    return
  fi

  (
    cd "$REPO_ROOT/frontend"
    exec npm run dev -- --host "$FRONTEND_BIND_HOST" --port "$FRONTEND_PORT"
  ) &
  FRONTEND_PID=$!
}

lan_ip() {
  if [[ -n "${AITESTHUB_LAN_IP:-}" ]]; then
    printf '%s\n' "$AITESTHUB_LAN_IP"
    return
  fi
  local interface ip
  if command -v ipconfig >/dev/null 2>&1; then
    for interface in en0 en1; do
      ip="$(ipconfig getifaddr "$interface" 2>/dev/null || true)"
      if [[ -n "$ip" ]]; then
        printf '%s\n' "$ip"
        return
      fi
    done
  fi
  if command -v hostname >/dev/null 2>&1; then
    hostname -I 2>/dev/null | awk '{print $1}' || true
  fi
}

print_access_info() {
  echo
  echo "访问地址："
  echo "  本机前端: http://${FRONTEND_LOCAL_HOST}:${FRONTEND_PORT}"
  echo "  本机后端健康检查: http://${BACKEND_LOCAL_HOST}:${BACKEND_PORT}/api/health"
  local ip
  ip="$(lan_ip)"
  if [[ -n "$ip" ]]; then
    echo "  局域网前端: http://${ip}:${FRONTEND_PORT}"
    echo "  局域网后端健康检查: http://${ip}:${BACKEND_PORT}/api/health"
  fi
  echo
}

wait_for_services() {
  if [[ "$TEST_MODE" == "1" ]]; then
    return
  fi

  echo "服务已启动，按 Ctrl+C 可同时停止。"
  wait
}

main() {
  require_env_file
  print_menu
  printf "请输入选项 [1/2/3/q]: "
  read -r choice

  case "$choice" in
    1)
      echo "已选择：frontend"
      start_frontend
      ;;
    2)
      echo "已选择：backend"
      start_backend
      ;;
    3)
      echo "已选择：all"
      start_backend
      start_frontend
      ;;
    q|Q)
      echo "已退出。"
      return
      ;;
    *)
      fail "无效选项：${choice}"
      ;;
  esac

  print_access_info
  wait_for_services
}

main "$@"
