from __future__ import annotations

from pathlib import Path
import pandas as pd

from .config import (
    BUCKET_BINS,
    BUCKET_LABELS,
    LIVE_CSV,
    REQUIRED_COLUMNS,
    SEED_CSV,
    is_holiday_like,
)


def _read_single_csv(path: Path, source: str) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()

    df = pd.read_csv(path, parse_dates=["route_date", "measured_at"])
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"{path}: не хватает колонок {sorted(missing)}")

    df = df.dropna(subset=["flight_id", "direction_id", "route_date", "measured_at", "price"]).copy()
    df["flight_id"] = pd.to_numeric(df["flight_id"], errors="coerce")
    df["direction_id"] = pd.to_numeric(df["direction_id"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df = df.dropna(subset=["flight_id", "direction_id", "price"]).copy()

    df["flight_id"] = df["flight_id"].astype(int)
    df["direction_id"] = df["direction_id"].astype(int)
    df = df[df["price"] > 0].copy()

    df["days_before"] = (df["route_date"] - df["measured_at"]).dt.days
    df = df[df["days_before"] >= 0].copy()
    if df.empty:
        return df

    # Один дневной минимум на (направление, дата вылета, дата замера).
    daily = (
        df.groupby(["direction_id", "route_date", "measured_at", "days_before"], as_index=False)["price"]
        .min()
    )
    daily["bucket"] = pd.cut(
        daily["days_before"],
        bins=BUCKET_BINS,
        labels=BUCKET_LABELS,
    ).astype(str)
    daily["month"] = daily["route_date"].dt.month
    daily["weekday"] = daily["route_date"].dt.weekday
    daily["is_holiday_like"] = daily["route_date"].dt.date.map(is_holiday_like)
    daily["source"] = source
    return daily


def load_combined_history(
    seed_path: Path = SEED_CSV,
    live_path: Path = LIVE_CSV,
    live_window_days: int = 180,
) -> pd.DataFrame:
    seed_df = _read_single_csv(seed_path, source="seed")
    live_df = _read_single_csv(live_path, source="live")

    if not live_df.empty and live_window_days > 0:
        cutoff = live_df["measured_at"].max() - pd.Timedelta(days=live_window_days)
        live_df = live_df[live_df["measured_at"] >= cutoff].copy()

    frames = [frame for frame in (seed_df, live_df) if not frame.empty]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def pick_direction_history(
    df: pd.DataFrame,
    direction_id: int,
    min_live_rows: int = 300,
    min_live_buckets: int = 4,
) -> tuple[pd.DataFrame, str]:
    """
    Возвращает (таблица, режим):
    - live_only: живых замеров достаточно, синтетику отключаем
    - blended: живые замеры подменяют только те корзины, где их уже >= 20
    - seed_only: пока опираемся на архив 2025 года
    """
    if df.empty:
        return df, "empty"

    sub = df[df["direction_id"] == direction_id]
    live = sub[sub["source"] == "live"]
    seed = sub[sub["source"] == "seed"]

    if live.empty:
        return seed, "seed_only"

    live_bucket_counts = live.groupby("bucket").size()
    mature_buckets = set(live_bucket_counts[live_bucket_counts >= 20].index)

    if len(live) >= min_live_rows and len(mature_buckets) >= min_live_buckets:
        return live, "live_only"

    if mature_buckets and not seed.empty:
        blended = pd.concat(
            [live, seed[~seed["bucket"].isin(mature_buckets)]],
            ignore_index=True,
        )
        return blended, "blended"

    return seed if not seed.empty else live, "seed_only" if not seed.empty else "live_only"
