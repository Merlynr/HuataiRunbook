from __future__ import annotations

from .models import AccountSnapshot, MarketBar, Position


def load_sample_account(account_id: str, initial_cash: float) -> AccountSnapshot:
    positions = [
        Position(symbol="600519.SH", quantity=0, available_quantity=0, last_price=1680.0),
        Position(symbol="000001.SZ", quantity=500, available_quantity=500, last_price=12.2),
    ]
    used_value = sum(position.market_value for position in positions)
    cash = max(initial_cash - used_value, 0)
    return AccountSnapshot(account_id=account_id, cash=cash, positions=positions)


def load_sample_market() -> list[MarketBar]:
    return [
        MarketBar(symbol="600519.SH", close=1680.0, prev_close=1660.0, score=0.79),
        MarketBar(symbol="002594.SZ", close=215.2, prev_close=209.4, score=0.74),
        MarketBar(symbol="300750.SZ", close=188.5, prev_close=191.0, score=0.58),
        MarketBar(symbol="601318.SH", close=52.1, prev_close=51.8, score=0.47),
        MarketBar(symbol="000333.SZ", close=61.0, prev_close=60.1, score=0.66),
    ]
