# L01 — PASS Certificate

**Program:** Data Engineer Mastery (L01–L26)  
**Lesson:** L01 — Baseline: Bank Payment Pipeline  
**Assessment date:** 2026-12-05  
**Certificate recorded:** 2026-12-06  
**Verdict:** **PASS**  
**Next lesson unlocked:** **L02 — SQL: Lifecycle State & Window Functions**

## Scorecard

| Dimension | Score | Evidence/status |
| --- | ---: | --- |
| Knowledge | Completed; numerical score not finalized (/10) | Prior L01 knowledge Q&A; no numeric value invented |
| Interview / architecture reasoning | 12/15 | System Design response and English follow-up |
| Independent hands-on | 32/35 | Python, DuckDB SQL, outputs, acceptance and regression tests |
| Data reliability / incident handling | 14/15 | Three simulated production incident responses (4.5/5, 5/5, 4.5/5) |
| Codex agent engineering | 13/15 | Prompt log, reviewed diff, test evidence and human sign-off |
| Technical English | 9/10 | Technical interview and conflicting-event follow-up |
| **Verified conservative subtotal** | **80/100** | Includes zero unawarded Knowledge points; final exact score not recorded |

**Gate check:** Minimum total >=80; Hands-on >=28; Reliability >=12; Agent >=9. All three required floors passed. **No critical defect was confirmed in the assessed scenarios.** This certificate records the verified assessment decision, not an independent CI attestation.

## Evidence

1. Independent initial implementation: [commit f831408](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/commit/f831408dfe6e7103077960452dbee89d7292ffc2).
2. Reviewed Hands-on fixes and regression tests: [commit 06dd5cb](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/commit/06dd5cb523843497c4585cd034860918c5698f36); `docs/test-results.txt` records `7 passed`.
3. System Design response: [docs/DESIGN_RESPONSE.md](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/blob/main/docs/DESIGN_RESPONSE.md), [commit f6d6577](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/commit/f6d6577c0eb8d411093187a3a0d37868e5a74650).
4. AI Agent Challenge: [commit f3062b4](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/commit/f3062b4601c31cd3184d906fcb6491067a507aca) on [feat/l01-agent-challenge](https://github.com/Nguyen-Newcastle/de-mastery-l01-banking-pipeline/tree/feat/l01-agent-challenge); `docs/AGENT_LOG.md`, `tests/test_operational_regression.py`, and `docs/agent-test-results.txt` recording `18 passed in 3.05s`.
5. Technical interview and incident evidence: L01 project chat (including recovery, backfill, and partial-publish incident responses); this conversation is the assessment record.

**Verification limitations:** Test outputs above were submitted in GitHub and source/diffs reviewed, but the evaluator did not execute the suite independently. Incident handling was assessed from written simulation responses, not a deployed production environment. The AI Agent branch is separately preserved and need not be merged for this certificate to reference it.

## Remaining risks and follow-up

- Test coverage for sums exceeding BIGINT when individual input amounts are valid.
- Crash-consistent atomic publication of the two report files is designed, not implemented in this lab.
- After rollback to a financially stale report version, keep the status provisional/disputed until approved reconciliation.
- Knowledge numerical score was not formally captured; no points were fabricated.

## Official lesson gate

```text
LESSON: L01
STATUS: PASS
TOTAL: >=80/100 (verified conservative minimum)
KNOWLEDGE: completed /10; exact score not recorded
INTERVIEW: 12/15
LAB: 32/35
RELIABILITY: 14/15
AGENT: 13/15
ENGLISH: 9/10
CRITICAL_DEFECTS: none confirmed in assessed evidence
DATE: 2026-12-05
CERTIFICATE_RECORDED: 2026-12-06
NEXT_UNLOCK: L02
```

**Issuer:** ChatGPT — Data Engineer Mastery technical assessment.  
**Scope:** Course progression certificate for project learning; not an external professional certification.
