#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../backend"
venv="${SUPOCLIP_BACKEND_VENV:-}"
if [ -z "$venv" ]; then
    if [ -d "$PWD/.venv" ]; then
        venv="$PWD/.venv"
    elif [ -d "$HOME/.local/share/supoclip-backend" ]; then
        venv="$HOME/.local/share/supoclip-backend"
    fi
fi
if [ -n "$venv" ] && [ -d "$venv/bin" ]; then
    export PATH="$venv/bin:$PATH"
fi
export PYTHONPATH="$PWD"
if [ -z "${SHERPA_MODEL_DIR:-}" ]; then
    if [ -d "$PWD/../models/parakeet-int8" ]; then
        export SHERPA_MODEL_DIR="$PWD/../models/parakeet-int8"
    elif [ -d "$PWD/../models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8" ]; then
        export SHERPA_MODEL_DIR="$PWD/../models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"
    fi
fi
export TEMP_DIR="${TEMP_DIR:-$PWD/../desktop-output/uploads}"
export CORS_ORIGINS="${CORS_ORIGINS:-http://localhost:3001}"
export REDIS_HOST="${REDIS_HOST:-127.0.0.1}"
export VIDEO_WORKER_MAX_JOBS="${VIDEO_WORKER_MAX_JOBS:-1}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-2}"
export MAX_VIDEO_UPLOAD_BYTES="${MAX_VIDEO_UPLOAD_BYTES:-8000000000}"
export SOCIAL_PUBLISHING_ACCESS="${SOCIAL_PUBLISHING_ACCESS:-all}"
mkdir -p "$TEMP_DIR"
if ffmpeg -hide_banner -loglevel error -f lavfi -i color=size=640x360 -frames:v 1 -c:v h264_nvenc -f null - 2>/dev/null; then
    export VIDEO_ENCODER=h264_nvenc
else
    export VIDEO_ENCODER=libx264
fi
echo "Native video encoder: $VIDEO_ENCODER"
pids=()
cleanup() { kill "${pids[@]}" 2>/dev/null || true; wait || true; }
trap cleanup EXIT
trap 'exit 0' INT TERM HUP
uvicorn src.main:app --host 127.0.0.1 --port 8000 & pids+=($!)
for i in {1..120}; do
    kill -0 "${pids[0]}" || exit 1
    if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then break; fi
    sleep 1
done
curl -fsS http://127.0.0.1:8000/health >/dev/null
python -m src.workers.run_workers & pids+=($!)
arq src.workers.ai_worker.AIWorkerSettings & pids+=($!)
wait -n
