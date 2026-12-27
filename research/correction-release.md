# Can both readers trust a correction when the total stays the same?

27 December 2026 | [Delta replay](harnesses/correction.py) | [Parquet and Iceberg replay](harnesses/table_snapshot.py)

**A reader saw the new total with both old product counts.** Even checking
the total's source version would have passed. For the [two readers](two-readers.md)
that need one consistent report, publish both answers together and have
each reader select one verified report version for the whole read.

## The correction

One eligible event moves from A to B on 4 June. The owner approves source
version 1. Both readers require that version. Each event in this fixture
has one product. The unique count still uses distinct IDs. A fourth event
is a disable, and an unrelated event belongs to the next day.

| What a reader opens | A | B | Unique | Source versions |
|---|---:|---:|---:|---|
| Before correction | 2 | 1 | 3 | All 0 |
| After writing only the total | 2 | 1 | 3 | Products 0, total 1 |
| After recovery | 1 | 2 | 3 | All 1 |
| Injected wrong labels on old counts | 2 | 1 | 3 | All 1 |

The final case also passes a version-only check. Fixed expectations for
all three rows exposed it. The source version identifies input to the
calculation. A table snapshot identifies the published result. Those are
different facts even when the version numbers happen to match.

## Local measurements

The Delta source emitted two change records, the old A and new B for event
1 at version 1. Both identified the same day. We checked them against the
known correction and read the complete affected partition at that version.
The probe fixes the day in advance and cannot discover arbitrary missing
changes. It never uses the two changed rows as the entire day.

| Delta publication path | Visible during interruption | Correction writes completed before stop | Recovery writes |
|---|---|---:|---:|
| Separate tables, total first | New total and stale products | 1 | 1 for products |
| One report, acknowledgement lost after commit | All three new rows | 1 | 0 after verification |

The one-table path also kept the old result until the commit. Two separate
latest reads straddling that commit still returned different source versions.
A read pinned to the old report stayed old. A fresh read saw the complete
correction. Pinning gives consistency, and comparing with approval tells
the reader whether that consistent answer is current.

Reopening the corrected partition separately for each calculation returned
eight source rows in total. Reading once returned four. This is a separate
choice from publishing together. Both publication paths can reuse the same
calculation. The count excludes change records, setup and verification reads.
It measures rows returned to Python, not bytes scanned or money saved.
Recovery reused the computed candidate. A restart without that candidate
would need to retrieve or recompute it.

### The same report at other storage boundaries

