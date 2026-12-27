# Does a shared report declaration pay for itself?

27 December 2026 | [Scala comparison](harnesses/Comparison.scala) | [PostgreSQL runner](harnesses/check.sh)

**Ordinary Scala needed no extra field list. A small contract detected a
wrong field type earlier. Wrapping that contract, the calculation and a
retry limit in one report removed no further edit or recovery action in
this trial.** Keep the ordinary path as the baseline. Use a typed contract
where checking the output before data arrives is worth maintaining it.

[ADR 0002](../docs/adr/0002-start-with-one-scala-report.md) applies these findings to the first implementation.

## What was compared

[Issue 19](https://github.com/com-vitthalmirji/eima/issues/19) set the
criteria before the experiment. Reject a missing field, a wrong result or
an unauthorized retry. Compare the work remaining on paths that pass.
Use the smallest one unless another demonstrates a saving.

The [public field addition](field-addition.md) included a distinct bounce
count. This smaller local exercise adds that count to an event count for
one product and one sealed day. The worker takes IDs 1 through 10 from a
filtered batch. Synthetic events 1 and 10 are bounces. Event 1 arrives
twice. The independent expectation is ten events and two bounces. This
is a controlled reproduction of parts of real workflows, not a production
deployment or an interview.

| Path | How the author supplies the result | Earliest rejection of a String count |
|---|---|---|
| Ordinary Scala and SQL | Compute a case class. Read its field names with productElementNames. | Runtime encoding of the wrong product |
| Contract extension | Extend the [existing label helper](harnesses/Declaration.scala) with a check that each element is a Long. | Compiler rejects derivation for the wrong product |
| Shared declaration | Bind that output contract, the function and the retry limit in Report. | Same compiler check as the extension |

This tests the specific claim that a wrapper saves work. All paths share
the same input, function, SQL boundary, retry policy and independent
reader checks. Giving one path a weaker recovery algorithm would measure
that algorithm instead. The contract check covers the derived helper on
flat count records only. The native case class also rejects a String passed
to a Long constructor. The difference appears when the entire declared
output changes type. Neither approach can infer the meaning of a bounce.

## Author and operator work

The unit of change is a fact or operation visible in the fixture. These
are counts from the implementations, not estimates of engineering hours.

| Work for this change | Ordinary | Contract | Report |
|---|---:|---:|---:|
| New case class field and new business expression | 1 each | 1 each | 1 each |
| New name in a separate application mapping list | 0 | 0 | 0 |
| New destination column | 1 | 1 | 1 |
| New count to specify independently in the expected result | 1 | 1 | 1 |
| Retry limit settings per path | 1 | 1 | 1 |
| Insert attempts after an interrupted uncommitted write, including the first attempt | 2 | 2 | 2 |
| Insert attempts when the worker stopped after commit, including the first attempt | 1 | 1 | 1 |
| Extra writes after a denied retry, exhausted retry or conflicting result | 0 | 0 | 0 |

All three used one existing database cluster, one table at a time, the same
reader login and one schema change. Each worker received the same ID list
in memory. A restart rebuilt the candidate. No production source scan was
timed. Each committed restart inspected the destination once through the
reader login before the runner independently checked it. Every path still
needs the SQL operation, consumer check and independent expected data.

The simple path needs an output value to obtain names this way. The
extension can supply them before running the transformation. It adds
a compile-time tuple walk and a contract encoder to maintain. The report
adds a type and two methods for preparation and explanation. Its offline
field list already exists on the contract. The trial uses a two-count
result, so the [single-total prototype](one-declaration.md) could not be
used unchanged. This is a comparison of the authoring choices, not a test
of a complete framework.

## Failure sequence and reproduction

Run `bash research/harnesses/check.sh --postgres` from the root with the
[listed prerequisites](README.md#supporting-experiments). Tested with
Scala CLI 1.20.0, Scala 3.10.1, JDK 21 and PostgreSQL 18.7.

1. Inspect the old table through information_schema. All paths detected
   the missing bounces column. Add it and rerun. The fixture checks column
   names, order and SQL types. The table has one publication slot.
2. Close the writer session with an open transaction and terminate the
   worker with exit 75. Withhold permission, then exhaust the attempt
   budget in a separate probe. Both left the slot empty. Permit a retry
   and check all fields through the finance login.
3. Start with an empty slot again. Commit and terminate the worker before
   it reports success. Restart and verify the row. The database identity
   sequence records attempts even on rollback or a suppressed insert.
4. Preload ten events with only one bounce. Every worker stopped and left
   the wrong row untouched. This is an unresolved incident. The worker
   also checked reordered input, a conflicting duplicate and a missing
   final event against the fixture.

The clock, permission and attempt history are not durable services in this
trial. The operator scenarios are supplied by the runner. It simulates a
lost worker response after a real commit, not a database network partition.
[Concurrent writers](stale-repair.md) and [withdrawn approval](withdrawn-approval.md)
need separate destination guarantees. A passing run establishes neither.

## What public changes actually cost

I checked GitHub with gh on 27 December 2026, following file patches,
review comments, issue discussions, tests and merge timestamps. Separate
time spent working, time waiting for a release and time running a backfill.

| Public record | Observable work | What remains unknown |
|---|---|---|
| [Mozilla 9513](https://github.com/mozilla/bigquery-etl/pull/9513/files) | Four fields, two files. The [missing schema review](https://github.com/mozilla/bigquery-etl/pull/9513#discussion_r3357176009) at 15:38:40 UTC preceded the [correcting commit](https://github.com/mozilla/bigquery-etl/commit/c5af8d43ab79756a65f4b1a76ef29a2d03b02d2c) at 15:51:15 by 12 min 35 s. Open to merge took 4 h 48 min 12 s. | Time spent typing or reviewing, and whether a tool produced the schema |
| [Mozilla 10122](https://github.com/mozilla/bigquery-etl/pull/10122) and [10126](https://github.com/mozilla/bigquery-etl/pull/10126) | Managed staging failed for a script-based table. The author reports one manual invocation inserting 827,059 rows, daily reconciliation and cancellation of the managed entry. The merges were 1 h 46 min 53 s apart. | Operator minutes and compute charges. The cost column reconciled here is a business value. |
| [Mozilla 10340](https://github.com/mozilla/bigquery-etl/pull/10340), [fix](https://github.com/mozilla/bigquery-etl/pull/10337), [rerun](https://github.com/mozilla/bigquery-etl/pull/10351) and [completion](https://github.com/mozilla/bigquery-etl/pull/10357) | The first run filled 578 of 588 days. Ten missing days and one invalid key required an 11-day correction. The rerun and completion merges were 68 h 20 min 1 s apart, spanning a weekend. | Job duration, author time and final consumer observations |
| [PostHog's incident timeline](https://github.com/PostHog/post-mortems/blob/cad5e7e4abc7d365f7de1083161a6831e0ad2fb9/2026-02-20-posthog-us-logs-data-loss.md) | The reported Kafka replay ran from 10:05 to 12:21 on 20 February, 2 h 16 min. Three days of retained events limited recovery. | The share of that time requiring human attention |

I reconstructed the [rerun dates](https://github.com/mozilla/bigquery-etl/blob/e8e941e9b3a693039013304b84fd9bbdbd6a4cb5/sql/moz-fx-data-shared-prod/search_derived/search_kpi_clients_daily_v1/backfill.yaml)
from 404 inclusive run dates, 30 August 2025 through 7 October 2026.
Removing 393 distinct exclusions and shifting each remaining date back
one day matched all 11 dates in the completion report. The author checked
platform coverage, duplicate and null keys and source totals. New deletion
requests changed some historical results. An old expected row can itself
go stale. The fixture assumes sealed inputs. Generating a date list could
remove clerical work, but the evidence does not establish manual entry of
393 dates or the right to replay deleted records.

A [StreamSets customer case, page 12](https://go.streamsets.com/rs/535-TEA-657/images/Dollars_and_Sense_of_DataOps_Whitepaper.pdf#page=12)
reports 10 to 20 engineering hours per added column before automation at
Generate Capital. This is a vendor-reported example with a different
pipeline. It is not a baseline for this project. The public evidence
supports testing repeated work. It cannot supply our team's labor cost,
intervention rate or return on investment.

## Checks against existing tools and practitioner reports

- [dbt's contract issue](https://github.com/dbt-labs/dbt/issues/7975),
  [merged implementation and tests](https://github.com/dbt-labs/dbt/pull/8006/files)
  and [contract reference](https://docs.getdbt.com/reference/resource-configs/contract)
  show existing schema checks. The trial gives all paths a real destination
  check. [Scala derivation](https://docs.scala-lang.org/scala3/reference/contextual/derivation.html)
  supplies structure only.
- [Dagster's optional-output regression](https://github.com/dagster-io/dagster/pull/32194/files),
  its [downstream example](https://dagster.io/blog/asset-lineage-downstream-impact-analysis)
  and [Databricks expectations](https://docs.databricks.com/aws/en/ldp/expectations)
  prompted separate checks for an absent result and a wrong result.
  [AWS's retry article](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
  informed the lost-response case. These products were not benchmarked.
- [Data engineers on contract maintenance](https://www.reddit.com/r/dataengineering/comments/1of9pi5),
  [a Power BI refresh report](https://www.reddit.com/r/PowerBI/comments/1t53gko)
  and [the dbt forum on stale rows](https://discourse.getdbt.com/t/running-backfills-in-incremental-models-obsolete-records-may-persist/7661)
  motivated counting manual checks separately from verifying the consumer.
  The [GitLab incident handbook](https://handbook.gitlab.com/handbook/enterprise-data/data-governance/incident-management/)
  gives context for handoffs. No interviews or stopwatch measurements
  were available.

## What would change the recommendation?

Reconsider the wrapper if a second real product removes a repeated rule,
mapping or manual intervention after setup and maintenance while passing
the same failure cases. Keep an independent owner expectation. A measured
saving on one workflow would justify a narrow implementation trial.
