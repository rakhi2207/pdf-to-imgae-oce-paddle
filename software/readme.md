# GPU PaddleOCR Engine – Deployment Guide

This repository contains a GPU-accelerated PaddleOCR microservice built using:

- **NVIDIA CUDA 11.8 Runtime** (Ubuntu 22.04)
- **Python 3.10 + Virtualenv**
- **PaddleOCR + PaddleX**
- **FastAPI + Gunicorn + UvicornWorker**
- **Supervisord** (to run API + OCR worker inside a single container)
- **Docker + NVIDIA Container Toolkit**

The service includes:

- REST API server (Gunicorn)
- Background OCR worker (running via Supervisor)
- All model files bundled inside the image
- Fully automated build using `build_and_run.sh`

---

## 🚀 1. Prerequisites (Fresh Server Setup)

This project requires:

- EC2 GPU instance (g4dn, g5, p3, p4)
- Ubuntu 22.04 recommended
- NVIDIA GPU Driver
- Docker Engine
- NVIDIA Container Toolkit

Run the following commands on a fresh GPU EC2 server:

### 1.1 Install NVIDIA Driver

```bash
sudo apt-get update
sudo apt-get install -y nvidia-driver-535
sudo reboot
```

Verify:

```bash
nvidia-smi
```

You should see your GPU (T4, A10, V100, etc.)

### 1.2 Install Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
newgrp docker
```

### 1.3 Install NVIDIA Container Toolkit

Required for `--gpus all` support.

```bash
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

Test GPU inside Docker:

```bash
docker run --rm --gpus all nvidia/cuda:11.8.0-runtime-ubuntu22.04 nvidia-smi
```

If it prints GPU info → ✔ NVIDIA runtime OK.

---

## 📦 2. Clone Repository

```bash
git clone <REPO_URL>
cd pr-ec2-ocr-engine-model/software
```

Ensure LFS models download:

```bash
git lfs install
git lfs fetch
git lfs checkout
```

---

## 🛠 3. Build + Run the Complete Service

Simply execute:

```bash
./build_and_run.sh
```

This will:

- Build Docker image
- Remove any old container named `ocr-gpu`
- Start the container with GPU enabled
- Launch Supervisor, which starts:
    - Gunicorn API server
    - OCR background worker

Container starts at:

```
http://<EC2_PUBLIC_IP>:7001
```

---

## ⚙️ 4. Environment Variables

You can control worker behavior during container startup.

### Enable / Disable Worker

```bash
-e WORKER_ENABLE=true     # default
-e WORKER_ENABLE=false    # skip running worker
```

### Change Worker Script

```bash
-e WORKER_SCRIPT="/app/service/workers/ocr_background_worker.py"
```

---

## 📂 5. Supervisord Process Management

Both processes run inside the container under Supervisor:

- `program:web` → Gunicorn API
- `program:ocr_worker` → Background OCR task

Check process status:

```bash
docker exec -it ocr-gpu supervisorctl status
```

Restart individual components:

```bash
docker exec -it ocr-gpu supervisorctl restart web
docker exec -it ocr-gpu supervisorctl restart ocr_worker
```

---

## 📜 6. Logs

### API Logs

```bash
docker exec -it ocr-gpu tail -n 200 /var/log/ocr/gunicorn.log
```

### Worker Logs

```bash
docker exec -it ocr-gpu tail -n 200 /var/log/ocr/ocr_worker.log
```

### Supervisor Logs

```bash
docker exec -it ocr-gpu tail -n 200 /var/log/supervisor/supervisord.log
```

---

## 🔄 7. Clean Build / Remove Old Images

To remove old dangling images:

```bash
docker image prune -f
```

Or remove everything not used:

```bash
docker system prune -a -f
```

---

## 🧪 8. Validate GPU Inside Container

```bash
docker exec -it ocr-gpu nvidia-smi
```

If GPU details appear → GPU is working correctly in the container.

---

## 📁 9. Expected Project Structure

```
/software
     /service
             main.py                # FastAPI entry
             workers/
                     ocr_background_worker.py
             models/
                     official_models/gpu/...
             requirements.txt
Dockerfile
build_and_run.sh
```

---

## 🎯 10. Summary

Once Docker + NVIDIA toolkit are installed, everything else is **AUTOMATIC**:

- PaddleOCR models included inside image
- GPU runtime detected automatically
- Supervisor ensures both API + worker run reliably
- Clean logs and restart handling
- One command deployment

```bash
./build_and_run.sh
```