- **Parquet and Arrow.** We replaced one of two local Parquet files. Both
  were readable and their Arrow schemas agreed. Concatenating the batches
  still produced the mixed row above. Replacing the second file fixed it.
  [Parquet metadata](https://parquet.apache.org/docs/file-format/) describes
  a file. [Arrow](https://arrow.apache.org/docs/format/Columnar.html) describes
  the values in memory. Neither tells these readers which two files belong together.
- **Iceberg.** With a SQLite catalog, one retained table handle kept the old
  report until refresh. A fresh handle saw the new report. Reading by the
  original snapshot ID still returned the old report. One overwrite produced
  two more snapshots. Scanning the parent chain by ID returned 3, 0 and 3
  rows respectively. The empty intermediate snapshot was addressable after
  commit. This is no evidence that a current reader saw an empty report
  during commit. The [pinned implementation](https://github.com/apache/iceberg-python/blob/pyiceberg-0.10.0/pyiceberg/table/__init__.py#L555-L610)
  describes multiple snapshots. [Issue 3577](https://github.com/apache/iceberg-python/issues/3577)
  and the [merged clarification](https://github.com/apache/iceberg-python/pull/4899)
  explain their visibility. Record the verified final snapshot. Selecting
  the first newer ID can select the wrong result.

## What an engineer still chooses

Use one result when both answers must appear together and share a release
schedule. Independent releases can suit different owners or freshness
requirements. A reader combining them then needs a common verified version
or must wait. If an engine already supports the required transaction, test
that path before adding publication machinery.

The reusable calculation takes the observed rows, the expected predecessor
and an independently checked target. An exact target needs no write. Only
the known predecessor is eligible for repair in this single-writer fixture.
Anything else stops. Opening tables, writing and reading back are separate
actions. This reuses the [earlier recovery rule](consumer-readback.md)
without assuming a matching total proves delivery.

The fixture uses fixed synthetic approvals and one sequential writer. It
models interruption by stopping between calls and discarding the write
result. It does not kill a process, revoke credentials, test concurrent
writers or simulate a network timeout. A second writer could invalidate
the check before overwrite. Never use this read-then-write example as a
concurrency guarantee.

## Platform checks for this correction

I checked documentation, issues, review patches and tests on 27 December
2026. Only the local paths above were executed. Each row below names the
existing capability and the question to verify before relying on it.

| Platform | What to verify for the move from A to B |
|---|---|
| [dbt](https://docs.getdbt.com/best-practices/materializations/4-incremental-models) | A lookback can miss older corrections. Select the affected day explicitly and verify both groups, including the old group if it vanishes. |
| [Snowflake](https://docs.snowflake.com/en/user-guide/dynamic-tables/data-consistency) | A dynamic table pipeline refresh reads consistent inputs. Ad hoc reads can see different latest versions. Compare data timestamps or request a coordinated refresh. |
| [Databricks](https://docs.databricks.com/aws/en/transactions/) | Test a multi-table transaction on supported compute with catalog commits enabled for the participating Unity Catalog managed Delta or Iceberg write targets. The local Delta run used independent commits. |
| [Delta Lake](https://docs.delta.io/delta-change-data-feed/) | Check change feed availability for the requested versions. Verify both images of an update. Retention can remove historical evidence. |
| [Apache Iceberg](https://iceberg.apache.org/docs/latest/spark-queries/) | Read the final approved snapshot of each table. Confirm it remains available before promising replay. |
| [Apache Hudi](https://hudi.apache.org/docs/table_types/) | For merge-on-read tables, compare a snapshot query with a read-optimized query before compaction. The latter can omit changes still in log files. |
| [Airflow](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html) | Several updates can yield one downstream run. Check the source versions actually processed. |
| [Azure Data Factory](https://learn.microsoft.com/en-us/azure/data-factory/tumbling-window-trigger-dependency) | Rerun the affected window and check dependents. Verify report contents after the dependency succeeds. |
| [Microsoft Power BI](https://learn.microsoft.com/power-bi/connect-data/asynchronous-refresh) | Check enhanced refresh commit mode. A partial batch can leave only some changes applied. Inspect the displayed result. |
| [AWS Redshift](https://docs.aws.amazon.com/redshift/latest/dg/materialized-view-refresh-sql-command.html) | CASCADE refreshes eligible nested materialized views in one transaction. Check the source type first. Iceberg materialized views do not support CASCADE. |
| [GCP BigQuery](https://docs.cloud.google.com/bigquery/docs/transactions) | Eligible DML can commit both tables together. Verify the transaction and then the consuming queries. |
| [Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html) | Independent keys can change separately. If a reader uses a single object listing immutable report files, test [If-Match](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html) on replacement of that object. |
| [Google Cloud Storage](https://docs.cloud.google.com/storage/docs/consistency) | Batch operations can succeed independently. A [generation match](https://docs.cloud.google.com/storage/docs/request-preconditions) protects a specific object from stale replacement. |
| [Azure Blob Storage](https://learn.microsoft.com/en-us/azure/storage/blobs/concurrency-manage) | Compare the blob ETag with If-Match. A stale writer must reread state after rejection. |

### How the evidence affected the test

I used gh to follow issue discussions into implementation and regression
tests. The dbt-core repository redirected to dbt-labs/dbt. Open reports
and proposed changes below are leads, not verified fixes.

- [dbt microbatch issue](https://github.com/dbt-labs/dbt/issues/17512)
  and [proposed fix](https://github.com/dbt-labs/dbt/pull/17520) describe
  predicates carrying across batches. The probe checks duplicate labels
  and includes an unrelated day. [The dbt forum](https://discourse.getdbt.com/t/on-the-limits-of-incrementality/303)
  explains why an explicit old-day correction matters.
- [Delta's change feed example](https://delta.io/blog/2023-07-14-delta-lake-change-data-feed-cdf/)
  informed the two-image assertion. [A Spark gap report](https://github.com/delta-io/delta/issues/8581)
  and [proposed regression test](https://github.com/delta-io/delta/pull/8582/files)
  cover missing commits. [A merged delta-rs test](https://github.com/delta-io/delta-rs/pull/5147/files)
  checks enablement at the starting version. Neither case was exercised by
  our intact one-version feed.
- [Airflow's conditional asset issue](https://github.com/apache/airflow/issues/77256)
  and [open scheduler change](https://github.com/apache/airflow/pull/77263/files)
  concern nested scheduling expressions. We check the report independently
  of any scheduler signal. [BigQuery's client test](https://github.com/googleapis/python-bigquery/pull/978/files)
  locates transaction evidence on the child job. [GCS examples](https://github.com/googleapis/python-storage/pull/949/files)
  show where generation checks enter a write.
- [Data engineers](https://www.reddit.com/r/dataengineering/comments/1bc85h9),
  [Snowflake users](https://www.reddit.com/r/snowflake/comments/1x6p6lp/dynamic_table_lag_question/)
  and [Databricks users](https://community.databricks.com/t5/get-started-discussions/delta-table-zero-downtime/td-p/153561)
  raised partial loads and reader timing. We therefore read between writes
  and across a commit. [Concurrent Iceberg writers](https://www.reddit.com/r/dataengineering/comments/1rp8x15)
  point to the remaining race, outside this experiment.

## Reproduction

Run from the root with uv and Python 3.13.9. Both scripts create temporary
local data and need no cloud accounts. Dependency downloads may require a network.

```sh
uv run --with deltalake==1.2.1 --with pyarrow==22.0.0 python -B research/harnesses/correction.py
uv run --with 'pyiceberg[sql-sqlite,pyarrow]==0.10.0' --with pyarrow==22.0.0 python -B research/harnesses/table_snapshot.py
```

Next, pause an authorized repair after reading the predecessor. Commit a
newer correction through a second writer, then resume the first. Verify
the reader still sees the newer result and count retries and rereads.
