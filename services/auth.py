# tnp/services/auth.py
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import jwt
from cryptography.exceptions import InvalidKey
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy.orm import Session

from config.settings import settings
from database.models import User, UserSettings
from database.repositories import SettingsRepository, UserRepository

logger = logging.getLogger(__name__)

# Relative to the working directory, the same place pydantic-settings reads .env from.
ENV_FILE = Path(".env")
_ENV_KEY_LINE = re.compile(r"^\s*ENCRYPTION_KEY\s*=", re.MULTILINE)
PBKDF2_ITERATIONS = 600_000  # OWASP guidance for PBKDF2-HMAC-SHA256
JWT_ALGORITHM = "HS256"
JWT_DEFAULT_LIFETIME = timedelta(hours=24)


def _env_file_has_key(path: Path) -> bool:
    return path.exists() and bool(
        _ENV_KEY_LINE.search(path.read_text(encoding="utf-8"))
    )


def _append_key_to_env_file(path: Path, key: str) -> None:
    # 0600: only the owner can read the key.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(f"\nENCRYPTION_KEY={key}\n")


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    """Return the one cipher shared by the whole process."""
    key = settings.ENCRYPTION_KEY
    if not key:
        if not settings.DEBUG:
            raise RuntimeError(
                "ENCRYPTION_KEY is not set. Add it to .env. "
                "It is only generated automatically when DEBUG=true."
            )
        if _env_file_has_key(ENV_FILE):
            # The key is in .env but settings did not load it. Generating a new one
            # here would make every stored MT5 password unreadable.
            raise RuntimeError(
                "ENCRYPTION_KEY is present in .env but was not loaded. "
                "Check the file format and working directory; refusing to generate a new key."
            )
        key = Fernet.generate_key().decode()
        _append_key_to_env_file(ENV_FILE, key)
        logger.warning(
            "Generated ENCRYPTION_KEY and saved it to .env. Back up this file: "
            "without this key, stored MT5 passwords cannot be decrypted."
        )
    try:
        return Fernet(key.encode())
    except ValueError as exc:
        raise RuntimeError(
            "ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes)."
        ) from exc


def _pbkdf2(salt: bytes) -> PBKDF2HMAC:
    # A PBKDF2HMAC object is single-use: create a new one for each derive or verify.
    return PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=32, salt=salt, iterations=PBKDF2_ITERATIONS
    )


class EncryptionService:
    """Fernet encryption for MT5 passwords. Every instance uses the same key."""

    def __init__(self) -> None:
        self.cipher = _fernet()

    def encrypt(self, data: str) -> str:
        if not data:
            return ""
        return self.cipher.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        if not encrypted_data:
            return ""
        try:
            return self.cipher.decrypt(encrypted_data.encode()).decode()
        except InvalidToken as exc:
            # Never include the value in the message or the log.
            raise ValueError(
                "Stored value cannot be decrypted (wrong or changed ENCRYPTION_KEY)."
            ) from exc

    @staticmethod
    def hash_password(
        password: str, salt: Optional[bytes] = None
    ) -> Tuple[bytes, bytes]:
        if salt is None:
            salt = os.urandom(16)
        return _pbkdf2(salt).derive(password.encode()), salt

    @staticmethod
    def verify_password(password: str, key: bytes, salt: bytes) -> bool:
        try:
            _pbkdf2(salt).verify(password.encode(), key)
        except InvalidKey:
            return False
        return True


class AuthService:
    """User checks, API keys, JWT tokens and webhook signatures."""

    def __init__(
        self, db_session: Session, encryption: Optional[EncryptionService] = None
    ) -> None:
        self.db = db_session
        self.user_repo = UserRepository(db_session)
        self.encryption = encryption or EncryptionService()
        # JWT_SECRET is required by settings, so there is no random fallback.
        # A random per-process secret would invalidate every token on restart.
        self.jwt_secret = settings.JWT_SECRET
        self.jwt_algorithm = JWT_ALGORITHM

    def verify_telegram_user(self, telegram_id: int, username: str) -> bool:
        """Return True if the Telegram user exists and is active."""
        user = self.user_repo.get_by_telegram_id(telegram_id)
        if not user:
            logger.info("Unknown Telegram user attempted access: %s", telegram_id)
            return False
        if not user.is_active or user.is_banned:
            logger.warning("Inactive or banned user attempted access: %s", telegram_id)
            return False
        return True

    def create_api_key(self, user_id: int) -> Optional[str]:
        return SettingsRepository(self.db).generate_api_key(user_id)

    def validate_api_key(self, api_key: str) -> Optional[Dict[str, Any]]:
        user_settings = (
            self.db.query(UserSettings)
            .filter(UserSettings.api_key == api_key, UserSettings.api_enabled.is_(True))
            .first()
        )
        if not user_settings:
            return None

        user = self.db.query(User).filter(User.id == user_settings.user_id).first()
        if not user or not user.is_active or user.is_banned:
            return None

        return {
            "user_id": user.id,
            "telegram_id": user.telegram_id,
            "subscription_tier": user.subscription_tier,
        }

    def generate_jwt(
        self, user_id: int, expires_delta: Optional[timedelta] = None
    ) -> str:
        now = datetime.now(timezone.utc)
        lifetime = expires_delta if expires_delta is not None else JWT_DEFAULT_LIFETIME
        payload = {"user_id": user_id, "iat": now, "exp": now + lifetime}
        return jwt.encode(payload, self.jwt_secret, algorithm=self.jwt_algorithm)

    def verify_jwt(self, token: str) -> Optional[Dict[str, Any]]:
        try:
            return jwt.decode(
                token,
                self.jwt_secret,
                algorithms=[self.jwt_algorithm],
                options={"require": ["exp", "iat"]},
            )
        except jwt.ExpiredSignatureError:
            logger.warning("JWT token expired")
            return None
        except jwt.InvalidTokenError as exc:
            logger.warning("Invalid JWT token: %s", exc)
            return None

    def encrypt_mt5_password(self, password: str) -> str:
        return self.encryption.encrypt(password)

    def decrypt_mt5_password(self, encrypted: str) -> str:
        return self.encryption.decrypt(encrypted)

    def generate_csrf_token(self) -> str:
        return secrets.token_urlsafe(32)

    def verify_hmac(self, secret: str, data: str, signature: str) -> bool:
        expected = hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()
        # Compare bytes: compare_digest raises TypeError on non-ASCII str input.
        return hmac.compare_digest(expected.encode(), signature.encode())
