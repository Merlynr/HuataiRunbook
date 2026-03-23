from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import AppConfig
from .models import ManualOrder, TradePlan
from .workflow import list_manual_orders, load_current_account, resolve_run_plan_path


@dataclass(slots=True)
class ReconcileFinding:
    severity: str
    category: str
    message: str


@dataclass(slots=True)
class ReconcileResult:
    generated_at: str
    run_id: str | None
    plan_file: str | None
    findings: list[ReconcileFinding]

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "run_id": self.run_id,
            "plan_file": self.plan_file,
            "findings": [asdict(item) for item in self.findings],
        }


def reconcile_state(
    config: AppConfig,
    plan_path: str | Path | None = None,
    run_id: str | None = None,
) -> tuple[list[ReconcileFinding], Path | None]:
    findings: list[ReconcileFinding] = []
    account = load_current_account(config)
    orders = list_manual_orders(config)
    plan_file = _resolve_plan_path(config, plan_path, run_id)
    plan = _load_plan(plan_file) if plan_file is not None and plan_file.exists() else None

    findings.extend(_check_account_snapshot(account))
    findings.extend(_check_oms_orders(orders))
    if plan is not None:
        findings.extend(_check_plan_vs_oms(plan, orders))

    return findings, plan_file


def write_reconcile_artifacts(
    config: AppConfig,
    findings: list[ReconcileFinding],
    plan_file: Path | None,
    run_id: str,
) -> tuple[Path, Path]:
    archive_dir = _resolve_reconcile_output_dir(config, plan_file, run_id)
    archive_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%H%M%S")
    json_path = archive_dir / f"reconcile_{timestamp}.json"
    md_path = archive_dir / f"reconcile_{timestamp}.md"

    result = ReconcileResult(
        generated_at=datetime.now().isoformat(timespec="seconds"),
        run_id=run_id,
        plan_file=str(plan_file) if plan_file is not None else None,
        findings=findings,
    )
    json_path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_render_reconcile_markdown(result), encoding="utf-8")
    return json_path, md_path


def _resolve_reconcile_output_dir(config: AppConfig, plan_file: Path | None, run_id: str) -> Path:
    if plan_file is not None and plan_file.exists():
        return plan_file.parent
    runs_dir = Path(config.execution.plan_dir) / "runs"
    if runs_dir.exists():
        for date_dir in sorted(runs_dir.iterdir(), reverse=True):
            if not date_dir.is_dir():
                continue
            candidate = date_dir / run_id
            if candidate.exists():
                return candidate
    return Path(config.execution.plan_dir)


def _render_reconcile_markdown(result: ReconcileResult) -> str:
    lines = [f"# Reconcile Result", ""]
    lines.append(f"- Generated at: `{result.generated_at}`")
    lines.append(f"- Run id: `{result.run_id}`")
    lines.append(f"- Plan file: `{result.plan_file}`")
    lines.append(f"- Findings: `{len(result.findings)}`")
    lines.append("")
    if result.findings:
        lines.append("## Findings")
        for item in result.findings:
            lines.append(f"- `{item.severity.upper()}` `{item.category}` {item.message}")
    else:
        lines.append("## Findings")
        lines.append("- No reconciliation findings.")
    lines.append("")
    return "\n".join(lines)


def _resolve_plan_path(config: AppConfig, plan_path: str | Path | None, run_id: str | None) -> Path | None:
    if plan_path is not None:
        return Path(plan_path)
    if run_id is not None:
        return resolve_run_plan_path(config, config.strategy.name, run_id)
    candidate = Path(config.execution.plan_dir) / f"trade_plan_{config.strategy.name}.json"
    return candidate if candidate.exists() else None


def _load_plan(path: Path) -> TradePlan:
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    return TradePlan(**raw)


