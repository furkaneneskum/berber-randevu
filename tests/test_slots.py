from datetime import date, datetime

from app.slots import day_is_bookable, free_starts, hhmm


def test_bos_gunde_son_randevu_kapanisa_sigar():
    assert free_starts(540, 600, 30, []) == [540, 555, 570]


def test_dolu_araliga_denk_gelenler_elenir():
    # 09:30-10:00 dolu; 30 dakikalık iş 09:00'da ve 10:00'da başlayabilir
    assert free_starts(540, 630, 30, [(570, 600)]) == [540, 600]


def test_gecmis_saatler_elenir():
    assert free_starts(540, 600, 15, [], not_before=570) == [570, 585]


def test_randevu_penceresi():
    now = datetime(2026, 12, 14, 8, 0)
    assert day_is_bookable(date(2026, 12, 14), now)
    assert day_is_bookable(date(2026, 12, 27), now)
    assert not day_is_bookable(date(2026, 12, 28), now)
    assert not day_is_bookable(date(2026, 12, 13), now)


def test_saat_yazimi():
    assert hhmm(545) == "09:05"
