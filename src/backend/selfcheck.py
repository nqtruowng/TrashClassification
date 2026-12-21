"""Self-check cho settings và validate upload model.

Chạy: uv run python -B -m src.backend.selfcheck
Check đếm lịch sử nhận diện cần một database Postgres TRỐNG, bị xóa sạch bảng sau khi chạy:
  SELFCHECK_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/greenlens_selfcheck
"""

import os
import sys
from datetime import timedelta
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Xóa env thật để check không phụ thuộc môi trường máy đang chạy.
for key in (
    "ENVIRONMENT", "ADMIN_EMAILS", "AUTH_COOKIE_SECURE", "JWT_ACCESS_TOKEN_MINUTES",
    "DATABASE_URL", "MAX_IMAGE_BYTES", "MODEL_UPLOAD_DIR",
    "MAX_MODEL_BYTES", "EVAL_DATA_YAML", "EVAL_IMGSZ", "DEVICE", "INFER_CONF", "EVAL_CONF",
):
    os.environ.pop(key, None)
os.environ["JWT_SECRET_KEY"] = "s" * 32
SELFCHECK_DB = os.environ.get("SELFCHECK_DATABASE_URL")
if SELFCHECK_DB:
    os.environ["DATABASE_URL"] = SELFCHECK_DB

from fastapi import HTTPException  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from sqlalchemy import update  # noqa: E402

from src.backend.admin import (  # noqa: E402
    ModelRun, Recognition, _progress, eval_progress, free_storage_key, list_recognitions, overview, record_recognition, safe_model_filename, summarize,
    user_stats, weights_path,
)
from src.backend.auth import Base, Credentials, SessionLocal, User, engine, registration_error  # noqa: E402
from src.backend.settings import Settings, settings  # noqa: E402

SECRET = "k" * 32


def build(**overrides) -> Settings:
    """Tạo Settings từ tham số truyền vào, bỏ qua file .env."""
    return Settings(_env_file=None, jwt_secret_key=SECRET, **overrides)


def rejects(label: str, **overrides) -> None:
    """Khẳng định Settings từ chối bộ tham số không hợp lệ."""
    try:
        build(**overrides)
    except ValidationError:
        return
    raise AssertionError(f"Settings phải từ chối: {label}")


def check_settings() -> None:
    """Kiểm tra Settings parse, ép kiểu và validate đúng."""
    config = build(admin_emails=" A@x.com , b@X.COM ,, ")
    assert config.admin_emails == {"a@x.com", "b@x.com"}, config.admin_emails
    assert config.environment == "local"
    assert build(admin_emails="").admin_emails == set()

    try:
        Settings(_env_file=None, jwt_secret_key="too-short")
    except ValidationError:
        pass
    else:
        raise AssertionError("JWT_SECRET_KEY ngắn hơn 32 ký tự phải bị từ chối")

    rejects("cloud + AUTH_COOKIE_SECURE=false", environment="cloud", auth_cookie_secure=False)
    rejects("environment lạ", environment="staging")
    rejects("token sống 0 phút", jwt_access_token_minutes=0)
    rejects("max_image_bytes = 0", max_image_bytes=0)

    assert build(environment="cloud", auth_cookie_secure=True).environment == "cloud"
    assert build(jwt_access_token_minutes="60").jwt_access_token_minutes == 60
    assert build(auth_cookie_secure="true").auth_cookie_secure is True
    print("ok  settings: parse, coerce, validate")


def from_env(**env) -> Settings:
    """Dựng Settings đúng như lúc chạy thật: giá trị đi qua biến môi trường."""
    previous = {key: os.environ.get(key) for key in env}
    os.environ.update({key: str(value) for key, value in env.items()})
    try:
        return Settings(_env_file=None)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def check_settings_from_env() -> None:
    """Kiểm tra Settings đọc đúng từ biến môi trường (ADMIN_EMAILS dạng CSV, coerce, validate)."""
    # Đường env khác đường init kwargs — pydantic-settings parse kiểu phức tạp
    # bằng JSON ở đây, nên ADMIN_EMAILS phải được test qua env mới có giá trị.
    assert from_env(ADMIN_EMAILS="A@x.com, b@X.COM ,,").admin_emails == {"a@x.com", "b@x.com"}
    assert from_env(ADMIN_EMAILS="solo@x.com").admin_emails == {"solo@x.com"}
    assert from_env(ADMIN_EMAILS="").admin_emails == set()

    config = from_env(
        ENVIRONMENT="cloud",
        AUTH_COOKIE_SECURE="true",
        JWT_ACCESS_TOKEN_MINUTES="45",
        MAX_MODEL_BYTES="1024",
        MODEL_UPLOAD_DIR="/tmp/uploads",
        DEVICE="cpu",
        INFER_CONF="0.3",
        EVAL_CONF="0.6",
    )
    assert config.environment == "cloud"
    assert config.auth_cookie_secure is True
    assert config.jwt_access_token_minutes == 45
    assert config.max_model_bytes == 1024
    assert config.model_upload_dir == Path("/tmp/uploads")
    assert config.device == "cpu"
    assert (config.infer_conf, config.eval_conf) == (0.3, 0.6)
    assert (build().infer_conf, build().eval_conf) == (0.25, 0.5)

    try:
        from_env(ENVIRONMENT="cloud", AUTH_COOKIE_SECURE="false")
    except ValidationError:
        pass
    else:
        raise AssertionError("ENVIRONMENT=cloud + AUTH_COOKIE_SECURE=false phải bị từ chối qua env")
    print("ok  settings qua env: ADMIN_EMAILS dạng CSV, coerce, validate")


