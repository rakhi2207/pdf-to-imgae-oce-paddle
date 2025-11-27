 1  git status
    2  git branch -a
    3  git checkout feature/baseOcrGPU
    4  ls -l | grep -i docker
    5  cd software/
    6  ls -l | grep -i docker
    7  cd ..
    8  sudo docker build -f software/Dockerfile -t pr-bts-ocr-tool-python:local .
    9  sudo docker run -d --restart unless-stopped --gpus all   -p 7001:7001   --name ocr-gpu pr-bts-ocr-tool-python:local
   10  sudo docker run -d --restart unless-stopped --gpus all   -p 7001:7001   --name ocr-gpu pr-bts-ocr-tool-python:local
   11  sudo docker ps --filter name=ocr-gpu --format "table {{.ID}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
   12  # run nvidia-smi inside the running container
   13  sudo docker exec -it ocr-gpu nvidia-smi
   14  sudo docker logs -f ocr-gpu
   15  # open a shell in the running container (optional; we run pip directly without interactive shell)
   16  sudo docker exec -it ocr-gpu /bin/bash -lc "/opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr]==3.3.6' || /opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr-core]==3.3.6'"
   17  sudo docker rm -f ocr-gpu || true
   18  sudo docker run -d --gpus all --name ocr-gpu-temp pr-bts-ocr-tool-python:local sleep infinity
   19  sudo docker exec -it ocr-gpu-temp /bin/bash -lc "/opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr]==3.3.6' || /opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr-core]==3.3.6'"
   20  sudo docker rm -f ocr-gpu-temp || true
   21  sudo docker run -d --gpus all --user root --name ocr-gpu-temp pr-bts-ocr-tool-python:local sleep infinity
   22  sudo docker exec -it ocr-gpu-temp /bin/bash -lc "/opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr]==3.3.6' || /opt/venv/bin/pip install --no-cache-dir 'paddlex[ocr-core]==3.3.6'"
   23  sudo docker exec -it ocr-gpu-temp /bin/bash -lc "ls -ld /opt/venv/lib/python3.10/site-packages | sed -n '1p'; /opt/venv/bin/python -c 'import paddlex; print(\"paddlex\", getattr(paddlex,\"__version__\",None)); import paddle; print(\"paddle\", getattr(paddle,\"__version__\",None))'"
   24  sudo docker commit ocr-gpu-temp pr-bts-ocr-tool-python:patched
   25  sudo docker rm -f ocr-gpu-temp
   26  sudo docker rm -f ocr-gpu || true
   27  sudo docker run -d --restart unless-stopped --gpus all -p 7001:7001 --name ocr-gpu pr-bts-ocr-tool-python:patched
   28  sudo docker logs -f ocr-gpu
   29  sudo docker inspect --format '{{.Name}} {{.State.Status}} RestartCount={{.RestartCount}} ExitCode={{.State.ExitCode}} StartedAt={{.State.StartedAt}}' ocr-gpu
   30  sudo docker exec -u root -it ocr-gpu bash
   31  history 























   root@b6db3854eeb0:/app# history
    1  ps aux | egrep 'gunicorn|uvicorn|python' || true
    2  ls -la /app
    3  ls -la /app | sed -n '1,120p'
    4  ls -la /opt/venv/bin/gunicorn /opt/venv/bin/uvicorn || true
    5  /opt/venv/bin/gunicorn --version || true
    6  /opt/venv/bin/python -V
    7  # change to app dir
    8  cd /app
    9  # run gunicorn in foreground with logs to console
   10  /opt/venv/bin/gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 1 --bind 0.0.0.0:7001
   11  ls -lh /app/models/official_models/gpu/PP-OCRv5_server_det
   12  ls -lh /app/models/official_models/gpu/PP-OCRv5_server_rec
   13  file /app/models/official_models/gpu/PP-OCRv5_server_det/* | sed -n '1,120p'
   14  head -n 5 /app/models/official_models/gpu/PP-OCRv5_server_det/* 2>/dev/null | sed -n '1,60p'
   15  # binary magic check for one suspect file (replace filename if needed)
   16  hexdump -C -n 16 /app/models/official_models/gpu/PP-OCRv5_server_det/*.pdmodel 2>/dev/null | sed -n '1,20p'
   17  stat -c '%U %G %a %s %n' /app/models/official_models/gpu/PP-OCRv5_server_det/* | sed -n '1,120p'
   18  /opt/venv/bin/python - <<'PY'
   19  import paddle, os
   20  path = '/app/models/official_models/gpu/PP-OCRv5_server_rec'
   21  for f in os.listdir(path):
   22      print(f)
   23  try:
   24      import paddlex
   25      print('paddlex', paddlex.__version__)
   26  except Exception as e:
   27      print('paddlex import failed', e)
   28  PY
   29  ls -lh /app/models/official_models/gpu/PP-OCRv5_server_det
   30  ls -lh /app/models/official_models/gpu/PP-OCRv5_server_rec
   31  file /app/models/official_models/gpu/PP-OCRv5_server_det/*.pdmodel || true
   32  hexdump -C -n 32 /app/models/official_models/gpu/PP-OCRv5_server_det/*.pdmodel 2>/dev/null || true
   33  /opt/venv/bin/gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 1 --bind 0.0.0.0:7001
   34  # create a short python script to fetch the two official models
   35  cat > /tmp/fetch_ppocr_models.py <<'PY'
   36  from paddlex.inference.pipelines import create_pipeline
   37  # create_pipeline will download the official model into ~/.paddlex/official_models if not present.
   38  print("Downloading PP-OCRv5_server_det ...")
   39  create_pipeline(config=None, pipeline_name='PP-OCRv5_server_det')
   40  print("Downloading PP-OCRv5_server_rec ...")
   41  create_pipeline(config=None, pipeline_name='PP-OCRv5_server_rec')
   42  print("Done.")
   43  PY
   44  /opt/venv/bin/python /tmp/fetch_ppocr_models.py
   45  # create a short python script to fetch the two official models
   46  cat > /tmp/fetch_ppocr_models.py <<'PY'
   47  from paddlex.inference.pipelines import create_pipeline
   48  # create_pipeline will download the official model into ~/.paddlex/official_models if not present.
   49  print("Downloading PP-OCRv5_server_det ...")
   50  # create_pipeline(config=None, pipeline_name='PP-OCRv5_server_det')
   51  print("Downloading PP-OCRv5_server_rec ...")
   52  create_pipeline(config=None, pipeline_name='PP-OCRv5_server_rec')
   53  print("Done.")
   54  PY
   55  /opt/venv/bin/python /tmp/fetch_ppocr_models.py
   56  pip list 
   57  ls
   58  sudo nano main.py 
   59  nano main.py 
   60  cat main.
   61  vim 
   62  apt-get install nano
   63  apt-get install vim
   64  python -v
   65  python --version 
   66  /opt/venv/bin/gunicorn main:app --worker-class uvicorn.workers.UvicornWorker --workers 1 --bind 0.0.0.0:7001
   67  head -n 10 /app/models/official_models/gpu/PP-OCRv5_server_rec/inference.pdiparams || true
   68  xxd -l 64 -g 1 /app/models/official_models/gpu/PP-OCRv5_server_rec/inference.pdiparams || true
   69  python - <<'PY'
   70  p="/app/models/official_models/gpu/PP-OCRv5_server_rec/inference.pdiparams"
   71  with open(p,'rb') as f:
   72      b=f.read(256)
   73      try:
   74          print("ASCIITEXT:", b.decode('utf-8', errors='strict')[:200])
   75      except Exception:
   76          print("Non-UTF8 binary. Hex:", b[:64].hex())
   77  PY
   78  ls -l /app/models/official_models/gpu/PP-OCRv5_server_rec/*
   79  which git-lfs || echo "git-lfs missing"
   80  cd /app && git lfs ls-files || echo "git lfs ls-files failed (maybe LFS not installed or not a git repo)"
   81  which git && git --version || echo "git-missing"
   82  apt-get update && apt-get install -y git-lfs
   83  cd /app && git rev-parse --is-inside-work-tree
   84  cd ..
   85  cd /app && git rev-parse --is-inside-work-tree
   86  cd ap
   87  exit
   88  hostory
   89  history





   sudo apt-get remove -y containerd containerd.io && sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable --now docker && sudo systemctl status docker --no-pager --full
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/ubuntu20.04/libnvidia-container.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo systemctl restart docker && sudo systemctl status docker --no-pager --full
