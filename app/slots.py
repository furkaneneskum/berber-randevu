"""Boş saatleri hesaplayan kurallar. Web'den bağımsız, o yüzden test etmesi kolay."""
from datetime import date, datetime, timedelta

from . import config


def free_starts(open_min: int, close_min: int, duration: int,
                busy: list[tuple[int, int]], not_before: int = 0,
                step: int = config.SLOT_STEP_MIN) -> list[int]:
    """Verilen süreye sığan başlangıç dakikalarını döndürür.

    İki aralık [a, b) ve [c, d) ancak a < d ve c < b ise çakışır.
    """
    result = []
    start = open_min
    while start + duration <= close_min:
        end = start + duration
        if start >= not_before and not any(start < b_end and b_start < end for b_start, b_end in busy):
            result.append(start)
        start += step
    return result


def day_is_bookable(day: date, now: datetime) -> bool:
    return now.date() <= day < now.date() + timedelta(days=config.BOOKING_DAYS)


def hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
