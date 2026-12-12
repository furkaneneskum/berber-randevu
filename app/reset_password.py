"""Parola unutulursa sunucuda çalıştırılır:  python -m app.reset_password
Yönetici hesabını siler; randevular ve ayarlar kalır. Panelden yeniden kurulum yapılır."""
from .db import connect, init_db


def main() -> None:
    init_db()
    conn = connect()
    conn.execute("DELETE FROM admin")
    conn.execute("DELETE FROM sessions")
    conn.close()
    print("Yönetici silindi. /panel adresinden yeniden kurulum yapın.")


if __name__ == "__main__":
    main()
