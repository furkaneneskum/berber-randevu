"""Dükkân sahibinin adresleri: kurulum, giriş ve (giriş şartlı) yönetim."""
import hmac
import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from . import config, schemas, security, setup_code, shops, stats
from .db import get_db, transaction
from .slots import hhmm

router = APIRouter(prefix="/api/panel")
admin_only = APIRouter(prefix="/api/panel", dependencies=[Depends(security.require_admin)])

Shop = Depends(security.require_admin)   # giriş yapan yöneticinin dükkân numarası


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        security.COOKIE, token, max_age=config.SESSION_DAYS * 86400,
        httponly=True,                   # JavaScript okuyamaz
        secure=config.cookie_secure(),   # yalnızca HTTPS
        samesite="strict",               # başka siteden gelen istekte gönderilmez
    )


@router.get("/state")
def state(request: Request, conn: sqlite3.Connection = Depends(get_db)):
    return {"logged_in": security.session_shop(conn, request) is not None}


@router.post("/setup", status_code=201)
def setup(data: schemas.Setup, request: Request, response: Response,
          conn: sqlite3.Connection = Depends(get_db)):
    """Yeni dükkân ve yöneticisini açar. Kodu yalnızca siteyi işleten bilir."""
    security.hit_limit(conn, f"setup:{security.client_ip(request)}", limit=5, window_sec=900)
    security.hit_limit(conn, "setup:all", limit=30, window_sec=900)
    if not hmac.compare_digest(data.code.encode(), setup_code.get().encode()):
        raise HTTPException(403, "Dükkân açma kodu yanlış.")
    password_hash = security.hash_password(data.password)
    with transaction(conn):
        if conn.execute("SELECT 1 FROM admins WHERE username = ?", (data.username,)).fetchone():
            raise HTTPException(409, "Bu kullanıcı adı alınmış.")
        shop_id = shops.create(conn, data.shop_name, data.area, [data.barber_name])
        conn.execute("INSERT INTO admins (shop_id, username, password_hash) VALUES (?, ?, ?)",
                     (shop_id, data.username, password_hash))
        token = security.create_session(conn, shop_id)
    _set_cookie(response, token)
    return {"ok": True}


@router.post("/login")
def login(data: schemas.Login, request: Request, response: Response,
          conn: sqlite3.Connection = Depends(get_db)):
    ip = security.client_ip(request)
    key = f"login:{ip}"
    security.hit_limit(conn, key, limit=5, window_sec=900)
    security.hit_limit(conn, "login:all", limit=50, window_sec=900)  # çok adresten saldırıya karşı
    admin = conn.execute("SELECT * FROM admins WHERE username = ?", (data.username,)).fetchone()
    # Kullanıcı adı yanlış olsa da parola kontrolü yapılır ki süreden anlaşılmasın.
    stored = admin["password_hash"] if admin else security.hash_password("yok")
    password_ok = security.verify_password(data.password, stored)
    if not (admin and password_ok):
        raise HTTPException(401, "Kullanıcı adı veya parola yanlış.")
    security.clear_limit(conn, key)
    _set_cookie(response, security.create_session(conn, admin["shop_id"]))
    return {"ok": True}


