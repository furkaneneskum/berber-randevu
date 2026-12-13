"""SQLite bağlantısı ve tablo tanımları."""
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    area  TEXT NOT NULL DEFAULT '',     -- semt: müşteri listede ayırt etsin
    phone TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS admins (      -- her dükkânın tek yöneticisi
    shop_id       INTEGER PRIMARY KEY REFERENCES shops(id),
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,     -- çerezdeki anahtarın kendisi değil, özeti
    shop_id    INTEGER NOT NULL REFERENCES shops(id),   -- oturum yalnızca bu dükkânı görür
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS attempts (   -- hız sınırı sayacı
    key TEXT NOT NULL,
    at  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts ON attempts (key, at);

CREATE TABLE IF NOT EXISTS barbers (
    id      INTEGER PRIMARY KEY,
    shop_id INTEGER NOT NULL REFERENCES shops(id),
    name    TEXT NOT NULL,
    active  INTEGER NOT NULL DEFAULT 1   -- silmek yerine pasif yapılır
);

CREATE TABLE IF NOT EXISTS services (
    id       INTEGER PRIMARY KEY,
    shop_id  INTEGER NOT NULL REFERENCES shops(id),
    name     TEXT NOT NULL,
    minutes  INTEGER NOT NULL CHECK (minutes BETWEEN 5 AND 240),
    price    INTEGER NOT NULL CHECK (price >= 0),
    active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS hours (
    shop_id   INTEGER NOT NULL REFERENCES shops(id),
    weekday   INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),  -- 0 = Pazartesi
    is_open   INTEGER NOT NULL,
    open_min  INTEGER NOT NULL,      -- gece yarısından beri dakika
    close_min INTEGER NOT NULL,
    PRIMARY KEY (shop_id, weekday),
    CHECK (open_min >= 0 AND close_min <= 1440 AND open_min < close_min)
);

CREATE TABLE IF NOT EXISTS appointments (
    id             INTEGER PRIMARY KEY,
    barber_id      INTEGER NOT NULL REFERENCES barbers(id),
    service_id     INTEGER NOT NULL REFERENCES services(id),
    service_name   TEXT NOT NULL,    -- o anki ad ve ücret saklanır
    price          INTEGER NOT NULL,
    day            TEXT NOT NULL,    -- YYYY-MM-DD
    start_min      INTEGER NOT NULL,
    end_min        INTEGER NOT NULL,
    customer_name  TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'aktif'
                   CHECK (status IN ('aktif', 'geldi', 'gelmedi', 'iptal')),
    token_hash     TEXT NOT NULL UNIQUE,
    created_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_appt_day ON appointments (day, barber_id);

-- Son güvenlik ağı: aynı berbere üst üste binen randevuyu veritabanı reddeder.
CREATE TRIGGER IF NOT EXISTS no_overlap BEFORE INSERT ON appointments
WHEN EXISTS (
    SELECT 1 FROM appointments
    WHERE barber_id = NEW.barber_id AND day = NEW.day AND status <> 'iptal'
      AND start_min < NEW.end_min AND end_min > NEW.start_min
)
BEGIN
    SELECT RAISE(ABORT, 'overlap');
END;
"""


def connect() -> sqlite3.Connection:
    # isolation_level=None: işlemleri (BEGIN/COMMIT) kendimiz yönetiyoruz.
    conn = sqlite3.connect(config.db_path(), isolation_level=None, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection):
    """Ya hepsi yazılır ya hiçbiri. IMMEDIATE: yazma kilidi en başta alınır."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def get_db():
    """Her istek için bir bağlantı açar, istek bitince kapatır."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
