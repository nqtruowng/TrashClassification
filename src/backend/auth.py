"""JWT cookie authentication and PostgreSQL user storage."""

import re
from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import uuid4

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, status
from pwdlib import PasswordHash
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import DateTime, String, create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from src.backend.settings import settings


JWT_ALGORITHM = "HS256"
JWT_ISSUER = "greenlens"
AUTH_COOKIE_NAME = "greenlens_access"

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
password_hash = PasswordHash.recommended()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# Trường `email` (API và cột DB) giữ tên cũ nhưng giờ là tên tài khoản: user thường đăng ký
# bằng tên đăng nhập, admin vẫn dùng email trong ADMIN_EMAILS.
# Đăng nhập không kiểm tra định dạng để admin và tài khoản tạo trước đây vẫn vào được;
# quy tắc định dạng chỉ áp khi đăng ký (registration_error).
class Credentials(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Bỏ khoảng trắng và chuyển tên tài khoản về chữ thường."""
        return value.strip().lower()


USERNAME_PATTERN = re.compile(r"[a-z0-9]{4,}")  # đã chuyển chữ thường ở normalize_email


def registration_error(credentials: Credentials) -> str | None:
    """Lý do từ chối đăng ký, hoặc None nếu hợp lệ."""
    password = credentials.password
    if role_for(credentials.email) == "admin":
        # Tài khoản admin không đổi: email trong ADMIN_EMAILS, mật khẩu ít nhất 8 ký tự.
        return None if len(password) >= 8 else "Mật khẩu admin cần ít nhất 8 ký tự."
    if not USERNAME_PATTERN.fullmatch(credentials.email):
        return "Tài khoản cần trên 3 ký tự, chỉ gồm chữ cái và số (không dấu, không ký tự đặc biệt)."
    if re.search(r"\s", password):
        return "Mật khẩu không được chứa dấu cách."
    if len(password) < 6 or not all(re.search(rule, password) for rule in ("[a-z]", "[A-Z]", "[0-9]")):
        return "Mật khẩu cần trên 5 ký tự, có chữ hoa, chữ thường và số."
    return None


def get_session():
    """Cấp một phiên DB cho mỗi request và tự đóng khi xong."""
    with SessionLocal() as session:
        yield session


def create_access_token(user: User) -> str:
    """Tạo JWT truy cập có thời hạn cho người dùng."""
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user.id,
            "email": user.email,
            "iss": JWT_ISSUER,
            "iat": now,
            "exp": now + timedelta(minutes=settings.jwt_access_token_minutes),
            "jti": str(uuid4()),
        },
        settings.jwt_secret_key,
        algorithm=JWT_ALGORITHM,
    )


def get_current_user(
    access_cookie: Annotated[str | None, Cookie(alias=AUTH_COOKIE_NAME)] = None,
    authorization: Annotated[str | None, Header()] = None,
    session: Session = Depends(get_session),
) -> User:
    """Lấy người dùng hiện tại từ JWT trong cookie hoặc header Bearer."""
    token = access_cookie
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Vui lòng đăng nhập.")

    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[JWT_ALGORITHM], issuer=JWT_ISSUER)
        user_id = payload.get("sub")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.") from None

    user = session.get(User, user_id) if isinstance(user_id, str) else None
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không còn tồn tại.")
    return user


def role_for(email: str) -> str:
    """Trả vai trò admin nếu email nằm trong ADMIN_EMAILS, ngược lại là user."""
    return "admin" if email.strip().lower() in settings.admin_emails else "user"


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Chặn mọi route quản trị với tài khoản không phải admin."""
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Chỉ admin được phép truy cập.")
    return user


def register_user(session: Session, credentials: Credentials) -> User:
    """Kiểm tra quy tắc đăng ký rồi tạo tài khoản với mật khẩu đã băm."""
    if error := registration_error(credentials):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=error)
    user = User(
        email=str(credentials.email),
        password_hash=password_hash.hash(credentials.password),
        role=role_for(str(credentials.email)),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tài khoản này đã được đăng ký.") from None
    session.refresh(user)
    return user


def authenticate_user(session: Session, credentials: Credentials) -> User:
    """Xác thực tài khoản và mật khẩu khi đăng nhập."""
    user = session.scalar(select(User).where(User.email == str(credentials.email)))
    if not user or not password_hash.verify(credentials.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản hoặc mật khẩu không chính xác.")
    return user


def public_user(user: User) -> dict[str, str]:
    """Trả thông tin người dùng an toàn để gửi về client."""
    return {"id": user.id, "email": user.email, "role": user.role}
