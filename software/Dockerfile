# FROM docker-proxy.repo.clarivate.io/python:3.12-slim

# ENV APP_ENV=production

# RUN apt update && apt upgrade -y
# RUN apt install -y \
#     build-essential \
#     poppler-utils libgl1 libglib2.0-0 \
#     curl

# WORKDIR /app

# COPY service /app

# RUN pip install -r requirements.txt

# EXPOSE 7001

# # CMD gunicorn main:app \
# #     --worker-class uvicorn.workers.UvicornWorker \
# #     --workers $(getconf _NPROCESSORS_ONLN) \
# #     --bind 0.0.0.0:7001
# CMD gunicorn main:app \
#     --worker-class uvicorn.workers.UvicornWorker \
#     --workers 2 \
#     --bind 0.0.0.0:7001

FROM docker-proxy.repo.clarivate.io/python:3.12-slim

ENV APP_ENV=production

# -----------------------------
# Install system dependencies
# -----------------------------
RUN apt update && apt upgrade -y
RUN apt install -y \
    build-essential \
    poppler-utils libgl1 libglib2.0-0 \
    curl git

# -----------------------------
# Work Directory
# -----------------------------
WORKDIR /app

# -----------------------------
# Copy your service code
# (make sure PaddleOCR local git repo is inside /service)
# -----------------------------
COPY service /app

# -----------------------------
# Install Python dependencies
# -----------------------------
RUN pip install --no-cache-dir -r requirements.txt

# -----------------------------
# INSTALL PADDLEPADDLE GPU (IMPORTANT)
# DO NOT install CPU wheel / DO NOT use PyPI
# -----------------------------
RUN pip install --no-cache-dir \
    paddlepaddle-gpu==3.2.0 \
    -i https://www.paddlepaddle.org.cn/packages/stable/cu118/

# -----------------------------
# Expose service port
# -----------------------------
EXPOSE 7001

CMD gunicorn main:app \
    --worker-class uvicorn.workers.UvicornWorker \
    --workers 2 \
    --bind 0.0.0.0:7001
