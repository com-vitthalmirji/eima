# When can the worker acknowledge a redelivery?

The [second review](review.md#5-delivery) separates application
acknowledgement from broker progress and durable output.

Investigated 2026-12-26. [ADR-0001](../docs/adr/0001-keep-business-rules-and-event-identity-explicit.md)
covers the choice of identity. This experiment tests one use of that choice.

**Invariant.** Preserve both distinct events for one account. Emit an ACK only
after observing a committed posting with the expected event ID, account,
amount and revision. A different payload under the same ID must leave the
original untouched and stop processing that delivery.

## Experiment

The [Scala fixture](harnesses/Declaration.scala) computes the posting and the
next permitted action. It can replay a decision from recorded evidence without
touching storage. The [worker](harnesses/Delivery.scala) reads the destination
and performs at most one conditional insert. The event ID is the primary key
of the result row, so identity and output commit together.

The [driver](harnesses/check.sh) starts a separate JVM for each delivery.
It checks exit status, captured output and the full ordered table through a
separate connection. It uses literal expected rows independent of the Scala
transformation. All data is synthetic and fixed. SQL interpolation here is
limited to those literals and must never receive external input.

```text
Driver                 Worker                         PostgreSQL
deliver e1          -> read, insert, commit        -> e1 visible
                       halt before ACK
inspect rows        --------------------------------> e1 present
redeliver e1        -> read and compare            -> e1 matches
receive ACK         <- acknowledge with no insert
deliver changed e1  -> read and compare            -> e1 differs
receive STOP        <- refuse overwrite
```

## Observations

| Intervention | Observed outcome |
|---|---|
| Close the writer connection with an uncommitted insert, then halt | A fresh connection saw no rows. No ACK was emitted. |
| Commit the retry and halt before ACK | The driver read exactly e1, a1, −200, v1. No ACK was emitted. |
| Redeliver e1 to a fresh worker | The worker emitted ACK. The original row was unchanged. |
| Change e1 to 100 cents | The worker emitted STOP. The original row was unchanged. |
| Change only the account on e1 to a2 | The worker emitted STOP. The posting still belonged to a1. |
| Deliver e2 for a1 | The worker emitted ACK. Both original e1 and e2 for 500 cents were present. |
| Rename the table before reading | The worker failed with a missing relation and emitted no ACK. After restoring the name, both rows matched. |

A changed revision, an exhausted insert budget and unknown evidence were
checked separately in pure calculations. An actual SQL read error terminates
the worker before a decision. It does not produce an empty lookup.

### Checking the verifier

On 2026-12-26 the original suite passed even when a temporary copy of
`decide` ignored account differences. The amount conflict exercised only
one field. The new checks vary the account alone and require both a stop
decision and an unchanged stored row. To reproduce the negative control in
a disposable copy, replace `actual == expected` with
`actual.copy(accountId = expected.accountId) == expected` in `Declaration.scala`.
The offline check must fail. To test the database check independently, restore
the policy and replace `account` with `expected.accountId` when reconstructing
the stored posting in `Delivery.scala`. The driver must reject `ACK e1`.

## Trade-off and limits

Blindly ignoring all key conflicts would let a changed payload pass unnoticed.
Comparing the stored value costs a read on every delivery and a second read
after an insert. This is a correctness experiment. It opens a fresh database
connection per statement and provides no throughput measurements.

Use this as a baseline only for an immutable ledger with unique event IDs
and authoritative reads. Revisit the protocol if rows can change or expire,
or if a destination cannot enforce key uniqueness. Reject unsupported delivery
guarantees in those cases. Capability negotiation remains untested.

The source is a script. ACK is a line on stdout. The database stays running.
The driver interrupts the worker after a known commit, without simulating
loss of PostgreSQL's commit response. Concurrent writers, broker offsets,
database crashes, external side effects and exactly-once delivery across
systems remain unverified.

## Reproduction

Tested on macOS with Bash, JDK 21, Scala CLI 1.20.0, Scala 3.10.1 and
PostgreSQL 18.7. Run as a non-root user with `initdb`, `pg_ctl` and `psql`
on PATH. The script starts its own cluster in a private temporary directory,
disables TCP, uses a Unix socket and stops the server on exit.

```sh
bash research/harnesses/check.sh --postgres
```

After the [offline checks](declaration.md#observed-standard-output), the
driver printed the following lines.

```text
Before commit: no row, no ACK
After commit: one row, no ACK
Redelivery: ACK e1, one unchanged row
Conflicting payload: STOP e1, one unchanged row
Different account: STOP e1, one unchanged row
Same account: ACK e2, two distinct rows
Unavailable ledger: worker failed, no ACK, rows unchanged
```
