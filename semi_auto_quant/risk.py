from __future__ import annotations

from .config import AccountConfig, RiskConfig
from .models import AccountSnapshot, OrderIntent, RiskDecision


def check_order(
    intent: OrderIntent,
    account: AccountSnapshot,
    account_config: AccountConfig,
    risk_config: RiskConfig,
    approved_count: int,
) -> RiskDecision:
    if intent.symbol in risk_config.blocked_symbols:
        return RiskDecision(allowed=False, reason="blocked_symbol")

    if approved_count >= risk_config.max_orders_per_day:
        return RiskDecision(allowed=False, reason="max_orders_per_day_reached")

    if intent.notional > risk_config.max_order_value:
        return RiskDecision(allowed=False, reason="max_order_value_exceeded")

    if intent.side == "BUY":
        remaining_cash = account.cash - intent.notional
        if remaining_cash < account_config.min_cash_buffer:
            return RiskDecision(allowed=False, reason="cash_buffer_breach")
    else:
        owned = next((p for p in account.positions if p.symbol == intent.symbol), None)
        if owned is None or intent.quantity > owned.available_quantity:
            return RiskDecision(allowed=False, reason="insufficient_sellable_quantity")

    return RiskDecision(allowed=True, reason="allowed", adjusted_intent=intent)
