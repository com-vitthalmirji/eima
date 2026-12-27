# eima research

**How much work can an engineer remove by describing a data product once?**
Start with [one declaration](one-declaration.md) and its
[complete Scala author file](product/DailySales.scala). The sales report is
one example. The test is whether one definition helps an engineer build,
change, operate and recover a product while keeping business choices and
platform limits visible.

[A supplier CSV check](column-review.md) shows why swapping two text
columns can change a billing address for one reader and leave another
reader unaffected. It shares a Blood comparison with the payout review.

[The original worksheet](product-experience.md) describes the wider goal,
including startup after setup and operating the product on existing systems.

[Two public Wikimedia cases](field-evidence.md) show how engineers handled
a planned change and an unexpected shift in readership. A worked example
separates the inputs needed for a correction from the outputs it may change.

[A read-only comparison](correction-preview.md) reproduced the correction
with Dagster and tested four input states. The existing mapping supplied
the dates. The owner's release policy determined which results had to wait.

[A consumer readback test](consumer-readback.md) found two different
payment sets behind the same report total. The live view followed both
corrections. The saved report needed an explicitly permitted refresh.

[A dashboard test](dashboard.md) found a current total alongside stale
sale details. Keying the cache by snapshot worked until the fixture changed
the contents of a previously approved version.

