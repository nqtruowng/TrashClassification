FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    YOLO_CONFIG_DIR=/tmp

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
      libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
# Cache wheel của uv giữa các lần build: đổi uv.lock chỉ tải package mới,
# không tải lại torch + thư viện CUDA (vài GB) như trước.
RUN --mount=type=cache,target=/root/.cache/uv UV_LINK_MODE=copy \
    uv sync --locked --no-dev --no-install-project

RUN mkdir -p /tmp/Ultralytics
COPY configs/eval-test.yaml ./configs/eval-test.yaml
COPY src/backend/ ./src/backend/
COPY src/training/evaluate.py ./src/training/evaluate.py

EXPOSE 8000
CMD ["uvicorn", "src.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
