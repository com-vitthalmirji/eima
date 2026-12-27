# Does one declaration save work when a daily report gains four fields?

27 December 2026 | [Replay](harnesses/field_addition.py) | [Earlier range check](negative-counts.md)

**Use the query output to find missing fields. Ask the owner what each
field means.** A list checked only against the saved schema missed all four
additions in the first revision. Comparing the query result with that schema
found all four. The existing tooling already supports this comparison.

## The change and the baseline

The [earlier report's history](https://github.com/mozilla/bigquery-etl/commits/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1/)
through the counter fix had no subsequent count addition to replay. I used
another daily Mozilla search report, [PR 9513](https://github.com/mozilla/bigquery-etl/pull/9513),
merged 4 June 2026. I inspected the commits, review, scripts and tests with gh.
The report groups URL bar events by day, client, profile group and product
result type. The change added a sampling identifier to that key.

| Revision | Work visible on GitHub | Local result |
|---|---|---|
| [Base](https://github.com/mozilla/bigquery-etl/tree/e21fe320947918d4b839a439267009a1123f3d59/sql/moz-fx-data-shared-prod/firefox_desktop_derived/urlbar_events_daily_engagement_by_product_result_type_v1) | Three existing event counts | 12 output names, 12 schema names |
| [First commit](https://github.com/mozilla/bigquery-etl/commit/0c0159476a20d0ee2247851bf346fa9a6f47ebd8) | SQL adds bounces, disables, abandonments and sample ID | 16 output names, 12 schema names |
| [Revision](https://github.com/mozilla/bigquery-etl/commit/c5af8d43ab79756a65f4b1a76ef29a2d03b02d2c) and [merge](https://github.com/mozilla/bigquery-etl/pull/9513/files) | Query cleaned up and four nullable integers added to the schema | 16 names on both sides at merge |

[One review comment](https://github.com/mozilla/bigquery-etl/pull/9513#discussion_r3357176009)
flagged the missing schema. The other two concerned SQL style. Two files
changed overall. There was no range macro or reconciliation list added in
this PR. The comparison below applies the earlier experiment to that real
change. The public record does not tell us who typed or generated the YAML,
how long review took, or whether historical values were populated.

The [native command](https://github.com/mozilla/bigquery-etl/blob/80d6aaefd37703c391fca26b12f64eafb2bf63c5/bigquery_etl/cli/query.py#L2104-L2115)
can update the schema. Its [validator](https://github.com/mozilla/bigquery-etl/blob/80d6aaefd37703c391fca26b12f64eafb2bf63c5/bigquery_etl/dryrun.py#L732-L794)
can compare the query, table and saved schema. It also has skip paths.
[Tests](https://github.com/mozilla/bigquery-etl/blob/80d6aaefd37703c391fca26b12f64eafb2bf63c5/tests/schema/test_schema.py#L154-L177)
cover unequal fields. I did not run cloud validation or establish whether
it ran on the draft. The local name check is narrower.

## What changes for the engineer?

Hold the SQL and published schema constant. Count new names maintained
outside those two files for the same three count checks and one ID check.

| Approach | Additional names to maintain | What the replay exposed |
|---|---|---|
| Native schema comparison alone | 0 | Detects the four missing names when comparing the actual projection. No value checks. |
| Explicit range checks beside SQL | 3 count names and 1 ID | All three negative counts fail. The ID needs its own 0 through 99 rule. |
| Derive a lower bound for every integer | 0 | Catches negative counts but accepts sample 100. |
| Shared list of roles | 3 count names and 1 ID | Same four names as explicit checks. Comparing roles with the saved schema alone sees no new field in the draft. Comparing with the projection catches an omitted role. |

The last three rows are local alternatives. The handwritten and shared
paths use the same predicates. Neither saves a field entry for this task.
A shared list adds classification and rendering code. It earns its keep
only if a second operation can safely use the same facts.

### Why adding the counts is a separate decision

[An earlier fix](https://github.com/mozilla/bigquery-etl/pull/8290/files)
changed this report to count distinct events after expanding a list of
results. I supplied one bounce with results A, A and B, plus a disable
and an abandonment for A. The merged query returned the following values.

| Product | Bounces | Disables | Abandonments |
|---|---:|---:|---:|
| A | 1 | 1 | 1 |
| B | 1 | 0 | 0 |

There was one bounce. Summing product rows gives two. The existing
[partner comparison](partner-split.md) could sum across the added code
for its stated measures. Reusing that strategy across product types here
would give a wrong event total even when every range check passes. To
verify a unique total, count distinct events at the requested grouping
before discarding event identity. The two output rows alone cannot tell
us whether the event was shared. A source comparison costs another read.

## Reproduction and limits

Run from the root with authenticated gh and network access. Tested with
gh 2.108.0 and Python 3.13.9.

```sh
uv run --with pyyaml==6.0.3 --with sqlglot==27.29.0 --with duckdb==1.4.3 python -B research/harnesses/field_addition.py
```

The script fetches three pinned queries and schemas, substitutes a local
event table, translates GoogleSQL and runs it in memory with external
database access disabled. The events and invalid values are synthetic.
All old fields matched on this fixture, and draft and merged rows agreed.
The probe compares top-level names without assuming column order. It does
not verify nested types, positional writes, changing sample assignments,
production performance or historical completeness. The ID bounds come from
the [merged schema](https://github.com/mozilla/bigquery-etl/blob/80d6aaefd37703c391fca26b12f64eafb2bf63c5/sql/moz-fx-data-shared-prod/firefox_desktop_derived/urlbar_events_daily_engagement_by_product_result_type_v1/schema.yaml#L66-L79).
The probe allows null and tests both endpoints plus -1 and 100.

### External checks

I searched GitHub, Reddit, community forums, engineering guides and vendor
documentation on 27 December 2026.

- [Downstream consumers and schema drift](https://www.reddit.com/r/dataengineering/comments/1sqc753)
  prompted comparing every original field on the fixture, beyond checking
  that the four new names appeared.
- [The dbt forum](https://discourse.getdbt.com/t/adding-a-column-to-an-incremental-model/55),
  [an incremental model guide](https://www.paradime.io/guides/blog-dbt-incremental-models-performance)
  and [dbt's documentation](https://docs.getdbt.com/docs/build/incremental-models)
  led me to separate changing a query from rewriting history.
  [BigQuery's schema documentation](https://docs.cloud.google.com/bigquery/docs/managing-table-schemas)
  explains why an added nullable column can leave old rows null. That is a
  possibility here, not evidence about Mozilla's stored data.

**Decision for the next experiment.** Keep eima's author experience small.
Try a single explicit grouping choice with the same input events and two
readers, one requesting counts by product and one requesting unique events.
Compare ordinary functions with a shared definition. Require both to
return one unique bounce and refuse a unique total from grouped counts
alone. Only pursue derivation if it removes a repeated decision without
requiring a second set of rules to explain the result.
