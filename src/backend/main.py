"""FastAPI backend for the trash classification frontend."""

from collections import OrderedDict
from contextlib import asynccontextmanager
from io import BytesIO
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
import torch
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool
from ultralytics import YOLO
from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.utils import YAML, IterableSimpleNamespace
from ultralytics.utils.checks import check_yaml
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.backend.admin import active_model, record_recognition, reset_interrupted_runs, router as admin_router
from src.backend.auth import (
    AUTH_COOKIE_NAME,
    Base,
    Credentials,
    SessionLocal,
    User,
    authenticate_user,
    create_access_token,
    engine,
    get_current_user,
    get_session,
    public_user,
    register_user,
)
from src.backend.settings import settings


def category_for(class_name: str) -> tuple[str, str, str]:
    """Ánh xạ tên lớp của model sang nhóm rác, nhãn tiếng Việt và gợi ý xử lý."""
    name = class_name.casefold()
    if "biodegradable" in name:
        return "organic", "Phân hủy sinh học", "Có thể cho vào thùng rác hữu cơ hoặc ủ compost."
    if "recyclable" in name and "non_recyclable" not in name:
        return "recycle", "Tái chế được", "Làm sạch vật dụng và bỏ vào thùng tái chế."
    if "non_recyclable" in name:
        return "non_recyclable", "Không tái chế được", "Bỏ vào thùng rác còn lại. Kiểm tra hướng dẫn tại địa phương."
    return "other", class_name, "Kiểm tra hướng dẫn phân loại rác tại địa phương."


TRACKER_CFG = IterableSimpleNamespace(**YAML.load(check_yaml("bytetrack.yaml")))
# Mỗi phiên video một tracker riêng: model.track(persist=True) dùng chung một tracker
# cho mọi user, hai video phát cùng lúc sẽ trộn track của nhau.
# ponytail: giữ tối đa 256 phiên trong RAM của process, phiên cũ nhất bị bỏ trước;
# nhiều worker/replica thì tracker phải đi theo phiên (sticky session).
_trackers: OrderedDict[str, BYTETracker] = OrderedDict()
MAX_TRACKERS = 256


def tracker_for(session_id: str) -> BYTETracker:
    """Lấy hoặc tạo tracker cho phiên video, bỏ phiên cũ nhất khi vượt giới hạn."""
    # Chỉ gọi từ event loop (không phải threadpool) nên không cần lock.
    tracker = _trackers.pop(session_id, None) or BYTETracker(TRACKER_CFG)
    _trackers[session_id] = tracker
    while len(_trackers) > MAX_TRACKERS:
        _trackers.popitem(last=False)
    return tracker


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Cấu hình đã được Settings kiểm tra lúc import, không cần validate lại ở đây.
    """Khởi tạo DB, chọn thiết bị và nạp model đang được chọn khi backend khởi động."""
    await run_in_threadpool(Base.metadata.create_all, engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'user'"))
    await run_in_threadpool(reset_interrupted_runs)

    # DEVICE mặc định là GPU "0"; máy không có CUDA thì Ultralytics lỗi ở mọi lần
    # nhận diện/đánh giá. Đổi ngay trên settings để cả hai đường đều dùng CPU.
    if settings.device.lower() != "cpu" and not torch.cuda.is_available():
        print(f"DEVICE={settings.device} nhưng không có GPU CUDA: chuyển sang CPU.")
        settings.device = "cpu"

    # DB là nguồn sự thật: mọi process boot lên đều nạp model đang được chọn.
    # Chưa có thì vẫn chạy để admin đăng nhập upload model; /predict trả 503 tới lúc đó.
    with SessionLocal() as session:
        selected = active_model(session)
    if selected:
        weights, label = selected
        print(f"Đang tải model: {label} ({weights})")
        try:
            app.state.model = await run_in_threadpool(YOLO, str(weights))
            app.state.model_name = label
        except Exception as exc:  # noqa: BLE001 - file hỏng không được chặn backend khởi động.
            # Crash ở đây thì container restart mãi và admin không vào được để đổi model.
            print(f"Không nạp được model {label}: {type(exc).__name__}: {exc}. Admin cần chọn model khác.")
    else:
        print("Chưa có model được chọn: admin upload .pt trong Admin portal rồi bấm 'Dùng model này'.")
    yield


app = FastAPI(title="Trash Classification API", version="1.0.0", lifespan=lifespan)
app.include_router(admin_router)


@app.get("/health")
def health(request: Request):
    """Trả trạng thái backend và model đang được nạp."""
    return {
        "status": "ready",
        "environment": settings.environment,
        "model": getattr(request.app.state, "model_name", None),
        "loaded": hasattr(request.app.state, "model"),
    }


def set_auth_cookie(response: Response, user: User) -> None:
    """Gắn cookie JWT httponly vào response."""
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=create_access_token(user),
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        max_age=settings.jwt_access_token_minutes * 60,
        path="/",
    )


@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(credentials: Credentials, response: Response, session: Session = Depends(get_session)):
    """Đăng ký tài khoản mới và đăng nhập luôn."""
    user = register_user(session, credentials)
    set_auth_cookie(response, user)
    return {"user": public_user(user)}


@app.post("/auth/login")
def login(credentials: Credentials, response: Response, session: Session = Depends(get_session)):
    """Đăng nhập và đặt cookie phiên."""
    user = authenticate_user(session, credentials)
    set_auth_cookie(response, user)
    return {"user": public_user(user)}


@app.get("/auth/me")
def current_user(user: User = Depends(get_current_user)):
    """Trả thông tin tài khoản đang đăng nhập."""
    return {"user": public_user(user)}


