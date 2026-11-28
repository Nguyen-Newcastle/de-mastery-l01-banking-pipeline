# Week 0 - Middle Data Engineer baseline assessment

**Domain:** Vietnamese retail banking payment events (fully synthetic, no PII).
**Target:** middle-level DE, bank / securities / financial services.
**Time:** one weekend (10 hours, including review and interview).
**Rule:** Perform independent SQL, Python, and design rounds BEFORE opening Codex.

## Scenario

A banking platform publishes payment lifecycle events. The goal is to build a
correct daily net settlement report for 2026-11-01 through 2026-11-04 and a
traceable rejection list. Some records are replayed, duplicated, malformed,
late, or inconsistent. An incorrect financial total is a serious defect.

The dataset contains only made-up account IDs and VND amounts. All timestamps
represent Vietnam local time (+07:00), without an explicit offset in the CSV.

### Input schemas

`data/accounts.csv`: account_id, segment, opened_at.
`data/payment_events.csv`: event_id, transaction_id, account_id,
event_type, event_ts, ingested_at, amount_vnd.

`event_type` belongs to {AUTHORIZED, FAILED, SETTLED, REVERSED}.

### Business rules (the contract)

1. Each source event has `event_id`; repeated `event_id` is a replay. Retain
   the earliest `ingested_at` occurrence, reject subsequent occurrences with
   `DUPLICATE_EVENT_ID`.
2. This exercise models at most one event of each type per transaction. After
   event-id dedup, repeated `(transaction_id, event_type)` is a logical
   duplicate; keep the earliest `event_ts` (tie: earliest `ingested_at`, then
   lexical `event_id`); reject extras with `DUPLICATE_BUSINESS_EVENT`.
3. All source events must have a known account, valid local ISO timestamp, and
   an `amount_vnd` strictly positive integer. Failure reason precedence:
   `INVALID_TIMESTAMP`, `INVALID_AMOUNT`, `UNKNOWN_ACCOUNT`, then duplicates.
   If multiple defects exist, apply only the first matching reason. No money
   should be represented as binary floating point.
4. `AUTHORIZED` and `FAILED` do not contribute to the financial report.
5. A valid `SETTLED` adds its positive VND amount to `settled_amount_vnd`
   on the calendar day of `event_ts`.
6. A `REVERSED` event is valid ONLY if it references a valid `SETTLED`
   transaction, has the same account and VND amount, and `event_ts` is not
   earlier than the settlement event time. Otherwise reject with
   `ORPHAN_REVERSAL` when settlement is absent or `AMOUNT_MISMATCH` when
   amount/account does not match (timestamp-order problems may use
   `INVALID_REVERSAL_ORDER`). A valid reversal adds to the positive
   `reversed_amount_vnd` on its own `event_ts` calendar day.
7. `net_amount_vnd = settled_amount_vnd - reversed_amount_vnd` per day.
   Do not retroactively alter the settlement day's gross figure.
8. `settled_txn_count` and `reversed_txn_count` count accepted events of
   those types, NOT raw source rows.
9. Report by **event_ts**, never by `ingested_at`. Late arrivals must update
   the correct historical day.
10. `daily_net.csv` contains one row for every date in the input's valid
    settlement/reversal event range (ascending order); rejected source rows
    go to `rejects.csv`, with stable order (event_id, reason ascending).
11. Re-running the ETL against identical input files must produce identical
    output bytes, with no appended or duplicated result rows.

This is a deliberately simplified financial lifecycle: VND only, full
reversals only, no chargebacks, FX conversion, fees, or partial settlement.

## Tasks and timeboxes

### Saturday: independent work (5 hours; no AI assistance)

- 0:30 - setup, read requirements, inspect raw input
- 1:30 - write analytical SQL in `sql/assessment.sql`
- 2:00 - implement `src/pipeline.py` and validate reports/rejects
- 1:00 - system design answer in `docs/DESIGN_TEMPLATE.md` (write elsewhere)

### Sunday: production mindset and AI (5 hours)

- 1:00 - finish self-tests, optimize and annotate unresolved issues
- 2:00 - use Codex with `docs/AGENT_EXERCISE.md`, review diff, save agent log
- 1:00 - technical interview (ChatGPT, including English questions)
- 1:00 - review self-assessment, retrospective, submit artifacts

## Setup on macOS

Python 3.11+ recommended. Docker and GCP are NOT required for Week 0.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/load_to_duckdb.py
python scripts/run_sql.py      # after implementing the SQL task
python -m pytest -q          # expected to fail before implementing Python
python -m scripts.run_python  # after implementing Python
```

### SQL environment

All values in `raw_payment_events` and `dim_accounts` are initially VARCHAR
for raw-data realism. Use type-safe conversion and reject malformed rows.
Tables are loaded into `warehouse.duckdb` by `scripts/load_to_duckdb.py`.
You can explore with Python and DuckDB without installing a CLI.

### Python environment

Implement `build_daily_report(events_path, accounts_path, output_dir)` in
`src/pipeline.py`. You may choose standard library, pandas, or DuckDB, but
explain why. The output CSV columns must match the skeleton docstring.

### Files to hand in

1. `sql/assessment.sql` + `output/sql_daily_net.csv`
2. `src/pipeline.py` + `output/daily_net.csv`, `output/rejects.csv`
3. System design response, 1-2 pages, based on `docs/DESIGN_TEMPLATE.md`
4. Additional tests and test run evidence
5. AI agent prompt log / human code-review log
6. Short English interview, held in ChatGPT (not a written script)

## Assessment rubric and PASS requirements (100 points)

In the 26-lesson mastery course, `project_upload/02_ASSESSMENT_PROTOCOL.md`
is authoritative. The earlier standalone Week 0 scoring rubric is superseded.

- Knowledge check: 10
- Interview and system design reasoning: 15
- Independent hands-on SQL/Python work: 35
- Reliability, reconciliation and incident recovery: 15
- Codex agent challenge and verified human review: 15
- Technical English explanation: 10

PASS requires at least 80/100, hands-on >=28/35, reliability >=12/15,
agent >=9/15, zero critical data-quality/security/repeatability defects and
actual reviewable artifacts. Otherwise RETRY or NOT_VERIFIED.

The accompanying acceptance tests reveal core expected results. Additional
edge cases and design follow-ups are evaluated conversationally.

## Integrity

Do not modify the input CSV or acceptance tests to make them pass.
If unsure of a requirement, document an assumption and ask as a DE would.
First record your independent attempt, then let an agent improve the work.

## Next six months

See `docs/ROADMAP_26_WEEKS.md` for the proposed week-by-week curriculum and
`docs/SCORECARD_TEMPLATE.md` for the recurring progress rubric.
