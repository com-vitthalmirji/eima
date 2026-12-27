# Does moving a column break the reader?

On 27 December 2026 we tested whether two products can share one comparison
without sharing a decision about order. A [payout](../examples/payout/README.md)
can arrive in another order if every ID and amount still agrees. In an
[order extract](../examples/orders/README.md), billing and shipping cities
must retain their meaning even though both are strings.

## Reproduce the failure

Use Blood 0.0.25, Scala CLI with Scala 3.10.1, JDK 21 and Maven from the
repository root. The [Spark test](ReaderCheck.scala) runs locally on one
thread using [Spark 4.1.3](stages/pom.xml). It reads the same two synthetic
files as the worker, independently of the worker's verdict.

```sh
sh examples/orders/test.sh
sh research/check-orders.sh
```

For order 101 the supplier moved both headings and their values together.
Each file has one record and three strings. We selected just the two cities.

| File and Spark read | Billing | Shipping | Expected review |
| --- | --- | --- | --- |
| Original, declared schema, enforceSchema=false | Berlin | Hamburg | Compatible |
| Swapped, declared schema, enforceSchema=true | Hamburg | Berlin | Hold |
| Swapped, declared schema, enforceSchema=false | Header rejected | No row | Hold |
| Swapped, names from that file's header, select by name | Berlin | Hamburg | Compatible with moves |

The first attempt checked only the outer exception. Spark wrapped the
header error, so the test now requires the specific cause. An unrelated
read failure cannot count as a successful refusal. Disabling enforcement
checks the heading positions. It does not remap fields.

## What the two examples share

The [Blood package](../blood/eima/README.md) pairs exact keys and returns
original positions. Sorting records in place would lose the evidence needed
to explain a move. Separate comparison loops would duplicate the handling
of missing, extra and duplicate keys. The extra cost here is two index
lists, results and copies of the payout IDs. No speedup was measured.

The Scala author selects the reader and declares three fields once.
Derivation removes a second list of names. The worker checks every row
width before reporting a result. Both readers refuse a missing or extra
column. A duplicate makes identity ambiguous. A bad final row invalidates
the file even after 150 valid records. The positional reader holds a move
that the named reader can accept. Neither changes the file.

## What informed the test

Checked on 27 December 2026 using gh for GitHub and web search for
documentation and practitioner experience.

- The [Spark checker](https://github.com/apache/spark/blob/v4.1.3/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/csv/CSVHeaderChecker.scala#L110-L117)
  and [CSV options](https://spark.apache.org/docs/4.1.3/sql-data-sources-csv.html)
  motivated the warning and rejection cases. The
  [column pruning test proposal](https://github.com/apache/spark/pull/44910/files)
  prompted a projection of two columns. That PR closed without merging.
  The dbt-core GitHub search was unavailable, so no dbt conclusion follows.
- Reports of [mid-file additions](https://www.reddit.com/r/dataengineering/comments/18jsihr),
  [schema order surprises](https://www.reddit.com/r/apachespark/comments/1g6own1)
  and [export ordering](https://community.databricks.com/t5/data-engineering/csv-export-from-ai-bi-dashboard-table-widget-does-not-preserve/td-p/168375)
  suggested testing an upstream change that keeps the row count intact.
  These reports cannot establish how common the problem is.
- [DuckDB's explanation](https://duckdb.org/2025/01/10/union-by-name) and
  [schema combination options](https://duckdb.org/docs/stable/data/multiple_files/combining_schemas)
  illustrate why order alone cannot determine safety. We tested the
  name-based counterexample in Spark. We did not run DuckDB here.

## Limits and next question

One unquoted file fits in memory. We did not check multiple files, types,
nullability, values under unchanged headings or a subsequent load. A file
could change after inspection. A compatible result cannot authorize publication.

Can one review of the same captured bytes tell two consumers who can continue
and exactly which mapping needs repair? Compare that with running each
reader independently before adding another interface.
