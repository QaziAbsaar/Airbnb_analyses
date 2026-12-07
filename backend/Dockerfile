# Build from the repository root:  docker compose build
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY vision /srv/vision
COPY backend /srv/backend
# ponytail: CPU wheels by default; for a GPU worker use an nvidia/cuda base image and the CUDA torch wheel.
RUN pip install --no-cache-dir -e "/srv/vision[ml]" && pip install --no-cache-dir -e /srv/backend
WORKDIR /srv/backend
EXPOSE 8000
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
