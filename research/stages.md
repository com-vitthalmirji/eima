# Where should a payout report switch execution engines?

27 December 2026. A [checked sum](report-apis.md) paid to copy a JVM array
for one calculation. Here we give each engine an input path and collect
only four result rows. The question for [ADR 0003](../docs/adr/0003-separate-public-apis-from-execution.md)
is whether moving an entire supported stage helps without changing which
reports can be released.

## Workload and scope

[Generate](stages/generate.py) the same 1,048,576 synthetic transactions as
unquoted numeric CSV and Snappy Parquet with 16 row groups. Four payout
IDs, signed integer cents, one eligibility flag and a unique event number.
Each group has 209,715 eligible entries. Python accumulates the expected
counts and totals as it generates the rows. No paid data or bank access.

- [Core](stages/core.sql) filters, groups and sums. A signed 64-bit total
  is safe for these bounded inputs. This is a subtotal within the earlier
  [payout report](blood-payout.md). It cannot verify transaction membership.
- [Joined](stages/joined.sql) adds a four-row fee table with exactly one
  row per key. Subtract the fee per eligible event in decimal arithmetic
  and return an integer cent total. The decimal operands still represent
  cents. This tests wide arithmetic without introducing a rounding rule.
- [Spark variants](stages/SparkRun.scala) express eligibility as a Scala
  function, or add a range check on eligible amounts using an assertion
  or a count of violations. All good inputs must produce exactly the same
  counts and cents as the corresponding reference. A second Parquet file
  contains an eligible 10,101-cent entry outside the allowed range.
  Both guards must block release. No nulls, missing fee keys, duplicate
  events or unbounded arithmetic are covered.

## Observations

**The same plugin helped the Parquet join and did little for CSV.**
Use the physical input and the complete supported stage to choose execution.
The earlier sum test answered a different question about copying an array.

### Spark versus Comet

[Samples](stages/samples.csv) include warmups. Wall and process CPU are
medians in milliseconds. Speedup is Spark wall time divided by Comet wall
time. Each pair uses the same query.

| Input and work | Spark wall | Comet wall | Speedup | Spark CPU | Comet CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Parquet core | 96.84 | 79.67 | 1.22x | 375 | 305 |
| Parquet fee join | 158.33 | 84.48 | 1.87x | 500 | 305 |
| Parquet join with Scala predicate | 152.20 | 88.42 | 1.72x | 445 | 310 |
| Parquet join with assertion | 143.91 | 129.33 | 1.11x | 360 | 435 |
| Parquet join with invalid count | 138.71 | 74.95 | 1.85x | 370 | 215 |
| CSV core | 154.41 | 185.19 | 0.83x | 580 | 675 |
| CSV fee join | 193.52 | 193.10 | 1.00x | 690 | 665 |
| CSV join with Scala predicate | 190.81 | 198.20 | 0.96x | 670 | 695 |
| CSV join with assertion | 200.02 | 197.10 | 1.01x | 685 | 695 |
| CSV join with invalid count | 206.80 | 193.21 | 1.07x | 705 | 675 |

Reversing the engine order gave 1.77x then 1.91x for the Parquet join,
1.13x then 1.05x with the assertion and 1.88x in each pass with counted
validation. CSV join speedups were 0.99x and 1.03x. Within Comet alone
the assertion consumed 435 ms of CPU versus 215 ms with the invalid count.
That comparison changes the expression as well as the plan, so it cannot
isolate the price of conversion alone.

A separate clean-directory run of the staged harness reused compiled
dependencies. It reproduced 1.77x for the Parquet join, 1.04x with the
assertion, 1.83x with counted validation and 0.98x for the CSV join.
The table and sample file retain the original measured runs. Both runs
passed the same plan, bad-input, readback and restart checks.

Container peaks in MiB were 2232 and 1549 for Spark, 1833 and 2033
for Comet. Neither consistently used less memory. In the CSV core case
both plans used Spark operators. The timing gap cannot establish which
part of the runtime caused it. These small local samples support no
universal ranking. An exploratory run during compilation was excluded.

### Local file workers

Separate macOS measurements in milliseconds. Each median uses five runs
after two warmups. A warm Scala caller either executes the row loop or
starts a worker and consumes its result. Direct also starts a fresh
worker, from Python. Worker-only CPU and peak resident memory are medians
of five further invocations. CPU resolution is coarse at this scale.

| Input and engine | Scala caller | Direct | CPU ms | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Parquet Scala core | 268.42 | n/a | n/a | n/a |
| Parquet DataFusion core | 19.55 | 20.11 | 20 | 42 |
| Parquet Blood core | 34.75 | 35.04 | 20 | 12 |
| Parquet DataFusion join | 24.10 | 26.17 | 30 | 46 |
| CSV Scala core | 167.79 | n/a | n/a | n/a |
| CSV DataFusion core | 39.08 | 44.00 | 100 | 36 |
| CSV Blood core | 41.51 | 42.37 | 30 | 18 |
| CSV DataFusion join | 43.19 | 44.29 | 110 | 43 |