def _check_account_snapshot(account: Any) -> list[ReconcileFinding]:
    findings: list[ReconcileFinding] = []
    if account.cash < 0:
        findings.append(ReconcileFinding("error", "account", f"negative cash detected: {account.cash:.2f}"))

    seen_symbols: set[str] = set()
    for position in account.positions:
        if position.symbol in seen_symbols:
            findings.append(ReconcileFinding("error", "account", f"duplicate position symbol: {position.symbol}"))
        seen_symbols.add(position.symbol)
        if position.quantity < 0:
            findings.append(ReconcileFinding("error", "account", f"negative quantity for {position.symbol}: {position.quantity}"))
        if position.available_quantity < 0:
            findings.append(ReconcileFinding("error", "account", f"negative available quantity for {position.symbol}: {position.available_quantity}"))
        if position.available_quantity > position.quantity:
            findings.append(ReconcileFinding("error", "account", f"available quantity exceeds total for {position.symbol}"))
    return findings


def _check_oms_orders(orders: list[ManualOrder]) -> list[ReconcileFinding]:
    findings: list[ReconcileFinding] = []
    seen_ids: set[str] = set()
    for order in orders:
        if order.order_id in seen_ids:
            findings.append(ReconcileFinding("error", "oms", f"duplicate order_id: {order.order_id}"))
        seen_ids.add(order.order_id)

        if order.status == "FILLED":
            if order.fill_quantity is None or order.fill_quantity <= 0:
                findings.append(ReconcileFinding("error", "oms", f"filled order missing fill_quantity: {order.order_id}"))
            if order.fill_price is None or order.fill_price <= 0:
                findings.append(ReconcileFinding("error", "oms", f"filled order missing fill_price: {order.order_id}"))
        else:
            if order.account_applied_at is not None:
                findings.append(ReconcileFinding("error", "oms", f"non-filled order has account_applied_at: {order.order_id}"))

        if order.status in {"EXPORTED", "APPROVED"} and (order.fill_price is not None or order.fill_quantity is not None):
            findings.append(ReconcileFinding("warn", "oms", f"pending order has fill fields: {order.order_id}"))

        if order.export_file is not None and not Path(order.export_file).exists():
            findings.append(ReconcileFinding("warn", "oms", f"export file missing for {order.order_id}: {order.export_file}"))
    return findings


def _check_plan_vs_oms(plan: TradePlan, orders: list[ManualOrder]) -> list[ReconcileFinding]:
    findings: list[ReconcileFinding] = []
    expected_plan_id = f"{plan.strategy_name}:{plan.created_at}"
    plan_orders = [order for order in orders if order.plan_id == expected_plan_id]
    approved_orders = [_order_signature(item) for item in plan.approved_orders]
    oms_signatures = [_manual_order_signature(order) for order in plan_orders]

    if len(plan.approved_orders) != len(plan_orders):
        findings.append(
            ReconcileFinding(
                "error",
                "plan_vs_oms",
                f"approved order count mismatch: plan={len(plan.approved_orders)} oms={len(plan_orders)}",
            )
        )

    missing = [signature for signature in approved_orders if signature not in oms_signatures]
    for signature in missing:
        findings.append(ReconcileFinding("error", "plan_vs_oms", f"approved plan order missing in OMS: {signature}"))

    extra = [signature for signature in oms_signatures if signature not in approved_orders]
    for signature in extra:
        findings.append(ReconcileFinding("warn", "plan_vs_oms", f"OMS order not found in plan: {signature}"))

    return findings


def _order_signature(item: Any) -> str:
    if isinstance(item, dict):
        symbol = item["symbol"]
        side = item["side"]
        quantity = item["quantity"]
        price = float(item["price"])
    else:
        symbol = item.symbol
        side = item.side
        quantity = item.quantity
        price = float(item.price)
    return f"{side}:{symbol}:{quantity}:{price:.2f}"


def _manual_order_signature(order: ManualOrder) -> str:
    return f"{order.side}:{order.symbol}:{order.quantity}:{order.price:.2f}"
