# Can an older repair overwrite a newer report?

27 December 2026 | [Runnable comparison](harnesses/stale_repair.py) | [Previous correction](correction-release.md)

**Yes. On both engines, reopening the table and reusing an old decision
replaced a newer report.** A fresh reader then saw exactly what the older
writer expected. Checking every row after the write could not recover the
lost update.

## One decision, two writers

A repair reads version 0 of the source report and plans to publish version
1. While it pauses, another writer publishes version 2. These are source
labels carried by the rows, independent of storage snapshot IDs.

| Source version | A | B | Unique events |
|---|---:|---:|---:|
| 0, original | 2 | 1 | 3 |
| 1, proposed repair | 1 | 2 | 3 |
| 2, newer correction | 2 | 1 | 3 |

The newer correction deliberately restores the original counts. Comparing
counts alone would make version 2 look like the predecessor. Each run uses
a new local table. Separate handles force the order of reads and commits
in one process. A fresh reader verifies the competing change before the
paused writer resumes and checks all labels, versions and values afterward.

| What the paused writer does | Delta Lake via delta-rs | Iceberg via PyIceberg |
|---|---|---|
| Write with the original handle and no competitor | Version 1 verified | Version 1 verified |
| Reopen after version 2 and write the old candidate | Version 2 lost | Version 2 lost |
| Keep the original handle across the version 2 overwrite | Conflict, version 2 preserved | Conflict, version 2 preserved |
| Keep the handle when a peer already published version 1 | Conflict, exact result verified | Conflict, exact result verified |
| Keep the handle when a peer appends a row for C | Overwrite succeeded and retained C alongside version 1 | Conflict, original rows and C preserved |

The append is a separate stress case. It adds C with source label 2 to the
original table without replacing the other rows. It tests a change in table
membership, not a valid complete report. Both tested Delta releases left C
alongside the repair. Readback caught the extra row only after publication.
The conflict results therefore do not establish protection against every
change. An unexpected row is cause to stop and investigate.

## What work remains for the engineer?

The existing [recovery function](harnesses/correction.py) still distinguishes
an exact target, a known predecessor and an unexpected result. Keep the
observed snapshot with that decision through the commit. A fresh handle
starts from a new state. Reevaluate the repair before using it.

After a conflict, the probe used one fresh report read and zero retry
writes. An exact match verified the data already present. A different
result stopped the repair. The check of the competing writer before resume
is test instrumentation. No operator time or network cost was measured.

Keep approval explicit. The probe assumes version 2 supersedes version 1
and simulates the competing publication. It does not provide an approval
service, protect an approval that changes without a table write, or test
distributed locks. Where a destination cannot reject all relevant changes,
do not promise a safe automatic overwrite. A fresh read followed by a
separate write leaves another opportunity for a competing commit.

## Reproduce

With uv and Python 3.13.9, run from the root. Both commands use temporary
local files, a SQLite Iceberg catalog and PyArrow 22.0.0. Expected Delta
conflicts can emit error logs. Assertions check the actual exceptions and
the rows that remained visible. A failed assertion exits the command.

```sh
for version in 1.2.1 1.7.0; do
  uv run --with "deltalake==$version" --with 'pyiceberg[sql-sqlite,pyarrow]==0.10.0' --with pyarrow==22.0.0 python -B research/harnesses/stale_repair.py || exit 1
done
```

## Evidence that changed the test

I used gh on 27 December 2026 to trace reports, fixes and regression tests.

- [Delta issue 3622](https://github.com/delta-io/delta-rs/issues/3622)
  concerned 0.22.3. The [linked writer change](https://github.com/delta-io/delta-rs/pull/3515/files)
  removed an automatic refresh and tested concurrent blind appends. This
  prompted comparing a retained handle with a reopened one.
- [Delta change 5065](https://github.com/delta-io/delta-rs/pull/5065/files)
  adds conflict tests for a full overwrite after an append. It merged on
  13 December, after the [1.7.0 release](https://github.com/delta-io/delta-rs/releases/tag/python-v1.7.0).
  The [tag comparison](https://github.com/delta-io/delta-rs/compare/python-v1.7.0...c62538f2a9ba9a3a0b6cd960c862ffd28c8fcd82)
  places that merge outside the tested tag. The new implementation was
  not run here. Retest the append case before changing this conclusion.
- [PyIceberg issue 1366](https://github.com/apache/iceberg-python/issues/1366)
  involved a newly created table and another catalog. We seeded a report
  before racing. The [0.10.0 SQL catalog](https://github.com/apache/iceberg-python/blob/pyiceberg-0.10.0/pyiceberg/catalog/sql.py#L405-L480)
  checks the metadata location. [Later retry and validation tests](https://github.com/apache/iceberg-python/pull/3320/files)
  cover additional cases beyond this pinned release.
- [Data engineers using Athena](https://www.reddit.com/r/dataengineering/comments/15gaso1),
  [Databricks users](https://www.reddit.com/r/databricks/comments/1kkx3ca)
  and the [Databricks forum](https://community.databricks.com/t5/get-started-discussions/concurrent-update-to-delta-throws-error/td-p/65599)
  describe concurrent jobs across partitions. That motivated testing
  different write shapes. [Delta's concurrency guide](https://docs.delta.io/concurrency-control/)
  and [the AWS Iceberg article](https://aws.amazon.com/blogs/big-data/resolving-concurrent-write-conflicts-for-apache-iceberg-tables-in-amazon-redshift/)
  describe other engines. Their retry behavior cannot establish what the
  pinned Python clients do.

The next question is whether a writer can detect withdrawn approval when
the destination still matches its predecessor. Test that separately from
storage conflicts before expanding the product declaration.