DataFusion's Parquet join plan had two projected scans, filtering, a
hash join, partial aggregation, hash repartitioning and final aggregation.
This leaves the input in the worker across all these steps. The core
Blood result is a reason to test one-pass grouping at higher cardinality
before considering it for the fee join.

The Scala-only processes, including JVM startup and all seven iterations,
peaked at 532 MiB for Parquet and 699 MiB for CSV. These are different
lifetimes from the worker-only figures. The row reader materializes
records, while DataFusion projects away the event ID. The engines differ
in parallelism and algorithms. These results do not isolate language
speed or justify comparing a local process against containerized Spark.

All 28 output files matched. The common publisher passed 56 restarts
and 56 conflicting replacement checks. Each retry reused the materialized
output. No timed query included publication.

## Interpretation

Inspect the physical plan for the expensive input. A native fee scan
in a CSV plan does not make the transaction scan native. With Parquet,
Comet combined the scan, filter, broadcast join, partial aggregation,
native shuffle and final aggregation. Only four rows needed conversion
for collection. The Scala function still appeared inside a Comet filter.
That does not establish that the function itself executed in Rust.

With the assertion, the native scan fed a row conversion before Spark's
filter, join and aggregates. Counting invalid entries in the aggregate
kept those operators in Comet. Both rejected the bad file. Counting
changes *when* failure becomes known. It is eligible only when the owner
permits computation before rejection, the validated population survives
the join, arithmetic remains safe and the consumer sees nothing until
all checks pass. Preserve the assertion for fail-fast requirements.
Do not rewrite arbitrary user functions or discard rejected rows.

## Reproduce

On macOS arm64 with Docker Desktop, JDK 21, Maven, Python with PyArrow
27.0.0, rustc 1.98.1, Blood 0.0.25 and the corresponding source commit:

```sh
BLOOD_SOURCE=/path/to/blood sh research/stages/run.sh
```

The [runner](stages/run.sh) builds in a fresh temporary directory and
prints its location. The process needs a running Docker daemon. It keeps generated inputs, compiled binaries, plans,
logs and samples there. Allow several GB for dependencies and compilation.
[Measurement](stages/measure.sh) runs Spark 4.1.3 and Comet 1.3.0 in
separate Linux arm64 containers with a four-CPU quota, local[4], JDK 21,
3 GiB heap, 1 GiB off-heap, four shuffle partitions, adaptive execution
off and identical bind mounts. Two passes reverse engine order. Each
case executes seven fresh queries per pass. Discard the first two, pool
ten samples and report medians. Time collect including physical planning,
excluding session setup, view registration and report publication.
Process CPU includes native threads. Container peak includes runtime,
cache and all cases. Per-case order is fixed. No cold-storage claim.

[Plain Scala](stages/Host.scala) uses Scala 2.13.17 with a line parser
or the Parquet Java Group reader. It is a simple row baseline. The same
Scala driver launches a fresh [Rust DataFusion](stages/src/main.rs)
or [Blood](stages/blood/main.blood) process per request. The input stays
in the worker. A 76-byte report crosses stdout. Rust also emits diagnostic
plans on stderr. No JNI array copy or cross-process Arrow transfer.
DataFusion 55.1.0 uses four target partitions. Blood reads the entire file,
scans CSV records once and calls its Parquet filter and sum once per group.
The latter approach scales poorly with group count. Blood and plain Scala
are limited to the core workload. The fee join runs in Spark, Comet and
DataFusion. No general-purpose Blood decimal join was assumed.

[Verification](stages/results.py) checks materialized rows against independent
expectations and times launches directly from Python as a control.
[Resource samples](stages/resources.py) use macOS time in separate runs.
[Publication](stages/publish.py) uses a single local publisher outside all
engines. It stops before and after the hard link, restarts, checks the
visible bytes and refuses replacement. These are controlled process exits
on one disk. No engine crash during a scan, external broker, concurrent
approval withdrawal or power loss was tested.

## Outside checks

Checked with gh and web search on 27 December. The [Comet rule](https://github.com/apache/datafusion-comet/blob/1.3.0/spark/src/main/scala/org/apache/comet/rules/CometExecRule.scala#L1268)
links adjacent native operators. The [published Spark comparison](https://datafusion.apache.org/blog/2026/12/14/comet-spark-comparison/)
suggested testing an assertion and accounting for native CPU. The
[merged fallback change and tests](https://github.com/apache/datafusion-comet/pull/7457/files)
illustrate why exception timing matters even for supported expressions.
The [community benchmark discussion](https://github.com/apache/datafusion-comet/discussions/3199)
and [Spark practitioner reports](https://www.reddit.com/r/apachespark/comments/1yezyg4/native_execution_engines_vs_hardware_acceleration/)
motivated checking fallback and both formats. They do not predict local
timings. Blood's [reader](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/parquet/reader.blood#L217)
supports a narrower operation than a relational plan.
