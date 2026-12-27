# What does the engineer write once?

27 December 2026 · Executable Scala experiment · [Complete author file](product/DailySales.scala)

Finance needs one daily net sales figure. A refund reduces the total.
An event may arrive twice. If the job stops after staging the report, can
the engineer use the same definition to decide whether to publish it?

**In this example, yes.** Changing the recovery window in one place changed
both the offline explanation and the decision at minute four. The database
test also verified one insert attempt across recovery and a repeated start.
The platform and finance team still supply facts the calculation cannot infer.

## The author experience

The author defines a payment, writes an ordinary Scala function that rejects
invalid amounts and currencies, then supplies these values. The full file
includes the function and imports. This is a research example, not a public API.

```scala
val report = DailyReport[Payment](
  source = "payments.v1", destination = "finance.daily_net_sales.v1",
  eventTime = _.paidAt, identity = _.eventId, calculate = net,
  revision = "v1", owner = "Finance", dueUtc = LocalTime.of(7, 0),
  publication = VerifiedDay(retryWithin = 5.minutes)
)
```

The example deliberately supports one shape of work. A daily report receives
typed events and returns a signed 64-bit total or a rejection. The table
distinguishes what the author chooses from what this particular example fixes.

| Question | Author or owner supplies | Reused by the example |
|---|---|---|
| What enters and leaves? | Payment type, versioned source and report names | The plan names both ends. The database fixture uses fixed tables, so the names do not provision resources. |
| What computes the result? | The net function and the event clock | Select the UTC day, order distinct events by ID and pass the same values to the function. |
| What must hold? | Finance requires nonzero EUR payments. The input owner supplies a sealed inventory. | Compare full records with the inventory. Reject the whole day on mismatch or overflow. A sealed empty day totals zero. |
| Which work is this? | Event ID, rule revision, day and snapshot | Count identical repeats once. Compare day, snapshot, revision, ordered IDs and total before declaring success. |
| What may be repeated? | Select the verified-day policy | Stage privately. Insert only if the day is absent. Verify the visible row. Stop for review on a different published result. |
| What are the limits? | Owner, deadline, recovery window and platform permissions | Show the deadline. The policy checks one retry, elapsed time, permission, cost approval and conditional publication support. |

The day, snapshot and inventory are run inputs. The fixture supplies an
independent [finance example](harnesses/finance.csv) for the expected answer.
The prototype assumes a snapshot identifier names immutable content. A
[previous test](dashboard.md) shows why that assumption must be checked.
The explanation cannot extract the meaning of arbitrary Scala code.

## Try it locally

Run from the root with Scala CLI, Scala 3.10.1 and JDK 21. The first
compilation may download dependencies. The offline path needs no database.

```sh
scala-cli run research/product --server=false --workspace target/research/product
```

For 25 December UTC the input contains sale A twice, refund B once and a
payment at midnight on the 26th. The calculation counts A once, includes B
and leaves the next payment out. The following lines come from the run.

```text
payments.v1 [2026-12-25 UTC, s17] -> finance.daily_net_sales.v1 (v1)
Count identical events once. Block conflicts and incomplete evidence.
Stage privately, verify, then publish conditionally. Review replacements.
One retry within 5 minutes. Owner: Finance. Due 2026-12-26 07:00 UTC.
Offline: access, cost and destination capabilities unknown.
Verified fixture: A,B -> 1000 cents
```

For a single command that includes a disposable PostgreSQL 18 cluster,
put the PostgreSQL tools on PATH and run as a non-root user.

```sh
bash research/harnesses/check.sh --product
```

### What happened at each boundary

| Intervention | Observed outcome | Evidence |
|---|---|---|
| Reverse the inputs, then separately change an amount under the same ID | Reordering preserved 1000 cents. The conflict blocked the day. | [Scala checks](product/Walkthrough.scala) |
| Keep the total but change both contributions under s17 | The sealed inventory rejected the changed records. | In-memory comparison with the expected events |
| Change five minutes to two | At minute four the plan and recovery decision changed together. At exactly five minutes the original window was closed. | Same [policy](product/Report.scala), supplied elapsed time |
| Simulate an append-only target, unknown read, absent authority, exhausted budget or missing stage | No case authorised publication. | Pure decisions on supplied observations |
| Stop at a private stage with the attempt exhausted | The finance login saw no published row. | Real PostgreSQL state with simulated attempt history |
| Start from that stage with one permitted attempt | The database accepted a conditional insert. A new finance connection read the expected row. | [Database driver](product/Publication.scala) |
| Start again with the same result visible | The identity sequence remained at one. Even a conflicting insert would have consumed a value. | Real database, repeated call within one JVM |
| Present correction s18 with the same total | The changed snapshot required review. | Pure decision. No correction was written. |

