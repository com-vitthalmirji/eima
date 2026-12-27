# Can an engineer trust yesterday's sales report before breakfast?

The [second review](review.md#6-product-experience) compares blocking
publication with allowing explicitly approved partial results.

26 December 2026 · Product research · Proposed experience and review of published evidence

A finance analyst opens a daily sales report at 07:00 UTC. A payment arrived
twice, a refund arrived once and the job stopped just after writing the result.
The engineer on call needs to answer two questions. **What can finance safely
use? What, if anything, do I have to do?**

Start here when evaluating eima. The value to test is whether the engineer can
answer both questions from the same definition used to build the product,
without reconstructing the run from several systems. The example is synthetic.
No CLI, adapter or automatic repair described below has shipped.

The [executable follow-up](one-declaration.md) tests a subset of this
worksheet. It separates local behaviour from the proposed experience below.

## What the engineer writes

Assume a team already has a versioned payments feed, a warehouse, a scheduler
and a report. Its platform team has registered those connections, credentials,
permissions and spending limits. Count that setup separately. Keep the
scheduler responsible for triggering runs. One system must own retries.

Here is a proposed author worksheet. It describes the information an engineer
would supply in ordinary Scala values and a function. It is not a new syntax.

| Author decision | Daily net sales |
|---|---|
| Input and output | Read a sealed payments snapshot for one UTC day. Publish one EUR total in cents for that day to the finance report by 07:00 UTC the next morning. |
| Calculation and context | Select by payment event time in the half-open UTC day. Sum signed cents once per event. Supply the day, snapshot and rule revision explicitly. |
| Meaning and checks | Finance owns the definition. Refunds reduce sales. Require a complete snapshot, valid IDs, EUR, nonzero amounts and a total within the output range. Block the day on invalid input. |
| Identity | A payment event ID identifies one immutable event. Equal repeats count once. Different contents under one ID block publication. A run is identified by day, snapshot and rule revision. |
| Publication and replay | Stage privately. Verify the total and event set before making the day visible. Preserve the previous approved result on failure. A corrected snapshot needs review before replacing a published day. |
| Authority and limits | The scheduled run may stage and conditionally publish this day only. Allow one automatic recovery attempt within five minutes and the team's cost cap. No deletion, full refresh or permission expansion. Escalate to the finance data owner. |

The snapshot owner must provide a trustworthy completeness signal and expected
event inventory. A successful read cannot prove that the source sent everything.
If that evidence is unavailable, the plan must say which claim is unverified.
A late correction is a new business input. Retrying yesterday's code cannot
decide which version finance should use.

### Which work could disappear?

| Fact supplied once | Work eima could derive | What still needs a person or platform |
|---|---|---|
| Input and output contracts | Boundary checks, sample inputs, compatibility differences and a description of the stages | Source authority, meaning of a changed field and downstream approval |
| Ordinary calculation with explicit context | Run the same function on a fixture and a pinned snapshot | Independent expected results. An arbitrary function cannot explain its own business intent. |
| Identity and publication conditions | Duplicate and conflict examples, proposed action order and verification queries for a supported destination | Evidence of isolation, conditional publication and reliable readback |
| Recovery limits and owner | A list of permitted actions, stop reasons and an incident receipt | Actual permission grants, budget enforcement and authority to change policy |

Keep the calculation independent of clocks, credentials and writes. The
calculation proposes a result. A separate decision uses recorded observations
and policy to propose an action. Recheck live authority before any effect.
A person or an optional external agent should get the same decision.

## Walk through the day

1. **Try it locally.** For 25 December, take a sealed fixture with sale A
   (+1200), an identical repeat of A and refund B (-200). Finance expects
   two distinct events and 1000 cents. Add C at exactly midnight on the
   26th. It belongs to the next day. An independent example with A changed
   to +1250 must block the day. No production access is needed.
2. **Inspect the plan offline.** Show the input version, day boundary,
   dependencies, checks, destination, expected visibility change and recovery
   limits. Mark current privileges, actual cost and live capabilities unknown
   until checked. Show stage dependencies only where declared.
3. **Bring it up after setup.** A proposed single command, `eima up`, checks
   access and limits, shows changes and obtains required approval. It should
   reconcile the existing schedule and monitoring, then report readiness or
   a blocker. Repeat it with no changes. Expect no duplicate schedule, run
   or publication. Provide inspection and stop controls separately.
4. **Operate it.** Inspect the consumer-visible version and freshness alongside
   the run. A failed day leaves the previous approved report clearly dated.
   If freshness is overdue, alert the owner even when containment succeeded.
5. **Change it.** The producer renames the amount column. Identify the affected
   calculation and report. Test old and new fixtures against the same expected
   result. Ask the owner whether the units changed. Never infer that a rename
   authorises rewriting history.
6. **Move it.** Repeat against a target that permits only append and offers
   no way to isolate an incomplete day or atomically expose the result.
   Refuse before writing and name the missing operation. Record what the team
   would need to change to meet the same visibility rule.

### The incident at 03:00

The worker loses its connection after requesting publication. An absent
response is compatible with both success and failure. Start by inspecting the
destination. The examples below assume a trustworthy read of publication
state and a conditional operation that protects against concurrent writers.

| Observation | Permitted response | Evidence before closing |
|---|---|---|
| The intended version is already visible | Leave it untouched. Reconcile run status. | Independently read the version visible to finance, compare the total, day and event evidence with the sealed input. |
| Only the verified private stage exists and the expected predecessor is still current | Recheck authority, time, cost and remaining attempts. Conditionally publish once if allowed. | Read the visible result independently. Stop on a changed predecessor or uncertain outcome. |
| Current state is unreadable, contents conflict, or the budget is exhausted | Freeze further writes and notify the owner. | Preserve last observation, affected day, attempted actions and missing evidence. The incident stays open. |

Example receipt for the first branch, assuming the independent checks pass:

```text
25 Dec UTC  |  finance.daily_net_sales  |  visible and verified
Snapshot s17  |  rule v1  |  3 in-day rows  |  2 unique events  |  EUR 10.00
Publication response lost. Visible version matches s17/v1.
Independent check matched A and B and the report total. No repeat write.
```

A total alone can hide a missing sale offset by a missing refund. Compare
the contributing event set and amounts using separate evidence. If the
destination exposes only an aggregate, require a verifiable link to its
inputs or report this check as unsupported. Never label an unverified result
recovered. The receipt above is illustrative, not an observed run.

## What existing tools already do

These are documented mechanisms, reviewed on 26 December 2026. We have not
run a competitive benchmark. Each row identifies a question for the same
report, not a missing feature claim.

| Existing path | Documented capability | Question to test on the team's stack |
|---|---|---|
| [Bauplan write-audit-publish](https://docs.bauplanlabs.com/common-scenarios/branching-workflows) and [rollback](https://docs.bauplanlabs.com/how-to/operate/roll-back-a-table) | Check isolated writes before merging. Restore a previous table state through a new commit. | Can the report consume that branch-backed state directly? If so, how little extra work remains? |
| [Ascend flow runs](https://docs.ascend.io/reference/resource/flow-run/) and [schema strategies](https://docs.ascend.io/concepts/component/schema-strategies/) | Configure tests, bounded retries and responses to schema changes. | Who owns retries after an ambiguous publication, and what evidence closes the incident? |
| [dbt model versions](https://docs.getdbt.com/docs/mesh/govern/model-versions) and [incremental models](https://docs.getdbt.com/docs/build/incremental-models) | Manage breaking changes for consumers and control incremental schema changes. | Which historical rows need recomputation, who approves it and what will it cost? |
| [Confluent JDBC sink](https://docs.confluent.io/kafka-connectors/jdbc/current/sink-connector/overview.html) | Upsert can accommodate redelivery of records with the same primary key. | If this feeds the report, where is an identical repeat distinguished from a conflicting payment before an update? |

Two practitioner reports make good test cases. A [connector user](https://github.com/confluentinc/kafka-connect-jdbc/issues/412)
wanted duplicates ignored instead of updating stored data. A [dbt community discussion](https://discourse.getdbt.com/t/adding-a-column-to-an-incremental-model/55)
separates adding a column from populating historical rows. These reports
illustrate different decisions about existing data. They establish neither
market frequency nor a unique opportunity.

## How to decide whether eima earns a place

Compare three ways to deliver the report. Keep the input, expected answers,
permissions, fault timing and consumer checks identical.

1. Use the team's existing scheduler, warehouse and native checks. Reuse
   working automation. Record only the additional work this report needs.
2. Extend the existing contract checks with a small runbook and independent
   verifier. This may be enough when one platform owns publication.
3. Prototype one shared declaration for inspection, execution and bounded
   recovery. Charge it for the adapter, setup and maintenance it introduces.

| Exercise | Capture for each path |
|---|---|
| First delivery and second unchanged start | Setup time separately from author time, systems touched, repeated facts, approval steps, visible result and duplicate resources |
| Rename and replay | Places edited, old and new outcomes, earliest useful error, affected consumers and backfill cost |
| Lost response and conflicting input | Time to a verified answer, manual queries, people interrupted, extra writes, missing events and cost |
| Second destination | Assumptions that broke, code outside the adapter that changed, unsupported actions and maintenance effort |

Reject any path that silently publishes incorrect data, exceeds authority or
claims recovery without evidence. Among the remaining paths, prefer the
least ongoing work. If native tools or a contract extension meet the same
checks with equal or lower effort, retain them. A separate framework needs
a demonstrated saving after setup and operating costs.

**Evidence still needed.** Walk through one real, anonymised change and one
incident with the engineer and report owner. Ask them to show where they
checked the last good version, what they repeated, how they proved recovery
and which step required judgement. Record observed effort separately from
estimates. Choose the first integration from that evidence.

The [declaration experiments](declaration.md) cover field changes and identity.
The [delivery experiment](delivery.md) covers an interrupted single-row write.
Neither demonstrates a complete daily report, atomic publication across tools
or fewer overnight interventions.
