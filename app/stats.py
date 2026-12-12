"""Ciro ve kesim istatistiği. Saf Python: veritabanından gelen satırları toplar."""
from datetime import date


def summarize(rows) -> dict:
    """rows: status, service_name, price alanları olan randevular.

    Ciro yalnızca 'geldi' olanlardan hesaplanır (işi yapılmış randevu).
    'aktif' olanlar henüz gerçekleşmediği için ayrı, 'bekleyen' olarak gösterilir.
    """
    revenue = expected = done = 0
    services: dict[str, dict] = {}
    for row in rows:
        if row["status"] == "aktif":
            expected += row["price"]
        if row["status"] != "geldi":
            continue
        revenue += row["price"]
        done += 1
        item = services.setdefault(row["service_name"], {"name": row["service_name"], "count": 0, "total": 0})
        item["count"] += 1
        item["total"] += row["price"]
    ordered = sorted(services.values(), key=lambda s: (-s["count"], s["name"]))
    return {"revenue": revenue, "expected": expected, "done": done, "services": ordered}


def shift_month(day: date, amount: int) -> str:
    """Ayı ileri/geri kaydırır, 'YYYY-MM' döndürür."""
    index = day.year * 12 + day.month - 1 + amount
    return f"{index // 12:04d}-{index % 12 + 1:02d}"