@app.post("/auth/logout")
def logout(response: Response):
    """Xóa cookie phiên để đăng xuất."""
    response.delete_cookie(AUTH_COOKIE_NAME, httponly=True, secure=settings.auth_cookie_secure, samesite="lax", path="/")
    return {"message": "Đã đăng xuất."}


async def predict_image(request: Request, user: User, *, kind: str, session_id: str | None = None, track: bool = False):
    """Đọc ảnh từ request, chạy nhận diện và ghi lịch sử phiên."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_image_bytes:
                return JSONResponse(status_code=413, content={"error": "Ảnh phải có dung lượng nhỏ hơn 20 MB."})
        except ValueError:
            return JSONResponse(status_code=400, content={"error": "Kích thước ảnh không hợp lệ."})

    # The frontend sends the image bytes directly as application/octet-stream.
    image_chunks = []
    image_size = 0
    async for chunk in request.stream():
        image_size += len(chunk)
        if image_size > settings.max_image_bytes:
            return JSONResponse(status_code=413, content={"error": "Ảnh phải có dung lượng nhỏ hơn 20 MB."})
        image_chunks.append(chunk)
    if image_size == 0:
        return JSONResponse(status_code=400, content={"error": "Ảnh phải có dung lượng nhỏ hơn 20 MB."})
    image_bytes = b"".join(image_chunks)

    try:
        with Image.open(BytesIO(image_bytes)) as source:
            source.load()
            image = source.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return JSONResponse(status_code=400, content={"error": "Không đọc được ảnh. Hãy thử ảnh JPG hoặc PNG."})

    if not hasattr(request.app.state, "model"):
        return JSONResponse(status_code=503, content={"error": "Chưa có model nhận diện. Admin cần upload và chọn model."})
    session_id = session_id or str(uuid4())
    detections = await run_in_threadpool(
        detect, request.app.state.model, image, tracker_for(session_id) if track else None
    )
    # Ghi cả frame rỗng: thời lượng camera tính từ frame đầu tới frame cuối.
    await run_in_threadpool(record_recognition, user.id, kind, session_id, detections)
    if not detections:
        return {
            "found": False,
            "message": "Model không phát hiện vật thể với ngưỡng tin cậy hiện tại.",
            "image_size": [image.width, image.height],
            "detections": [],
        }
    return {"found": True, "detections": detections, "image_size": [image.width, image.height]}


def detect(model: YOLO, image: Image.Image, tracker: BYTETracker | None = None) -> list[dict]:
    """Chạy model trên ảnh, trả danh sách box kèm nhóm rác và track_id."""
    # Mọi box đều được trả để vẽ đúng vị trí vật thể trong frame. track_id chỉ dùng để
    # đếm mỗi vật thể một lần: box chưa được tracker xác nhận (mới xuất hiện ở frame đầu,
    # hoặc độ tin cậy dưới ngưỡng tracker) vẫn hiện nhưng track_id là None.
    prediction = model.predict(image, imgsz=1088, conf=settings.infer_conf, max_det=1000, device=settings.device, verbose=False)[0]
    boxes = prediction.boxes
    if boxes is None:
        return []
    track_ids = [None] * len(boxes)
    if tracker is not None:
        # Frame rỗng cũng phải update để track cũ hết hạn.
        # Mỗi dòng: x1, y1, x2, y2, track_id, score, cls, chỉ số detection gốc.
        for row in tracker.update(boxes.cpu().numpy()):
            track_ids[int(row[-1])] = int(row[4])
    confidences = boxes.conf.cpu().tolist()
    class_ids = boxes.cls.cpu().tolist()
    coordinates = boxes.xyxy.cpu().tolist()
    detections = []
    for class_id, confidence, xyxy, track_id in zip(class_ids, confidences, coordinates, track_ids):
        class_name = prediction.names[int(class_id)]
        key, label, advice = category_for(class_name)
        detections.append({
            "class_name": class_name,
            "label": label,
            "category": key,
            "confidence": round(confidence, 4),
            "box": [round(value, 1) for value in xyxy],
            "track_id": track_id,
            "advice": advice,
        })
    detections.sort(key=lambda item: item["confidence"], reverse=True)
    return detections


# Video and live camera clients send extracted frames as image bytes. Every response
# uses the same detection schema, including `box: [x1, y1, x2, y2]` in pixels.
# `session` là uuid client sinh cho mỗi lượt phát video / lần bật camera, để admin
# đếm được bao nhiêu video và bao nhiêu phút camera thay vì bao nhiêu frame.
@app.post("/predict/image")
async def predict_uploaded_image(request: Request, user: User = Depends(get_current_user)):
    """Nhận diện một ảnh người dùng tải lên."""
    return await predict_image(request, user, kind="image")


@app.post("/predict/video/frame")
async def predict_video_frame(request: Request, session: UUID, user: User = Depends(get_current_user)):
    """Nhận diện một frame video, có tracker để không đếm trùng vật thể."""
    return await predict_image(request, user, kind="video", session_id=str(session), track=True)


@app.post("/predict/camera/frame")
async def predict_camera_frame(request: Request, session: UUID, user: User = Depends(get_current_user)):
    """Nhận diện một frame từ camera trực tiếp."""
    return await predict_image(request, user, kind="camera", session_id=str(session))


@app.post("/predict", include_in_schema=False)
async def predict_legacy(request: Request, user: User = Depends(get_current_user)):
    """Endpoint /predict cũ, giữ để tương thích, xử lý như ảnh."""
    return await predict_image(request, user, kind="image")
