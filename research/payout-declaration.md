# Can one Scala declaration drive a useful Blood report?

27 December 2026. [Run the example](../examples/payout/README.md).
A reviewer has a deposit of EUR 10.00. The same two entries still add
up to EUR 10.00 after one rises and the other falls by a euro. The new
report identifies both changes and the corresponding lines in the two
inputs. The earlier [two-ID fixture](blood-payout.md) classified this
case but could not review an arbitrary set of transaction IDs.

## What moved out of the caller?

[DailyPayout](../examples/payout/DailyPayout.scala) names an ID, currency
and three input paths. [Payout](../examples/payout/Payout.scala) turns
those values into a readable explanation and one argument list. A reviewer
can inspect it with no files present. Selecting another worker changes
one process argument and zero lines of the declaration. No credentials,
scheduler, database, network call or JVM are needed to run Blood alone.

The operation is deliberately narrow. Both workers understand review-v1.
Each compares unique transaction IDs and exact EUR cents with a separately
supplied expected list and deposit. The owner chooses the files and supplies
their meaning. The caller cannot tell whether an approval is legitimate.
A match grants no write permission. Both workers refuse the same file
through a hard link, but a copy could still be presented as an approval.
Use stable inputs under one operator's control.

A second design would translate a general Scala calculation to a relational
plan. The [Comet rule](https://github.com/apache/datafusion-comet/blob/1.3.0/spark/src/main/scala/org/apache/comet/rules/CometExecRule.scala#L1268)
and [stage comparison](stages.md) make that interesting for supported
operators. Here the work includes source locations, exact validation and
a human explanation. A fixed operation let us test the whole review without
inventing translations for arbitrary functions. It also exposed the cost:
both workers implement the same rules. Adding a currency or changing the
duplicate policy requires independent implementations and shared tests.
No reduction in maintenance time has been established. Reconsider a shared
plan when another actual report repeats the same transformations.

## Checks and boundaries

Ran `sh examples/payout/test.sh` on macOS arm64 with Blood 0.0.25, rustc
1.98.1, Scala 3.10.1, Scala CLI 1.20.0, JDK 21 and Python 3.15.3.
Three Blood tests passed on each of the VM and native engines. The linter
flagged four swappable string arguments. Naming the inputs in a Request
removed the finding. No compiler defect was reproduced.

[Independent checks](../examples/payout/check.py) exercised the Blood
sort and merge and Rust ordered maps. They compared literal reports for
a match, a same-total correction, a substituted ID and a one-cent gap.
Both accepted 1,000 reordered entries. They rejected repeated IDs, bad
amounts, wrong currency, missing and malformed evidence, a hard link
and an unknown request. The Scala wrapper rejected a success status
paired with a HOLD prefix. This is a trusted executable boundary. It
does not authenticate results or protect against an untrusted program.

The review reads a strict four-column projection and a separate deposit
file into memory. It does not import provider exports directly, infer
payout membership, compare multiple accounts, publish, or guarantee a
consistent snapshot across concurrent file changes. The test established
behaviour on synthetic inputs. Time saved, demand and production safety
remain unmeasured.

## Ecosystem check

Searched GitHub using gh, public discussions and articles on 27 December.
Repository descriptions are leads. We inspected selected source and tests
and did not benchmark other projects.

- [KeyLens](https://github.com/qianorbit/keylens/tree/edf4572f660be9867963895422dfd693f958ea78)
  already applies Blood to reconciliation. Its [edge cases](https://github.com/qianorbit/keylens/blob/edf4572f660be9867963895422dfd693f958ea78/tests/test_edge_cases.py)
  made original row coordinates and duplicate IDs useful checks here.
  [Blood Data](https://github.com/adonm/blood-data) and
  [Platelet](https://github.com/treyorr/platelet) also cover parts of the
  data stack. The search cannot establish a first-to-market claim.
- [Blood HTML](https://github.com/jamesward/blood-html) demonstrates
  compile-time checks for known structures. [Blood Testcontainers](https://github.com/jamesward/blood-testcontainers)
  may help with a future database test. Neither dependency is needed
  for a local review. The [language experience report](https://github.com/anomalyco/blood/issues/5382)
  and its follow-ups highlight version sensitivity. Record the compiler
  and a minimized case before reporting any failure.
- [Stripe's itemized report](https://docs.stripe.com/reports/payout-reconciliation)
  informed the input fields and decimal units. [Trailhead's merged tests](https://github.com/admin-mmr/trailhead/pull/78/files)
  include a missing booking and a deposit gap. [Stripe discussion](https://www.reddit.com/r/stripe/comments/1tqvzln/reconsiliation/),
  [Xero discussion](https://www.reddit.com/r/xero/comments/1o9czmx/),
  [Frappe forum](https://discuss.frappe.io/t/handling-stripe-processing-fee-recovered-from-customer-creates-unallocated-advance-amount/162699/4)
  and a [bookkeeping article](https://clearinghouse.app/blog/stripe-clearing-accounts-bookkeepers-guide)
  helped separate a request to explain a discrepancy from authority to
  change accounting records. Treat these reports as examples only.
