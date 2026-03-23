# Semi-Auto A-Share Trading MVP

This repository contains a minimal semi-automated trading workflow for small-capital A-share trading.

## Scope

- Daily or low-frequency signal generation
- Risk checks before execution
- Trade plan generation for manual confirmation
- Local account and market snapshot input
- HTSC manual order sheet export
- Manual OMS order state tracking
- Filled trades synced back to account snapshot
- Daily markdown report generation
- Report archive by date
- Reconciliation checks for plan, OMS and account snapshot
- Shared `run_id` across a full execution
- Reconciliation artifacts saved to the run directory

## Project layout

```text
semi_auto_quant/
  cli.py
  config.py
  data_io.py
  models.py
  oms.py
  reconcile.py
  report.py
  sample_data.py
  strategy.py
  risk.py
  planner.py
  broker.py
  workflow.py
configs/
  base.json
data/
  account_snapshot.json
  market_snapshot.csv
output/
  manual_oms_orders.json
  runs/
    YYYY-MM-DD/
      <run_id>/
        trade_plan_*.json
        htsc_manual_orders_*.csv
        daily_report_*.md
        reconcile_*.json
        reconcile_*.md
```

## Strategy

Current strategy is `small_cap_rotation`, designed for about 50k capital in A-shares.

- filters out expensive stocks with `max_price`
- requires positive expected move over `prev_close`
- caps total target exposure with `target_position_pct`
- keeps only 2 to 3 names to avoid over-diversifying small capital
- ignores small drifts with `rebalance_threshold_pct`
- rejects positions below `min_position_value`

This is a practical low-frequency rotation template, not a production alpha model.

## Run Id

Use the same `--run-id` across `plan`, `submit`, `report`, and `reconcile` to keep one execution in one directory.
If omitted, the command will generate a new run id.

Example:

```bash
python -m semi_auto_quant.cli plan --config configs/base.json --run-id 170500_small_cap_rotation
python -m semi_auto_quant.cli submit --config configs/base.json --run-id 170500_small_cap_rotation
python -m semi_auto_quant.cli report --config configs/base.json --run-id 170500_small_cap_rotation
python -m semi_auto_quant.cli reconcile --config configs/base.json --run-id 170500_small_cap_rotation
```

## OMS flow

`submit` now does two things:

- exports the Huatai manual order CSV
- registers each approved order into `manual_oms_orders.json`

Manual order statuses:

- `EXPORTED`
- `APPROVED`
- `REJECTED`
- `FILLED`
- `CANCELED`

Allowed transitions:

- `EXPORTED -> APPROVED / REJECTED / FILLED / CANCELED`
- `APPROVED -> FILLED / CANCELED / REJECTED`

Filled orders can be synced back into `data/account_snapshot.json`.
Each order is only applied once, tracked by `account_applied_at`.

## Reconciliation

`reconcile` checks consistency across the selected plan, OMS and account snapshot.
Current checks include:

- duplicate OMS order ids
- invalid OMS field combinations such as `FILLED` without fill data
- non-filled orders with `account_applied_at`
- account snapshot anomalies such as duplicate symbols or invalid quantities
- selected plan approved orders missing in OMS
- OMS orders for the selected plan that do not exist in the plan

`reconcile` also saves both JSON and Markdown artifacts into the same run directory.

## Quick start

1. Prepare local snapshots:

- `data/account_snapshot.json`: cash and positions
- `data/market_snapshot.csv`: close, prev_close, score, tradable

2. Generate a trade plan:

```bash
python -m semi_auto_quant.cli plan --config configs/base.json --run-id 170500_small_cap_rotation
```

3. Export the HTSC manual order sheet and register OMS orders:

```bash
python -m semi_auto_quant.cli submit --config configs/base.json --run-id 170500_small_cap_rotation
```

4. View OMS orders:

```bash
python -m semi_auto_quant.cli orders --config configs/base.json
python -m semi_auto_quant.cli orders --config configs/base.json --status EXPORTED
```

5. Update manual execution status:

```bash
python -m semi_auto_quant.cli update-order --config configs/base.json --order-id MO-00001 --status APPROVED
python -m semi_auto_quant.cli update-order --config configs/base.json --order-id MO-00001 --status FILLED --fill-price 45.70 --fill-quantity 300
```

6. Sync filled trades into account snapshot:

```bash
python -m semi_auto_quant.cli sync-account --config configs/base.json
python -m semi_auto_quant.cli account --config configs/base.json
```

7. Generate end-of-day report archive:

```bash
python -m semi_auto_quant.cli report --config configs/base.json --run-id 170500_small_cap_rotation
```

8. Run reconciliation and save artifacts:

```bash
python -m semi_auto_quant.cli reconcile --config configs/base.json --run-id 170500_small_cap_rotation
```

## Important note

The HTSC CSV is an operator sheet for manual execution, not an official Huatai API or guaranteed import template. Confirm symbol, price and quantity in the client before placing any order.
For A-shares, buy fills are written with `available_quantity=0` to reflect T+1 selling restrictions in a conservative way.
