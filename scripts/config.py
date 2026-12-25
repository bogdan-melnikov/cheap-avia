from __future__ import annotations

from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CSV_HEADER = ["flight_id", "direction_id", "route_date", "measured_at", "price"]
REQUIRED_COLUMNS = set(CSV_HEADER)

SEED_CSV = PROJECT_ROOT / "data" / "flight_price_history_2025.csv"
LIVE_CSV = PROJECT_ROOT / "data" / "flight_price_history_live.csv"

DIRECTIONS: dict[int, tuple[str, str]] = {
    1: ("MOW", "LED"),
    2: ("LED", "MOW"),
}

CARRIER_SLOT: dict[int, dict[str, int]] = {
    1: {"DP": 101, "5N": 102, "SU": 103},
    2: {"DP": 201, "5N": 202, "SU": 203},
}

FALLBACK_SLOT: dict[int, int] = {
    1: 102,
    2: 202,
}

BUCKET_BINS = [-1, 3, 7, 14, 30, 60, 10_000]
BUCKET_LABELS = ["0-3", "4-7", "8-14", "15-30", "31-60", "61+"]
BUCKET_REP_DAYS: dict[str, int] = {
    "0-3": 2,
    "4-7": 5,
    "8-14": 11,
    "15-30": 22,
    "31-60": 45,
    "61+": 60,
}

HOLIDAYS_BY_YEAR: dict[int, set[date]] = {
    2025: {
        date(2025, 1, 1), date(2025, 1, 2), date(2025, 1, 3), date(2025, 1, 4),
        date(2025, 1, 5), date(2025, 1, 6), date(2025, 1, 7), date(2025, 1, 8),
        date(2025, 2, 22), date(2025, 2, 23),
        date(2025, 3, 8), date(2025, 3, 9),
        date(2025, 5, 1), date(2025, 5, 2), date(2025, 5, 3), date(2025, 5, 4),
        date(2025, 5, 8), date(2025, 5, 9), date(2025, 5, 10), date(2025, 5, 11),
        date(2025, 6, 12), date(2025, 6, 13), date(2025, 6, 14), date(2025, 6, 15),
        date(2025, 11, 2), date(2025, 11, 3), date(2025, 11, 4),
        date(2025, 12, 29), date(2025, 12, 30), date(2025, 12, 31),
    },
    2026: {
        date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 4),
        date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7), date(2026, 1, 8),
        date(2026, 1, 9), date(2026, 1, 10), date(2026, 1, 11),
        date(2026, 2, 21), date(2026, 2, 22), date(2026, 2, 23),
        date(2026, 3, 7), date(2026, 3, 8), date(2026, 3, 9),
        date(2026, 5, 1), date(2026, 5, 2), date(2026, 5, 3),
        date(2026, 5, 9), date(2026, 5, 10), date(2026, 5, 11),
        date(2026, 6, 12), date(2026, 6, 13), date(2026, 6, 14),
        date(2026, 11, 4),
        date(2026, 12, 31),
    },
    2027: {
        date(2027, 1, 1), date(2027, 1, 2), date(2027, 1, 3), date(2027, 1, 4),
        date(2027, 1, 5), date(2027, 1, 6), date(2027, 1, 7), date(2027, 1, 8),
        date(2027, 1, 9), date(2027, 1, 10),
        date(2027, 2, 23),
        date(2027, 3, 8),
        date(2027, 5, 1), date(2027, 5, 9),
        date(2027, 6, 12),
        date(2027, 11, 4),
        date(2027, 12, 31),
    },
}


def is_holiday_like(d: date) -> bool:
    holidays = (
        HOLIDAYS_BY_YEAR.get(d.year - 1, set())
        | HOLIDAYS_BY_YEAR.get(d.year, set())
        | HOLIDAYS_BY_YEAR.get(d.year + 1, set())
    )
    return d in holidays or any(abs((d - h).days) == 1 for h in holidays)
