#!/usr/bin/env bash
set -euo pipefail

ECR_REPO="${ECR_REPO:-975050026569.dkr.ecr.us-west-2.amazonaws.com/pr-ec2-ocr-engine-model}"
AWS_REGION="${AWS_REGION:-us-west-2}"
TAG="${1:-main}"
IMAGE="${ECR_REPO}:${TAG}"

CONTAINER_NAME="ocr-gpu"
HOST_PORT="7001"
CONTAINER_PORT="7001"

WORKER_ENABLE="${WORKER_ENABLE:-true}"
WORKER_SCRIPT="${WORKER_SCRIPT:-/app/service/workers/ocr_background_worker.py}"

echo ""
echo "=== Deploying image: $IMAGE ==="
echo ""

# Login to ECR
echo "[1/6] Logging into ECR..."
aws ecr get-login-password --region "$AWS_REGION" \
 | docker login --username AWS --password-stdin "$(echo "$ECR_REPO" | awk -F/ '{print $1}')"
echo "Login OK"
echo ""

# Pull image
echo "[2/6] Pulling image: $IMAGE"
docker pull "$IMAGE"
echo "Image pulled"
echo ""

# Remove old container
echo "[3/6] Removing old container (if any)"
docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
echo "Old container removed (or none existed)"
echo ""

# Run new container
echo "[4/6] Running new container..."
RUN_CMD=(docker run -d --name "$CONTAINER_NAME" --gpus all \
 -p "${HOST_PORT}:${CONTAINER_PORT}" \
 -e "WORKER_ENABLE=${WORKER_ENABLE}" \
 -e "WORKER_SCRIPT=${WORKER_SCRIPT}" \
 "$IMAGE")
echo "Command: ${RUN_CMD[*]}"
CID=$("${RUN_CMD[@]}")
echo "Started container: $CID"
echo ""

# Wait for container to be running (timeout)
echo "[5/6] Waiting for container to reach 'running' state (30s timeout)..."
max_wait=30
i=0
while [ $i -lt $max_wait ]; do
  state=$(docker inspect --format='{{.State.Status}}' "$CID" 2>/dev/null || echo "unknown")
  if [ "$state" = "running" ]; then
    echo "Container is running."
    break
  fi
  if [ "$state" = "exited" ] || [ "$state" = "dead" ] || [ "$state" = "created" ]; then
    echo "Container state: $state"
    echo "===> Container failed to stay running. Collecting debug output..."
    echo
    echo "----- docker inspect -----"
    docker inspect --format '{{json .State}}' "$CID" || true
    echo
    echo "----- docker logs (last 500 lines) -----"
    docker logs --tail 500 "$CID" || true
    echo
    echo "----- End debug output -----"
    echo "Aborting deploy due to container crash."
    exit 2
  fi
  sleep 1
  i=$((i+1))
done

if [ $i -ge $max_wait ]; then
  echo "Timed out waiting for container to become running. Check logs:"
  docker logs --tail 200 "$CID" || true
  exit 3
fi

# Write supervisor worker.conf inside container (overwrite)
echo "[6/6] Writing worker supervisor config and starting supervisord..."
docker exec "$CONTAINER_NAME" bash -c "mkdir -p /etc/supervisor ; mkdir -p /var/log/ocr ; mkdir -p /var/log/supervisor"
docker exec -i "$CONTAINER_NAME" bash <<'EOF'
cat > /etc/supervisor/worker.conf <<'CONF'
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
command=/bin/bash -lc "if [ \"${WORKER_ENABLE}\" = \"false\" ]; then tail -f /dev/null; else /opt/venv/bin/python /app/service/workers/ocr_background_worker.py; fi"
autostart=true
autorestart=true
startretries=3
stdout_logfile=/var/log/ocr/ocr_worker.log
stderr_logfile=/var/log/ocr/ocr_worker.err
priority=20
stopwaitsecs=10
CONF
EOF

docker exec -d "$CONTAINER_NAME" /usr/bin/supervisord -c /etc/supervisor/worker.conf || true

echo ""
echo "=== Deployment complete ==="
docker ps --filter name="$CONTAINER_NAME" --format "table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""
echo "Gunicorn log (last 40 lines):"
docker exec "$CONTAINER_NAME" bash -lc "tail -n 40 /var/log/ocr/gunicorn.log || true"
echo ""
echo "Worker log (last 40 lines):"
docker exec "$CONTAINER_NAME" bash -lc "tail -n 40 /var/log/ocr/ocr_worker.log || true"
echo ""