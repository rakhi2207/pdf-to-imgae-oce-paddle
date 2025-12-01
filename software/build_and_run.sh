#!/usr/bin/env bash
set -euo pipefail

# Usage:
#  Local build & run (default):
#    ./scripts/build_and_run.sh
#  CI-run (pull image from ECR after push):
#    IMAGE_TAG=account.dkr.ecr.region.amazonaws.com/repo:tag PULL_IMAGE=true ./scripts/build_and_run.sh

IMAGE_NAME="${IMAGE_NAME:-pr-bts-ocr-tool-python:local}"
DOCKERFILE_PATH="${DOCKERFILE_PATH:-./Dockerfile}"
BUILD_CONTEXT="${BUILD_CONTEXT:-.}"
CONTAINER_NAME="${CONTAINER_NAME:-ocr-gpu}"

WORKER_ENABLE=${WORKER_ENABLE:-true}
WORKER_SCRIPT=${WORKER_SCRIPT:-"/app/service/workers/ocr_background_worker.py"}

# If PULL_IMAGE=true, require IMAGE_TAG env var
PULL_IMAGE=${PULL_IMAGE:-false}
IMAGE_TAG=${IMAGE_TAG:-}

echo "== Script env =="
echo "PULL_IMAGE=$PULL_IMAGE"
echo "IMAGE_TAG=$IMAGE_TAG"
echo "CONTAINER_NAME=$CONTAINER_NAME"
echo

echo "== Ensure git-lfs on host (best-effort) =="
if ! command -v git-lfs >/dev/null 2>&1; then
  echo "git-lfs not found. Please install git-lfs on host/runner (sudo apt install git-lfs)."
  # not exiting — LFS is optional if CI already checked out LFS objects.
else
  git lfs install || true
  git lfs fetch || true
  git lfs checkout || true
fi

if [ "$PULL_IMAGE" = "true" ]; then
  if [ -z "$IMAGE_TAG" ]; then
    echo "ERROR: PULL_IMAGE=true but IMAGE_TAG is empty."
    exit 2
  fi
  echo "== Pulling image from registry: $IMAGE_TAG =="
  docker pull "$IMAGE_TAG"
  IMAGE_NAME="$IMAGE_TAG"
else
  echo "== Building Docker image: $IMAGE_NAME =="
  docker build -f "$DOCKERFILE_PATH" -t "$IMAGE_NAME" "$BUILD_CONTEXT"
fi

echo "== Removing old container (if present) =="
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true

echo "== Starting container: $CONTAINER_NAME =="
docker run -d --name "$CONTAINER_NAME" --gpus all \
  -p 7001:7001 \
  -e WORKER_ENABLE="$WORKER_ENABLE" \
  -e WORKER_SCRIPT="$WORKER_SCRIPT" \
  "$IMAGE_NAME"

echo "Container started (detached)."

# Ensure logs directories exist inside container and prepare supervisord conf
docker exec -i "$CONTAINER_NAME" bash -lc "mkdir -p /var/log/supervisor /var/log/ocr || true; touch /var/log/supervisor/supervisord.log /var/log/ocr/ocr_worker.log /var/log/ocr/ocr_worker.err /var/log/ocr/gunicorn.log || true"

# Write the worker.conf inside container (only supervises worker).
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
docker exec -d "$CONTAINER_NAME" /usr/bin/supervisord -c /etc/supervisor/worker.conf || true

sleep 1

echo
echo "=== Status & quick checks ==="
docker ps --filter name="$CONTAINER_NAME" --format "table {{.ID}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
echo
docker exec -it "$CONTAINER_NAME" supervisorctl -c /etc/supervisor/worker.conf status || echo "supervisorctl status unavailable yet"
echo
docker exec -it "$CONTAINER_NAME" tail -n 100 /var/log/ocr/ocr_worker.log || echo "worker log missing/empty"
echo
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