The stage and final table are real. The driver starts at the interruption
boundary and ignores a successful command's output. It does not kill a
process or drop a network connection. [The earlier worker test](delivery.md)
covers a real process exit for a different workload.

## Is this simpler than what teams already have?

| Approach | Work removed or retained | Cost to include in a fair comparison |
|---|---|---|
| Existing scheduler and checks | Keep native scheduling, retries and audit queries. The engineer links run status to the visible result. | Count only the extra work for this product. |
| Existing contract plus a small verifier | Reuse the contract and compare the expected row with the published one. | Keep one authoritative rule for permissions and retry limits. This may already suffice. |
| The declaration above | One recovery window drives the plan and decision. The calculation and identity are reusable in the fixture. | The prototype still needs a reader, inventory, database code and tests. The declaration alone cannot run a team's system. |

For the five-to-two-minute change, the author edits one duration. An existing
scheduler with a shared configuration could also require only one edit.
The example demonstrates reuse, with no measured productivity advantage.
Reject the additional layer if it only restates information the team already owns.

### Evidence that influenced the design

We inspected GitHub through `gh` on 27 December. The links pin the files reviewed.

- Bitol's [simple product example](https://github.com/bitol-io/open-data-product-standard/blob/e2e8acc7fe21bb3e743ceb1fbefde0f0c506a13e/docs/examples/simple-data-product.odps.yaml)
  refers to versioned inputs, outputs and contracts. A [Scala and Spark practitioner](https://www.reddit.com/r/dataengineering/comments/1tqbuvw/looking_for_advice_on_data_contracts_killing/)
  describes duplicated input classes. Count the cost of restating an existing
  contract. This prototype defines its own fixture type and imports no registry.
- [Dagster run keys](https://github.com/dagster-io/dagster/blob/23a6e44cd7c661708ba69044b86fc8af59edff3a/python_modules/dagster/dagster/_core/definitions/run_request.py#L70-L76)
  address duplicate launches. [Asset checks](https://dagster.io/blog/dagster-asset-checks)
  cover quality conditions. [Issue 34172](https://github.com/dagster-io/dagster/issues/34172)
  reports a retry classification problem in one integration. Test destination
  evidence separately from run identity. We did not reproduce that issue.
- SQLMesh has [plan construction](https://github.com/SQLMesh/sqlmesh/blob/20c398943a8f3039ba7e9e216f1d4c45a49c71b7/sqlmesh/core/plan/builder.py#L396-L430)
  and [restatement tests](https://github.com/SQLMesh/sqlmesh/blob/20c398943a8f3039ba7e9e216f1d4c45a49c71b7/tests/core/test_plan.py#L842-L865).
  [PR 6196](https://github.com/SQLMesh/sqlmesh/pull/6196) describes historical
  code becoming unavailable. [Practitioners comparing tools](https://www.reddit.com/r/dataengineering/comments/1jdifm1/sql_mesh_users_would_you_go_back_to_dbt/)
  weigh setup against ease of change. Reproducing a result needs the actual
  rule implementation as well as a revision label.
- [Sales operations](https://www.reddit.com/r/SalesOperations/comments/1o5nbhm/sales_data_vs_finance_data/)
  describes conflicting meanings of sales. The [data product design article](https://martinfowler.com/articles/designing-data-products.html)
  starts from consumers. The [dbt audit discussion](https://discourse.getdbt.com/t/how-to-not-lose-your-mind-when-auditing-data/445)
  illustrates the effort of verifying replacements. Keep finance's expected
  answer separate from the calculation under test.

## Limits before a real trial

This is a small, single-writer, in-memory calculation with one database
publication slot. It retains all selected records and sorts distinct keys.
It does not establish a throughput, latency or cost bound. The stage must
remain unchanged between inspection and insert. The database protects the
day key but the fixture does not coordinate concurrent changes to the stage.
The CSV supplies expected amounts. Event timestamps come from the fixture.
Readback checks the IDs and total, not a second copy of every source field.

The deadline is displayed. Monitoring, actual cost measurement, permission
discovery, durable retry accounting, approval capture and production startup
are unimplemented. The harness recreates a local cluster on each invocation.
Repeated reconciliation inside one test does not demonstrate a deployed CLI.

The next decision needs an engineer and owner walking through an existing
change and incident. Record edits, systems consulted, failed checks,
interventions and time to a trustworthy answer on each path. Keep the
framework, adapter and public syntax decisions open.
