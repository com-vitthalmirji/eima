# Can finance specify the expected result once?

The [second review](review.md#11-acceptance) shows why comparisons also
need to account for duplicate rows.

27 December 2026 · Local experiment and external review

**Yes for the expected values in this example.** The database reader and
dashboard test now share three examples. They still need separate observations.
A dashboard can serve a stale sale even when the database returns every
expected value.

## What changed for the engineer

Previously the [database driver](harnesses/check.sh) and [dashboard test](harnesses/dashboard.py)
each specified expected amounts. The engineer now maintains the approved
answers in [one CSV](harnesses/finance.csv). It records the day, snapshot,
net cents, sale A and refund B. This is a stand-in for owner approval.
No finance team reviewed it.

| Where the example runs | What the reader can verify | What remains separate |
|---|---|---|
| PostgreSQL 18.7, before and after refresh | Day, snapshot, total and both payments from a finance login | Permission, previous version and readback after the operation |
| Streamlit 1.69.0, during local testing and simulated corrections | Snapshot and cents on the selected Net or Sale A metric | Filter, rerun sequence, cache state and the fact that refund B has no separate panel |

The dashboard uses a single fixed day. It checks the fixture date but cannot
verify a displayed date. The two tests have independent synthetic inputs.
Neither generates expected results from those inputs or calls the other.
This is not a live PostgreSQL-to-dashboard connection.

## Reproduce

Use the prerequisites in [consumer readback](consumer-readback.md) and
[dashboard](dashboard.md). Run from the repository root.

```sh
bash research/harnesses/check.sh --postgres
uv run --no-project --python 3.13 --with streamlit==1.69.0 python research/harnesses/dashboard.py
```

Both passed. The dashboard test still expects the intentionally stale panels
to disagree with the current example. To check sensitivity, we copied the
harnesses into a temporary directory and changed only the s17 net expectation
from 1000 to 1001. Both commands exited 1. PostgreSQL returned 1000 and the
dashboard's uncached and versioned panels returned 1000. The original examples
were untouched. A shared mistake can therefore break both checks at once.
The test cannot detect an error shared by the input, expected answer and code.

## What the external evidence changed

GitHub was inspected with `gh` on 27 December, including source, tests,
issues, comments and merged changes.

- Great Expectations already separates [batch and expectation parameters](https://github.com/fivetran/great_expectations/blob/f64e1bc197ec8003661b8786c84287ae43eec7ad/great_expectations/core/validation_definition.py#L328-L372).
  Its [test](https://github.com/fivetran/great_expectations/blob/f64e1bc197ec8003661b8786c84287ae43eec7ad/tests/core/test_validation_definition.py#L237-L261)
  passes a year and a threshold separately. Keep the expected answer independent
  of how the reader selects records. Try existing validation tools before
  introducing another rule format.
- [Streamlit issue 7709](https://github.com/streamlit/streamlit/issues/7709)
  reported the same query crossing connection boundaries. [Merged PR 14094](https://github.com/streamlit/streamlit/pull/14094/files)
  added connection identity and tests. The [request for selective invalidation](https://github.com/streamlit/streamlit/issues/18009)
  asks a different question. Our test scopes cached results to a fixture
  directory and selection. It does not test SQL connection caching.
- [Dagster issue 25112](https://github.com/dagster-io/dagster/issues/25112)
  describes a failed check and downstream execution. Its discussion contains
  a stale notice. We found no fix demonstrated there. The [dbt community](https://discourse.getdbt.com/t/adding-tests-that-stop-creation-of-the-model/11432)
  discusses placing a check upstream. Verify separately where execution stops
  and what a consumer already sees.
- [dbt unit tests](https://docs.getdbt.com/docs/build/unit-tests) use static
  inputs. [Data engineers debating test boundaries](https://www.reddit.com/r/dataengineering/comments/1ljq8r4/)
  distinguish a code change from unexpected live data. We retained separate
  negative cases for a wrong expectation and a stale observation.
- [Power BI practitioners](https://www.reddit.com/r/PowerBI/comments/1fvcpjp/)
  describe reconciling totals. [Tableau practitioners](https://www.reddit.com/r/tableau/comments/1vzkmqh/)
  also describe spot checks against source records. Keep a detail check because
  two different payment sets can yield the same net amount.
- The [Data Contracts article](https://martinfowler.com/articles/data-contracts.html)
  examines producer promises and consumer needs. [Airbnb's engineering account](https://airbnb.tech/data/data-quality-score-the-next-chapter-of-data-quality-at-airbnb/)
  describes the burden of rigorous certification. Measure how much work the
  owner must repeat before proposing a new approval process.

## Decision for the next comparison

Keep the shared examples for now. They remove one copy of the expected
amounts but add two small readers. They do not define a general rule for
unseen sales, prove live freshness or demonstrate time saved. Compare the
next change with a team's current acceptance process, including the cost of
reviewing expected values and maintaining both readers.
