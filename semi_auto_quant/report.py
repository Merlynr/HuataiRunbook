from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import AppConfig
from .models import TradePlan
from .workflow import build_run_archive_dir, list_manual_orders, load_current_account


def generate_daily_report(config: AppConfig, plan: TradePlan, plan_path: str | Path, run_id: str) -> Path:
    orders = list_manual_orders(config)
    account = load_current_account(config)
    report_time = datetime.fromisoformat(plan.created_at)
    archive_dir = build_run_archive_dir(config, plan, run_id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    report_path = archive_dir / f"daily_report_{plan.strategy_name}_{report_time.strftime('%H%M%S')}.md"

    status_counter = Counter(order.status for order in orders)
    filled_orders = [order for order in orders if order.status == "FILLED"]
    pending_orders = [order for order in orders if order.status in {"EXPORTED", "APPROVED"}]

    lines: list[str] = []
    lines.append(f"# Daily Report - {plan.strategy_name}")
    lines.append("")
    lines.append("## Archive")
    lines.append(f"- Run id: `{run_id}`")
    lines.append(f"- Report timestamp: `{report_time.isoformat(timespec='seconds')}`")
    lines.append(f"- Report file: `{report_path}`")
    lines.append("")

    lines.append("## Plan Summary")
    lines.append(f"- Plan created: `{plan.created_at}`")
    lines.append(f"- Plan file: `{Path(plan_path)}`")
    lines.append(f"- Account id: `{plan.account_id}`")
    lines.append(f"- Starting cash: `{plan.starting_cash:.2f}`")
    lines.append(f"- Planned ending cash: `{plan.ending_cash:.2f}`")
    lines.append(f"- Approved orders: `{len(plan.approved_orders)}`")
    lines.append(f"- Rejected orders: `{len(plan.rejected_orders)}`")
    lines.append("")

    lines.append("## Targets")
    if plan.targets:
        for target in plan.targets:
            target_symbol = _get_value(target, "symbol")
            target_weight = float(_get_value(target, "target_weight", 0.0))
            target_reason = _get_value(target, "reason", "")
            lines.append(f"- `{target_symbol}` target_weight=`{target_weight:.2%}` reason=`{target_reason}`")
    else:
        lines.append("- No targets")
    lines.append("")

    lines.append("## OMS Summary")
    if orders:
        for status, count in sorted(status_counter.items()):
            lines.append(f"- `{status}`: `{count}`")
    else:
        lines.append("- No OMS orders")
    lines.append("")

    lines.append("## Filled Orders")
    if filled_orders:
        for order in filled_orders:
            fill_price = order.fill_price if order.fill_price is not None else order.price
            fill_qty = order.fill_quantity if order.fill_quantity is not None else order.quantity
            lines.append(
                f"- `{order.order_id}` `{order.side}` `{order.symbol}` qty=`{fill_qty}` fill_price=`{fill_price:.2f}` applied_at=`{order.account_applied_at}`"
            )
    else:
        lines.append("- No filled orders")
    lines.append("")

    lines.append("## Pending Orders")
    if pending_orders:
        for order in pending_orders:
            lines.append(
                f"- `{order.order_id}` `{order.status}` `{order.side}` `{order.symbol}` qty=`{order.quantity}` price=`{order.price:.2f}`"
            )
    else:
        lines.append("- No pending orders")
    lines.append("")

    lines.append("## Account Snapshot")
    lines.append(f"- Cash: `{account.cash:.2f}`")
    lines.append(f"- Equity: `{account.equity:.2f}`")
    lines.append(f"- Positions: `{len(account.positions)}`")
    if account.positions:
        for position in account.positions:
            lines.append(
                f"- `{position.symbol}` qty=`{position.quantity}` available=`{position.available_quantity}` last_price=`{position.last_price:.2f}` market_value=`{position.market_value:.2f}`"
            )
    lines.append("")

    lines.append("## Notes")
    if plan.rejected_orders:
        for item in plan.rejected_orders:
            intent = _get_value(item, "intent", {})
            lines.append(
                f"- Rejected `{_get_value(intent, 'side')}` `{_get_value(intent, 'symbol')}` qty=`{_get_value(intent, 'quantity')}` reason=`{_get_value(item, 'reason')}`"
            )
    else:
        lines.append("- No rejected orders in this plan")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def _get_value(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)
