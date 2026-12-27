# Which results can people trust after a rule changes?

The [second review](review.md#7-historical-corrections) asks which
historical adjustments a rerun must preserve.

26 December 2026 · Public case review and a worked example

**First task worth testing.** Give the engineer a reviewable answer to
"what changed, what needs recomputing, and which results can people use now?"
Show it before requesting a write. Use the same evidence to explain what
remains outstanding afterwards.

Two changes to Wikimedia's readership data expose this work. They share an
organisation and data estate. They do not establish how often other teams
face it. These are public records, with no interviews or access to live systems.

## A planned change to referral categories

[Wikimedia T406531](https://phabricator.wikimedia.org/T406531) records a
request to recognise additional sources of incoming traffic. Product and
engineering contributors discussed which categories would be useful and
which inputs should count. After deploying the classification change, the
engineer inspected incoming data and began reprocessing the hourly Hive
table from 10 May 2025 at 04:00, one month at a time.

Long domain names exposed a performance problem during historical processing.
The engineer reported that one hour of input could take two days to process
and submitted a fix. On 10 November the ticket reported that the downstream
Druid data sources had also been rebuilt.

**What to take from this.** Seeing the new categories in fresh data answered
one question. It left the historical range and the serving system outstanding.
Ask the owner which history must change. Show progress separately for each
output. Test a difficult historical sample before committing the full budget.
The two-day figure describes an exceptional input, not typical processing time.

## An unexpected rise in readership

[Wikimedia T395934](https://phabricator.wikimedia.org/T395934) documents
an investigation into a rise in May 2025 readership metrics. The team obtained
a temporary retention extension while investigating. Revised automated
traffic detection went live in August. The investigation closed on
24 September. A comment the next day directed readers to a separate backfill
task. The ticket also records a related statistics update closing on 23 October.

**What to take from this.** A change in the metric needed investigation by
people who understood it. Once they chose a correction, input availability
and downstream progress became operational questions. Closing an investigation
does not establish when every consumer saw corrected figures. The public
timeline gives no reliable measure of person-hours, and we did not verify
the final datasets.

The later [incident runbook, revision 2491078](https://wikitech.wikimedia.org/w/index.php?title=Data_Platform_Engineering/Automated_Traffic_Incident_Runbook&oldid=2491078)
documents how engineers identify dependent jobs, derive different date ranges
for different schedules, check parent readiness, pace reruns and keep analysts
informed. It describes a six-week budget for this work. That is a planning
limit, not the measured duration of either case. The runbook is separate
evidence of the procedure, not a reconstruction of every action taken in 2025.

## What should the engineer have to specify?

| Supply or confirm once | Reuse where the evidence supports it |
|---|---|
| Which business rule changed, approved effective interval and owner | Explain the change and identify candidate products through declared dependencies |
| Event clock, time zone, window boundaries and output cadence | Calculate affected outputs and required inputs separately |
| Authoritative inputs, retention and consumer checks | Flag unavailable history and show which results have independent evidence |
| Permitted actions, budgets and stopping conditions | Show a bounded proposal and the reason any action is blocked |

Reuse existing metadata where its meaning is clear. A dependency edge alone
does not tell us how far back a calculation reads. Unknown windows, undeclared
consumers and unverified retention must remain visible. Never extend retention,
change the definition of a metric or authorise a historical rewrite by inference.

## Worked example for the sales report

This synthetic extension of the [daily report](product-experience.md) tests
the arithmetic independently of a scheduler. The same payments also feed an
hourly rolling total. Each output labelled H includes the hour starting at H
and the preceding 23 hourly buckets. All timestamps are UTC. Assume complete
hourly inputs, no gaps and no other dependencies.

Finance corrects one payment in the hour beginning 31 January 2026 at 23:00.
It retains the original event time. Assume the outputs already exist.

| Question | Expected answer |
|---|---|
| What input changed? | One hourly bucket, 31 January at 23:00 |
| Which daily totals change? | Only 31 January. The daily report reads payments directly. |
| Which rolling totals change? | 24 hourly outputs from 31 January at 23:00 through 1 February at 22:00 inclusive |
| What must be readable to recompute those rolling totals from scratch? | 47 distinct hourly buckets from 31 January at 00:00 through 1 February at 22:00 inclusive |
| What must stay untouched? | The 1 February daily report, the rolling output at 1 February 23:00 and every other unaffected output |

The following check enumerates windows around the correction. Run with Python 3.
It verifies the expected ranges only. No platform was queried.

```python
from datetime import datetime, timedelta

hour = timedelta(hours=1)
changed = datetime(2026, 1, 31, 23)
windows = {
    changed + i * hour: {changed + (i - j) * hour for j in range(24)}
    for i in range(-48, 49)
}
affected = {t for t, inputs in windows.items() if changed in inputs}
required = set.union(*(windows[t] for t in affected))
assert affected == {changed + i * hour for i in range(24)}
assert required == {changed + i * hour for i in range(-23, 24)}
```

**Test a refusal too.** Remove the 31 January 00:00 input and assume there
is no approved substitute. The daily report and first rolling output lack
required evidence. The other 23 rolling windows do not require that hour.
If finance requires both products to move together, hold the entire release.
If they can move independently, show readiness separately. The owner chooses
that policy. This calculation grants no write permission.

## Compare the simplest alternatives first

[Airflow 3.4 backfill](https://airflow.apache.org/docs/apache-airflow/3.4.0/core-concepts/backfill.html)
already previews candidate dates for a DAG, supports reprocessing options
and limits active runs. Use those capabilities in the baseline. This reference
does not identify the version deployed in the cases above.

| Path | What to give the engineer | What to count |
|---|---|---|
| Existing tools | Scheduler preview, existing scripts, dependency information and consumer checks | Manual interval calculations, handoffs, queries and time to a correct answer |
| Contract extension | Same tools plus a pure calculation of read and write ranges from known windows | Additional metadata, maintenance and any remaining manual checks |
| Shared product declaration | Same facts reused for preview, run constraints and consumer verification | Duplicate entries removed, integration work added and evidence still gathered by hand |

Run the complete and missing-input cases on each path. Require the exact output
set, proof of available inputs, a refusal when policy requires it and a
consumer-visible check after any authorised change. Reject a result that
silently skips a day or writes extra partitions. Record setup and repeat work
separately. No comparative timings have been collected.

**Decision still open.** Start with a read-only comparison. If a small
contract extension and the existing runbook give the same dependable answer
with less work, keep them. Before choosing an integration, observe a team
handling a real correction and ask the report owner what evidence lets them
resume using the result.

## External cross-checks

27 December 2026. This follow-up revisits the earlier studies. GitHub issues,
comments, pull requests and changed files were inspected with `gh`. The
community reports below supplied failure cases. They do not indicate frequency.

### Contract changes

The [Avro specification](https://avro.apache.org/docs/1.12.0/specification/#aliases)
allows implementations to use aliases. [Avro PR 2633](https://github.com/apache/avro/pull/2633/files)
changed the Rust compatibility calculation. That change cannot establish
behaviour in another reader. A [converter version question](https://forum.confluent.io/t/how-to-find-out-which-avro-version-is-supported/9836)
and a [discussion of source changes](https://www.reddit.com/r/dataengineering/comments/1kzlnk0/)
highlight separate dependencies on the deployed converter and the producer.
The [rename experiment](declaration.md#field-rename) remains limited to maps.
Before claiming compatibility, test the deployed reader against historical
records and confirm the change in meaning with the producer.

### Delivery and identity

A comment on [JDBC sink issue 412](https://github.com/confluentinc/kafka-connect-jdbc/issues/412)
points to [PR 605](https://github.com/confluentinc/kafka-connect-jdbc/pull/605/files).
That fix generates a no-op for conflicts when every column belongs to the
key. The [ledger](delivery.md) has non-key values that must be compared.
Ignoring any duplicate would miss changed payments. A [Confluent forum example](https://forum.confluent.io/t/jdbc-sink-connector-upsert-on-non-primary-key-field/7095)
distinguishes a generated database key from an incoming business key.
[Kafka users](https://www.reddit.com/r/apachekafka/comments/fhh4wc/) also
report key configuration affecting deletes. Our fixture covers immutable
inserts only. It makes no claim about those delete semantics.

### Historical corrections

[Dagster's partitioning article](https://dagster.io/blog/partitioned-data-pipelines)
describes computing subsets of a dataset. A [backfill discussion](https://www.reddit.com/r/dataengineering/comments/1erduof/)
shows the practical constraint of a single writer while regular processing
continues. The [dbt community example](https://discourse.getdbt.com/t/adding-a-column-to-an-incremental-model/55)
separates a schema change from filling historical values.

[Dagster issue 14856](https://github.com/dagster-io/dagster/issues/14856)
reported unexpected rolling windows with different start dates on 1.3.10.
We added a [boundary check](harnesses/preview.py) on 1.13.35. The input
begins 1 January and the rolling output starts 31 January at 23:00 UTC.
All 24 output-to-input mappings matched the existing case. This is one
variation inspired by the report. It does not establish resolution of the
original issue or safe concurrent execution.

### Consumer verification

The [shared examples review](acceptance.md#what-the-external-evidence-changed)
covers report verification, cache scope and the limits of upstream checks.
The recurring question across these cases is which observation would change
the next action. The public sources give no comparative effort measurement
for this project.