def check_upload_filename() -> None:
    """Kiểm tra chỉ nhận file .pt và bỏ đường dẫn do client gửi."""
    assert safe_model_filename("best.pt") == "best.pt"
    assert safe_model_filename("BEST.PT") == "BEST.PT"
    # Thành phần đường dẫn do client gửi bị bỏ, chỉ giữ tên file.
    assert safe_model_filename("../../etc/best.pt") == "best.pt"
    assert safe_model_filename("/abs/path/best.pt") == "best.pt"

    for bad in (None, "", "   ", "best.pth", "best.pt.exe", "model.onnx", "../../etc/passwd"):
        try:
            safe_model_filename(bad)
        except HTTPException as exc:
            assert exc.status_code == 400, exc.status_code
        else:
            raise AssertionError(f"Phải từ chối filename: {bad!r}")
    print("ok  upload: chỉ nhận .pt, bỏ path do client gửi")


def check_weights_path() -> None:
    # storage_key do server sinh ra, nên file luôn nằm trong thư mục upload.
    """Kiểm tra đường dẫn weights không thoát khỏi thư mục upload."""
    run = ModelRun(filename="../../evil.pt", storage_key="deadbeef.pt", size_bytes=1, uploaded_by="a@b.c")
    path = weights_path(run).resolve()
    assert path.parent == settings.model_upload_dir.resolve(), path
    assert path.name == "deadbeef.pt", path.name
    print("ok  weights_path: không thoát khỏi MODEL_UPLOAD_DIR")


def check_free_storage_key() -> None:
    """Kiểm tra storage_key giữ tên gốc và thêm hậu tố khi trùng."""
    import tempfile

    class FakeSession:  # storage_key đã có trong DB = {"db.pt"}
        def scalar(self, stmt):
            """Giả lập truy vấn DB: chỉ storage_key 'db.pt' đã tồn tại."""
            return "id" if "db.pt" in stmt.compile().params.values() else None

    original = settings.model_upload_dir
    with tempfile.TemporaryDirectory() as tmp:
        settings.model_upload_dir = Path(tmp)
        try:
            (Path(tmp) / "best.pt").write_bytes(b"x")
            (Path(tmp) / "best-1.pt").write_bytes(b"x")
            session = FakeSession()
            assert free_storage_key("new.pt", session) == "new.pt"
            # Trùng file có sẵn trong models/: không ghi đè, thêm hậu tố.
            assert free_storage_key("best.pt", session) == "best-2.pt"
            # Trùng storage_key trong DB dù file đã bị xoá khỏi đĩa.
            assert free_storage_key("db.pt", session) == "db-1.pt"
        finally:
            settings.model_upload_dir = original
    print("ok  storage_key: giữ tên gốc, trùng thì thêm -1, -2")


