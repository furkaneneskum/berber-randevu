"""Parola unutulursa sunucuda çalıştırılır:  python -m app.reset_password KULLANICI_ADI
Yeni parola ekranda görünmeden sorulur; dükkân, randevular ve ayarlar aynen kalır."""
import getpass
import sys

from . import security
from .db import connect, init_db


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Kullanım: python -m app.reset_password KULLANICI_ADI")
    password = getpass.getpass("Yeni parola (en az 10 karakter): ")
    if len(password) < 10:
        sys.exit("Parola en az 10 karakter olmalı.")
    init_db()
    conn = connect()
    admin = conn.execute("SELECT shop_id FROM admins WHERE username = ?", (sys.argv[1],)).fetchone()
    if admin is None:
        sys.exit("Böyle bir kullanıcı yok.")
    conn.execute("UPDATE admins SET password_hash = ? WHERE shop_id = ?",
                 (security.hash_password(password), admin["shop_id"]))
    conn.execute("DELETE FROM sessions WHERE shop_id = ?", (admin["shop_id"],))
    conn.close()
    print("Parola değiştirildi.")


if __name__ == "__main__":
    main()
