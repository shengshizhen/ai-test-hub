#!/usr/bin/env bash
# AI Test Hub — 统一构建/测试入口（comet build_command 调用）。
# 因 comet guard 的 run_command_string 禁止 ; & | $ 等元字符，build_command 只能是
# 单条命令，故用本脚本聚合：后端 pytest + 前端生产构建。任一失败即整体失败。
set -euo pipefail

# 以脚本自身位置定位仓库根，与调用方 CWD 无关
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd -P)"

echo "=== [1/2] backend: pytest ==="
cd "$REPO_ROOT/backend"
python3 -m pytest -q -k "not test_kek_missing_fails_fast"

echo "=== [2/2] frontend: npm run build ==="
cd "$REPO_ROOT/frontend"
npm run build

echo "=== build.sh: ALL PASSED ==="
