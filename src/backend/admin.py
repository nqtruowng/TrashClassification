"""Quản trị model: upload, đánh giá nền và chọn model phục vụ nhận diện."""

import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import Boolean, DateTime, Integer, String, Text, func, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column
from starlette.concurrency import run_in_threadpool
from ultralytics import YOLO

from src.backend.auth import Base, SessionLocal, User, get_session, require_admin
from src.backend.settings import settings
from src.training.evaluate import evaluate

# ponytail: một lock toàn process, mỗi lần chỉ một job eval chạy. Eval ăn CPU và
# cạnh tranh với inference; chạy song song nhiều job sẽ làm cả hai chậm hoặc OOM.
# Cần throughput cao hơn thì tách worker riêng, bảng model_runs làm hàng chờ.
_eval_lock = threading.Lock()

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class ModelRun(Base):
    """Một lần upload model kèm kết quả đánh giá."""

    __tablename__ = "model_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by: Mapped[str] = mapped_column(String(254), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def weights_path(run: ModelRun) -> Path:
    return settings.model_upload_dir / run.storage_key


def public_run(run: ModelRun) -> dict:
    return {
        "id": run.id,
        "filename": run.filename,
        "size_bytes": run.size_bytes,
        "uploaded_by": run.uploaded_by,
        "status": run.status,
        "metrics": run.metrics,
        "error": run.error,
        "is_active": run.is_active,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }


def safe_model_filename(raw: str | None) -> str:
    """Chỉ nhận .pt và bỏ mọi thành phần đường dẫn do client gửi."""
    name = Path(raw or "").name.strip()
    if not name or not name.casefold().endswith(".pt"):
        raise HTTPException(status_code=400, detail="Model phải là file .pt của YOLO.")
    return name


def active_model(session: Session) -> tuple[Path, str] | None:
    """(đường dẫn weights, tên hiển thị) của model đang được chọn, nếu file còn.

    Trả cả tên gốc để /health hiện "best-new.pt" chứ không phải storage_key dạng uuid.
    """
    run = session.scalar(select(ModelRun).where(ModelRun.is_active.is_(True)))
    if run is None:
        return None
    path = weights_path(run)
    return (path, run.filename) if path.is_file() else None


def reset_interrupted_runs() -> None:
    """Job nền mất khi process restart — đánh dấu các run treo là thất bại."""
    with SessionLocal() as session:
        session.execute(
            update(ModelRun)
            .where(ModelRun.status.in_(("pending", "running")))
            .values(status="failed", error="Job bị ngắt do backend khởi động lại.", finished_at=func.now())
        )
        session.commit()


def run_evaluation(run_id: str) -> None:
    """Chạy nền: đánh giá model vừa upload rồi ghi metric vào DB."""
    with _eval_lock, SessionLocal() as session:
        run = session.get(ModelRun, run_id)
        if run is None:
            return
        run.status = "running"
        session.commit()
        try:
            metrics = evaluate(
                weights_path(run),
                settings.eval_data_yaml,
                imgsz=settings.eval_imgsz,
                device=settings.eval_device,
                project=settings.model_upload_dir / "evaluation",
                name=run.id,
            )
        except FileNotFoundError as exc:
            run.status, run.error = "failed", str(exc)
        except Exception as exc:  # noqa: BLE001 - lỗi nào cũng phải ghi lại, không được im lặng.
            run.status, run.error = "failed", f"{type(exc).__name__}: {exc}"
        else:
            run.status, run.metrics, run.error = "done", metrics, None
        run.finished_at = datetime.now(timezone.utc)
        session.commit()


@router.post("/models", status_code=status.HTTP_202_ACCEPTED)
async def upload_model(
    request: Request,
    background: BackgroundTasks,
    filename: str | None = None,
    session: Session = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Nhận file .pt dạng application/octet-stream rồi xếp job đánh giá chạy nền.

    File .pt là pickle của torch — nạp nó tức là chạy code trong file. Chỉ admin
    gọi được endpoint này, nên weights được tin ở mức "admin tin nó".
    """
    name = safe_model_filename(filename)
    settings.model_upload_dir.mkdir(parents=True, exist_ok=True)
    storage_key = f"{uuid4().hex}.pt"
    target = settings.model_upload_dir / storage_key

    size = 0
    try:
        with target.open("wb") as destination:
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_model_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Model phải nhỏ hơn {settings.max_model_bytes // (1024 * 1024)} MB.",
                    )
                destination.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Chưa nhận được dữ liệu model.")
    except BaseException:
        # Gồm cả client ngắt kết nối giữa lúc upload: không để file dở trên đĩa.
        target.unlink(missing_ok=True)
        raise

    run = ModelRun(
        filename=name,
        storage_key=storage_key,
        size_bytes=size,
        uploaded_by=admin.email,
        status="pending",
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    background.add_task(run_evaluation, run.id)
    return {"run": public_run(run)}


@router.get("/models")
def list_models(session: Session = Depends(get_session)):
    runs = session.scalars(select(ModelRun).order_by(ModelRun.created_at.desc())).all()
    return {"runs": [public_run(run) for run in runs], "default_model": settings.model_path.name}


@router.post("/models/{run_id}/reeval", status_code=status.HTTP_202_ACCEPTED)
def reevaluate_model(run_id: str, background: BackgroundTasks, session: Session = Depends(get_session)):
    run = session.get(ModelRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy model.")
    if run.status in ("pending", "running"):
        raise HTTPException(status_code=409, detail="Model này đang được đánh giá.")
    if not weights_path(run).is_file():
        raise HTTPException(status_code=410, detail="File model không còn trên máy chủ.")
    run.status, run.metrics, run.error, run.finished_at = "pending", None, None, None
    session.commit()
    background.add_task(run_evaluation, run.id)
    return {"run": public_run(run)}


@router.post("/models/{run_id}/activate")
async def activate_model(run_id: str, request: Request, session: Session = Depends(get_session)):
    """Nạp model này cho các request nhận diện tiếp theo."""
    run = session.get(ModelRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy model.")
    path = weights_path(run)
    if not path.is_file():
        raise HTTPException(status_code=410, detail="File model không còn trên máy chủ.")

    # Nạp trước khi ghi DB: file lỗi thì không đổi gì cả.
    try:
        model = await run_in_threadpool(YOLO, str(path))
    except Exception as exc:  # noqa: BLE001 - weights lỗi là lỗi của người dùng, trả 400.
        raise HTTPException(status_code=400, detail=f"Không nạp được model: {type(exc).__name__}: {exc}") from None

    session.execute(update(ModelRun).where(ModelRun.is_active.is_(True)).values(is_active=False))
    run.is_active = True
    session.commit()
    # ponytail: chỉ đổi model của process đang xử lý request. Nhiều uvicorn worker
    # hoặc nhiều replica sẽ lệch tới lần restart kế (lúc boot đọc is_active từ DB).
    request.app.state.model = model
    request.app.state.model_name = run.filename
    return {"run": public_run(run)}
