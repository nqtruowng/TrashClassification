"""Cấu hình tập trung, đọc từ biến môi trường và file .env.

Mọi biến nhạy cảm nằm ở đây và trong .env.example — không đọc os.environ rải rác
trong code. App fail ngay lúc boot nếu cấu hình sai, thay vì chạy sai lúc runtime.
"""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


def _split_emails(value: object) -> object:
    """Tách chuỗi ADMIN_EMAILS (cách nhau bằng dấu phẩy) thành tập email chữ thường."""
    if isinstance(value, str):
        return {email.strip().lower() for email in value.split(",") if email.strip()}
    return value


# NoDecode: chặn pydantic-settings JSON-decode biến môi trường trước validator.
AdminEmails = Annotated[set[str], NoDecode, BeforeValidator(_split_emails)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",            # .env còn giữ POSTGRES_* cho docker compose.
        protected_namespaces=(),   # Cho phép field bắt đầu bằng model_.
    )

    # Môi trường
    environment: Literal["local", "cloud"] = "local"

    # Database
    database_url: str = "postgresql+psycopg://greenlens:greenlens@localhost:5432/greenlens"

    # Auth — JWT_SECRET_KEY bắt buộc, không có default.
    jwt_secret_key: str = Field(min_length=32)
    jwt_access_token_minutes: int = Field(default=720, gt=0)
    auth_cookie_secure: bool = False
    admin_emails: AdminEmails = Field(default_factory=set)

    # Inference: model đang dùng là model admin chọn (lưu trong DB), không cấu hình ở đây.
    max_image_bytes: int = Field(default=20 * 1024 * 1024, gt=0)
    # Ngưỡng conf khi người dùng nhận diện (ảnh, video, camera).
    infer_conf: float = Field(default=0.25, gt=0, lt=1)

    # Quản lý model (upload + đánh giá)
    model_upload_dir: Path = ROOT / "models"
    max_model_bytes: int = Field(default=512 * 1024 * 1024, gt=0)
    eval_data_yaml: Path = ROOT / "configs" / "eval-test.yaml"
    eval_imgsz: int = Field(default=640, gt=0)
    # Ngưỡng conf khi admin đánh giá model trên tập test.
    eval_conf: float = Field(default=0.5, gt=0, lt=1)
    # GPU cho cả nhận diện và đánh giá: "0" = GPU đầu tiên, "cpu" nếu máy không có GPU.
    device: str = "0"

    @model_validator(mode="after")
    def check_cloud(self) -> "Settings":
        """Bắt buộc AUTH_COOKIE_SECURE=true khi chạy ở môi trường cloud."""
        if self.environment == "cloud" and not self.auth_cookie_secure:
            raise ValueError(
                "ENVIRONMENT=cloud yêu cầu AUTH_COOKIE_SECURE=true "
                "(cookie auth phải đi qua HTTPS)."
            )
        return self


settings = Settings()
