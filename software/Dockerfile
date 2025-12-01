
# FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04

# ENV DEBIAN_FRONTEND=noninteractive
# ENV VENV_PATH=/opt/venv

# # Install system deps
# RUN apt-get update && apt-get install -y --no-install-recommends \
#     python3.10 python3.10-venv python3.10-distutils python3.10-dev \
#     build-essential git curl wget ca-certificates \
#     libgl1-mesa-glx libglib2.0-0 libsm6 libxext6 libxrender1 && \
#     rm -rf /var/lib/apt/lists/*


# # Create venv
# RUN python3.10 -m venv ${VENV_PATH} && \
#     ${VENV_PATH}/bin/python -m pip install --upgrade pip setuptools wheel

# # Copy project first
# WORKDIR /app
# COPY . /app

# # Install service requirements from inside container
# RUN if [ -f service/requirements.txt ]; then \
#       ${VENV_PATH}/bin/pip install --no-cache-dir -r service/requirements.txt ; \
#     fi

# # Install Paddle + PaddleX
# RUN ${VENV_PATH}/bin/pip install --no-cache-dir \
#       paddlepaddle-gpu==3.2.0 \
#       -i https://www.paddlepaddle.org.cn/packages/stable/cu118/ && \
#     ${VENV_PATH}/bin/pip install --no-cache-dir paddlex[ocr]==3.3.6

# # Set working directory so imports like "from config..." work
# WORKDIR /app/service

# # ENTRYPOINT
# EXPOSE 7001
# CMD ["/opt/venv/bin/gunicorn","main:app","--worker-class","uvicorn.workers.UvicornWorker","--workers","2","--bind","0.0.0.0:7001"]


FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV VENV_PATH=/opt/venv
ENV APP_DIR=/app/service
ENV WORKER_SCRIPT=/app/service/workers/ocr_background_worker.py
ENV GUNICORN_CMD="/opt/venv/bin/gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 2 --bind 0.0.0.0:7001"

# Install system deps + supervisor
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.10 python3.10-venv python3.10-distutils python3.10-dev \
    build-essential git curl wget ca-certificates \
    libgl1-mesa-glx libglib2.0-0 libsm6 libxext6 libxrender1 \
    supervisor && \
    rm -rf /var/lib/apt/lists/*

# Create venv
RUN python3.10 -m venv ${VENV_PATH} && \
    ${VENV_PATH}/bin/python -m pip install --upgrade pip setuptools wheel

# Copy project
WORKDIR /app
COPY . /app

# Install service requirements
RUN if [ -f service/requirements.txt ]; then \
      ${VENV_PATH}/bin/pip install --no-cache-dir -r service/requirements.txt ; \
    fi

# Install Paddle + PaddleX
RUN ${VENV_PATH}/bin/pip install --no-cache-dir \
      paddlepaddle-gpu==3.2.0 \
      -i https://www.paddlepaddle.org.cn/packages/stable/cu118/ && \
    ${VENV_PATH}/bin/pip install --no-cache-dir paddlex[ocr]==3.3.6

# Ensure log directories exist
RUN mkdir -p /var/log/supervisor /var/log/ocr && \
    touch /var/log/supervisor/supervisord.log /var/log/ocr/ocr_worker.log /var/log/ocr/ocr_worker.err /var/log/ocr/gunicorn.log /var/log/ocr/gunicorn.err

WORKDIR ${APP_DIR}

# Create a stable supervisord config for the worker (only supervises worker).
# RUN mkdir -p /etc/supervisor && \
#     cat > /etc/supervisor/worker.conf <<'EOF'
# [supervisord]
# nodaemon=false
# logfile=/var/log/supervisor/supervisord.log
# logfile_maxbytes=50MB
# logfile_backups=3

# [supervisorctl]
# # place socket in /tmp to avoid permission issues
# serverurl=unix:///tmp/supervisor.sock

# [program:ocr_worker]
# command=/bin/bash -lc 'if [ "${WORKER_ENABLE:-true}" = "false" ] || [ "${WORKER_ENABLE:-0}" = "0" ]; then exec /bin/sh -c "tail -f /dev/null"; else exec /opt/venv/bin/python /app/service/workers/ocr_background_worker.py; fi'
# autostart=true
# autorestart=true
# startretries=3
# stdout_logfile=/var/log/ocr/ocr_worker.log
# stderr_logfile=/var/log/ocr/ocr_worker.err
# priority=20
# stopwaitsecs=10
# EOF

# Start supervisord for the worker in background and exec gunicorn as PID 1
# ENTRYPOINT ["/bin/bash", "-lc", "supervisord -c /etc/supervisor/worker.conf || true & exec /opt/venv/bin/gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 1 --bind 0.0.0.0:7001"]
CMD ["/opt/venv/bin/gunicorn","main:app","--worker-class","uvicorn.workers.UvicornWorker","--workers","2","--bind","0.0.0.0:7001"]
EXPOSE 7001