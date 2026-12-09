import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent
SCHEMA_VERSION = "2026.12.1"


def load_app_env() -> None:
    candidates = []
    env_override = os.environ.get("ENV_FILE")
    if env_override:
        candidates.append(Path(env_override))
    candidates.extend([BASE_DIR / ".env", REPO_ROOT / ".env"])
    for path in candidates:
        if path.is_file():
            load_dotenv(dotenv_path=path, override=False)
            break


load_app_env()


def get_data_dir() -> Path:
    val = os.environ.get("DATA_DIR", "").strip()
    p = Path(val) if val else (BASE_DIR / "data")
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_upload_root() -> Path:
    val = os.environ.get("UPLOAD_ROOT", "").strip()
    p = Path(val) if val else (BASE_DIR / "uploads")
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_database_url() -> str:
    explicit_url = os.environ.get("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url
    db_path = os.environ.get("DB_PATH", "").strip()
    if db_path:
        p = Path(db_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{p.as_posix()}"
    return f"sqlite:///{(get_data_dir() / 'internship.db').as_posix()}"


def get_jwt_secret() -> str:
    return os.environ.get("JWT_SECRET", "internship-system-secret-key-2026")


def get_public_base_url() -> str:
    return os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")


def get_cors_origins() -> List[str]:
    raw = os.environ.get("CORS_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]


def expose_demo_passwords() -> bool:
    return os.environ.get("EXPOSE_DEMO_PASSWORDS", "false").strip().lower() in ("1", "true", "yes")


def get_seed_password(role: str) -> str:
    fallback = os.environ.get("SEED_DEFAULT_PASSWORD", "123456")
    role_key = {
        "admin": "SEED_ADMIN_PASSWORD",
        "teacher": "SEED_TEACHER_PASSWORD",
        "student": "SEED_STUDENT_PASSWORD",
    }.get(role)
    if role_key:
        val = os.environ.get(role_key, "").strip()
        if val:
            return val
    return fallback


def get_frontend_dist_dir() -> Path:
    val = os.environ.get("FRONTEND_DIST_DIR", "").strip()
    if val:
        return Path(val)
    return REPO_ROOT / "frontend" / "dist"
