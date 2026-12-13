"""Uygulamanın giriş noktası: parçaları birleştirir."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import panel, public, setup_code, shops
from .db import connect, init_db, transaction

STATIC = Path(__file__).parent / "static"

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    conn = connect()
    with transaction(conn):
        shops.seed_demo(conn)
    conn.close()
    setup_code.announce()
    yield


app = FastAPI(title="Berber Randevu", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect(request: Request, call_next):
    # CSRF koruması: veri değiştiren istek, yalnızca kendi sayfamızın ekleyebildiği başlığı taşımalı.
    if request.method not in ("GET", "HEAD") and request.headers.get("x-requested-with") != "randevu":
        response = JSONResponse({"detail": "İstek reddedildi."}, status_code=403)
    else:
        response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    # API cevabı hiç saklanmaz. Sayfa dosyaları saklanabilir ama her açılışta güncel mi diye sorulur;
    # yoksa güncelleme sonrası tarayıcı eski HTML'i yeni stille karıştırabilir.
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def turkish_validation_error(request: Request, exc: RequestValidationError):
    # Gelen değerleri (parola dahil) geri yansıtmadan, anlaşılır bir cümle döner.
    names = {"password": "Parola en az 10 karakter olmalı.", "new": "Yeni parola en az 10 karakter olmalı.",
             "phone": "Telefon numarasını kontrol edin.", "name": "Ad en az 2 harf olmalı.", "shop_name": "Dükkân adı en az 2 harf olmalı.",
             "barber_name": "Berber adı en az 2 harf olmalı.",
             "username": "Kullanıcı adı en az 3 karakter olmalı."}
    field = str(exc.errors()[0]["loc"][-1])
    return JSONResponse({"detail": names.get(field, "Bilgileri kontrol edin.")}, status_code=422)


app.include_router(public.router)
app.include_router(panel.router)
app.include_router(panel.admin_only)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/randevu")
def my_appointment():
    return FileResponse(STATIC / "randevu.html")


@app.get("/panel")
def panel_page():
    return FileResponse(STATIC / "panel.html")


@app.get("/saglik")
def health():
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")
