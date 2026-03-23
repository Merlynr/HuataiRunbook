from __future__ import annotations

from .config import StrategyConfig
from .models import MarketBar, TargetPosition


def generate_targets(bars: list[MarketBar], strategy_config: StrategyConfig) -> list[TargetPosition]:
    candidates = []
    for bar in bars:
        if not bar.tradable:
            continue
        if bar.score < strategy_config.min_score:
            continue
        if bar.close > strategy_config.max_price:
            continue

        expected_return = _expected_return_pct(bar)
        if expected_return < strategy_config.min_expected_return_pct:
            continue

        candidates.append((bar, expected_return))

    if not candidates:
        return []

    candidates.sort(key=lambda item: (item[0].score, item[1]), reverse=True)
    selected = candidates[: strategy_config.top_n]
    target_weight = round(strategy_config.target_position_pct / len(selected), 4)

    targets: list[TargetPosition] = []
    for bar, expected_return in selected:
        targets.append(
            TargetPosition(
                symbol=bar.symbol,
                target_weight=target_weight,
                reason=(
                    f"small_cap_rotation score={bar.score:.2f} "
                    f"expected_return={expected_return:.2%}"
                ),
            )
        )
    return targets


def should_rebalance(current_weight: float, target_weight: float, threshold_pct: float) -> bool:
    return abs(target_weight - current_weight) >= threshold_pct


def _expected_return_pct(bar: MarketBar) -> float:
    if bar.prev_close <= 0:
        return 0.0
    return (bar.close - bar.prev_close) / bar.prev_close
