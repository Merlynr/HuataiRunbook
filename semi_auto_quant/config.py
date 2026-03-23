from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class AccountConfig:
    account_id: str
    initial_cash: float
    min_cash_buffer: float
    max_single_position_pct: float
    max_total_position_pct: float
    lot_size: int


@dataclass(slots=True)
class StrategyConfig:
    name: str
    top_n: int
    min_score: float
    min_expected_return_pct: float
    max_price: float
    min_position_value: float
    target_position_pct: float
    rebalance_threshold_pct: float


@dataclass(slots=True)
class RiskConfig:
    max_orders_per_day: int
    max_order_value: float
    blocked_symbols: list[str]


@dataclass(slots=True)
class DataConfig:
    account_snapshot_path: str
    market_snapshot_path: str
    use_sample_if_missing: bool


@dataclass(slots=True)
class ExecutionConfig:
    plan_dir: str
    broker: str
    export_dir: str
    oms_file: str


@dataclass(slots=True)
class AppConfig:
    account: AccountConfig
    strategy: StrategyConfig
    risk: RiskConfig
    data: DataConfig
    execution: ExecutionConfig


def load_config(path: str | Path) -> AppConfig:
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return AppConfig(
        account=AccountConfig(**raw["account"]),
        strategy=StrategyConfig(**raw["strategy"]),
        risk=RiskConfig(**raw["risk"]),
        data=DataConfig(**raw["data"]),
        execution=ExecutionConfig(**raw["execution"]),
    )


def dump_summary(config: AppConfig) -> dict[str, Any]:
    return {
        "account_id": config.account.account_id,
        "initial_cash": config.account.initial_cash,
        "strategy": config.strategy.name,
        "broker": config.execution.broker,
        "account_snapshot_path": config.data.account_snapshot_path,
        "market_snapshot_path": config.data.market_snapshot_path,
        "oms_file": config.execution.oms_file,
    }
