"""Ortama göre değişen ayarlar. Gizli değerler koda yazılmaz, ortam değişkeninden okunur."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo


def db_path() -> str:
    return os.environ.get("DB_PATH", "randevu.db")


def cookie_secure() -> bool:
    # Varsayılan: çerez yalnızca HTTPS ile gider. Yalnızca yerel denemede kapatılır.
    return os.environ.get("COOKIE_SECURE", "1") != "0"


def trust_proxy() -> bool:
    # Uygulama bir vekil sunucunun (Render gibi) arkasındaysa 1 yapılır.
    return os.environ.get("TRUST_PROXY", "0") == "1"


def client_ip_header() -> str:
    # Vekil sunucunun gerçek ziyaretçi adresini yazdığı başlık. Sağlayıcıya göre değişir.
    return os.environ.get("CLIENT_IP_HEADER", "x-real-ip")


def demo() -> bool:
    # Gösterim sitesi: açılışta örnek dükkânlar yüklenir.
    return os.environ.get("DEMO", "0") == "1"


def now() -> datetime:
    """Dükkânın saat dilimindeki şu an (saat dilimi bilgisi olmadan)."""
    zone = ZoneInfo(os.environ.get("SHOP_TZ", "Asia/Nicosia"))
    return datetime.now(zone).replace(tzinfo=None)


SLOT_STEP_MIN = 15          # Saat seçenekleri 15 dakikada bir
BOOKING_DAYS = 14           # Kaç gün sonrasına kadar randevu alınabilir
MAX_ACTIVE_PER_PHONE = 2    # Bir telefonla en fazla kaç ileri tarihli randevu
SESSION_DAYS = 7
