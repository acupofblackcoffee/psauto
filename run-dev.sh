#!/usr/bin/env bash
# 開発用: バックエンド(FastAPI :8000)とフロントエンド(Vite :5173)を同時起動する。
# 使い方: ./run-dev.sh  → ブラウザで http://localhost:5173 を開く
set -euo pipefail
cd "$(dirname "$0")"

# バックエンド
.venv/bin/uvicorn server.main:app --reload --port 8000 &
BACKEND_PID=$!

# フロントエンド
(cd frontend && npm run dev) &
FRONTEND_PID=$!

# どちらか終了したら両方止める
trap 'kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true' EXIT
echo "──────────────────────────────────────────"
echo " バックエンド: http://localhost:8000  (API)"
echo " フロントエンド: http://localhost:5173  ← ブラウザで開く"
echo "──────────────────────────────────────────"
wait
