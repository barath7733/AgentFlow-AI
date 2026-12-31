"""Local-only configuration. No network providers or keys are used."""
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
# Keep the local graph offline even if unrelated tracing credentials are present.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

def bounded(name, default, low, high):
    try:
        return max(low, min(high, int(os.getenv(name, str(default)))))
    except ValueError:
        return default

@dataclass(frozen=True)
class Settings:
    root: Path = ROOT
    secure_cookie: bool = os.getenv("COOKIE_SECURE", "false").lower() in {"true", "1", "yes"}
    jwt_secret: str = os.getenv("JWT_SECRET", "").strip() or secrets.token_urlsafe(48)
    db_path: Path = ROOT / os.getenv("LOCAL_DATABASE_PATH", "data/agentflow-local.db")
    review_rounds: int = bounded("MAX_REVIEW_ROUNDS", 3, 1, 3)
    max_jobs: int = bounded("MAX_ACTIVE_JOBS", 3, 1, 6)

settings = Settings()
