# What can we reuse when a counter goes negative?

27 December 2026 | [Previous change](partner-split.md) | [Runnable check](harnesses/negative_counts.py)

**One list of 11 counts was enough to reconcile the old groups and reproduce
the new output check.** The same list cannot tell an engineer what to do
with a bad source entry. That distinction matters even when the daily count
looks healthy.

## The second change

On 17 December Mozilla merged [DENG-12138](https://github.com/mozilla/bigquery-etl/pull/10372).
A client had sent -2,147,483,639 on 22 June 2025. The US Google desktop
urlbar report showed roughly -2.1 billion tagged searches. The change
touched three files.

1. The [source query](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/search_clients_daily_glean_v1/query.sql#L322-L346)
   drops individual negative entries before aggregation and ranking. It
   keeps nulls, zero and valid neighbours in the same submission.
2. The [regression fixture](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/search_clients_daily_glean_v1/tests/test_legacy_labels.yaml#L99-L122)
   adds one example across content, searches with ads and ad clicks. A code
   with only a negative entry must disappear. Replacing it with zero could
   leave an extra group.
3. The [daily report check](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1/checks.sql#L22-L25)
   fails on a negative measure for the selected date. It cannot identify
   every offending source entry.

The author reported one failing row on 22 June, a pass on 23 June and a
read-only check of sample 36. Historical repair was separate. A search
with gh for the ticket and related backfills did not establish whether
that day was corrected. A merged fix alone leaves that question open.

## What somebody actually had to repeat

The [review](https://github.com/mozilla/bigquery-etl/pull/10372#discussion_r4953840228)
caught a predicate duplicated in the test and its error message. The
[revision](https://github.com/mozilla/bigquery-etl/commit/aecddf4d3088ac693a6b8004a6b83e3c82ecd39f)
replaced 22 comparisons with one list of 11 names. The existing
[range macro](https://github.com/mozilla/bigquery-etl/blob/45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b/tests/checks/in_range.jinja)
reports the offending columns. This is the baseline for eima.

| Approach | Work for the author | Limit |
|---|---|---|
| Keep the macro | List 11 fields once in the check. Keep the upstream filter and expected values. | A newly added count can go unchecked. |
| Select every integer from the schema | No separate list for this version. | A signed adjustment would wrongly fail. An integer can also be an identifier. |
| Reuse the earlier comparison's explicit count list | Choose the lower bound and date scope once. Render the macro call and compare field coverage with the schema. Review added or removed integers. | Saves one list only if both checks already need the same fields. Adds a renderer, schema comparison and responsibility for keeping the classification current. |

The earlier comparison is ours. We have no evidence Mozilla maintained a
second copy of that list for reconciliation. Both tasks happen to use the
same fields here. A signed adjustment could be additive too. Keep the
choice of which fields to sum separate from the choice of bounds if they
diverge. None of these options removes an upstream policy decision,
independent expected rows or a historical repair approval.

## Reproduce the comparison

I used gh 2.108.0 to inspect the review, commits, SQL, macro and tests.
Run from the root with authenticated gh and network access. Tested with
Python 3.13.9 and PyYAML 6.0.3.

```sh
uv run --with pyyaml==6.0.3 python -B research/harnesses/partner_split.py
uv run --with pyyaml==6.0.3 python -B research/harnesses/negative_counts.py
```

The second script reads the pinned files and compares the generated call
literally with the merged line. The remaining checks are local calculations.
They do not run BigQuery, reproduce the full ranking query or write data.

| Probe | Observed result |
|---|---|
| Published case 4 | Four of eight entries survived. Only codeD remained. Seven values matched the independent expectation. |
| Inject -1 into each output field in turn | All 11 were identified. A null mobile SERP measure passed the lower bound. |
| Add 8 and -1 before checking | The output check accepted 7. Filtering the bad entry first gave 8. |
| Add a negative count or signed adjustment | The old list missed both. Checking all integers rejected both. Comparing the list to the schema flagged either addition and a removed counter for review. |

**Recommendation.** Keep the existing macro and test reuse beside the
contract. The only new reusable work demonstrated here is supplying the
same fields to two checks and flagging drift. Before adding an API, try
one real field addition. Count edits and false alarms with the native
check and the shared list. Keep the independent fixture in both paths.
A solution that silently accepts a missed count or discards a valid signed
value fails the comparison regardless of edit count. Operator time, scan
cost and interventions still require measurements from the team.

## Outside checks

I checked these sources on 27 December 2026 to challenge the experiment.

- [Data engineering discussion](https://www.reddit.com/r/dataengineering/comments/16sqakc)
  and the [Databricks community example](https://community.databricks.com/t5/community-articles/lakeflow-expectations-dropping-bad-rows-can-hide-real-sales/m-p/175627/highlight/true)
  raised the loss of valid data when rejecting whole rows. That motivated
  checking the surviving values as well as the rejected entries.
- [AWS's Deequ article](https://aws.amazon.com/blogs/big-data/test-data-quality-at-scale-with-deequ/)
  describes dataset constraints. I followed [the exception records discussion](https://github.com/awslabs/deequ/issues/223)
  through the later [row-level implementation](https://github.com/awslabs/deequ/pull/668)
  with gh. Its [tests](https://github.com/awslabs/deequ/blob/1f5238c0a134e090657c5b3466bcd57773015ebb/src/test/scala/com/amazon/deequ/dqdl/EvaluateDataQualityRowLevelSpec.scala#L233-L244)
  distinguish skipped dataset rules from a row verdict. That informed the
  masked input test. No Deequ execution was required.
- [BigQuery COUNTIF](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/aggregate_functions#countif)
  counts true conditions. A null comparison supplies no negative match.
  Completeness would require its own rule. The [dbt forum](https://discourse.getdbt.com/t/utilizing-dbt-utils-or-dbt-expectations-macros-inside-test-macros/13117)
  also illustrates why matching a macro invocation leaves actual execution
  unverified.
