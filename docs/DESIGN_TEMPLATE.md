# System design mini-case - answer in 1-2 pages

Your bank produces 2 million payment events per day across core banking,
mobile payment, and card systems. Ingest may be up to 7 days late. Business
wants daily payment metrics with a 15-minute freshness SLO and full audit
trails. Customer data must be protected. Both a local/on-prem and a cloud
solution are acceptable if you justify your choices.

Answer these seven questions:

1. Draw the data path: sources, CDC/file/API ingestion, raw, validation,
   transformation, serving, and consumption.
2. Which components handle orchestration, incremental loads, retry, and replay?
3. What is the event key and business key? Where is idempotency enforced?
4. How do you handle late data, corrections, reversal events, and backfill?
5. How do you reconcile raw events against ledger and daily aggregates?
6. Define three SLOs and at least five alerts or data-quality checks.
7. How do you secure account identifiers, secrets, access logs, and retention?

No architecture diagramming tool is necessary. ASCII or Mermaid is enough.
