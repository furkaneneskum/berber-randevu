"""Parola özeti, oturum çerezi ve hız sınırı."""
import base64
import hashlib
import hmac
import secrets
import sqlite3
import time
from datetime import timedelta

from fastapi import Depends, HTTPException, Request

from . import config
from .db import get_db, transaction

# scrypt ayarları: her parola denemesi bilerek yavaş ve bellek isteyen bir iş.
_N, _R, _P = 2**14, 8, 1
COOKIE = "oturum"


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)  # her parolaya ayrı tuz
    return base64.b64encode(salt).decode() + "$" + base64.b64encode(_scrypt(password, salt)).decode()


def verify_password(password: str, stored: str) -> bool:
    salt_b64, digest_b64 = stored.split("$")
    actual = _scrypt(password, base64.b64decode(salt_b64))
    # compare_digest: süre farkından bilgi sızmasın
    return hmac.compare_digest(actual, base64.b64decode(digest_b64))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def client_ip(request: Request) -> str:
    if config.trust_proxy():
        real = request.headers.get(config.client_ip_header())
        if real:
            return real
    return request.client.host if request.client else "bilinmiyor"


def hit_limit(conn: sqlite3.Connection, key: str, limit: int, window_sec: int) -> None:
    """Denemeyi sayar; sınır dolmuşsa 429 döner. Sayma ve kontrol tek işlemde."""
    now = time.time()
    with transaction(conn):
        conn.execute("DELETE FROM attempts WHERE at < ?", (now - 86400,))
        count = conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE key = ? AND at > ?", (key, now - window_sec)
        ).fetchone()[0]
        if count < limit:
            conn.execute("INSERT INTO attempts (key, at) VALUES (?, ?)", (key, now))
    if count >= limit:
        raise HTTPException(429, "Çok fazla deneme yapıldı. Biraz sonra tekrar deneyin.")


def clear_limit(conn: sqlite3.Connection, key: str) -> None:
    conn.execute("DELETE FROM attempts WHERE key = ?", (key,))


def create_session(conn: sqlite3.Connection, shop_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (config.now() + timedelta(days=config.SESSION_DAYS)).isoformat()
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (config.now().isoformat(),))
    conn.execute("INSERT INTO sessions (token_hash, shop_id, expires_at) VALUES (?, ?, ?)",
                 (token_hash(token), shop_id, expires))
    return token


def session_shop(conn: sqlite3.Connection, request: Request) -> int | None:
    """Oturum geçerliyse ait olduğu dükkânın numarasını döndürür."""
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    row = conn.execute(
        "SELECT shop_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
        (token_hash(token), config.now().isoformat()),
    ).fetchone()
    return row["shop_id"] if row else None


def require_admin(request: Request, conn: sqlite3.Connection = Depends(get_db)) -> int:
    # Dükkân numarası her zaman oturumdan gelir, istekten asla: başka dükkânın verisine erişilemez.
    shop_id = session_shop(conn, request)
    if shop_id is None:
        raise HTTPException(401, "Lütfen giriş yapın.")
    return shop_id
