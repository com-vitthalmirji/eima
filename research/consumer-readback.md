# What does finance actually see?

The [second review](review.md#9-consumer-readback) adds a nested report.
It stayed at s16 after the parent reached s18.

26 December 2026 · PostgreSQL 18.7 · Local experiment

**A committed correction left finance reading EUR 9 instead of EUR 10.**
After a second correction the saved report showed the right total but the
wrong payments. The simplest successful path here was an ordinary SQL view.
It required no repair after either commit.

## The question an engineer needs answered

The [correction preview](correction-preview.md) checks whether the required
inputs are available. Suppose they are. Can the owner of the [daily sales
report](product-experience.md) confirm that the approved result is visible?

We compared an ordinary view with a materialized copy of that view. Both
read the same approved payments for 25 December UTC. A separate login with
read access to the reports queried each one through a new connection. The
test compared the complete returned row with fixed expectations supplied
independently of the SQL sum.

| Approved snapshot | Payments in cents | Live view after commit | Saved report before refresh |
|---|---|---|---|
| s16 | A +1200, B -300 | s16, 900 | s16, 900 |
| s17 | A +1200, B -200 | s17, 1000 | s16, 900 |
| s18 | A +1300, B -300 | s18, 1000 | s17, 1000 |

The saved report was refreshed and verified between the two changes. At s18,
a total-only check would have cleared the incident too early. These fixtures
include the day, snapshot and ordered contributions in each report row.
Real consumers may expose less evidence. If only a total is visible, the
two EUR 10 results cannot be distinguished from that total alone.

## What the operator could do

The [original policy](product-experience.md) forbids full refreshes.
[PostgreSQL refreshes the entire materialized view](https://www.postgresql.org/docs/18/sql-refreshmaterializedview.html).
The first attempt under that policy stopped and preserved s16. For a separate
experiment we explicitly allowed one refresh per invocation of this
single-day view. A table constraint limits the fixture to that day.

| Condition tested | Result |
|---|---|
| Expected predecessor and approved target match, refresh permitted | A separate maintenance login refreshed the view. Finance read back the expected s17 row. |
| Repeat the s17 request | The reader verified s17 and the driver skipped the write. |
| Request s17 after approval moved to s18 | The driver detected the changed source even though the saved report still matched s17. |
| Request s18 with the wrong predecessor or no permission | Both requests stopped. The saved row stayed at s17. |
| Withdraw the finance login's read access | The driver failed without a success receipt. After restoring access, the saved row was still s17. |
| Allow the s18 refresh after restoring access | Finance verified s18 and the changed contributions. |

## Implication for eima

Ask the owner which result consumers use and what would prove it is current.
Reuse that answer during publication and incident diagnosis. Where a live
view meets latency and cost requirements, it removes a refresh operation
and one way to serve stale data. Where a saved result is necessary, the
engineer needs to see the approved version, observed version, allowed action
and evidence still missing. A small SQL check may be sufficient.

The next comparison should use a real team's serving path. Identify where
the consumer actually reads, whether that interface exposes a version and
how the owner checks it today. A warehouse read alone cannot establish
what a separate dashboard cache displays.

## Reproduce and interpret

Run the [driver](harnesses/check.sh) from the repository root with Bash,
Scala CLI, JDK 21 and PostgreSQL 18 client and server tools on PATH.

```sh
bash research/harnesses/check.sh --postgres
```

The driver creates a disposable cluster. Commits, role permissions, reads
and refreshes are real. The approved rows, expected results and per-call
permission are synthetic. The upstream job is represented by a committed
SQL update. There is no scheduler, BI cache or live finance system.

The driver assumes one writer. Its reads and refresh are separate operations.
Another writer could change the source between them. The final check could
detect a mismatch after exposure but could not prevent it. The fixture
enforces no durable attempt budget, cost cap or deadline. It does not prove
safe concurrent repair, atomic publication across reports or a performance
advantage for either view.