[Shared acceptance examples](acceptance.md) let two independent readers
check the same three finance snapshots. A deliberate one-cent error failed
both checks. [External evidence](field-evidence.md#external-cross-checks)
also informed a new boundary case for the partition experiment.

[A real report change](partner-split.md) split 13 expected rows into 22.
Swapping two partner codes preserved every old group total. The comparison
found no demonstrated reduction in author or release work yet.

[A negative counter incident](negative-counts.md) on the same report let
us reuse the 11 field names for a second check. A positive total could
still hide a bad source entry.

[A four-field addition](field-addition.md) exposed a stale schema. The
query output revealed all four names. One bounce counted under two products
showed why nonnegative counts cannot always be added together.

[Two readers](two-readers.md) saw the same product counts for two histories
with different unique totals. An ordinary Scala function and SQL grouping
sets each computed both answers from one source traversal in the fixture.

[A correction across two readers](correction-release.md) kept the total
unchanged while product counts moved. Local Delta, Iceberg, Parquet and
Arrow checks show what consumers saw. The note also compares the relevant
[platform guarantees](correction-release.md#platform-checks-for-this-correction).

[A stale repair](stale-repair.md) replaced a newer correction on both
engines when it reopened the table. Keeping the original handle protected
against a competing overwrite. An append exposed a limit on Delta.

[Withdrawing approval](withdrawn-approval.md) left the destination unchanged.
A saved permission still let the repair publish. A conditional PostgreSQL
update blocked publication when withdrawal committed first.

## Second review of all eleven questions

[Read the findings and source comparisons](review.md) or
[rerun the checks](review.md#reproduction). Existing libraries provide a
stronger baseline for author effort. Tests also exposed a stale downstream
copy, a duplicate missed by set comparison and reporting days of varying
length.

## What the three approaches changed

[Compare the same field addition and interrupted publication](comparison.md).
Ordinary Scala supplied field names. The contract caught an incompatible
count type before execution. The shared declaration removed no additional
mapping or recovery operation in this trial. Public change records put
bounds on what we can say about time and manual work. Local operator time
and production savings remain unmeasured.

[Calling Rust from Scala](scala-rust.md) worked for a checked sum. Splitting
the same input into independent batches hid an overflow.

[A payout report in Blood](blood-payout.md) checks whether the expected
entries are present even when the deposit total matches.

[Public API experiment](report-apis.md) compares one checked operation
from Java, Scala, Rust and Blood and measures both native JVM paths.

[Whole payout stages](stages.md) compare Spark and Comet on the same
inputs and exercise file workers from Scala. The input format and the
validation rule changed which operators could run together.

[One payout declaration](payout-declaration.md) drives a standalone Blood
review and a Rust reference. Both identify changed entries by source line.

## Supporting experiments

These narrower checks do not establish the end-to-end experience.

From the repository root with Bash, Scala CLI and a JDK, run one command.

```sh
bash research/harnesses/check.sh
```

This checks the declaration and recovery decisions without a database. Add
`--postgres` to run the same checks plus [delivery](delivery.md),
[consumer readback](consumer-readback.md) and [approval races](withdrawn-approval.md)
in a temporary PostgreSQL 18 cluster. This mode also needs Python 3.
Both paths use synthetic records. Neither needs
an AI service, private notes, a running database or production credentials.
The harnesses compile separately from sbt and write temporary files under
`target/research/`. Both PostgreSQL modes create a local socket there.
If PostgreSQL reports that the socket path is too long, use a shorter
checkout path. On the tested Mac the full socket path was limited to 103 bytes.

## What the original Scala and delivery experiments established

| Question | Evidence | Limit |
|---|---|---|
| [What can Scala derive?](declaration.md) | Compiler diagnostics, malformed inputs and two policies over one entry type | Field labels only. The public API remains open. |
| [What does a rename cost?](declaration.md#field-rename) | Shared handwritten keys and derived labels drive the same descriptor and reader | Derivation saved one repeated name. Positional mapping silently swapped two IDs. |
| [Can the model preserve identity through a reorder?](declaration.md#typed-field-roles) | Two model orders, historical records and incorrect roles | Unique roles survive a reorder. The author can still assign them backwards. |
| [What prevents an ID swap during transformation?](declaration.md#from-input-to-posting) | Three paths with the same input, policies and expected output | Types catch swapped arguments. Raw strings still need independent checks. |
| [When may a worker acknowledge a delivery?](delivery.md) | Pure decisions and separate worker processes against PostgreSQL | One immutable table, sequential deliveries and a simulated source. |

### Follow-ups when the workflow calls for them

- Extend the [library comparison](review.md#4-transformation) to typed IDs
  and conflicting historical names before designing a new mapping API.
- Connect a real source and interrupt delivery after commit but before
  acknowledgement. Compare rows, offsets, recovery time and manual work.
- Repeat on another destination and record changed assumptions, supported
  operations, refusals and work outside the adapter.
- Give a human and an optional external agent the same acceptance tests.
  Verify that neither can weaken the contract or bypass verification.

## Sources for every investigation

Apply these steps to new questions and follow-ups. Give each question its own traceable evidence and
state how the sources affected the answer. Record when and how a source was checked.

- **Start with GitHub using the gh CLI.** Search across relevant repositories.
  Read issue discussions, linked PRs and the actual implementation and tests.
  Check versions, merge status and whether a fix covers the case. Link to the
  relevant lines or discussion. An issue being closed does not prove a fix.
- **Look for experience outside GitHub.** Search Reddit across relevant
  subreddits, community forums, engineering blogs, articles and the wider web.
  Check original reports against primary documentation and look for counterexamples.
  Use public search terms. Protect local material and credentials.
- **Test what would change the answer.** Separate reported experience,
  documented behaviour, local observations and proposals. Record conflicting
  results, gaps and inaccessible sources. Say which evidence changed the test
  or conclusion. A collection of links cannot establish demand or correctness.

## How to investigate

1. State the decision, workload, invariant and failure cases before choosing
   tools. Pick the smallest experiment that can change the recommendation.
2. Keep data and pure calculations testable without I/O. Put platform setup,
   failure injection and independent checks in the harness. State exactly
   which effects are real, simulated or untested.
3. Record the date, versions, command, observations, costs and limits. Separate
   measurements from assumptions. Preserve failed or superseded findings when
   they affect the conclusion. A successful process exit alone proves little.
4. Keep evidence here. Use the [ADR workflow](../docs/adr/README.md#using-research)
   when a finding informs an architectural choice. A finding can stand alone.
