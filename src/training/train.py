"""Fine-tune YOLOv8s ưu tiên Precision. Chạy: uv run python -B src/training/train.py."""

import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True

from ultralytics import YOLO
from ultralytics.utils.metrics import Metric

# best.pt và early stopping mặc định theo mAP50-95; đổi sang chủ yếu theo Precision.
# Giữ 10% mAP50-95 để không chọn epoch chỉ đoán rất ít box nhưng P cao giả.
Metric.fitness = lambda self: 0.9 * self.mp + 0.1 * self.map


def train():
    """Đọc dataset, train trên GPU và lưu theo ngày-tháng-năm-tên_model."""
    root = Path(__file__).resolve().parents[2]
    data = root / "processed-data/data.yaml"  # Toàn bộ 59k ảnh; bản 12k cắt recyclable 74k -> 21k box.
    if not data.is_file():
        raise FileNotFoundError(f"Chưa có dataset YOLO: {data}")

    model_dir = root / "model"
    model_dir.mkdir(exist_ok=True)
    weights = model_dir / "yolov8s.pt"
    model = YOLO(str(weights))  # Tự tải pretrained khi chưa có.
    model.train(
        data=str(data),
        epochs=50,      # ~9 phút/epoch trên RTX 3060 Ti với 59k ảnh.
        patience=15,
        imgsz=640,
        batch=16,       # Vừa 8 GB VRAM; nbs=64 nên batch hiệu dụng 64.
        workers=4,
        device=0,
        # LR thấp giữ đặc trưng pretrained: AdamW 1e-4 cho P/mAP tốt nhất lịch sử (run 10-11),
        # còn lr0=0.01 (AdamW, MuSGD) đều làm metric tụt hoặc sụp.
        optimizer="AdamW",
        lr0=0.0001,
        lrf=0.01,
        warmup_bias_lr=0.0,  # Mặc định 0.1 = gấp 1000 lần lr0 cho bias khi warmup.
        weight_decay=0.0005,
        momentum=0.937,
        cls=1.0,        # Như run 10-11; nhấn phân lớp vì recyclable hay bị đoán thành non_recyclable.
        # Augmentation mặc định (HSV, translate, scale, lật ngang, mosaic); không mixup.
        close_mosaic=10,
        seed=42,
        project=str(model_dir),
        save_period=5,
        name=f"{date.today():%d-%m-%Y}-{weights.stem}",  # Ví dụ: 15-10-2026-yolov8s.
    )


if __name__ == "__main__":
    train()
