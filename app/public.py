"""Müşterinin kullandığı adresler. Giriş gerektirmez."""
import secrets
import sqlite3
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request

from . import config, schemas, security
from .db import get_db, transaction
from .slots import day_is_bookable, free_starts, hhmm

router = APIRouter(prefix="/api")


@router.get("/shop")
def shop_info(conn: sqlite3.Connection = Depends(get_db)):
    shop = conn.execute("SELECT name, phone FROM shop WHERE id = 1").fetchone()
    if shop is None:
        return {"ready": False}
    open_days = {r["weekday"] for r in conn.execute("SELECT weekday FROM hours WHERE is_open = 1")}
    today = config.now().date()
    days = []
    for offset in range(config.BOOKING_DAYS):
        day = today + timedelta(days=offset)
        days.append({"day": day.isoformat(), "open": day.weekday() in open_days})
    return {
        "ready": True,
        "name": shop["name"],
        "phone": shop["phone"],
        "services": [dict(r) for r in conn.execute(
            "SELECT id, name, minutes, price FROM services WHERE active = 1 ORDER BY id")],
        "barbers": [dict(r) for r in conn.execute(
            "SELECT id, name FROM barbers WHERE active = 1 ORDER BY id")],
        "days": days,
    }


def _available(conn: sqlite3.Connection, service_id: int, barber_id: int, day: date):
    """(hizmet, boş başlangıçlar) döndürür. Hem listeleme hem kayıt bunu kullanır."""
    service = conn.execute(
        "SELECT * FROM services WHERE id = ? AND active = 1", (service_id,)).fetchone()
    barber = conn.execute(
        "SELECT 1 FROM barbers WHERE id = ? AND active = 1", (barber_id,)).fetchone()
    if service is None or barber is None:
        raise HTTPException(404, "Bu hizmet veya usta artık yok. Sayfayı yenileyin.")
    now = config.now()
    if not day_is_bookable(day, now):
        return service, []
    hours = conn.execute("SELECT * FROM hours WHERE weekday = ?", (day.weekday(),)).fetchone()
    if hours is None or not hours["is_open"]:
        return service, []
    busy = [(r["start_min"], r["end_min"]) for r in conn.execute(
        "SELECT start_min, end_min FROM appointments "
        "WHERE barber_id = ? AND day = ? AND status <> 'iptal'", (barber_id, day.isoformat()))]
    not_before = now.hour * 60 + now.minute + 1 if day == now.date() else 0
    return service, free_starts(hours["open_min"], hours["close_min"], service["minutes"], busy, not_before)


@router.get("/slots")
def slots(service_id: int, barber_id: int, day: date, conn: sqlite3.Connection = Depends(get_db)):
    _, starts = _available(conn, service_id, barber_id, day)
    return {"slots": [{"start_min": s, "label": hhmm(s)} for s in starts]}


@router.post("/appointments", status_code=201)
def book(data: schemas.Booking, request: Request, conn: sqlite3.Connection = Depends(get_db)):
    security.hit_limit(conn, f"book:{security.client_ip(request)}", limit=8, window_sec=3600)
    token = secrets.token_urlsafe(24)
    now = config.now()
    # Kontrol ve kayıt tek işlemde: iki kişi aynı anda bassa da biri kazanır.
    with transaction(conn):
        service, starts = _available(conn, data.service_id, data.barber_id, data.day)
        if data.start_min not in starts:
            raise HTTPException(409, "Bu saat az önce doldu. Lütfen başka bir saat seçin.")
        active = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE customer_phone = ? AND status = 'aktif' "
            "AND (day > ? OR (day = ? AND end_min > ?))",
            (data.phone, now.date().isoformat(), now.date().isoformat(), now.hour * 60 + now.minute),
        ).fetchone()[0]
        if active >= config.MAX_ACTIVE_PER_PHONE:
            raise HTTPException(409, "Bu telefonla zaten 2 randevu var. Yenisi için birini iptal edin.")
        conn.execute(
            "INSERT INTO appointments (barber_id, service_id, service_name, price, day, start_min, "
            "end_min, customer_name, customer_phone, token_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (data.barber_id, data.service_id, service["name"], service["price"], data.day.isoformat(),
             data.start_min, data.start_min + service["minutes"], data.name, data.phone,
             security.token_hash(token), now.isoformat()),
        )
    return {"token": token}


def _by_token(conn: sqlite3.Connection, token: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT a.*, b.name AS barber_name FROM appointments a JOIN barbers b ON b.id = a.barber_id "
        "WHERE a.token_hash = ?", (security.token_hash(token),)).fetchone()
    if row is None:
        raise HTTPException(404, "Randevu bulunamadı.")
    return row


def _is_future(row: sqlite3.Row) -> bool:
    now = config.now()
    return (row["day"], row["start_min"]) > (now.date().isoformat(), now.hour * 60 + now.minute)


# Anahtar adres satırında değil gövdede gider; sunucu kayıtlarına yazılmaz.
@router.post("/appointments/view")
def view(data: schemas.Token, conn: sqlite3.Connection = Depends(get_db)):
    row = _by_token(conn, data.token)
    return {
        "service": row["service_name"], "price": row["price"], "barber": row["barber_name"],
        "day": row["day"], "time": hhmm(row["start_min"]), "name": row["customer_name"],
        "status": row["status"], "can_cancel": row["status"] == "aktif" and _is_future(row),
    }


@router.post("/appointments/cancel")
def cancel(data: schemas.Token, conn: sqlite3.Connection = Depends(get_db)):
    with transaction(conn):
        row = _by_token(conn, data.token)
        if row["status"] != "aktif" or not _is_future(row):
            raise HTTPException(409, "Bu randevu artık iptal edilemez.")
        conn.execute("UPDATE appointments SET status = 'iptal' WHERE id = ?", (row["id"],))
    return {"ok": True}
