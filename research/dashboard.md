# Can finance trust the dashboard after a correction?

The [second review](review.md#10-dashboard) checks the scope of the cache
claim against upstream connection and filter tests.

26 December 2026 · Streamlit 1.69.0 · Local app test

**The net total was current while the sale detail was stale.** Refreshing the
selected total fixed that selection alone. An engineer checking only the
landing page would have missed the discrepancy.

## Why look beyond the warehouse?

In a [Metabase community thread](https://discourse.metabase.com/t/how-to-check-when-the-data-gets-updated-in-metabase/15040),
an Athena user wanted to know when hourly updates reached the dashboard.
[Metabase documents](https://www.metabase.com/docs/latest/configuring-metabase/caching)
how cached questions and filter combinations can be refreshed. This is a
reported user question and a documented mechanism. We did not reproduce a
Metabase incident or access a production dashboard.

The [database experiment](consumer-readback.md) ended at a report query.
For this follow-up, we used the same payments in temporary files and a real
Streamlit app. It displays the latest approved version in a caption. Each
metric separately shows the version returned with its value. That separation
makes a misleading caption easy to spot.

## What appeared in the app

Three panels read the same data. The first caches by report selection, the
second reads the approved snapshot on every rerun, and the third caches by
both snapshot and selection. All caches are scoped to the fixture directory.
The app starts with a net total of 900 cents at s16.

| Action | Selection cache | Direct read | Version and selection cache |
|---|---|---|---|
| Approve s17 and rerun Net | s16 / 900 | s17 / 1000 | s17 / 1000 |
| Clear Net and open Sale A at s17 | s17 / 1200 | s17 / 1200 | s17 / 1200 |
| Approve s18 and rerun Net | s17 / 1000 | s18 / 1000 | s18 / 1000 |
| Clear Net at s18 | s18 / 1000 | s18 / 1000 | s18 / 1000 |
| Open Sale A | s17 / 1200 | s18 / 1300 | s18 / 1300 |
| Clear Sale A | s18 / 1300 | s18 / 1300 | s18 / 1300 |
| Deliberately overwrite s18 and open Sale A again | s18 / 1300 | s18 / 1400 | s18 / 1300 |

The final row breaks the assumption that a version always names the same
content. Every label agrees and the net total is still 1000 cents. Even a
versioned cache serves the wrong sale. The direct read establishes what the
file contains. It cannot establish that the unapproved edit is legitimate.

## What should an engineer have to do?

For this fixture, a direct read was sufficient. Where repeated reads cost
too much, the versioned panel avoided manual invalidation across both approved
changes. It still had to discover the current version on each rerun and read
the specific snapshot named by that version. No latency or cost was measured.

For the [sales report](product-experience.md), ask finance which views must
agree before closing an incident. Reuse those examples during development
and recovery. A useful answer after clearing Net would be:

> Net shows the approved EUR 10.00 from s18. Sale A still shows EUR 12.00
> from s17. Finance expects EUR 13.00. Keep the incident open.

The next safe step depends on the evidence. When only a known selection is
stale, check whether a targeted refresh is authorised and verify that result.
When the same version exposes contradictory values, preserve the observations
and ask the owner to establish the authoritative content. A refresh could
spread the unapproved change.

**Open product question.** Can a team reuse its existing report acceptance
examples to check the consumer path without maintaining a second set of
business rules? Compare the team's current checks first. A new dashboard
connector would need to remove measurable work.

## Reproduce

Run the [fixture](harnesses/dashboard.py) with uv and Python 3.13. The first
run may download dependencies.

```sh
uv run --no-project --python 3.13 --with streamlit==1.69.0 python research/harnesses/dashboard.py
```

The test drives the selection and clear button, then asserts the caption,
metric labels and values against literal expectations after every rerun.
It uses [Streamlit's cache API](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data)
and reads the app's element tree. It does not exercise a browser, a live
warehouse, multiple users, permission scopes or multiple server instances.
The test deliberately reproduces stale results. A passing run means those
failures were observed as expected.
