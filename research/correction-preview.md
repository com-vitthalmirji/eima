# Which results can be rebuilt together?

The [second review](review.md#8-partition-preview) adds Berlin reporting
days with 23 and 25 hourly inputs to the UTC baseline.

26 December 2026 · Local read-only comparison

**Use the scheduler's existing dependency calculation where it is accurate.**
In the [sales correction example](field-evidence.md#worked-example-for-the-sales-report),
Dagster already found the exact affected hours. The decision that changed
the answer for finance was whether two reports could be released separately.

## What the engineer sees

One payment changed in the hour beginning 31 January at 23:00 UTC. The daily
total and 24 rolling totals need recomputation. Suppose the midnight input
from the start of 31 January is unavailable.

- The daily total and the rolling total labelled 23:00 both need that hour.
- The other 23 rolling totals have all the required input versions.
- If finance needs the reports to agree at every release, hold all 25 outputs.
  If each output can move independently, 23 pass the input check.

This is a proposal for a preview. Passing an input check gives no authority
to publish. It says nothing about the values a consumer can currently see.

## What we ran

[Executable comparison](harnesses/preview.py) with Python 3.13 and Dagster
1.13.35. Run from the repository root with uv. The first run may download
dependencies. This optional experiment is separate from the Scala checks.

```sh
uv run --no-project --python 3.13 --with dagster==1.13.35 python research/harnesses/preview.py
```

1. **Native mapping.** Use hourly UTC inputs, daily outputs and hourly
   rolling outputs with a start offset of -23. Ask Dagster for downstream
   keys, then ask for the upstream keys of each result. Compare each set
   with the calendar example. With the offset omitted, the rolling mapping
   returned only one affected hour. The calculation depends on a correct
   declaration of what the transformation reads.
2. **Small contract check.** Compare those required keys with an expected
   version list and a simulated inventory. Flag an output if any required
   version is missing, stale or unknown. Apply the two release choices directly.
3. **Explicit release groups.** Represent the same choices as one group of
   25 or 25 singleton groups. A group passes only when every member passes.
   Compare exact eligible sets with step 2. This tests one part of a proposed
   product declaration. It does not implement a framework.

The native calculation returned **one daily output, 24 rolling outputs and
47 distinct input hours**. All four inventory cases use that same mapping.
Dagster's partition definitions describe scheduled intervals. This experiment
did not query its materialisation history or connect to a warehouse.

| Simulated inventory | Outputs missing required evidence | Eligible separately | Eligible together |
|---|---:|---:|---:|
| All expected versions present | 0 | 25 | 25 |
| First hour of 31 January absent | 2 | 23 | 0 |
| Corrected hour still at its old version | 25 | 0 | 0 |
| Inventory unavailable | 25 | 0 | 0 |

## What this changes

The two policy implementations agreed in every case. The group declaration
added another representation without removing work in this example. Keep the
small check for now. A reusable declaration would earn its place if the same
owner decision also controlled publication and consumer verification without
a second configuration.

**Next test.** Keep every input correct but leave the consumer reading the
old version. Ask whether existing tools can identify precisely which result
is stale and show the engineer why. Require independent readback before
claiming recovery. An approved joint release also needs a mechanism that can
actually expose both results together.

The input inventory and release choices are fixtures. No jobs ran, no data
was published and no human effort was timed. The comparison does not select
an orchestrator or establish what a team's installed tooling lacks.
