from __future__ import annotations

import argparse
import json
from datetime import date

from .buy_window import evaluate_purchase
from .history_store import load_combined_history


def main() -> None:
    parser = argparse.ArgumentParser(description="Оценка цены и окна покупки MOW <-> LED")
    parser.add_argument("--direction", type=int, choices=[1, 2], required=True)
    parser.add_argument("--date", type=date.fromisoformat, required=True, help="YYYY-MM-DD")
    parser.add_argument("--price", type=int, default=None)
    args = parser.parse_args()

    history = load_combined_history()
    result = evaluate_purchase(
        history_df=history,
        direction_id=args.direction,
        target_date=args.date,
        current_price=args.price,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
