from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import AccountSnapshot, MarketBar, Position
from .sample_data import load_sample_account, load_sample_market


def load_account_snapshot(path: str | Path, fallback_account_id: str, fallback_cash: float, use_sample_if_missing: bool) -> AccountSnapshot:
    snapshot_path = Path(path)
    if snapshot_path.exists():
        raw = json.loads(snapshot_path.read_text(encoding="utf-8-sig"))
        positions = [Position(**item) for item in raw.get("positions", [])]
        return AccountSnapshot(
            account_id=raw.get("account_id", fallback_account_id),
            cash=float(raw.get("cash", fallback_cash)),
            positions=positions,
        )

    if use_sample_if_missing:
        return load_sample_account(account_id=fallback_account_id, initial_cash=fallback_cash)

    raise FileNotFoundError(f"account snapshot not found: {snapshot_path}")


def save_account_snapshot(path: str | Path, snapshot: AccountSnapshot) -> Path:
    snapshot_path = Path(path)
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "account_id": snapshot.account_id,
        "cash": round(snapshot.cash, 2),
        "positions": [
            {
                "symbol": position.symbol,
                "quantity": position.quantity,
                "available_quantity": position.available_quantity,
                "last_price": position.last_price,
            }
            for position in snapshot.positions
        ],
    }
    snapshot_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return snapshot_path


def load_market_snapshot(path: str | Path, use_sample_if_missing: bool) -> list[MarketBar]:
    snapshot_path = Path(path)
    if snapshot_path.exists():
        with snapshot_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            return [
                MarketBar(
                    symbol=row["symbol"],
                    close=float(row["close"]),
                    prev_close=float(row["prev_close"]),
                    score=float(row["score"]),
                    tradable=_parse_bool(row.get("tradable", "true")),
                )
                for row in reader
            ]

    if use_sample_if_missing:
        return load_sample_market()

    raise FileNotFoundError(f"market snapshot not found: {snapshot_path}")


def _parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}
