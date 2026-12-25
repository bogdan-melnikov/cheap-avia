from __future__ import annotations

from datetime import date, timedelta
import pandas as pd

from .config import BUCKET_LABELS, BUCKET_REP_DAYS, is_holiday_like
from .history_store import pick_direction_history

BUCKET_ORDER = {name: idx for idx, name in enumerate(BUCKET_LABELS)}


def bucket_for_days(days_left: int) -> str:
    if days_left <= 3:
        return "0-3"
    if days_left <= 7:
        return "4-7"
    if days_left <= 14:
        return "8-14"
    if days_left <= 30:
        return "15-30"
    if days_left <= 60:
        return "31-60"
    return "61+"


def _select_cohort(
    df: pd.DataFrame,
    target_date: date,
    holiday_like: bool,
    min_per_bucket: int,
) -> tuple[pd.DataFrame, str]:
    candidates = [
        (
            "holiday+month+weekday",
            df[
                (df["is_holiday_like"] == holiday_like)
                & (df["month"] == target_date.month)
                & (df["weekday"] == target_date.weekday())
            ],
        ),
        (
            "holiday+month",
            df[(df["is_holiday_like"] == holiday_like) & (df["month"] == target_date.month)],
        ),
        ("holiday", df[df["is_holiday_like"] == holiday_like]),
        ("direction_only", df),
    ]

    for level, subset in candidates:
        if subset.empty:
            continue
        counts = subset.groupby("bucket").size()
        if len(counts) >= 2 and int(counts.min()) >= min_per_bucket:
            return subset, level

    return df, "direction_only"


def _price_band(price: float, p25: float, p75: float) -> str:
    if price < p25:
        return "cheap"
    if price > p75:
        return "expensive"
    return "normal"


def evaluate_purchase(
    history_df: pd.DataFrame,
    direction_id: int,
    target_date: date,
    current_price: int | None = None,
    today: date | None = None,
    min_per_bucket: int = 15,
    near_best_pct: float = 0.05,
) -> dict:
    today = today or date.today()
    days_left = (target_date - today).days

    if days_left < 0:
        return {
            "action": "past_date",
            "reason": "Дата вылета уже прошла.",
            "target_date": target_date.isoformat(),
            "days_left": days_left,
        }

    dir_df, data_mode = pick_direction_history(history_df, direction_id)
    if dir_df.empty:
        return {
            "action": "low_data",
            "reason": "По направлению пока нет данных.",
            "direction_id": direction_id,
            "target_date": target_date.isoformat(),
            "data_mode": data_mode,
        }

    holiday_like = is_holiday_like(target_date)
    cohort, fallback_level = _select_cohort(dir_df, target_date, holiday_like, min_per_bucket)

    curve = (
        cohort.groupby("bucket")["price"]
        .agg(
            n="count",
            p25=lambda s: s.quantile(0.25),
            p50="median",
            p75=lambda s: s.quantile(0.75),
        )
        .round(0)
        .reset_index()
    )
    curve["order"] = curve["bucket"].map(BUCKET_ORDER)
    curve["rep_days"] = curve["bucket"].map(BUCKET_REP_DAYS)
    curve = curve.sort_values("order", ascending=False).drop(columns=["order"]).reset_index(drop=True)

    ideal_row = curve.loc[curve["p50"].idxmin()]
    ideal_days = int(ideal_row["rep_days"])
    missed_ideal_window = (target_date - timedelta(days=ideal_days)) < today

    reachable = curve[curve["rep_days"] <= max(days_left, 2)]
    if reachable.empty:
        reachable = curve.tail(1)

    best_row = reachable.loc[reachable["p50"].idxmin()]
    best_days = int(best_row["rep_days"])
    best_p50 = float(best_row["p50"])

    good_days = reachable[reachable["p50"] <= best_p50 * (1 + near_best_pct)]["rep_days"].tolist()
    win_start = max(today, target_date - timedelta(days=int(max(good_days))))
    win_end = max(today, target_date - timedelta(days=int(min(good_days))))
    recommended_buy_date = max(today, target_date - timedelta(days=best_days))

    cur_bucket = bucket_for_days(days_left)
    ref_match = curve[curve["bucket"] == cur_bucket]
    if ref_match.empty:
        ref = curve.loc[(curve["rep_days"] - days_left).abs().idxmin()]
    else:
        ref = ref_match.iloc[0]

    ref_p25 = int(ref["p25"])
    ref_p50 = int(ref["p50"])
    ref_p75 = int(ref["p75"])
    ref_n = int(ref["n"])
    band = _price_band(current_price, ref_p25, ref_p75) if current_price is not None else None

    if ref_n < min_per_bucket:
        action = "low_data"
        reason = "Мало сопоставимых замеров — ориентир примерный."
    elif band == "cheap":
        action = "buy_now"
        reason = f"Цена ниже p25 ({ref_p25} ₽) для корзины {ref['bucket']} дн. — можно брать."
    elif missed_ideal_window and band in {"normal", None}:
        action = "buy_now"
        reason = "Дешёвый горизонт уже позади, дальше билеты обычно дорожают."
    elif win_start <= today <= win_end and band != "expensive":
        action = "buy_now"
        reason = "Сейчас идёт расчётное окно покупки без переплаты."
    elif band == "expensive":
        action = "wait" if days_left > 7 else "buy_if_fixed"
        reason = (
            f"Выше p75 ({ref_p75} ₽) для {ref['bucket']} дн. — если дата гибкая, лучше подождать."
            if days_left > 7
            else f"Выше p75 ({ref_p75} ₽), но до вылета {days_left} дн. — ждать рискованно."
        )
    else:
        action = "wait"
        reason = f"Лучшее окно ближе к {recommended_buy_date.isoformat()}."

    return {
        "direction_id": direction_id,
        "target_date": target_date.isoformat(),
        "days_left": days_left,
        "data_mode": data_mode,
        "is_synthetic_baseline": data_mode != "live_only",
        "fallback_level": fallback_level,
        "recommended_buy_date": recommended_buy_date.isoformat(),
        "window_buy_dates": [win_start.isoformat(), win_end.isoformat()],
        "missed_ideal_window": missed_ideal_window,
        "reference_bucket": {
            "bucket": str(ref["bucket"]),
            "n": ref_n,
            "p25": ref_p25,
            "p50": ref_p50,
            "p75": ref_p75,
        },
        "current_price": current_price,
        "price_band": band,
        "action": action,
        "reason": reason,
        "curve": curve.to_dict(orient="records"),
    }
