import sqlite3
import threading
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import config, security
from app.db import connect
from app.main import app

from .conftest import HEADERS, NOW, setup_body

TODAY = NOW.date().isoformat()


def book(client, start=540, phone="0533 111 22 33", day=TODAY, service=1, barber=1):
    return client.post("/api/appointments", json={
        "service_id": service, "barber_id": barber, "day": day,
        "start_min": start, "name": "Mehmet", "phone": phone})


def slot_starts(client, day=TODAY, service=1):
    r = client.get("/api/slots", params={"service_id": service, "barber_id": 1, "day": day})
    return [s["start_min"] for s in r.json()["slots"]]


# ---------- kurulum ve giriş ----------
def test_kurulumdan_once_dukkan_hazir_degil(client):
    assert client.get("/api/shops").json() == {"demo": False, "shops": []}
    assert client.get("/api/panel/state").json() == {"logged_in": False}


def test_yanlis_kurulum_kodu_reddedilir(client, creds):
    body = setup_body(creds) | {"code": "yanlis"}
    assert client.post("/api/panel/setup", json=body).status_code == 403
    assert client.get("/api/shops").json()["shops"] == []


def test_ayni_kullanici_adiyla_ikinci_dukkan_acilmaz(admin, creds):
    assert admin.post("/api/panel/setup", json=setup_body(creds | {"username": "USTA"})).status_code == 409
    assert len(admin.get("/api/shops").json()["shops"]) == 1


def test_parola_duz_yazi_saklanmaz(admin, creds):
    stored = connect().execute("SELECT password_hash FROM admins").fetchone()[0]
    assert creds["password"] not in stored
    assert security.verify_password(creds["password"], stored)
    assert not security.verify_password(creds["password"] + "x", stored)


def test_cerez_guvenli_bayraklarla_gelir(client, creds):
    cookie = client.post("/api/panel/setup", json=setup_body(creds)).headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie


def test_kisa_parola_reddedilir_ve_geri_yansitilmaz(client, creds):
    r = client.post("/api/panel/setup", json=setup_body(creds | {"password": "kisa123"}))
    assert r.status_code == 422
    assert "kisa123" not in r.text


def test_cikis_sonrasi_eski_cerez_gecersiz(admin):
    old = admin.cookies.get("oturum")
    assert admin.post("/api/panel/logout").status_code == 200
    admin.cookies.set("oturum", old)
    assert admin.get("/api/panel/settings").status_code == 401