@admin_only.post("/logout")
def logout(request: Request, response: Response, conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("DELETE FROM sessions WHERE token_hash = ?",
                 (security.token_hash(request.cookies[security.COOKIE]),))
    response.delete_cookie(security.COOKIE)
    return {"ok": True}


@admin_only.post("/password")
def change_password(data: schemas.PasswordChange, request: Request, response: Response,
                    shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    security.hit_limit(conn, f"pw:{security.client_ip(request)}", limit=5, window_sec=900)
    admin = conn.execute("SELECT * FROM admins WHERE shop_id = ?", (shop_id,)).fetchone()
    if not security.verify_password(data.current, admin["password_hash"]):
        raise HTTPException(403, "Şimdiki parola yanlış.")
    new_hash = security.hash_password(data.new)
    with transaction(conn):
        conn.execute("UPDATE admins SET password_hash = ? WHERE shop_id = ?", (new_hash, shop_id))
        conn.execute("DELETE FROM sessions WHERE shop_id = ?", (shop_id,))  # diğer cihazlar çıkar
        token = security.create_session(conn, shop_id)
    _set_cookie(response, token)
    return {"ok": True}


# Bir randevu hangi dükkânın? Berberi üzerinden bulunur.
OWN = "barber_id IN (SELECT id FROM barbers WHERE shop_id = ?)"


@admin_only.get("/appointments")
def appointments(day: date, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute(
        "SELECT a.*, b.name AS barber_name FROM appointments a JOIN barbers b ON b.id = a.barber_id "
        "WHERE b.shop_id = ? AND a.day = ? ORDER BY a.start_min, b.id", (shop_id, day.isoformat())).fetchall()
    return {"items": [{
        "id": r["id"], "time": hhmm(r["start_min"]), "end": hhmm(r["end_min"]),
        "name": r["customer_name"], "phone": r["customer_phone"], "service": r["service_name"],
        "price": r["price"], "barber": r["barber_name"], "status": r["status"],
    } for r in rows], "today": config.now().date().isoformat(), "summary": stats.summarize(rows)}


@admin_only.get("/calendar")
def calendar_month(month: str | None = None, shop_id: int = Shop,
                   conn: sqlite3.Connection = Depends(get_db)):
    # Takvim bilerek kısıtlı: geçen ay, bu ay, gelecek ay; ad ve telefon gönderilmez.
    today = config.now().date()
    allowed = [stats.shift_month(today, offset) for offset in (-1, 0, 1)]
    month = month or allowed[1]
    if month not in allowed:
        raise HTTPException(404, "Takvimde yalnızca geçen ay, bu ay ve gelecek ay görülebilir.")
    rows = conn.execute(
        f"SELECT day, status, service_name, price FROM appointments "
        f"WHERE {OWN} AND substr(day, 1, 7) = ? AND status <> 'iptal'", (shop_id, month)).fetchall()
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["day"]] = counts.get(r["day"], 0) + 1
    position = allowed.index(month)
    return {
        "month": month, "today": today.isoformat(), "counts": counts,
        "prev": allowed[position - 1] if position > 0 else None,
        "next": allowed[position + 1] if position < 2 else None,
        "summary": stats.summarize(rows),
    }


@admin_only.post("/appointments/{appointment_id}/status")
def set_status(appointment_id: int, data: schemas.StatusChange, shop_id: int = Shop,
               conn: sqlite3.Connection = Depends(get_db)):
    # Yalnızca 'aktif' randevu değişir; iptal edilen geri açılamaz (saat başkasına verilmiş olabilir).
    cur = conn.execute(
        f"UPDATE appointments SET status = ? WHERE id = ? AND status = 'aktif' AND {OWN}",
        (data.status, appointment_id, shop_id))
    if cur.rowcount == 0:
        raise HTTPException(409, "Bu randevu zaten kapatılmış. Sayfayı yenileyin.")
    return {"ok": True}


@admin_only.get("/settings")
def settings(shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    return {
        "shop": dict(conn.execute("SELECT name, area, phone FROM shops WHERE id = ?", (shop_id,)).fetchone()),
        "services": [dict(r) for r in conn.execute(
            "SELECT id, name, minutes, price FROM services WHERE shop_id = ? AND active = 1 ORDER BY id",
            (shop_id,))],
        "barbers": [dict(r) for r in conn.execute(
            "SELECT id, name FROM barbers WHERE shop_id = ? AND active = 1 ORDER BY id", (shop_id,))],
        "hours": [dict(r) for r in conn.execute(
            "SELECT weekday, is_open, open_min, close_min FROM hours WHERE shop_id = ? ORDER BY weekday",
            (shop_id,))],
    }


@admin_only.put("/shop")
def update_shop(data: schemas.ShopInfo, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("UPDATE shops SET name = ?, area = ?, phone = ? WHERE id = ?",
                 (data.name, data.area, data.phone, shop_id))
    return {"ok": True}


@admin_only.post("/services", status_code=201)
def add_service(data: schemas.Service, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("INSERT INTO services (shop_id, name, minutes, price) VALUES (?, ?, ?, ?)",
                 (shop_id, data.name, data.minutes, data.price))
    return {"ok": True}


@admin_only.put("/services/{item_id}")
def update_service(item_id: int, data: schemas.Service, shop_id: int = Shop,
                   conn: sqlite3.Connection = Depends(get_db)):
    cur = conn.execute(
        "UPDATE services SET name = ?, minutes = ?, price = ? WHERE id = ? AND shop_id = ? AND active = 1",
        (data.name, data.minutes, data.price, item_id, shop_id))
    if cur.rowcount == 0:
        raise HTTPException(404, "Hizmet bulunamadı.")
    return {"ok": True}


@admin_only.post("/barbers", status_code=201)
def add_barber(data: schemas.Barber, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    conn.execute("INSERT INTO barbers (shop_id, name) VALUES (?, ?)", (shop_id, data.name))
    return {"ok": True}


def _deactivate(conn: sqlite3.Connection, table: str, item_id: int, shop_id: int) -> None:
    # table adı kullanıcıdan gelmez; aşağıdaki iki sabit değerden biridir.
    with transaction(conn):
        if not conn.execute(f"SELECT 1 FROM {table} WHERE id = ? AND shop_id = ? AND active = 1",
                            (item_id, shop_id)).fetchone():
            raise HTTPException(404, "Kayıt bulunamadı.")
        left = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE shop_id = ? AND active = 1 AND id <> ?",
                            (shop_id, item_id)).fetchone()[0]
        if left == 0:
            raise HTTPException(409, "En az bir tane kalmalı.")
        conn.execute(f"UPDATE {table} SET active = 0 WHERE id = ?", (item_id,))


@admin_only.delete("/services/{item_id}")
def delete_service(item_id: int, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    _deactivate(conn, "services", item_id, shop_id)
    return {"ok": True}


@admin_only.delete("/barbers/{item_id}")
def delete_barber(item_id: int, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    waiting = conn.execute(
        f"SELECT COUNT(*) FROM appointments WHERE barber_id = ? AND {OWN} AND status = 'aktif' AND day >= ?",
        (item_id, shop_id, config.now().date().isoformat())).fetchone()[0]
    if waiting:
        raise HTTPException(409, f"Bu berberin {waiting} açık randevusu var. Önce onları kapatın.")
    _deactivate(conn, "barbers", item_id, shop_id)
    return {"ok": True}


@admin_only.put("/hours")
def update_hours(data: schemas.Hours, shop_id: int = Shop, conn: sqlite3.Connection = Depends(get_db)):
    if sorted(d.weekday for d in data.days) != list(range(7)):
        raise HTTPException(422, "Haftanın yedi günü de gönderilmeli.")
    if any(d.open_min >= d.close_min for d in data.days):
        raise HTTPException(422, "Kapanış saati açılıştan sonra olmalı.")
    with transaction(conn):
        conn.executemany(
            "UPDATE hours SET is_open = ?, open_min = ?, close_min = ? WHERE shop_id = ? AND weekday = ?",
            [(int(d.is_open), d.open_min, d.close_min, shop_id, d.weekday) for d in data.days])
    return {"ok": True}
