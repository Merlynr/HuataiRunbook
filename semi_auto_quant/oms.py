from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import ManualOrder, TradePlan

_ALLOWED_TRANSITIONS = {
    "EXPORTED": {"APPROVED", "REJECTED", "CANCELED", "FILLED"},
    "APPROVED": {"FILLED", "CANCELED", "REJECTED"},
    "REJECTED": set(),
    "CANCELED": set(),
    "FILLED": set(),
}


class ManualOms:
    def __init__(self, store_path: str | Path) -> None:
        self.store_path = Path(store_path)
        self.store_path.parent.mkdir(parents=True, exist_ok=True)

    def register_plan(self, plan: TradePlan, export_file: str | None = None) -> list[ManualOrder]:
        book = self._load_book()
        next_seq = self._next_sequence(book)
        created_at = datetime.now().isoformat(timespec="seconds")
        plan_id = f"{plan.strategy_name}:{plan.created_at}"
        new_orders: list[ManualOrder] = []

        for offset, intent in enumerate(plan.approved_orders, start=1):
            order = ManualOrder(
                order_id=f"MO-{next_seq + offset - 1:05d}",
                plan_id=plan_id,
                account_id=plan.account_id,
                strategy_name=plan.strategy_name,
                symbol=_get_value(intent, "symbol"),
                side=_get_value(intent, "side"),
                quantity=int(_get_value(intent, "quantity")),
                price=float(_get_value(intent, "price")),
                status="EXPORTED",
                reason=_get_value(intent, "reason"),
                created_at=created_at,
                updated_at=created_at,
                export_file=export_file,
                account_applied_at=None,
            )
            new_orders.append(order)

        book.extend(asdict(order) for order in new_orders)
        self._save_book(book)
        return new_orders

    def list_orders(self, status: str | None = None) -> list[ManualOrder]:
        book = [ManualOrder(**self._normalize_item(item)) for item in self._load_book()]
        if status is None:
            return book
        normalized = status.upper()
        return [order for order in book if order.status == normalized]

    def update_order(
        self,
        order_id: str,
        status: str,
        fill_price: float | None = None,
        fill_quantity: int | None = None,
        note: str = "",
    ) -> ManualOrder:
        normalized = status.upper()
        book = self._load_book()

        for index, raw in enumerate(book):
            item = self._normalize_item(raw)
            if item["order_id"] != order_id:
                continue

            current = item["status"]
            if normalized not in _ALLOWED_TRANSITIONS.get(current, set()):
                raise ValueError(f"invalid status transition: {current} -> {normalized}")

            item["status"] = normalized
            item["updated_at"] = datetime.now().isoformat(timespec="seconds")
            if fill_price is not None:
                item["fill_price"] = fill_price
            if fill_quantity is not None:
                item["fill_quantity"] = fill_quantity
            if note:
                item["note"] = note
            book[index] = item
            self._save_book(book)
            return ManualOrder(**item)

        raise KeyError(f"order not found: {order_id}")

    def mark_account_applied(self, order_id: str) -> ManualOrder:
        book = self._load_book()
        for index, raw in enumerate(book):
            item = self._normalize_item(raw)
            if item["order_id"] != order_id:
                continue
            item["account_applied_at"] = datetime.now().isoformat(timespec="seconds")
            item["updated_at"] = item["account_applied_at"]
            book[index] = item
            self._save_book(book)
            return ManualOrder(**item)
        raise KeyError(f"order not found: {order_id}")

    def _load_book(self) -> list[dict]:
        if not self.store_path.exists():
            return []
        return json.loads(self.store_path.read_text(encoding="utf-8-sig"))

    def _save_book(self, book: list[dict]) -> None:
        self.store_path.write_text(json.dumps(book, ensure_ascii=False, indent=2), encoding="utf-8")

    def _next_sequence(self, book: list[dict]) -> int:
        if not book:
            return 1
        numbers = [int(self._normalize_item(item)["order_id"].split("-")[-1]) for item in book]
        return max(numbers) + 1

    def _normalize_item(self, item: dict) -> dict:
        normalized = dict(item)
        normalized.setdefault("account_applied_at", None)
        normalized.setdefault("note", "")
        normalized.setdefault("export_file", None)
        normalized.setdefault("fill_price", None)
        normalized.setdefault("fill_quantity", None)
        return normalized


def _get_value(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj[key]
    return getattr(obj, key)
