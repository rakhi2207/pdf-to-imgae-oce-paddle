
# set -euo pipefail

# IMAGE_NAME="pr-bts-ocr-tool-python:local"
# BUILD_CONTEXT="."   # adjust if Dockerfile is not in repo root
# DOCKERFILE_PATH="./Dockerfile"  # adjust if needed

# # Worker runtime vars (adjust before running if needed)
# # Default worker: python3 software/service/worker.py
# WORKER_ENABLE=${WORKER_ENABLE:-true}
# WORKER_CMD=${WORKER_CMD:-"python3 software/service/workers/ocr_background_worker.py"}

# echo "== Ensure git-lfs on host =="
# if ! command -v git-lfs >/dev/null 2>&1; then
#   echo "git-lfs not found. Install it (sudo apt-get install -y git-lfs) and re-run."
#   exit 1
# fi

# echo "== git lfs install & fetch =="
# git lfs install
# git lfs fetch
# git lfs checkout

# echo
# echo "== Model file sizes on host (sanity check) =="
# ls -lh ./software/service/models/official_models/gpu/*/inference.* || true
# echo

# echo "== Building Docker image: $IMAGE_NAME =="
# docker build -f "$DOCKERFILE_PATH" -t "$IMAGE_NAME" "$BUILD_CONTEXT"

# echo "Build succeeded."

# # Remove any old container
# docker rm -f ocr-gpu || true

# # Run container with worker env injected into container (entrypoint will handle starting worker)
# docker run -d --name ocr-gpu --gpus all \
#   -p 7001:7001 \
#   -e WORKER_ENABLE="$WORKER_ENABLE" \
#   -e WORKER_CMD="$WORKER_CMD" \
#   "$IMAGE_NAME"

# echo "Started container 'ocr-gpu'."
# echo "To tail web logs: docker logs -f ocr-gpu --since 10s"
# echo "To tail worker log inside container: docker exec -it ocr-gpu tail -n 200 /var/log/ocr_worker.log"


#!/usr/bin/env bash
# set -euo pipefail

# IMAGE_NAME="pr-bts-ocr-tool-python:local"
# BUILD_CONTEXT="."
# DOCKERFILE_PATH="./Dockerfile"

# # Worker runtime vars
# # To disable worker at runtime, set WORKER_ENABLE=false before running this script or in docker run env
# WORKER_ENABLE=${WORKER_ENABLE:-true}
# # If you really need a custom worker command location, change WORKER_SCRIPT env at docker run time:
# # -e WORKER_SCRIPT="/app/service/workers/ocr_background_worker.py"
# WORKER_SCRIPT=${WORKER_SCRIPT:-"/app/service/workers/ocr_background_worker.py"}

# echo "== Ensure git-lfs on host =="
# if ! command -v git-lfs >/dev/null 2>&1; then
#   echo "git-lfs not found. Install it (sudo apt install git-lfs) and re-run."
#   exit 1
# fi

# echo "== git-lfs fetch =="
# git lfs install
# git lfs fetch
# git lfs checkout

# echo
# echo "== Model file sizes (sanity) =="
# ls -lh ./software/service/models/official_models/gpu/*/inference.* || true
# echo

# echo "== Building Docker image: $IMAGE_NAME =="
# docker build --no-cache  -t "$DOCKERFILE_PATH" -t "$IMAGE_NAME" "$BUILD_CONTEXT"

# echo "Build succeeded."

# docker rm -f ocr-gpu || true

# echo "== Starting container with supervisor =="
# docker run -d --name ocr-gpu --gpus all \
#   -p 7001:7001 \
#   -e WORKER_ENABLE="$WORKER_ENABLE" \
#   -e WORKER_SCRIPT="$WORKER_SCRIPT" \
#   "$IMAGE_NAME"

# echo "Started container 'ocr-gpu'."
# echo "To tail API logs: docker exec -it ocr-gpu tail -n 200 /var/log/ocr/gunicorn.log"
# echo "To tail worker logs: docker exec -it ocr-gpu tail -n 200 /var/log/ocr/ocr_worker.log"
# echo "To see supervisord status: docker exec -it ocr-gpu supervisorctl status"


#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="pr-bts-ocr-tool-python:local"
BUILD_CONTEXT="."
DOCKERFILE_PATH="./Dockerfile"
CONTAINER_NAME="ocr-gpu"

