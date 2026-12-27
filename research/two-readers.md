# Can two readers share one definition of a bounce?

27 December 2026 | [Scala](harnesses/Readers.scala) | [SQL control](harnesses/reader_totals.py)

**Yes, when both readers mean a bounce with at least one product result.**
An ordinary Scala function can return both answers from one pass over the
events. The database can do the same with grouping sets. Neither reader
needs a framework to choose its grouping.

| Input for one client on one day | Product A | Product B | Unique bounces |
|---|---:|---:|---:|
| One bounce shows A twice and B once | 1 | 1 | 1 |
| One bounce shows A and another shows B | 1 | 1 | 2 |

Both histories give the same product report. An exact reader given only
those two counts cannot distinguish them. Keep the separately computed
total for the same snapshot or request the source events. If neither is
available, leave the total unavailable. Summing the rows silently picks
the second history.

## What the engineer decides

The [field addition](field-addition.md) counts distinct event IDs within
each product after expanding the results. I held date, client, profile
group and sample fixed, with non-null labels and stable IDs in that scope.
The second reader is an experiment. Its question is how many distinct
bounce events contributed to the product report. A bounce with no results
contributes zero. A reader asking for **all** bounces would need a different
eligibility rule before expansion. The experiment assumes repeated records
for one ID agree. It does not resolve conflicting input.

The shared path keeps each distinct product and event pair until both
answers have been computed.

```scala
def together(events: Iterator[Event]): Counts =
  val pairs = memberships(events)
  Counts(perProduct(pairs), pairs.map(_._2).size)
```

The pair set deduplicates repeated appearances within a product. Projecting
it to a set of IDs removes overlap between products. The harness keeps
input traversal counters outside the counting functions. Only the small
in-memory fixture uses Scala sets.

| Path | Decisions the author maintains | Cost on the first fixture |
|---|---|---|
| Two ordinary functions | One shared eligibility predicate. Each reader selects event identity. Each has its own grouping. | Two traversals, six event visits. The unique reader alone can skip building product pairs. |
| One ordinary function returning both answers | One predicate and one selection of event identity. Both groupings remain explicit. | One traversal, three event visits. Two distinct pairs and one distinct ID are retained during calculation. |
| SQL grouping sets | One filter, one distinct event expression, product grouping and an empty grouping for the total. | Three source rows scanned in DuckDB. Separate statements scanned six in total. |

The combined Scala path removes one place where the author chooses the ID
and one source traversal when both answers are requested together. It still
traverses intermediate sets. Memory grows with distinct product-event pairs
and distinct IDs. The SQL control uses the engine's existing aggregation.
No production latency, warehouse spend or developer time was measured.

**Keep the two groupings explicit.** A list of count fields cannot choose
the population or tell us whether groups overlap. If the two results are
published separately, compare their source versions before presenting them
together. The experiment returns both in memory and tests no publication
guarantee. A changed snapshot between independent reads can produce two
valid answers to different questions.

## Reproduction

From the repository root with Scala CLI 1.20.0, Scala 3.10.1, JDK 21 and
Python 3.13.9, run the following. The SQL control imports the [local event
fixture](harnesses/field_addition.py). Neither command needs production data.

```sh
bash research/harnesses/check.sh
uv run --with pyyaml==6.0.3 --with sqlglot==27.29.0 --with duckdb==1.4.3 python -B research/harnesses/reader_totals.py
```

Both Scala paths matched six independent expectations including identical
redelivery, empty products, unrelated exits and empty input. A negative
compilation test rejected a product-count map passed to the unique-event
reader. A caller could still manually sum the map. This check protects
the function boundary only.

The SQL control ran separate and combined queries on synthetic inputs.
It used `GROUPING` to identify the total and profiled each statement
separately with `EXPLAIN ANALYZE`. The table shows the events scan
operator's reported rows, excluding fixture setup and result assertions.

| State | Live events | Two statements | Grouping sets | Unique |
|---|---:|---:|---:|---:|
| Original fixture | 3 | 6 | 3 | 1 |
| Split the bounce across two events | 4 | 10 | 5 | 2 |
| Empty every product list | 4 | 18 | 9 | 0 |
| Rebuild from those same live rows | 4 | 8 | 4 | 0 |

An initial assertion equating scans with live rows failed after the first
update. The rebuild preserved the answer while changing the scan count.
The check now verifies the live count and compares plans on the same table
state. It makes no claim about bytes read, physical I/O or BigQuery plans.

## Why these cases

I used gh on 27 December 2026 to trace Mozilla's [overcount fix](https://github.com/mozilla/bigquery-etl/pull/8290/files),
[backfill request](https://github.com/mozilla/bigquery-etl/pull/8292)
and [completion](https://github.com/mozilla/bigquery-etl/pull/8315).
A [separate review](https://github.com/mozilla/bigquery-etl/pull/10079#discussion_r4382136476)
and its [regression test](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/urlbar_clients_daily_v1/tests/test_annoyance_on_repeated_type.yaml#L3-L22)
cover a dismissal with three results of the same type. This prompted the
repeated A in the first case. [Mozilla's event documentation](https://mozilla.github.io/data-docs/datasets/other/urlbar_events/reference.html)
and the [client query](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/urlbar_clients_daily_v1/query.sql#L89-L106)
distinguish events from sessions. We count events here.

I also checked [Power BI practitioners](https://www.reddit.com/r/PowerBI/comments/1g60cwr),
[analytics engineers](https://www.reddit.com/r/analyticsengineering/comments/1xgckab/dashboards_showing_different_numbers_for_the_same/),
the [Fabric forum](https://community.fabric.microsoft.com/discussions/power-bi-designer/count-distinct-shows-wrong-grand-total/456360)
and [SQLBI's worked examples](https://www.sqlbi.com/articles/why-power-bi-totals-might-seem-inaccurate/).
Their distinction between summing visible rows and recalculating a total
motivated the two indistinguishable histories. [GoogleSQL grouping sets](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/query-syntax#group_by_grouping_sets)
suggested the native control. Only DuckDB ran locally.

## What would change the recommendation?

Compare one combined result with two independently refreshed reports when
a correction moves a bounce between products without changing the unique
total. Measure which version each reader sees, source reads and manual
recovery. Reuse an existing snapshot check before introducing another
declaration. If readers need different populations, keep their rules separate.
