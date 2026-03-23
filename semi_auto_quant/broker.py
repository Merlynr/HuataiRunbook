from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import OrderIntent, TradePlan


@dataclass(slots=True)
class ManualBrokerAdapter:
    name: str = "manual"

    def submit_plan(self, plan: TradePlan, export_dir: str | None = None) -> tuple[str, Path | None]:
        return (
            "Manual broker adapter does not place real orders. Review the JSON plan and confirm in the broker client.",
            None,
        )

    def format_order(self, intent: OrderIntent) -> str:
        return f"{intent.side} {intent.symbol} qty={intent.quantity} price={intent.price:.2f}"


@dataclass(slots=True)
class HtscManualBrokerAdapter:
    name: str = "htsc_manual"

    def submit_plan(self, plan: TradePlan, export_dir: str | None = None) -> tuple[str, Path | None]:
        if export_dir is None:
            raise ValueError("export_dir is required for htsc_manual")

        output_dir = Path(export_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        export_path = output_dir / f"htsc_manual_orders_{plan.strategy_name}.csv"

        with export_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["market", "symbol", "side", "quantity", "limit_price", "reason"],
            )
            writer.writeheader()
            for order in plan.approved_orders:
                symbol = _get_value(order, "symbol")
                side = _get_value(order, "side")
                quantity = _get_value(order, "quantity")
                price = float(_get_value(order, "price"))
                reason = _get_value(order, "reason")
                writer.writerow(
                    {
                        "market": _market_from_symbol(symbol),
                        "symbol": _code_from_symbol(symbol),
                        "side": _side_to_cn(side),
                        "quantity": quantity,
                        "limit_price": f"{price:.2f}",
                        "reason": reason,
                    }
                )

        message = (
            "HTSC manual order sheet exported. Review the CSV and place orders in the Huatai client. "
            f"orders={len(plan.approved_orders)}"
        )
        return message, export_path


def build_broker_adapter(name: str) -> ManualBrokerAdapter | HtscManualBrokerAdapter:
    if name == "htsc_manual":
        return HtscManualBrokerAdapter()
    return ManualBrokerAdapter()


def _market_from_symbol(symbol: str) -> str:
    return symbol.split(".")[-1]


def _code_from_symbol(symbol: str) -> str:
    return symbol.split(".")[0]


def _side_to_cn(side: str) -> str:
    return "买入" if side.upper() == "BUY" else "卖出"


def _get_value(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj[key]
    return getattr(obj, key)
