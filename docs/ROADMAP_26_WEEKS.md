# Personalized 26-week Middle Data Engineer plan

Target sector: banking, securities, financial services in Vietnam.
Study capacity: 10 hours/week, Sat 5 hours and Sun 5 hours.
Main approach: banking/securities data products, not disconnected tutorials.
Proposed default weekly split: 6 hours DE hands-on, 2 hours AI agents,
2 hours interview/retrospective.

This is a proposed schedule. Reorder or skip based on Week 0 measured results.

| Week | Main engineering objective | Verifiable deliverable |
|---|---|---|
| 01 | Baseline: SQL, Python, data correctness, system design | Assessed payment events kata and mock interview |
| 02 | SQL analytics and optimization | Window SQL, incremental queries, EXPLAIN analysis |
| 03 | Production Python ETL | Typed/structured Python package, pytest, logging, retries |
| 04 | Dimensional modeling | Bank transaction star schema, grain, SCD Type 2 |
| 05 | PostgreSQL ingestion and ACID | Raw -> staging ETL, constraints, safe reload, SQL checks |
| 06 | dbt core | staging/intermediate/mart, incremental model, tests/docs |
| 07 | Airflow orchestration | DAG with dependencies, retries, parameterized backfill |
| 08 | Data quality + incident drill | Reconciliation checks, quarantine, freshness alerts |
| 09 | CDC patterns | DB change-stream simulation; upsert/delete and replay rules |
| 10 | Kafka / Redpanda basics | Local producer-consumer, partitions, offsets and ordering |
| 11 | Streaming correctness | Out-of-order, duplicates, watermark, offset recovery tests |
| 12 | Integration checkpoint | Batch-vs-stream design interview and working demo |
| 13 | PySpark fundamentals | Partitioned Parquet processing and SQL transformations |
| 14 | Spark performance | Join/shuffle/skew experiments, simple benchmark results |
| 15 | Warehouse and lakehouse | Data zones, Parquet, table formats, lineage proposal |
| 16 | GCP or AWS application | Ingest to GCS/BigQuery or AWS equivalent; cost/IAM checks |
| 17 | Banking ledger domain | Reconciliation between event stream and settlement ledger |
| 18 | Governance and security | Access matrix, masking, audit trails, retention design |
| 19 | CI/CD and Docker | Automated tests, lint, image build and deployment checklist |
| 20 | Production operations | SLIs/SLOs, incident runbook, postmortem, rollback drill |
| 21 | Capstone architecture | Architecture ADR, requirements and measurable SLOs |
| 22 | Capstone batch layer | Historical ingestion, incremental jobs, backfill, reconciliations |
| 23 | Capstone streaming path | Event feed, state transitions, dedup and lag monitoring |
| 24 | Capstone production hardening | CI tests, data contracts, observability, threat review |
| 25 | Interview and portfolio sprint | SQL/Python mock, system design in English, refined CV |
| 26 | Final assessment | End-to-end demo, independent exam, feedback and application plan |

## Example capstone options

A. Bank payments data platform: payment events + ledger + daily reconciliation,
   batch and near-real-time reporting, auditability.
B. Securities analytics: orders/trades/positions/market data, end-of-day
   position reconciliation and market-data integrity checks.

Use A as the default, extend to B once the core concepts are comfortable.
All data must be synthetic or publicly licensed; do not copy private customer
records or production secrets into any AI tool.

## Work model

- Saturday: 5h independent DE coding/design with measurable acceptance tests.
- Sunday: 1h DE reliability testing, 2h AI agent delegation and diff review,
  2h SQL/system-design/English mock interview plus reflection.
- Keep source, docs, tests, agent logs and runbooks in one Git repository.
- End of each 4-week block with a scored checkpoint, demo and adjusted backlog.

## Evidence required for "done"

- Can reproduce the pipeline locally from documented instructions.
- Tests are run and actual output is provided.
- Data totals match independent reconciliation queries.
- Incremental reruns, late data, duplicates and failure recovery have tests.
- Architecture decisions, alternatives and operational constraints are explained.
- AI-generated changes are reviewed and accepted or rejected by the human.
