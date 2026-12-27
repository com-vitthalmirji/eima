# Which transactions explain this payout?

A candidate for our first standalone Blood data product, 27 December 2026.

A treasurer opens the daily report to check one automatic payout. Yesterday
the expected entries were EUR 12.00 and EUR -2.00. Today's file says EUR
13.00 and EUR -3.00 under the same two IDs. Both total EUR 10.00.
The useful answer is **hold for review, A increased by EUR 1.00 and B
decreased by EUR 1.00**. A matching deposit alone cannot tell the reader
which entries changed. This extends the [saved report case](consumer-readback.md).

## Why this workflow?

- [Stripe's report specification](https://docs.stripe.com/reports/payout-reconciliation)
  distinguishes the payout from its arrival date. Group the itemized rows
  by automatic payout ID within the account and currency. Identify entries
  by balance transaction ID. The daily window selects work. It cannot
  establish membership. Net amounts use major units, so the test reads
  decimal text. Manual payouts and currency conversion are outside scope.
- Using gh, inspected [Trailhead's merged change](https://github.com/admin-mmr/trailhead/pull/78),
  [implementation](https://github.com/admin-mmr/trailhead/blob/0586a7bd85a06dfba18c9cda562b259d9b6f9026/web-apps/mmr-webapp/lib/stripe-reconcile-payouts.ts)
  and [tests](https://github.com/admin-mmr/trailhead/blob/0586a7bd85a06dfba18c9cda562b259d9b6f9026/web-apps/mmr-webapp/__tests__/lib/stripe-reconcile-payouts.test.ts).
  Missing itemization and a zero gap can coexist. This prompted the test
  where A alone equals the deposit but B is missing. The open
  [SudoSOS proposal](https://github.com/GEWIS/sudosos-backend/pull/1016)
  combines online and terminal payments for a treasurer. A period total
  serves a different purpose from identifying every member of one payout.
- Reports in [r/stripe](https://www.reddit.com/r/stripe/comments/1x31qqr/)
  and [r/Bookkeeping](https://www.reddit.com/r/Bookkeeping/comments/1ravjzq/)
  raise net totals and missing fees. The first promotes a tool. The
  [Frappe discussion](https://discuss.frappe.io/t/handling-stripe-processing-fee-recovered-from-customer-creates-unallocated-advance-amount/162699/4)
  and a [bookkeeping article](https://clearinghouse.app/blog/stripe-clearing-accounts-bookkeepers-guide)
  describe separating fees and clearing activity. This is a reason to
  preserve signed entries and source references. It supplies no estimate
  of demand, time saved or the frequency of corrections.

## What ran

On macOS arm64 with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)
on PATH and a local Blood git repository containing that tag's commit, run
from the project root:

```sh
BLOOD_SOURCE=/path/to/blood sh research/blood-payout/run.sh
```

The [runner](blood-payout/run.sh) extracts the tagged CSV package into
a temporary workspace. It prints the installed compiler version. Use the
matching compiler to repeat this observation. Both native and VM runs
executed all six [tests](blood-payout/report_tests.blood) with verdict
caching disabled. All passed.

The fixture is a synthetic projection with five columns in order:
payout ID, balance transaction ID, currency, net and ignored note.
It has no header. One account, payout po, EUR, expected IDs A and B,
amounts and deposit are fixed independently in the test. The decimal
rule allows an optional minus sign, one to seven whole digits and exactly
two fractional digits. That deliberate bound keeps the two-entry sum
within signed 64-bit range. No rounding or floating point is involved.

| Input | Observed classification |
| --- | --- |
| Approved pair, either order | Match |
| All 48 cuts of the 47-byte example, including escaped quotes, CRLF and an unterminated final line | Match |
| Opposite corrections with the same net | Changed |
| One cent short | Gap |
| Only A present at the full deposit value | Incomplete |
| Repeated A or conflicting B after an apparent match | Duplicate |
| Wrong payout, wrong currency, missing amount, bad digits or short row | Invalid |

The result is a classification. The reader explanation above is a proposed
output. No real CSV export, bank record, persistent state or delivery was
tested. A complete input is held in memory. Two chunks exercise parser
boundaries without establishing a memory bound. There was no benchmark.

## What Blood can learn from a full report

[Blood's existing ETL tests](https://github.com/anomalyco/blood/blob/v0.0.25/bench/everyday/etl/etl_tests.blood#L126-L260)
already cover pagination, chunked CSV and transactional rollback. Repeating
a generic import would teach less about what happens when the source
changes after publication. The [CSV stream tests](https://github.com/anomalyco/blood/blob/v0.0.25/pkg/csv/stream_tests.blood#L753)
inspired varying the byte cut while checking the business outcome.
The [merged scratch allocation change](https://github.com/anomalyco/blood/pull/7985)
and its tests were inspected with gh. Its merge commit is outside the
tested release ancestry. We make no claim about that optimization.

Try a standalone file-to-reader report before a JVM helper. The standalone
version exercises diagnostics, I/O and restart in Blood. It costs a second
executable and independent checks. A [native helper](scala-rust.md) would
leave those tasks with the JVM and add a binary interface. Keep accepted
Scala work independent. Share input and expected results across languages
without generating the expectations from any implementation.

1. Supply an itemized extract, a separately approved list of expected
   entries and a deposit record. Without the list, report the net comparison
   and mark membership unverified. Preserve source row references for review.
2. Keep the calculation pure. Move file reads and publication outside it.
   Reject an incomplete file, late bad row or conflicting repeat. Verify
   the last approved report remains visible after an interrupted write.
3. Restart after publication but before confirmation. Read through an
   independent consumer, compare every promised entry and count writes.
   A changed input under an existing key requires review. Stop on unknown
   evidence. Measure manual lookups and time to the correct decision.
4. For a suspected Blood issue, reduce to a synthetic case, compare native
   and VM, record compiler and package revisions and retest current source.
   Search for duplicates before proposing a regression test upstream.

No language defect reproduced here. A fixed decimal policy and duplicate
semantics belong to the owner. A disagreement across valid byte cuts or
engines would justify investigating the implementation. The language
[remains pre-alpha](https://blood-lang.org/). This experiment selects
neither a production runtime nor a public product contract.

## File publication and restart, 27 December 2026

The same command now also builds a [Blood worker](blood-payout/report.blood)
and runs a [Python 3 reader and failure harness](blood-payout/walk.py).
The first six tests above exercise the parser and fixture classifications.
The new process checks use separate files for actual entries, approved
entries and the deposit. Each private directory represents one immutable
account, day and payout request. The deposit is decimal text without a
line ending. The report lists A, B and net in cents in that order.

The worker reads both CSV files completely, validates the deposit and
approval, then stages a candidate. Blood's
[copy options](https://github.com/anomalyco/blood/blob/v0.0.25/std/sys/fs.blood#L358-L361)
default to replacement. We explicitly select FailIfExists and test the
[race at publication](https://github.com/anomalyco/blood/blob/v0.0.25/std/sys/fs_tests.blood#L7744-L7756).
A single worker owns the staging path. A separate Python process controls
the worker through pipes, reads the final bytes against an independent
literal and simulates acknowledgement only after a match.

| Injection | Observed reader state and recovery |
| --- | --- |
| Kill after staging | No final file. One restart published once. |
| Kill after publication before worker confirmation | Correct file visible. One restart skipped staging and publication. Inode and modification time stayed unchanged. |
| Hide the file after successful worker exit | Reader failed. Withheld acknowledgement. Restored visibility and verified without a new publication. |
| Another writer creates the final file during the pause | Copy failed. Restart detected the conflict. Other bytes survived. |
| Same net with changed entries, missing approval, late duplicate, malformed final row, gap or missing item | No new report. A newly approved correction under an occupied key also left the existing report intact. |

Each kill required one scripted restart, zero manual file edits and one
successful publication across both attempts. The visibility test required
one simulated restoration. Human response time and intervention rates in
production remain unknown. Generic I/O failures still need better diagnostics.

On macOS arm64 with Python 3.15.3 and Blood 0.0.25, a 21-directory run
measured median wall times of 3.825 ms for first publication and 3.036 ms
for repeat verification. Launch through staging took 3.062 ms, staging
through publication 0.419 ms and publication through exit 0.351 ms.
The independent read took 0.040 ms. Medians were taken separately.
These include scheduling and pipe coordination. Launch, parsing and staging
are combined. This tiny fixture cannot identify a compute bottleneck.

### Evidence and limits

Checked with gh on the same date. [Issue 5639](https://github.com/anomalyco/blood/issues/5639)
discusses directory-relative staging. [Merged change 8561](https://github.com/anomalyco/blood/pull/8561)
shares helpers in the compiler host. Neither establishes that an arbitrary
application has a safe shared staging directory. Use a private test directory.
The [Python forum discussion](https://discuss.python.org/t/adding-atomicwrite-in-stdlib/11899?page=2)
and examples from [r/Python](https://www.reddit.com/r/Python/comments/1sbfk0p/)
and [r/rust](https://www.reddit.com/r/rust/comments/13kjz1w/) motivated testing
a competing writer separately from partial output. The [filesystem analysis](https://danluu.com/deconstruct-files/)
also distinguishes visibility from persistence after power loss.

Only process death at two controlled boundaries was tested. No power loss,
mid-copy kill, hostile filesystem, mutable approval, broker or live bank
was involved. A worker holds all inputs in memory. Treat the local test as
evidence for the fixture only. It does not change the PostgreSQL decision.
