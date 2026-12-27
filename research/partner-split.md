# Can an engineer change a daily report once and trust the rewritten history?

27 December 2026 | [Reproduce the comparison](#reproduction)

Mozilla added a partner code to a daily search report. A reader still needed
the same search counts when grouping without the new column. A reader using
the code also needed the right counts under each code. **The first promise
can hold while the second fails.** Swapping two codes passed every old
group total in the published example.

The engineering task is to change the transformation, check the entire
written result and decide whether to release it. Can one declaration remove
work from that sequence? Start by counting what the existing process does.

## What actually changed

I used gh on 27 December to inspect the merged changes, file patches,
review replies, tests and completion report for DENG-12093 in
`mozilla/bigquery-etl`. These are search counts, not currency.

| Step | Observable work | Decision |
|---|---|---|
| [Change the daily query, 9 December](https://github.com/mozilla/bigquery-etl/pull/10317/files) | Five files. Four SQL expressions carry the field through desktop selection, grouping, mobile NULL and final projection. Schema and metadata explain it. Three check comments changed. The test gained nine expected rows. | Desktop keeps the code, including sentinel values. Mobile has none. |
| [Initiate the rewrite, 10 December](https://github.com/mozilla/bigquery-etl/pull/10329) | One new entry in backfill.yaml. The [review](https://github.com/mozilla/bigquery-etl/pull/10317#discussion_r4846066440) had flagged the risk of historical desktop rows looking like mobile. | Choose the historical interval and retain the one-day offset. |
| [Complete the rewrite, 10 December](https://github.com/mozilla/bigquery-etl/pull/10336) | One status edit in the same file. The author reports agreement on nine measures across 16.7 million old groups, desktop and mobile null checks and all 586 partitions present. | Authorize the staged swap after comparing with production. |

That is three merged PRs, six distinct files and two explicit backfill
state changes. The [existing workflow](https://github.com/mozilla/bigquery-etl/blob/23d5656907bf3b8140ac160cddd0da903e6332fe/docs/cookbooks/backfilling_a_table.md#completing-the-backfill)
already handles backup and swap. The public record does not establish
hands-on time, which checks ran manually, retries, or the final consumer
readback. I could not inspect private CI or production data.

## Reproduction

From the repository root with network access and authenticated gh 2.108.0,
I ran the [read-only comparison](harnesses/partner_split.py) with Python
3.13.9 and PyYAML 6.0.3.

```sh
uv run --with pyyaml==6.0.3 python research/harnesses/partner_split.py
```

The [old fixture](https://github.com/mozilla/bigquery-etl/blob/eaf2596874cef22a35f0bffe81ab41f9f7482699/sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1/tests/test_levers.yaml#L456)
and [new fixture](https://github.com/mozilla/bigquery-etl/blob/001074584e3054fef2de4cf01f93b9cbc66929c7/sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1/tests/test_levers.yaml#L456)
have identical inputs and parameters for 21 September. The new fixture was
unchanged at completion. Its 17 desktop and five mobile rows collapse to the
original 13 groups by date, partner, device, OS, source and country.
All 11 numeric counters in the fixtures reconcile, preserving all-null
sums. The production report names nine measures without listing all nine.
I compared expected outputs locally and did not execute BigQuery SQL.

The [offset implementation](https://github.com/mozilla/bigquery-etl/blob/23d5656907bf3b8140ac160cddd0da903e6332fe/bigquery_etl/backfill/date_range.py#L74-L85)
and [tests](https://github.com/mozilla/bigquery-etl/blob/23d5656907bf3b8140ac160cddd0da903e6332fe/tests/backfill/test_date_range.py#L57-L79)
explain why runs from 2 May 2025 through 8 December 2026 target 1 May 2025
through 7 December 2026. The script confirms 586 expected dates. Only a
read of staged partitions could establish actual coverage.

The first row checks the published example against itself as a control.
The other rows are local fault injections. Each column runs independently.

| Candidate output | Daily sums | Old groups | Code present only on desktop | All expected rows with multiplicity |
|---|---|---|---|---|
| Published example | Pass | Pass | Pass | Pass |
| Move one search between the last two mobile groups | Pass | Fail | Pass | Fail |
| Add a code to the last mobile row | Pass | Pass | Fail | Fail |
| Exchange the first two desktop codes | Pass | Pass | Pass | Fail |

The last case assigns 10 searches to a code that should have five and
vice versa. Comparing every old group still misses it. The fixture supplies
an independent expectation for a changed query. In production, checking
the allocation would require trusted source evidence at the new level.
Even then, [the report owner warns](https://github.com/mozilla/bigquery-etl/blob/23d5656907bf3b8140ac160cddd0da903e6332fe/sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1/metadata.yaml#L36-L41)
that four ad counters only make sense summed across codes. A new column
does not make every measure meaningful at that level.

## What work could eima remove?

| Option | Author and operator effort | What it buys |
|---|---|---|
| Keep the existing workflow | Maintain the six files above and review both state changes. Keep the 17 explicit desktop code examples as independent evidence. | Existing scheduling, tests and controlled release. No new integration. |
| Add a comparison beside the existing test | The local check adds six grouping fields, eleven counter names and one device rule. Maintain them as the report changes. Reading live results would also require access, stable versions and scan budget. | Reuse both expected outputs and the existing run dates. Explain which guarantee failed. No observed edit or approval disappears. |
| Use the [current shared declaration](one-declaration.md) | Its single daily total cannot represent 22 rows. Supporting this change would require grouped output, nullable measures, historical comparisons and a platform readback. The owner still supplies the allocation rules and examples. | No demonstrated saving on this workload. Generating expected codes from the same mapping would hide the swap. |

Keep the comparison in research. A useful next measurement is a second
change to the same report. Have the engineer and owner identify which checks
they repeated, then compare setup, edits, review time, bytes scanned and
interventions with and without a reused check. Reconsider a shared definition
if it removes repeated work after maintenance and still detects all three
faults. Stop release if the staged version changes after verification or
coverage is unknown. A previous comparison cannot authorize a different
version. Reading all groups has a cost, and publishing remains a separate action.

## How other evidence changed the test

I searched these sources on 27 December 2026. They informed the comparisons,
without establishing how Mozilla spent its time.

- [Data engineers comparing a large migration](https://www.reddit.com/r/dataengineering/comments/1qgy9rx)
  question whether counts and schemas suffice. [Analysts discussing manual reporting](https://www.reddit.com/r/analytics/comments/1xay4td/what_part_of_your_reporting_work_is_still_manual/)
  raise reconciliation as a separate task. I counted release actions separately
  and tested equal totals with misplaced searches.
- [The dbt forum on incremental tests](https://discourse.getdbt.com/t/testing-incremental-models/1528)
  prompted a separate check of historical scope. [Databricks community guidance](https://community.databricks.com/t5/technical-blog/data-migration-decoded-part-2-creating-and-running-tests/ba-p/98115)
  prompted comparison of whole rows when the old key stops being unique.
- [Google's validation tool](https://opensource.googleblog.com/2021/08/introducing-data-validation-tool.html)
  provides an existing alternative for grouped comparisons. I searched its
  issues with gh. [Averages and standard deviations](https://github.com/GoogleCloudPlatform/professional-services-data-validator/issues/1540)
  had an open cross-engine discrepancy report. The local result covers exact
  integer sums only. I did not benchmark that tool.