# Worker runtime vars (adjust before running if needed)
WORKER_ENABLE=${WORKER_ENABLE:-true}
WORKER_SCRIPT=${WORKER_SCRIPT:-"/app/service/workers/ocr_background_worker.py"}

echo "== Ensure git-lfs on host =="
if ! command -v git-lfs >/dev/null 2>&1; then
  echo "git-lfs not found. Install it (sudo apt install git-lfs) and re-run."
  exit 1
fi

echo "== git-lfs fetch =="
git lfs install
git lfs fetch
git lfs checkout || true

echo
echo "== Model file sizes (sanity) =="
ls -lh ./software/service/models/official_models/gpu/*/inference.* || true
echo

echo "== Building Docker image: $IMAGE_NAME =="
docker build -f "$DOCKERFILE_PATH" -t "$IMAGE_NAME" "$BUILD_CONTEXT"

echo "Build succeeded."

# Remove old container if present
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

echo "== Starting container: $CONTAINER_NAME =="
docker run -d --name "$CONTAINER_NAME" --gpus all \
  -p 7001:7001 \
  -e WORKER_ENABLE="$WORKER_ENABLE" \
  -e WORKER_SCRIPT="$WORKER_SCRIPT" \
  "$IMAGE_NAME"

echo "Container started (detached)."

# --- Write worker.conf and start supervisord inside container (detached) ---
echo "== Writing supervisord worker.conf inside container =="
docker exec -i "$CONTAINER_NAME" bash -lc "mkdir -p /var/log/supervisor /var/log/ocr || true; touch /var/log/supervisor/supervisord.log /var/log/ocr/ocr_worker.log /var/log/ocr/ocr_worker.err /var/log/ocr/gunicorn.log || true"

docker exec -i "$CONTAINER_NAME" bash -lc "cat > /etc/supervisor/worker.conf <<'EOF'

[unix_http_server]
file=/tmp/supervisor.sock            
chmod=0700                            

[supervisord]
nodaemon=false
logfile=/var/log/supervisor/supervisord.log
logfile_maxbytes=50MB
logfile_backups=3

[supervisorctl]
serverurl=unix:///tmp/supervisor.sock

[program:ocr_worker]
command=/bin/bash -lc 'if [ \"\${WORKER_ENABLE:-true}\" = \"false\" ] || [ \"\${WORKER_ENABLE:-0}\" = \"0\" ]; then exec /bin/sh -c \"tail -f /dev/null\"; else exec /opt/venv/bin/python /app/service/workers/ocr_background_worker.py; fi'
autostart=true
autorestart=true
startretries=3
stdout_logfile=/var/log/ocr/ocr_worker.log
stderr_logfile=/var/log/ocr/ocr_worker.err
priority=20
stopwaitsecs=10
EOF"

echo "== Starting supervisord (detached) inside container =="
# Start supervisord detached so it doesn't get killed by our shell/session
docker exec -d "$CONTAINER_NAME" /usr/bin/supervisord -c /etc/supervisor/worker.conf || true

# small pause to let supervisord create socket and start worker
sleep 1

echo
echo "=== Status & quick checks ==="
echo "Container:"
docker ps --filter name="$CONTAINER_NAME" --format "table {{.ID}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"

echo
echo "Supervisor status (may say socket missing if supervisord is still coming up):"
docker exec -it "$CONTAINER_NAME" supervisorctl -c /etc/supervisor/worker.conf status || echo "supervisorctl status unavailable yet"

echo
echo "Tail worker log (last 100 lines):"
docker exec -it "$CONTAINER_NAME" tail -n 100 /var/log/ocr/ocr_worker.log || echo "worker log missing/empty"

echo
echo "Tail web log (last 100 lines):"
docker exec -it "$CONTAINER_NAME" tail -n 100 /var/log/ocr/gunicorn.log || echo "gunicorn log missing/empty"

echo
echo "To interactively view supervisor status later:"
echo "  docker exec -it $CONTAINER_NAME supervisorctl -c /etc/supervisor/worker.conf status"
echo "To tail worker log:"
echo "  docker exec -it $CONTAINER_NAME tail -n 200 /var/log/ocr/ocr_worker.log"
echo "To tail web logs:"
echo "  docker exec -it $CONTAINER_NAME tail -n 200 /var/log/ocr/gunicorn.log"

echo
echo "Done."