def test_giris_denemeleri_sinirli(admin, creds):
    admin.cookies.clear()
    wrong = creds | {"password": "yanlis-parola-1"}
    codes = [admin.post("/api/panel/login", json=wrong).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    # Sınır dolunca doğru parola da beklemek zorunda
    assert admin.post("/api/panel/login", json=creds).status_code == 429


def test_dogru_giris_sayaci_sifirlar(admin, creds):
    wrong = creds | {"password": "yanlis-parola-1"}
    for _ in range(4):
        admin.post("/api/panel/login", json=wrong)
    assert admin.post("/api/panel/login", json=creds).status_code == 200
    assert admin.post("/api/panel/login", json=wrong).status_code == 401


def test_panel_adresleri_giris_ister(admin):
    admin.cookies.clear()
    assert admin.get("/api/panel/settings").status_code == 401
    assert admin.get("/api/panel/appointments", params={"day": TODAY}).status_code == 401
    assert admin.post("/api/panel/barbers", json={"name": "Veli"}).status_code == 401
    assert admin.delete("/api/panel/services/1").status_code == 401


def test_parola_degisince_eski_parola_calismaz(admin, creds):
    new = creds["password"] + "-yeni"
    assert admin.post("/api/panel/password", json={"current": "hatali-parola", "new": new}).status_code == 403
    assert admin.post("/api/panel/password", json={"current": creds["password"], "new": new}).status_code == 200
    assert admin.get("/api/panel/settings").status_code == 200
    assert admin.post("/api/panel/login", json=creds).status_code == 401
    assert admin.post("/api/panel/login", json=creds | {"password": new}).status_code == 200


def test_baslik_olmadan_veri_degistirilemez(admin):
    bare = TestClient(app, base_url="https://testserver")
    bare.cookies = admin.cookies
    assert bare.post("/api/panel/barbers", json={"name": "Veli"}).status_code == 403


def test_guvenlik_basliklari(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-frame-options"] == "DENY"
    assert client.get("/docs").status_code == 404


def test_sayfalar_ve_dosyalar_acilir(client):
    for path in ["/", "/panel", "/randevu", "/saglik", "/static/style.css",
                 "/static/ortak.js", "/static/musteri.js", "/static/panel.js", "/static/randevu.js"]:
        assert client.get(path).status_code == 200, path


# ---------- randevu ----------
def test_randevu_al_saat_dolsun_panelde_gorunsun(admin):
    assert 540 in slot_starts(admin)
    assert book(admin).status_code == 201
    assert 540 not in slot_starts(admin) and 555 not in slot_starts(admin)
    assert 570 in slot_starts(admin)
    [item] = admin.get("/api/panel/appointments", params={"day": TODAY}).json()["items"]
    assert (item["time"], item["end"], item["phone"]) == ("09:00", "09:30", "05331112233")


def test_cakisan_randevu_reddedilir(admin):
    assert book(admin).status_code == 201
    assert book(admin, start=555, phone="05332223344").status_code == 409


def test_veritabani_da_cakismayi_reddeder(admin):
    book(admin)
    with pytest.raises(sqlite3.IntegrityError, match="overlap"):
        connect().execute(
            "INSERT INTO appointments (barber_id, service_id, service_name, price, day, start_min, end_min,"
            " customer_name, customer_phone, token_hash, created_at)"
            " VALUES (1, 1, 'x', 1, ?, 550, 580, 'x', 'x', 'baska', 'x')", (TODAY,))


def test_ayni_anda_iki_istek_tek_randevu(admin):
    results = []
    def go(phone):
        with TestClient(app, base_url="https://testserver", headers=HEADERS) as c:
            results.append(book(c, phone=phone).status_code)
    threads = [threading.Thread(target=go, args=(f"0533000000{i}",)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 409, 409, 409, 409]


@pytest.mark.parametrize("kwargs", [
    {"start": 500},                                              # açılmadan önce
    {"start": 1125},                                             # kapanışı aşıyor
    {"start": 547},                                              # 15 dakikaya uymuyor
    {"day": (NOW.date() - timedelta(days=1)).isoformat()},       # geçmiş
    {"day": (NOW.date() + timedelta(days=6)).isoformat()},       # pazar
    {"day": (NOW.date() + timedelta(days=30)).isoformat()},      # çok ileri
])
def test_gecersiz_saat_reddedilir(admin, kwargs):
    assert book(admin, **kwargs).status_code == 409


def test_gecersiz_telefon(admin):
    assert book(admin, phone="abc").status_code == 422


def test_telefon_basina_iki_randevu_farkli_yazim_ayni_numara(admin):
    assert book(admin, start=540, phone="0533 111 22 33").status_code == 201
    assert book(admin, start=600, phone="+90 533 111 22 33").status_code == 201
    assert book(admin, start=660, phone="5331112233").status_code == 409


def test_adresten_cok_randevu_sinirlanir(admin):
    codes = [book(admin, start=540 + 30 * i, phone=f"0533999000{i}").status_code for i in range(9)]
    assert codes == [201] * 8 + [429]


def test_musteri_gorur_ve_iptal_eder(admin):
    token = book(admin).json()["token"]
    seen = admin.post("/api/appointments/view", json={"token": token}).json()
    assert seen["status"] == "aktif" and seen["can_cancel"] and seen["time"] == "09:00"
    assert admin.post("/api/appointments/cancel", json={"token": token}).status_code == 200
    assert admin.post("/api/appointments/cancel", json={"token": token}).status_code == 409
    assert 540 in slot_starts(admin)


def test_yanlis_anahtarla_randevu_gorulmez(admin):
    book(admin)
    assert admin.post("/api/appointments/view", json={"token": "x" * 32}).status_code == 404


def test_gecmis_randevu_iptal_edilemez(admin, monkeypatch):
    token = book(admin).json()["token"]
    monkeypatch.setattr(config, "now", lambda: NOW + timedelta(hours=5))
    assert admin.post("/api/appointments/cancel", json={"token": token}).status_code == 409


def test_durum_bir_kez_degisir(admin):
    book(admin)
    url = "/api/panel/appointments/1/status"
    assert admin.post(url, json={"status": "geldi"}).status_code == 200
    assert admin.post(url, json={"status": "iptal"}).status_code == 409
    assert admin.post(url, json={"status": "aktif"}).status_code == 422


# ---------- ayarlar ----------
def test_hizmet_ekle_degistir_sil(admin):
    assert admin.post("/api/panel/services", json={"name": "Yıkama", "minutes": 15, "price": 50}).status_code == 201
    assert admin.put("/api/panel/services/4", json={"name": "Fön", "minutes": 20, "price": 80}).status_code == 200
    assert "Fön" in [s["name"] for s in admin.get("/api/shops/1").json()["services"]]
    assert admin.delete("/api/panel/services/4").status_code == 200
    assert len(admin.get("/api/shops/1").json()["services"]) == 3


def test_son_berber_ve_randevulu_berber_silinemez(admin):
    assert admin.delete("/api/panel/barbers/1").status_code == 409
    admin.post("/api/panel/barbers", json={"name": "Veli"})
    book(admin, barber=2)
    assert admin.delete("/api/panel/barbers/2").status_code == 409
    assert admin.delete("/api/panel/barbers/1").status_code == 200


def test_saatleri_degistir(admin):
    days = [{"weekday": d, "is_open": d == 0, "open_min": 600, "close_min": 720} for d in range(7)]
    assert admin.put("/api/panel/hours", json={"days": days}).status_code == 200
    assert slot_starts(admin) == [600, 615, 630, 645, 660, 675, 690]
    days[0]["close_min"] = 500
    assert admin.put("/api/panel/hours", json={"days": days}).status_code == 422


def test_dukkan_bilgisi(admin):
    assert admin.put("/api/panel/shop", json={"name": "Yeni Ad", "phone": "0392 000 00 00"}).status_code == 200
    assert admin.get("/api/shops/1").json()["name"] == "Yeni Ad"
    assert admin.put("/api/panel/shop", json={"name": "Yeni Ad", "phone": "<script>"}).status_code == 422


def test_vekil_sunucu_arkasinda_gercek_adres_kullanilir(admin, creds, monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    wrong = creds | {"password": "yanlis-parola-1"}
    for _ in range(5):
        admin.post("/api/panel/login", json=wrong, headers={"X-Real-IP": "203.0.113.1"})
    assert admin.post("/api/panel/login", json=wrong, headers={"X-Real-IP": "203.0.113.1"}).status_code == 429
    assert admin.post("/api/panel/login", json=creds, headers={"X-Real-IP": "203.0.113.2"}).status_code == 200


def test_render_basligi_ayarlaninca_sahte_x_real_ip_ise_yaramaz(admin, creds, monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("CLIENT_IP_HEADER", "cf-connecting-ip")
    wrong = creds | {"password": "yanlis-parola-1"}
    for i in range(5):
        admin.post("/api/panel/login", json=wrong,
                   headers={"CF-Connecting-IP": "203.0.113.1", "X-Real-IP": f"198.51.100.{i}"})
    blocked = admin.post("/api/panel/login", json=wrong,
                         headers={"CF-Connecting-IP": "203.0.113.1", "X-Real-IP": "198.51.100.99"})
    assert blocked.status_code == 429


# ---------- ciro, istatistik, takvim ----------
def mark(client, appointment_id, status):
    return client.post(f"/api/panel/appointments/{appointment_id}/status", json={"status": status})


def day_summary(client):
    return client.get("/api/panel/appointments", params={"day": TODAY}).json()["summary"]


def test_ciro_yalnizca_gelen_musteriden(admin):
    book(admin, start=540, phone="05330000001", service=1)   # 300 TL
    book(admin, start=600, phone="05330000002", service=1)   # 300 TL
    book(admin, start=660, phone="05330000003", service=2)   # 150 TL
    book(admin, start=720, phone="05330000004", service=3)   # 400 TL
    assert day_summary(admin) == {"revenue": 0, "expected": 1150, "done": 0, "services": []}
    mark(admin, 1, "geldi")
    mark(admin, 2, "geldi")
    mark(admin, 3, "gelmedi")
    mark(admin, 4, "iptal")
    assert day_summary(admin) == {
        "revenue": 600, "expected": 0, "done": 2,
        "services": [{"name": "Saç kesimi", "count": 2, "total": 600}]}


def test_fiyat_degisince_gecmis_ciro_degismez(admin):
    book(admin)
    mark(admin, 1, "geldi")
    admin.put("/api/panel/services/1", json={"name": "Saç kesimi", "minutes": 30, "price": 999})
    assert day_summary(admin)["revenue"] == 300


def test_takvim_sayilari_verir_kisisel_bilgi_vermez(admin):
    book(admin, start=540, phone="05330000001")
    book(admin, start=600, phone="05330000002")
    mark(admin, 2, "iptal")
    r = admin.get("/api/panel/calendar")
    body = r.json()
    assert body["month"] == "2026-12" and body["counts"] == {TODAY: 1}
    assert (body["prev"], body["next"]) == ("2026-11", "2027-01")
    assert "Mehmet" not in r.text and "0533" not in r.text


def test_takvim_uc_ayla_sinirli_ve_giris_ister(admin):
    assert admin.get("/api/panel/calendar", params={"month": "2026-11"}).json()["prev"] is None
    assert admin.get("/api/panel/calendar", params={"month": "2027-01"}).json()["next"] is None
    assert admin.get("/api/panel/calendar", params={"month": "2026-10"}).status_code == 404
    assert admin.get("/api/panel/calendar", params={"month": "abc"}).status_code == 404
    admin.cookies.clear()
    assert admin.get("/api/panel/calendar").status_code == 401


# ---------- birden çok dükkân ----------
@pytest.fixture
def second(admin, creds):
    """İkinci dükkân: berber 2, hizmetler 4-6. Kendi oturumuyla ayrı bir istemci döner."""
    other = TestClient(app, base_url="https://testserver", headers=HEADERS)
    body = setup_body(creds | {"username": "komsu"}) | {"shop_name": "Komşu Berber", "barber_name": "Can"}
    assert other.post("/api/panel/setup", json=body).status_code == 201
    return other


def test_musteri_dukkanlari_gorur_ve_berber_listesi_ayridir(admin, second):
    assert [s["name"] for s in admin.get("/api/shops").json()["shops"]] == ["Deneme Berber", "Komşu Berber"]
    assert [b["name"] for b in admin.get("/api/shops/2").json()["barbers"]] == ["Can"]
    assert admin.get("/api/shops/99").status_code == 404


def test_baska_dukkanin_hizmetiyle_randevu_alinmaz(admin, second):
    assert book(admin, service=4, barber=1).status_code == 404
    assert book(admin, service=1, barber=2).status_code == 404
    assert book(admin, service=4, barber=2).status_code == 201


def test_dukkan_baskasinin_randevusunu_goremez_degistiremez(admin, second):
    book(admin)
    assert second.get("/api/panel/appointments", params={"day": TODAY}).json()["items"] == []
    assert second.get("/api/panel/calendar").json()["counts"] == {}
    assert mark(second, 1, "iptal").status_code == 409
    assert day_summary(admin)["expected"] == 300


def test_dukkan_baskasinin_ayarlarina_dokunamaz(admin, second):
    admin.post("/api/panel/services", json={"name": "Yıkama", "minutes": 15, "price": 50})   # id 7
    admin.post("/api/panel/barbers", json={"name": "Veli"})                                  # id 3
    assert second.put("/api/panel/services/7", json={"name": "Ele geçti", "minutes": 15, "price": 1}).status_code == 404
    assert second.delete("/api/panel/services/7").status_code == 404
    assert second.delete("/api/panel/barbers/3").status_code == 404
    days = [{"weekday": d, "is_open": False, "open_min": 600, "close_min": 720} for d in range(7)]
    second.put("/api/panel/hours", json={"days": days})
    second.put("/api/panel/shop", json={"name": "Başka Ad", "phone": ""})
    assert slot_starts(admin) and admin.get("/api/shops/1").json()["name"] == "Deneme Berber"
    assert "Yıkama" in [s["name"] for s in admin.get("/api/shops/1").json()["services"]]


def test_parola_degisince_diger_dukkanin_oturumu_kalir(admin, second, creds):
    admin.post("/api/panel/password", json={"current": creds["password"], "new": creds["password"] + "-yeni"})
    assert second.get("/api/panel/settings").status_code == 200


def test_ornek_veri_yalnizca_demo_modunda_ve_yoneticisiz(env, monkeypatch):
    monkeypatch.setenv("DEMO", "1")
    for _ in range(2):   # yeniden başlatınca ikiye katlanmasın
        with TestClient(app, base_url="https://testserver", headers=HEADERS) as c:
            body = c.get("/api/shops").json()
    assert body["demo"] and len(body["shops"]) == 3 and all(s["barbers"] >= 2 for s in body["shops"])
    assert connect().execute("SELECT COUNT(*) FROM admins").fetchone()[0] == 0


def test_sayfalar_her_acilista_tazelik_sorar(client):
    for path in ("/", "/panel", "/static/style.css"):
        assert client.get(path).headers["cache-control"] == "no-cache"
    assert client.get("/api/shops").headers["cache-control"] == "no-store"
