from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class Position:
    symbol: str
    quantity: int
    available_quantity: int
    last_price: float

    @property
    def market_value(self) -> float:
        return self.quantity * self.last_price


@dataclass(slots=True)
class AccountSnapshot:
    account_id: str
    cash: float
    positions: list[Position] = field(default_factory=list)

    @property
    def equity(self) -> float:
        return self.cash + sum(position.market_value for position in self.positions)

    @property
    def position_ratio(self) -> float:
        equity = self.equity
        if equity <= 0:
            return 0.0
        return 1 - self.cash / equity


@dataclass(slots=True)
class MarketBar:
    symbol: str
    close: float
    prev_close: float
    score: float
    tradable: bool = True


@dataclass(slots=True)
class TargetPosition:
    symbol: str
    target_weight: float
    reason: str


@dataclass(slots=True)
class OrderIntent:
    symbol: str
    side: str
    quantity: int
    price: float
    reason: str

    @property
    def notional(self) -> float:
        return self.quantity * self.price


@dataclass(slots=True)
class RiskDecision:
    allowed: bool
    reason: str
    adjusted_intent: OrderIntent | None = None


@dataclass(slots=True)
class TradePlan:
    created_at: str
    account_id: str
    strategy_name: str
    account_equity: float
    starting_cash: float
    ending_cash: float
    targets: list[TargetPosition]
    approved_orders: list[OrderIntent]
    rejected_orders: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def create(
        cls,
        account_id: str,
        strategy_name: str,
        account_equity: float,
        starting_cash: float,
        ending_cash: float,
        targets: list[TargetPosition],
        approved_orders: list[OrderIntent],
        rejected_orders: list[dict[str, Any]],
    ) -> "TradePlan":
        return cls(
            created_at=datetime.now().isoformat(timespec="seconds"),
            account_id=account_id,
            strategy_name=strategy_name,
            account_equity=account_equity,
            starting_cash=starting_cash,
            ending_cash=ending_cash,
            targets=targets,
            approved_orders=approved_orders,
            rejected_orders=rejected_orders,
        )


@dataclass(slots=True)
class ManualOrder:
    order_id: str
    plan_id: str
    account_id: str
    strategy_name: str
    symbol: str
    side: str
    quantity: int
    price: float
    status: str
    reason: str
    created_at: str
    updated_at: str
    export_file: str | None = None
    fill_price: float | None = None
    fill_quantity: int | None = None
    note: str = ""
    account_applied_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
