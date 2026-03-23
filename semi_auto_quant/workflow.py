from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .broker import build_broker_adapter
from .config import AppConfig
from .data_io import load_account_snapshot, load_market_snapshot, save_account_snapshot
from .models import AccountSnapshot, ManualOrder, Position, TradePlan
from .oms import ManualOms
from .planner import build_order_intents
from .risk import check_order
from .strategy import generate_targets


def default_run_id(strategy_name: str) -> str:
    return f"{datetime.now().strftime('%H%M%S')}_{strategy_name}"


def generate_trade_plan(config: AppConfig, run_id: str | None = None) -> tuple[TradePlan, Path, str]:
    account = load_account_snapshot(
        path=config.data.account_snapshot_path,
        fallback_account_id=config.account.account_id,
        fallback_cash=config.account.initial_cash,
        use_sample_if_missing=config.data.use_sample_if_missing,
    )
    starting_cash = account.cash
    starting_equity = account.equity
    market = load_market_snapshot(
        path=config.data.market_snapshot_path,
        use_sample_if_missing=config.data.use_sample_if_missing,
    )
    market_by_symbol = {bar.symbol: bar for bar in market}
    targets = generate_targets(market, config.strategy)
    intents = build_order_intents(account, targets, market_by_symbol, config.account, config.strategy)

    approved = []
    rejected = []
    approved_count = 0
    simulated_cash = account.cash

    for intent in intents:
        decision = check_order(intent, account, config.account, config.risk, approved_count)
        if decision.allowed and decision.adjusted_intent:
            approved.append(decision.adjusted_intent)
            approved_count += 1
            if intent.side == "BUY":
                simulated_cash -= intent.notional
                account.cash = simulated_cash
            else:
                simulated_cash += intent.notional
                account.cash = simulated_cash
        else:
            rejected.append({"intent": intent, "reason": decision.reason})

    plan = TradePlan.create(
        account_id=account.account_id,
        strategy_name=config.strategy.name,
        account_equity=round(starting_equity, 2),
        starting_cash=round(starting_cash, 2),
        ending_cash=round(simulated_cash, 2),
        targets=targets,
        approved_orders=approved,
        rejected_orders=rejected,
    )

    resolved_run_id = run_id or default_run_id(config.strategy.name)
    output_dir = Path(config.execution.plan_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    latest_output_path = output_dir / f"trade_plan_{config.strategy.name}.json"
    latest_output_path.write_text(
        json.dumps(plan.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    archived_output_path = archive_plan_file(config, plan, latest_output_path, resolved_run_id)
    return plan, archived_output_path, resolved_run_id


def archive_plan_file(config: AppConfig, plan: TradePlan, latest_output_path: Path, run_id: str) -> Path:
    archive_dir = build_run_archive_dir(config, plan, run_id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    archived_output_path = archive_dir / latest_output_path.name
    archived_output_path.write_text(latest_output_path.read_text(encoding="utf-8-sig"), encoding="utf-8")
    return archived_output_path


def build_run_archive_dir(config: AppConfig, plan: TradePlan, run_id: str) -> Path:
    plan_time = datetime.fromisoformat(plan.created_at)
    base_dir = Path(config.execution.plan_dir) / "runs" / plan_time.strftime("%Y-%m-%d")
    return base_dir / run_id


def resolve_run_plan_path(config: AppConfig, strategy_name: str, run_id: str) -> Path | None:
    runs_dir = Path(config.execution.plan_dir) / "runs"
    if not runs_dir.exists():
        return None
    for date_dir in sorted(runs_dir.iterdir(), reverse=True):
        if not date_dir.is_dir():
            continue
        candidate = date_dir / run_id / f"trade_plan_{strategy_name}.json"
        if candidate.exists():
            return candidate
    return None


def load_trade_plan(path: str | Path) -> TradePlan:
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return TradePlan(**raw)


def submit_trade_plan(plan: TradePlan, config: AppConfig, run_id: str) -> tuple[str, Path | None, list[ManualOrder]]:
    broker = build_broker_adapter(config.execution.broker)
    archive_dir = build_run_archive_dir(config, plan, run_id)
    message, export_path = broker.submit_plan(plan, str(archive_dir))
    oms = ManualOms(config.execution.oms_file)
    orders = oms.register_plan(plan, str(export_path) if export_path is not None else None)
    return message, export_path, orders


def list_manual_orders(config: AppConfig, status: str | None = None) -> list[ManualOrder]:
    oms = ManualOms(config.execution.oms_file)
    return oms.list_orders(status=status)


def update_manual_order(
    config: AppConfig,
    order_id: str,
    status: str,
    fill_price: float | None = None,
    fill_quantity: int | None = None,
    note: str = "",
) -> ManualOrder:
    oms = ManualOms(config.execution.oms_file)
    order = oms.update_order(order_id, status, fill_price=fill_price, fill_quantity=fill_quantity, note=note)
    if order.status == "FILLED":
        sync_filled_orders_to_account(config, order_ids=[order.order_id])
        refreshed = {item.order_id: item for item in oms.list_orders()}
        return refreshed[order.order_id]
    return order


def load_current_account(config: AppConfig) -> AccountSnapshot:
    return load_account_snapshot(
        path=config.data.account_snapshot_path,
        fallback_account_id=config.account.account_id,
        fallback_cash=config.account.initial_cash,
        use_sample_if_missing=config.data.use_sample_if_missing,
    )


def sync_filled_orders_to_account(config: AppConfig, order_ids: list[str] | None = None) -> tuple[AccountSnapshot, list[ManualOrder]]:
    oms = ManualOms(config.execution.oms_file)
    account = load_current_account(config)
    orders = oms.list_orders(status="FILLED")
    pending = [order for order in orders if order.account_applied_at is None]
    if order_ids is not None:
        pending = [order for order in pending if order.order_id in set(order_ids)]

    applied: list[ManualOrder] = []
    for order in pending:
        fill_qty = order.fill_quantity if order.fill_quantity is not None else order.quantity
        fill_price = order.fill_price if order.fill_price is not None else order.price
        apply_fill_to_account(account, order.side, order.symbol, fill_qty, fill_price)
        applied_order = oms.mark_account_applied(order.order_id)
        applied.append(applied_order)

    save_account_snapshot(config.data.account_snapshot_path, account)
    return account, applied


def apply_fill_to_account(account: AccountSnapshot, side: str, symbol: str, quantity: int, price: float) -> None:
    positions = {position.symbol: position for position in account.positions}
    if side == "BUY":
        account.cash = round(account.cash - quantity * price, 2)
        position = positions.get(symbol)
        if position is None:
            account.positions.append(
                Position(
                    symbol=symbol,
                    quantity=quantity,
                    available_quantity=0,
                    last_price=price,
                )
            )
            return
        position.quantity += quantity
        position.last_price = price
        return

    account.cash = round(account.cash + quantity * price, 2)
    position = positions.get(symbol)
    if position is None:
        raise ValueError(f"cannot apply sell fill without position: {symbol}")
    position.quantity -= quantity
    position.available_quantity = max(position.available_quantity - quantity, 0)
    position.last_price = price
    if position.quantity < 0:
        raise ValueError(f"position below zero after sell: {symbol}")
    if position.quantity == 0:
        account.positions = [item for item in account.positions if item.symbol != symbol]
