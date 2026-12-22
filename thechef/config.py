"""Runtime configuration, read from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader so we don't need an extra dependency. Never overrides real env vars."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _ai_provider() -> str | None:
    """THECHEF_AI_PROVIDER if set, else whichever key is present (Anthropic first)."""
    has = {
        "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")),
        "openai": bool(os.environ.get("OPENAI_API_KEY")),
    }
    chosen = os.environ.get("THECHEF_AI_PROVIDER", "").strip().lower()
    if chosen in has:
        return chosen if has[chosen] else None
    return next((name for name, ok in has.items() if ok), None)


@dataclass(frozen=True)
class Settings:
    db_path: str
    model: str
    ai_provider: str | None  # "anthropic", "openai" or None (AI off)
    secure_cookies: bool
    allow_signup: bool
    spoonacular_key: str | None = None
    session_days: int = 30
    public_url: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    openai_model: str = "gpt-5.5"

    @property
    def ai_enabled(self) -> bool:
        return self.ai_provider is not None

    @property
    def google_enabled(self) -> bool:
        return bool(self.public_url and self.google_client_id and self.google_client_secret)

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(ROOT / ".env")
        return cls(
            db_path=os.environ.get("THECHEF_DB_PATH", str(ROOT / "data" / "thechef.db")),
            model=os.environ.get("THECHEF_MODEL", "claude-opus-5-5"),
            ai_provider=_ai_provider(),
            openai_model=os.environ.get("THECHEF_OPENAI_MODEL", "gpt-5.5"),
            secure_cookies=_bool("THECHEF_SECURE_COOKIES", False),
            allow_signup=_bool("THECHEF_ALLOW_SIGNUP", True),
            spoonacular_key=os.environ.get("SPOONACULAR_API_KEY") or None,
            public_url=(os.environ.get("THECHEF_PUBLIC_URL") or "").rstrip("/") or None,
            google_client_id=os.environ.get("GOOGLE_CLIENT_ID") or None,
            google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET") or None,
        )
