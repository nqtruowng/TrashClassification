"""Quản trị model: upload, đánh giá nền và chọn model phục vụ nhận diện."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func, select, update
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, insert
from sqlalchemy.orm import Mapped, Session, mapped_column
from starlette.concurrency import run_in_threadpool
from ultralytics import YOLO

from src.backend.auth import Base, SessionLocal, User, get_session, require_admin
from src.backend.settings import settings
from src.training.evaluate import evaluate

# ponytail: một thread riêng toàn process, mỗi lần chỉ một job eval chạy, job sau xếp hàng
# trong executor. Eval ăn GPU và cạnh tranh với inference; chạy song song sẽ chậm hoặc OOM.
# Không dùng BackgroundTasks: job chờ khoá sẽ giữ thread của threadpool FastAPI, đủ nhiều
# job là mọi endpoint (kể cả xác thực) bị treo.
# Cần throughput cao hơn thì tách worker riêng, bảng model_runs làm hàng chờ.
_eval_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="eval")
# Tiến độ job eval đang chạy, chỉ sống trong RAM của process (cùng giới hạn với _eval_executor).
# run_id -> (batch đã xong, tổng batch, thời điểm bắt đầu theo time.monotonic()).
_progress: dict[str, tuple[int, int, float]] = {}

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


CATEGORIES = ("recycle", "organic", "non_recyclable", "other")
# Ngày trong thống kê tính theo giờ Việt Nam, không theo UTC của Postgres.
LOCAL_TZ = "Asia/Ho_Chi_Minh"


class Recognition(Base):
    """Một phiên nhận diện: một ảnh, một lượt phát video hoặc một lần bật camera."""

    __tablename__ = "recognitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)  # image | video | camera
    frames: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    recycle: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    organic: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    non_recyclable: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    other: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # track_id đã đếm của video: mỗi vật thể chỉ tính một lần dù xuất hiện ở nhiều frame.
    seen_tracks: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True, nullable=False)
    last_frame_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def record_recognition(user_id: str, kind: str, session_id: str, detections: list[dict]) -> None:
    """Cộng dồn một frame vào phiên. Gọi cả khi không phát hiện gì để tính thời lượng camera."""
    with SessionLocal() as session:
        session.execute(
            insert(Recognition).values(id=session_id, user_id=user_id, kind=kind, seen_tracks=[]).on_conflict_do_nothing()
        )
        row = session.scalar(select(Recognition).where(Recognition.id == session_id).with_for_update())
        if row.user_id != user_id or row.kind != kind:
            return  # session id của người khác hoặc loại khác: không ghi đè.
        if kind == "video":
            # Video chỉ đếm vật thể tracker đã xác nhận, mỗi track_id một lần.
            fresh = [d for d in detections if d["track_id"] is not None and d["track_id"] not in row.seen_tracks]
        else:
            fresh = detections
        new_tracks = {d["track_id"] for d in fresh if d["track_id"] is not None}
        if new_tracks:
            row.seen_tracks = [*row.seen_tracks, *new_tracks]
        for detection in fresh:
            setattr(row, detection["category"], getattr(row, detection["category"]) + 1)
        row.frames += 1
        row.last_frame_at = func.now()
        session.commit()


def _camera_seconds():
    """Biểu thức SQL tính tổng số giây bật camera."""
    seconds = func.extract("epoch", Recognition.last_frame_at - Recognition.started_at)
    return func.coalesce(func.sum(seconds).filter(Recognition.kind == "camera"), 0)


def _objects():
    """Biểu thức SQL tính tổng số vật thể của một phiên."""
    return Recognition.recycle + Recognition.organic + Recognition.non_recyclable + Recognition.other


def summarize(session: Session, since: datetime | None = None) -> dict:
    """Số ảnh, số video, phút camera và số vật thể theo nhóm (toàn bộ hoặc từ `since`)."""
    query = select(
        func.count().filter(Recognition.kind == "image"),
        func.count().filter(Recognition.kind == "video"),
        _camera_seconds(),
        func.count(func.distinct(Recognition.user_id)),
        *(func.coalesce(func.sum(getattr(Recognition, name)), 0) for name in CATEGORIES),
    )
    if since is not None:
        query = query.where(Recognition.started_at >= since)
    images, videos, camera_seconds, users, *counts = session.execute(query).one()
    return {
        "images": images,
        "videos": videos,
        "camera_minutes": round(float(camera_seconds) / 60, 1),
        "active_users": users,
        "categories": dict(zip(CATEGORIES, counts)),
    }


def user_stats(session: Session, limit: int | None = None) -> list[dict]:
    """Mức sử dụng của từng tài khoản, nhiều vật thể nhất lên đầu."""
    R = Recognition
    objects = func.coalesce(func.sum(_objects()), 0)
    query = (
        select(
            User.email,
            User.role,
            User.created_at,
            func.count(R.id).filter(R.kind == "image"),
            func.count(R.id).filter(R.kind == "video"),
            _camera_seconds(),
            objects,
            func.max(R.last_frame_at),
        )
        .outerjoin(R, R.user_id == User.id)
        .group_by(User.id)
        .order_by(objects.desc(), User.created_at.desc())
        .limit(limit)
    )
    return [
        {
            "email": email,
            "role": role,
            "created_at": created.isoformat(),
            "images": images,
            "videos": videos,
            "camera_minutes": round(float(seconds) / 60, 1),
            "objects": total,
            "last_active": last.isoformat() if last else None,
        }
        for email, role, created, images, videos, seconds, total, last in session.execute(query)
    ]


def weights_path(run: ModelRun) -> Path:
    """Trả đường dẫn file weights của một model đã upload."""
    return settings.model_upload_dir / run.storage_key


def eval_progress(run_id: str) -> dict | None:
    """Phần trăm, thời gian đã chạy và ước lượng thời gian còn lại của job eval."""
    if run_id not in _progress:
        return None
    done, total, started = _progress[run_id]
    elapsed = time.monotonic() - started
    return {
        "done": done,
        "total": total,
        "percent": round(done / total * 100, 1) if total else 0.0,
        "elapsed_s": round(elapsed),
        # Ước lượng theo tốc độ trung bình; trước batch đầu tiên (đang quét dataset) chưa biết.
        "eta_s": round(elapsed / done * (total - done)) if done else None,
    }


def public_run(run: ModelRun) -> dict:
    """Chuyển ModelRun thành dict trả về cho frontend."""
    return {
        "id": run.id,
        "filename": run.filename,
        "size_bytes": run.size_bytes,
        "uploaded_by": run.uploaded_by,
        "status": run.status,
        "metrics": run.metrics,
        "error": run.error,
        "progress": eval_progress(run.id),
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


def free_storage_key(name: str, session: Session) -> str:
    """Giữ tên gốc; trùng file trên đĩa hoặc bản ghi trong DB thì thêm -1, -2, ..."""
    # models/ còn chứa file admin tự để sẵn, nên không bao giờ được ghi đè file đã có.
    stem, suffix = Path(name).stem, Path(name).suffix
    key, i = name, 0
    while (settings.model_upload_dir / key).exists() or session.scalar(
        select(ModelRun.id).where(ModelRun.storage_key == key)
    ):
        i += 1
        key = f"{stem}-{i}{suffix}"
    return key


def active_model(session: Session) -> tuple[Path, str] | None:
    """(đường dẫn weights, tên hiển thị) của model đang được chọn, nếu file còn."""
    # Trả tên gốc để /health hiện "best-new.pt" chứ không phải storage_key (có thể có hậu tố -1, -2).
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
    with SessionLocal() as session:
        run = session.get(ModelRun, run_id)
        if run is None:
            return
        run.status = "running"
        session.commit()
        started = time.monotonic()
        _progress[run_id] = (0, 0, started)
        try:
            metrics = evaluate(
                weights_path(run),
                settings.eval_data_yaml,
                imgsz=settings.eval_imgsz,
                device=settings.device,
                conf=settings.eval_conf,
                project=settings.model_upload_dir / "evaluation",
                name=run.id,
                on_batch=lambda done, total: _progress.__setitem__(run_id, (done, total, started)),
            )
        except FileNotFoundError as exc:
            run.status, run.error = "failed", str(exc)
        except Exception as exc:  # noqa: BLE001 - lỗi nào cũng phải ghi lại, không được im lặng.
            run.status, run.error = "failed", f"{type(exc).__name__}: {exc}"
        else:
            run.status, run.metrics, run.error = "done", metrics, None
        finally:
            _progress.pop(run_id, None)
        run.finished_at = datetime.now(timezone.utc)
        session.commit()


@router.post("/models", status_code=status.HTTP_202_ACCEPTED)
async def upload_model(
    request: Request,
    filename: str | None = None,
    session: Session = Depends(get_session),
    admin: User = Depends(require_admin),
):
    """Nhận file .pt dạng application/octet-stream rồi xếp job đánh giá chạy nền."""
    # File .pt là pickle của torch — nạp nó tức là chạy code trong file. Chỉ admin
    # gọi được endpoint này, nên weights được tin ở mức "admin tin nó".
    name = safe_model_filename(filename)
    settings.model_upload_dir.mkdir(parents=True, exist_ok=True)
    storage_key = free_storage_key(name, session)
    target = settings.model_upload_dir / storage_key

    # Mở "xb" ngoài try: nếu file vừa xuất hiện (upload song song cùng tên) thì lỗi,
    # không ghi đè và cũng không để nhánh except bên dưới xoá mất file của người khác.
    destination = target.open("xb")
    size = 0
    try:
        with destination:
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
    _eval_executor.submit(run_evaluation, run.id)
    return {"run": public_run(run)}


@router.get("/overview")
def overview(request: Request, days: int = Query(30, ge=1, le=365), session: Session = Depends(get_session)):
    """Thống kê tổng quan cho admin: số liệu, biểu đồ 7 ngày và top người dùng."""
    now = datetime.now(timezone.utc)
    local_day = func.date(func.timezone(LOCAL_TZ, Recognition.started_at))
    today = session.scalar(select(func.date(func.timezone(LOCAL_TZ, func.now()))))
    week = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    rows = session.execute(
        select(local_day, Recognition.kind, func.count())
        .where(local_day >= week[0])
        .group_by(local_day, Recognition.kind)
    ).all()
    daily = {day: {"date": day.isoformat(), "image": 0, "video": 0, "camera": 0} for day in week}
    for day, kind, count in rows:
        if day in daily:
            daily[day][kind] = count
    return {
        "days": days,
        "total_users": session.scalar(select(func.count()).select_from(User)),
        "summary": summarize(session, now - timedelta(days=days)),
        "daily": list(daily.values()),
        "top_users": user_stats(session, limit=5),
        "model": getattr(request.app.state, "model_name", None),
    }


@router.get("/recognitions")
def list_recognitions(
    kind: str | None = Query(None, pattern="^(image|video|camera)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """Danh sách phiên nhận diện có phân trang, lọc theo loại."""
    query = select(Recognition, User.email).join(User, User.id == Recognition.user_id)
    if kind:
        query = query.where(Recognition.kind == kind)
    rows = session.execute(query.order_by(Recognition.started_at.desc()).limit(limit).offset(offset)).all()
    return {
        "summary": summarize(session),
        "items": [
            {
                "id": row.id,
                "email": email,
                "kind": row.kind,
                "frames": row.frames,
                "categories": {name: getattr(row, name) for name in CATEGORIES},
                "seconds": round((row.last_frame_at - row.started_at).total_seconds()),
                "started_at": row.started_at.isoformat(),
            }
            for row, email in rows
        ],
    }


# ponytail: trả toàn bộ user một lần, thêm limit/offset khi vượt vài nghìn tài khoản.
@router.get("/users")
def list_users(session: Session = Depends(get_session)):
    """Danh sách mọi tài khoản kèm mức sử dụng."""
    return {"users": user_stats(session)}


@router.get("/models")
def list_models(session: Session = Depends(get_session)):
    """Danh sách model đã upload, mới nhất lên đầu."""
    runs = session.scalars(select(ModelRun).order_by(ModelRun.created_at.desc())).all()
    return {"runs": [public_run(run) for run in runs]}


@router.post("/models/{run_id}/reeval", status_code=status.HTTP_202_ACCEPTED)
def reevaluate_model(run_id: str, session: Session = Depends(get_session)):
    """Xếp lại job đánh giá cho một model đã upload."""
    run = session.get(ModelRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy model.")
    if run.status in ("pending", "running"):
        raise HTTPException(status_code=409, detail="Model này đang được đánh giá.")
    if not weights_path(run).is_file():
        raise HTTPException(status_code=410, detail="File model không còn trên máy chủ.")
    run.status, run.metrics, run.error, run.finished_at = "pending", None, None, None
    session.commit()
    _eval_executor.submit(run_evaluation, run.id)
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
