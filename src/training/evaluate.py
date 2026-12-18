"""Đánh giá model YOLO trên tập test. Dùng bởi CLI và bởi background job của admin."""

from collections.abc import Callable
from pathlib import Path

from ultralytics import YOLO


ROOT = Path(__file__).resolve().parents[2]
# Sửa đường dẫn model tại đây khi chạy bằng CLI (tính từ thư mục dự án).
MODEL_PATH = "model/12-12-2026-yolov8s-2/weights/best.pt"
TEST_DATA = ROOT / "processed-data" / "data.yaml"


def evaluate(
    weights: Path,
    data_yaml: Path,
    *,
    imgsz: int = 640,
    device: str = "cpu",
    conf: float = 0.5,
    project: Path | None = None,
    name: str | None = None,
    on_batch: Callable[[int, int], None] | None = None,
) -> dict:
    """Chạy validation và trả về metric. Raise FileNotFoundError nếu thiếu file."""
    weights = Path(weights)
    data_yaml = Path(data_yaml)
    for path, description in ((weights, "model weights"), (data_yaml, "dataset YAML")):
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy {description}: {path}")

    model = YOLO(str(weights))
    if on_batch:
        # (số batch đã xong, tổng số batch) sau mỗi batch validation.
        model.add_callback("on_val_batch_end", lambda validator: on_batch(validator.batch_i + 1, len(validator.dataloader)))
    metrics = model.val(
        data=str(data_yaml),
        split="test",
        imgsz=imgsz,
        device=device,
        conf=conf,
        plots=True,
        project=str(project or ROOT / "model" / "evaluation"),
        name=name or weights.stem,
    )
    return {
        "precision": round(float(metrics.box.mp), 4),
        "recall": round(float(metrics.box.mr), 4),
        "map50": round(float(metrics.box.map50), 4),
        "map50_95": round(float(metrics.box.map), 4),
        "imgsz": imgsz,
        "save_dir": str(metrics.save_dir),
    }


def main():
    result = evaluate((ROOT / MODEL_PATH).resolve(), TEST_DATA, device=0)
    print(f"Precision:    {result['precision']:.4f}")
    print(f"Recall:       {result['recall']:.4f}")
    print(f"mAP@0.5:      {result['map50']:.4f}")
    print(f"mAP@0.5:0.95: {result['map50_95']:.4f}")
    print(f"Kết quả và biểu đồ: {result['save_dir']}")


if __name__ == "__main__":
    main()
