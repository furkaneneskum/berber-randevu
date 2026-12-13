"""Yeni dükkân açma ve gösterim için örnek dükkânlar."""
import sqlite3

from . import config

DEFAULT_SERVICES = [("Saç kesimi", 30, 300), ("Sakal tıraşı", 15, 150), ("Saç ve sakal", 45, 400)]

# Adlar uydurmadır; telefon bilerek boş, kimsenin gerçek numarası görünmesin.
DEMO_SHOPS = [
    ("Köşe Berber", "Dereboyu", ["Ali", "Mert", "Hasan"],
     [("Saç kesimi", 30, 350), ("Sakal tıraşı", 15, 150), ("Saç ve sakal", 45, 450), ("Çocuk tıraşı", 30, 250)]),
    ("Sur İçi Erkek Kuaförü", "Arasta", ["Kemal", "Emre"],
     [("Saç kesimi", 30, 300), ("Sakal tıraşı", 30, 180), ("Saç yıkama ve fön", 15, 100)]),
    ("Kampüs Berberi", "Yakın Doğu Bulvarı", ["Deniz", "Burak"],
     [("Öğrenci saç kesimi", 30, 250), ("Sakal düzeltme", 15, 100), ("Saç ve sakal", 45, 320)]),
]


def create(conn: sqlite3.Connection, name: str, area: str, barbers: list[str],
           services=DEFAULT_SERVICES) -> int:
    """Dükkânı berber, hizmet ve saatleriyle birlikte yazar. Çağıran işlem (transaction) açar."""
    shop_id = conn.execute("INSERT INTO shops (name, area) VALUES (?, ?)", (name, area)).lastrowid
    conn.executemany("INSERT INTO barbers (shop_id, name) VALUES (?, ?)", [(shop_id, b) for b in barbers])
    conn.executemany("INSERT INTO services (shop_id, name, minutes, price) VALUES (?, ?, ?, ?)",
                     [(shop_id, *s) for s in services])
    # Pazartesi-Cumartesi 09:00-19:00, Pazar kapalı
    conn.executemany("INSERT INTO hours VALUES (?, ?, ?, ?, ?)",
                     [(shop_id, d, int(d != 6), 540, 1140) for d in range(7)])
    return shop_id


def seed_demo(conn: sqlite3.Connection) -> None:
    """DEMO=1 ise ve hiç dükkân yoksa örnekleri yükler. Yönetici hesabı OLUŞTURMAZ."""
    if config.demo() and not conn.execute("SELECT 1 FROM shops").fetchone():
        for name, area, barbers, services in DEMO_SHOPS:
            create(conn, name, area, barbers, services)
