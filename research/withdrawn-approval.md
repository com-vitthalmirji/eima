# What if the owner withdraws approval while a repair waits?

27 December 2026 | [PostgreSQL replay](harnesses/approval.py) | [Previous writer test](stale-repair.md)

**A saved approval let a stopped repair publish after withdrawal.** The
report still matched the expected predecessor. To make withdrawal effective
at publication, the experiment moved the approval check into the update
that selects the visible report.

## What finance saw

The [finance fixture](harnesses/finance.csv) has two reports for 25 December.
Both total 1,000 cents. Sale A moves from 1,200 to 1,300 cents and refund B
from -200 to -300. A separate finance login checked the day, snapshot,
total and both contributions after each case.

| Order of events | Report visible to finance |
|---|---|
| Save approval, withdraw it, then check only the old report | s18 leaked through |
| Withdrawal holds the row, publication waits, withdrawal commits | s17 stayed visible |
| Publication holds the row, withdrawal waits, publication commits | s18 stayed visible after withdrawal |
| The target changes to s19 under the original request | s17 stayed visible |
| Withdraw request 1, approve the same target under request 2, resume request 1 | s17 stayed visible |
| Publish with request 2 and repeat it | s18 became visible once. The repeat updated zero rows. |

In both races, the test observed a blocked session through
`pg_blocking_pids` before releasing the first update. Finance still saw s17
while the first transaction was open. No sleep determined the winner.

## Which promises can the author make?

The fixture assumes withdrawal takes effect when it commits. It blocks
future publication. It does not recall a report already delivered.
The day, expected predecessor, target and request number come from the
approved repair. A replacement approval gets a new number, even for the
same target. The test models a single day with immutable report contents.

```sql
UPDATE release_day SET visible = target
WHERE day = DATE '2026-12-25' AND visible = 's17'
  AND allowed AND request = 1 AND target = 's18'
RETURNING visible;
```

The [Scala example](product/Report.scala) can explain a decision from
observed permission. With a saved boolean, a withdrawal between that
calculation and the write goes unnoticed. This local alternative puts
permission and the visible pointer on one PostgreSQL row. Both writers
contend for that row. At Read Committed a waiting update rechecks the
condition after the first writer commits. The cost is coordination on
that day and a requirement that all publishers follow the same protocol.

A zero-row update alone cannot distinguish a withdrawn request from an
already published result. Inspect the visible report and the current
request before considering another action. Never silently transfer a
worker to a replacement approval.

The probe uses privileged writers and a read-only finance login. It tests
the update order, not enforcement against a writer that bypasses the
predicate. Approval is fixture data. External workflow approvals, mutable
staged data, remote sinks and retroactive recall are outside this result.
Where approval and publication are independent, this test gives no basis
for promising withdrawal up to the moment of publication.

## Reproduction and evidence

Run `bash research/harnesses/check.sh --postgres` from the root with the
[usual harness prerequisites](README.md#supporting-experiments). The
probe uses the existing temporary cluster, psql and the Python standard
library. Tested with PostgreSQL 18.7 and Python 3.15.3.

I used gh on 27 December 2026 to trace the following changes.

- Airflow [replaced review details on task clear](https://github.com/apache/airflow/pull/73235).
  Its [later fix and tests](https://github.com/apache/airflow/pull/74688/files)
  reject a mismatched request timestamp when the client supplies one.
  That motivated the replacement case. [Workflow approval](https://airflow.apache.org/docs/apache-airflow-providers-standard/stable/operators/hitl.html)
  and committing a report remain separate operations.
- PostgreSQL's [executor](https://github.com/postgres/postgres/blob/REL_18_7/src/backend/executor/nodeModifyTable.c#L2600-L2655)
  and [isolation tests](https://github.com/postgres/postgres/blob/REL_18_7/src/test/isolation/specs/eval-plan-qual.spec)
  informed the two waiting updates. The [isolation documentation](https://www.postgresql.org/docs/18/transaction-iso.html)
  explains why checking a predicate on the updated row matters.
- [PostgreSQL practitioners](https://www.reddit.com/r/PostgreSQL/comments/17e0qw9)
  asked what happens to a waiting session. [Data engineers](https://www.reddit.com/r/dataengineering/comments/10tkcac)
  discussed validation timing. [Cybertec's example](https://www.cybertec-postgresql.com/en/transaction-anomalies-with-select-for-update/)
  illustrates surprises when a locking query reads several relations.
  Those sources led to an explicit wait check and a single-row comparison.
