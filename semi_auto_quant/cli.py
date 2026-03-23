from __future__ import annotations

import argparse
from pathlib import Path

from .config import dump_summary, load_config
from .reconcile import reconcile_state, write_reconcile_artifacts
from .report import generate_daily_report
from .workflow import (
    default_run_id,
    generate_trade_plan,
    list_manual_orders,
    load_current_account,
    load_trade_plan,
    resolve_run_plan_path,
    submit_trade_plan,
    sync_filled_orders_to_account,
    update_manual_order,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Semi-auto A-share trading workflow")
    parser.add_argument("command", choices=["plan", "submit", "orders", "update-order", "sync-account", "account", "report", "reconcile"])
    parser.add_argument("--config", default="configs/base.json")
    parser.add_argument("--status")
    parser.add_argument("--order-id")
    parser.add_argument("--fill-price", type=float)
    parser.add_argument("--fill-quantity", type=int)
    parser.add_argument("--note", default="")
    parser.add_argument("--plan-file")
    parser.add_argument("--run-id")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(args.config)

    if args.command == "plan":
        run_id = args.run_id or default_run_id(config.strategy.name)
        plan, output_path, run_id = generate_trade_plan(config, run_id=run_id)
        print("config:", dump_summary(config))
        print(f"run_id: {run_id}")
        print("approved_orders:", len(plan.approved_orders))
        print("rejected_orders:", len(plan.rejected_orders))
        print("plan_file:", output_path)
        return

    if args.command == "submit":
        run_id = args.run_id or default_run_id(config.strategy.name)
        plan_path = Path(args.plan_file) if args.plan_file else resolve_run_plan_path(config, config.strategy.name, run_id)
        if plan_path is not None and plan_path.exists():
            plan = load_trade_plan(plan_path)
            plan_path = plan_path
        else:
            plan, plan_path, run_id = generate_trade_plan(config, run_id=run_id)
        message, export_path, orders = submit_trade_plan(plan, config, run_id)
        print(f"run_id: {run_id}")
        print("plan_file:", plan_path)
        print(message)
        if export_path is not None:
            print("export_file:", export_path)
        print("oms_orders:", len(orders))
        for order in orders:
            print(f"{order.order_id} {order.status} {order.side} {order.symbol} qty={order.quantity} price={order.price:.2f}")
        return

    if args.command == "orders":
        orders = list_manual_orders(config, status=args.status)
        print("orders:", len(orders))
        for order in orders:
            line = (
                f"{order.order_id} {order.status} {order.side} {order.symbol} "
                f"qty={order.quantity} price={order.price:.2f} created={order.created_at}"
            )
            if order.fill_price is not None:
                line += f" fill_price={order.fill_price:.2f}"
            if order.fill_quantity is not None:
                line += f" fill_qty={order.fill_quantity}"
            if order.account_applied_at is not None:
                line += f" applied_at={order.account_applied_at}"
            if order.note:
                line += f" note={order.note}"
            print(line)
        return

    if args.command == "sync-account":
        account, applied = sync_filled_orders_to_account(config)
        print("applied_fills:", len(applied))
        for order in applied:
            print(f"{order.order_id} applied symbol={order.symbol} side={order.side}")
        print(f"account cash={account.cash:.2f} equity={account.equity:.2f} positions={len(account.positions)}")
        return

    if args.command == "account":
        account = load_current_account(config)
        print(f"account_id={account.account_id} cash={account.cash:.2f} equity={account.equity:.2f} positions={len(account.positions)}")
        for position in account.positions:
            print(
                f"{position.symbol} qty={position.quantity} available={position.available_quantity} "
                f"last_price={position.last_price:.2f} market_value={position.market_value:.2f}"
            )
        return

    if args.command == "report":
        run_id = args.run_id or default_run_id(config.strategy.name)
        if args.plan_file:
            plan_path = Path(args.plan_file)
        else:
            resolved = resolve_run_plan_path(config, config.strategy.name, run_id)
            plan_path = resolved if resolved is not None else Path(config.execution.plan_dir) / f"trade_plan_{config.strategy.name}.json"
        if plan_path.exists():
            plan = load_trade_plan(plan_path)
        else:
            plan, plan_path, run_id = generate_trade_plan(config, run_id=run_id)
        report_path = generate_daily_report(config, plan, plan_path, run_id=run_id)
        print(f"run_id: {run_id}")
        print(f"report_file: {report_path}")
        return

    if args.command == "reconcile":
        run_id = args.run_id or default_run_id(config.strategy.name)
        findings, resolved_plan_path = reconcile_state(config, plan_path=args.plan_file, run_id=run_id)
        json_path, md_path = write_reconcile_artifacts(config, findings, resolved_plan_path, run_id)
        print(f"run_id: {run_id}")
        print(f"plan_file: {resolved_plan_path}")
        print(f"findings: {len(findings)}")
        for finding in findings:
            print(f"[{finding.severity.upper()}] {finding.category}: {finding.message}")
        if not findings:
            print("No reconciliation findings.")
        print(f"reconcile_json: {json_path}")
        print(f"reconcile_md: {md_path}")
        return

    if not args.order_id or not args.status:
        raise SystemExit("update-order requires --order-id and --status")

    order = update_manual_order(
        config,
        order_id=args.order_id,
        status=args.status,
        fill_price=args.fill_price,
        fill_quantity=args.fill_quantity,
        note=args.note,
    )
    print(
        f"updated {order.order_id} status={order.status} "
        f"symbol={order.symbol} side={order.side} qty={order.quantity}"
    )
    if order.account_applied_at is not None:
        print(f"account_applied_at={order.account_applied_at}")


if __name__ == "__main__":
    main()
