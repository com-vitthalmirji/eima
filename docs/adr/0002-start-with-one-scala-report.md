# 0002. Start with one Scala report and a checked publication

## Status

Proposed

## Context

An engineer adds a count to a daily report and must establish what a
reader can use after the publishing worker stops. The [three-way
comparison](../../research/comparison.md) gave ordinary Scala, a small
contract extension and a shared report declaration the same inputs and
PostgreSQL operation. All three derived the field names, detected the
stale destination and avoided a second insert after commit. A derived
contract rejected an unsupported field type before running the calculation.

A separate framework could coordinate several products and engines. In
this example its extra report type saved no mapping or recovery operation.
Ordinary functions alone were sufficient at runtime. The reason to add
a narrow contract is to inspect the intended output and reject declared
shape errors before reading data. The trial did not measure engineering
hours or establish a production cost advantage.

## Decision

Build the first implementation as a small Scala 3 library exercised by one
runnable daily report. Start with an ordinary transformation over typed
input and explicit context. Follow [ADR 0001](0001-keep-business-rules-and-event-identity-explicit.md)
for the proposed treatment of identity and business rules. Reuse an existing
contract where it describes the required output. Derive only supported field
names and types for inspection and checking. Let the owner choose the day,
event identity, duplicate policy, expected result, publication key and retry
limits. Keep the public declaration syntax open.

Use PostgreSQL as the first test destination. Keep the decision to stop,
verify or attempt a conditional insert separate from reading, writing and
acknowledging. Have the database code own the transaction, enforce the
publication key and read the complete visible result through a consumer
login. Acknowledge only after a match. If the result is unknown, conflicts
with the target, or the required approval cannot be enforced, stop and
explain why. Leave replacement of published data, external scheduling and
cross-system approval coordination outside this first implementation.

## Consequences

The author should be able to inspect the intended fields and publication
conditions before connecting, then run the same calculation on a fixture
and a real input. A type check cannot validate a live table or prove an
approval is still current. Supporting another destination requires evidence
for each promised operation. The single-day example has no real broker or
durable retry ledger.

Verify the first implementation by changing one field and running the same
failure sequence as the comparison. Reject a bad declared type and a stale
table separately. Check a duplicate input, conflicting input, an interrupted
write and a lost acknowledgement. Prove through the consumer that a committed
result survives restart without another insert. Refuse an unsupported
operation and keep independent expected values outside the generator.

Revisit the contract if the early diagnostic does not justify its maintenance.
Reconsider a separate framework if a second product demonstrably removes
repeated decisions or operator steps after setup while preserving these
checks. Choose a second adapter when a concrete workflow needs it.
