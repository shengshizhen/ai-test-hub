#!/usr/bin/env bash
set -euo pipefail

"/d/code/python/ai-test-hub/backend/venv/Scripts/python.exe" -m pytest backend/tests/test_pipelines_api.py -q
cd frontend
npm test -- --run src/utils/pipelineNodes.test.js src/components/NodePalette.test.jsx
npm run build