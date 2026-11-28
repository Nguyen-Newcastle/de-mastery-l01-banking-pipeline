# AI agent round - only after independent SQL/Python submission

Use your Codex agent as a junior DE working on an existing repository.

Goal: improve test coverage and operational robustness without changing
business definitions or changing source data.

Suggested agent prompt:

"Inspect this payments ETL assessment repository. Do not edit any source CSV.
First, write a short test plan including late arrivals, duplicate event_id,
logical duplicate settlements, orphan reversals, amount mismatch, malformed
amounts, and idempotent re-runs. Then add focused tests and propose small
refactorings for maintainability. Do NOT modify business rules without asking.
Run the test suite and report which tests fail and why. Do not claim success
without actual test output."

You must personally review the final diff. Document:
- Prompt(s) used and what files the agent changed.
- One correct agent decision and one decision you rejected or changed.
- Test commands run and actual outputs (not paraphrased success claims).
- Residual risks, security concerns, and what requires human sign-off.

Bonus: ask the agent to design a GitHub Actions check (do not deploy).
