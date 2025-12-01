# software/Dockerfile
FROM nvidia/cuda:11.8.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV VENV_PATH=/opt/venv
ENV APP_DIR=/app/service
ENV PATH="${VENV_PATH}/bin:${PATH}"

# Install system deps + supervisor + git-lfs
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.10 python3.10-venv python3.10-distutils python3.10-dev \
    build-essential git curl wget ca-certificates \
    libgl1-mesa-glx libglib2.0-0 libsm6 libxext6 libxrender1 \
    supervisor git-lfs tzdata && \
    git lfs install --system && \
    rm -rf /var/lib/apt/lists/*

# Create venv and upgrade pip
RUN python3.10 -m venv ${VENV_PATH} && \
    ${VENV_PATH}/bin/python -m pip install --upgrade pip setuptools wheel

WORKDIR /app

# Copy code
COPY . /app

# -----------------------------------------
# ✅ FIX 1: Move your actual service folder
# From: /app/software/service
# To:   /app/service
# -----------------------------------------
RUN if [ -d /app/software/service ]; then \
      rm -rf /app/service; \
      mv /app/software/service /app/service; \
    fi

# Best-effort: if .git exists, attempt git-lfs checkout inside the image (non-fatal).
RUN set -eux; \
    if [ -d .git ]; then \
      git lfs install --local || true; \
      git lfs fetch --all || true; \
      git lfs checkout || true; \
    fi

# ---------------------------------------------------------------
# ✅ FIX 2: Install requirements from correct path
# Previously: service/requirements.txt   (WRONG)
# Now:       /app/service/requirements.txt (CORRECT)
# ---------------------------------------------------------------
RUN if [ -f /app/service/requirements.txt ]; then \
      ${VENV_PATH}/bin/pip install --no-cache-dir -r /app/service/requirements.txt ; \
    fi

# Defensive: ensure gunicorn & uvicorn exist
RUN ${VENV_PATH}/bin/pip install --no-cache-dir gunicorn uvicorn || true

# Install Paddle GPU and PaddleX (if required)
RUN ${VENV_PATH}/bin/pip install --no-cache-dir \
      paddlepaddle-gpu==3.2.0 \
      -i https://www.paddlepaddle.org.cn/packages/stable/cu118/ && \
    ${VENV_PATH}/bin/pip install --no-cache-dir "paddlex[ocr]==3.3.6"

# Ensure log directories exist
RUN mkdir -p /var/log/supervisor /var/log/ocr && \
    touch /var/log/supervisor/supervisord.log /var/log/ocr/ocr_worker.log \
          /var/log/ocr/ocr_worker.err /var/log/ocr/gunicorn.log /var/log/ocr/gunicorn.err

WORKDIR ${APP_DIR}
EXPOSE 7001

# Keep gunicorn as the main container process
CMD ["/opt/venv/bin/gunicorn","main:app","--worker-class","uvicorn.workers.UvicornWorker","--workers","2","--bind","0.0.0.0:7001"]
