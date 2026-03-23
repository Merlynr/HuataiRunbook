from __future__ import annotations

from .config import AccountConfig, StrategyConfig
from .models import AccountSnapshot, MarketBar, OrderIntent, TargetPosition
from .strategy import should_rebalance


def build_order_intents(
    account: AccountSnapshot,
    targets: list[TargetPosition],
    market_by_symbol: dict[str, MarketBar],
    account_config: AccountConfig,
    strategy_config: StrategyConfig,
) -> list[OrderIntent]:
    intents: list[OrderIntent] = []
    positions_by_symbol = {position.symbol: position for position in account.positions}
    equity = account.equity

    for target in targets:
        bar = market_by_symbol[target.symbol]
        target_value = equity * target.target_weight
        if target_value < strategy_config.min_position_value:
            continue

        current_position = positions_by_symbol.get(target.symbol)
        current_value = current_position.market_value if current_position else 0.0
        current_weight = current_value / equity if equity > 0 else 0.0
        if not should_rebalance(current_weight, target.target_weight, strategy_config.rebalance_threshold_pct):
            continue

        delta_value = target_value - current_value
        raw_quantity = int(delta_value / bar.close)
        lot_quantity = normalize_lot(raw_quantity, account_config.lot_size)
        if lot_quantity == 0:
            continue

        side = "BUY" if lot_quantity > 0 else "SELL"
        intents.append(
            OrderIntent(
                symbol=target.symbol,
                side=side,
                quantity=abs(lot_quantity),
                price=bar.close,
                reason=target.reason,
            )
        )

    target_symbols = {target.symbol for target in targets}
    for position in account.positions:
        if position.symbol in target_symbols or position.available_quantity <= 0:
            continue
        current_weight = position.market_value / equity if equity > 0 else 0.0
        if current_weight < strategy_config.rebalance_threshold_pct:
            continue

        sell_qty = normalize_lot(-position.available_quantity, account_config.lot_size)
        if sell_qty == 0:
            continue
        intents.append(
            OrderIntent(
                symbol=position.symbol,
                side="SELL",
                quantity=abs(sell_qty),
                price=position.last_price,
                reason="not_in_target_book",
            )
        )
    return intents


def normalize_lot(raw_quantity: int, lot_size: int) -> int:
    if raw_quantity == 0:
        return 0
    sign = 1 if raw_quantity > 0 else -1
    lots = abs(raw_quantity) // lot_size
    return sign * lots * lot_size