def check_recognitions() -> None:
    """Kiểm tra ghi và thống kê lịch sử nhận diện trên database thật."""
    if not SELFCHECK_DB:
        print("bỏ  recognitions: chưa set SELFCHECK_DATABASE_URL")
        return
    Base.metadata.create_all(engine)
    try:
        with SessionLocal() as session:
            alice, bob = User(email="a@x.com", password_hash="x"), User(email="b@x.com", password_hash="x")
            session.add_all([alice, bob])
            session.commit()

        def det(category, track_id=None):
            """Tạo detection giả với nhóm rác và track_id."""
            return {"category": category, "track_id": track_id}

        video, camera = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"
        # Video: track 1 xuất hiện ở cả hai frame, chỉ tính một lần.
        # Box chưa có track_id (tracker chưa xác nhận) được vẽ nhưng không được đếm.
        record_recognition(alice.id, "video", video, [det("recycle", 1), det("organic", 2), det("other")])
        record_recognition(alice.id, "video", video, [det("recycle", 1), det("recycle", 3)])
        # Bob đoán được session id của Alice: không được ghi vào phiên của Alice.
        record_recognition(bob.id, "video", video, [det("other", 9)])
        # Camera: frame rỗng vẫn tính thời lượng.
        record_recognition(alice.id, "camera", camera, [det("non_recyclable")])
        record_recognition(alice.id, "camera", camera, [])
        record_recognition(bob.id, "image", "00000000-0000-4000-8000-000000000003", [det("organic"), det("organic")])

        with SessionLocal() as session:
            row = session.get(Recognition, video)
            assert (row.frames, row.recycle, row.organic, row.other) == (2, 2, 1, 0), (row.frames, row.recycle, row.organic, row.other)
            assert sorted(row.seen_tracks) == [1, 2, 3], row.seen_tracks
            assert session.get(Recognition, camera).frames == 2
            # Giả lập camera bật 90 giây.
            session.execute(update(Recognition).where(Recognition.id == camera)
                            .values(last_frame_at=Recognition.started_at + timedelta(seconds=90)))
            session.commit()

            summary = summarize(session)
            assert summary["images"] == 1 and summary["videos"] == 1, summary
            assert summary["camera_minutes"] == 1.5, summary
            assert summary["active_users"] == 2, summary
            assert summary["categories"] == {"recycle": 2, "organic": 3, "non_recyclable": 1, "other": 0}, summary

            stats = {row["email"]: row for row in user_stats(session)}
            assert (stats["a@x.com"]["videos"], stats["a@x.com"]["camera_minutes"], stats["a@x.com"]["objects"]) == (1, 1.5, 4)
            assert (stats["b@x.com"]["images"], stats["b@x.com"]["objects"]) == (1, 2)
            assert user_stats(session, limit=1)[0]["email"] == "a@x.com"

            request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(model_name="best.pt")))
            data = overview(request, days=30, session=session)
            assert data["total_users"] == 2 and data["model"] == "best.pt"
            assert len(data["daily"]) == 7 and data["daily"][-1] | {"date": None} == {"date": None, "image": 1, "video": 1, "camera": 1}, data["daily"]
            videos = list_recognitions(kind="video", limit=50, offset=0, session=session)["items"]
            assert [(item["email"], item["frames"]) for item in videos] == [("a@x.com", 2)], videos
        print("ok  recognitions: chống đếm trùng track, chặn session người khác, phút camera, thống kê")
    finally:
        Base.metadata.drop_all(engine)


def check_eval_progress() -> None:
    """Kiểm tra phần trăm, thời gian đã chạy và ETA của job eval."""
    import time

    assert eval_progress("missing") is None
    _progress["r"] = (0, 0, time.monotonic() - 5)
    early = eval_progress("r")
    assert (early["percent"], early["eta_s"], early["elapsed_s"]) == (0.0, None, 5), early
    _progress["r"] = (25, 100, time.monotonic() - 60)
    mid = eval_progress("r")
    assert (mid["percent"], mid["elapsed_s"], mid["eta_s"]) == (25.0, 60, 180), mid
    _progress.pop("r")
    print("ok  eval_progress: phần trăm, thời gian đã chạy, ETA")


def check_registration_rules() -> None:
    """Kiểm tra quy tắc đăng ký cho tài khoản thường và admin."""
    def ok(account: str, password: str) -> bool:
        """Trả True nếu cặp tài khoản/mật khẩu được phép đăng ký."""
        return registration_error(Credentials(email=account, password=password)) is None

    assert ok("abcd", "Abc123") and ok("Truong99", "xY9abc")
    assert not ok("abc", "Abc123"), "tài khoản phải trên 3 ký tự"
    for bad in ("ab_cd", "ab cd", "abc.d", "user@mail.com", "trường"):
        assert not ok(bad, "Abc123"), bad
    for bad in ("Abc12", "abc123", "ABC123", "Abcdef", "Abc 123", " Abc123", "Abc123\t"):
        assert not ok("abcd", bad), bad

    # Admin (ADMIN_EMAILS) vẫn đăng ký bằng email, mật khẩu cũ >= 8 ký tự, không cần hoa/thường/số.
    original = settings.admin_emails
    settings.admin_emails = {"admin@x.com"}
    try:
        assert ok("Admin@X.com", "password") and not ok("admin@x.com", "short")
        assert not ok("other@x.com", "Abc123"), "email không phải admin bị từ chối"
    finally:
        settings.admin_emails = original
    print("ok  đăng ký: tài khoản thường theo quy tắc mới, admin giữ quy tắc cũ")


if __name__ == "__main__":
    check_registration_rules()
    check_settings()
    check_settings_from_env()
    check_upload_filename()
    check_weights_path()
    check_free_storage_key()
    check_eval_progress()
    check_recognitions()
    print("Tất cả check đều pass.")
