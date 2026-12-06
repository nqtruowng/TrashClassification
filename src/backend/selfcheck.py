"""Self-check cho settings và validate upload model.

Chạy: uv run python -B -m src.backend.selfcheck
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Xóa env thật để check không phụ thuộc môi trường máy đang chạy.
for key in (
    "ENVIRONMENT", "ADMIN_EMAILS", "AUTH_COOKIE_SECURE", "JWT_ACCESS_TOKEN_MINUTES",
    "DATABASE_URL", "MODEL_PATH", "MAX_IMAGE_BYTES", "MODEL_UPLOAD_DIR",
    "MAX_MODEL_BYTES", "EVAL_DATA_YAML", "EVAL_IMGSZ", "EVAL_DEVICE",
):
    os.environ.pop(key, None)
os.environ["JWT_SECRET_KEY"] = "s" * 32

from fastapi import HTTPException  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.backend.admin import ModelRun, safe_model_filename, weights_path  # noqa: E402
from src.backend.settings import Settings, settings  # noqa: E402

SECRET = "k" * 32


def build(**overrides) -> Settings:
    return Settings(_env_file=None, jwt_secret_key=SECRET, **overrides)


def rejects(label: str, **overrides) -> None:
    try:
        build(**overrides)
    except ValidationError:
        return
    raise AssertionError(f"Settings phải từ chối: {label}")


def check_settings() -> None:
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
    assert build(model_path="/tmp/x.pt").model_path == Path("/tmp/x.pt")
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
    """Đường env khác đường init kwargs — pydantic-settings parse kiểu phức tạp
    bằng JSON ở đây, nên ADMIN_EMAILS phải được test qua env mới có giá trị."""
    assert from_env(ADMIN_EMAILS="A@x.com, b@X.COM ,,").admin_emails == {"a@x.com", "b@x.com"}
    assert from_env(ADMIN_EMAILS="solo@x.com").admin_emails == {"solo@x.com"}
    assert from_env(ADMIN_EMAILS="").admin_emails == set()

    config = from_env(
        ENVIRONMENT="cloud",
        AUTH_COOKIE_SECURE="true",
        JWT_ACCESS_TOKEN_MINUTES="45",
        MAX_MODEL_BYTES="1024",
        MODEL_UPLOAD_DIR="/tmp/uploads",
        EVAL_DEVICE="0",
    )
    assert config.environment == "cloud"
    assert config.auth_cookie_secure is True
    assert config.jwt_access_token_minutes == 45
    assert config.max_model_bytes == 1024
    assert config.model_upload_dir == Path("/tmp/uploads")
    assert config.eval_device == "0"

    try:
        from_env(ENVIRONMENT="cloud", AUTH_COOKIE_SECURE="false")
    except ValidationError:
        pass
    else:
        raise AssertionError("ENVIRONMENT=cloud + AUTH_COOKIE_SECURE=false phải bị từ chối qua env")
    print("ok  settings qua env: ADMIN_EMAILS dạng CSV, coerce, validate")


def check_upload_filename() -> None:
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
    run = ModelRun(filename="../../evil.pt", storage_key="deadbeef.pt", size_bytes=1, uploaded_by="a@b.c")
    path = weights_path(run).resolve()
    assert path.parent == settings.model_upload_dir.resolve(), path
    assert path.name == "deadbeef.pt", path.name
    print("ok  weights_path: không thoát khỏi MODEL_UPLOAD_DIR")


if __name__ == "__main__":
    check_settings()
    check_settings_from_env()
    check_upload_filename()
    check_weights_path()
    print("Tất cả check đều pass.")
