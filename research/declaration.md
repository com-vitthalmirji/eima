# What can Scala derive from a data product?

The [second review](review.md#1-derivation) compares Circe decoding,
[renames](review.md#2-renames), [opaque IDs](review.md#3-field-roles) and
[Chimney transformations](review.md#4-transformation) with these fixtures.

Investigated 2026-12-26. Local experiment. The public declaration API remains open.

Related decision · [ADR-0001](../docs/adr/0001-keep-business-rules-and-event-identity-explicit.md)

**Finding.** Two valid business policies gave opposite answers for the same
decoded record. Choosing the wrong identity also discarded a legitimate event.
The Scala model supplied field names but could not distinguish the intended
uses in this example.

## Question and constraints

Can an author declare a record once and reuse it for inspection, validation
and replay? Keep the input type and deliveries fixed. Vary only the interpretation
of the amount and the choice of key. A viable design must preserve two separate
events for one account while recognising a repeated delivery of the first.

## Observations

| Check | Evidence | Boundary |
|---|---|---|
| Describe an entry | Scala's product mirror yielded three field labels in declaration order. | This experiment derives labels only. The decoder is handwritten. |
| Connect two stages | The compiler rejected a function producing `Long` followed by one expecting `String`. | This checks a Scala function signature. It says nothing about incoming records. |
| Decode external fields | The decoder accepted the valid row and rejected a missing ID and a non-numeric amount. | These are two explicit error cases, not a general validation scheme. |
| Interpret the amount | A positive-only charge rule rejected −200 cents. A nonzero signed ledger rule accepted it. | Both are fixture policies. Neither is implied by `Long`. |
| Recognise redelivery | On events e1, e2, e1 for account a1, event identity retained e1 and e2. Account identity retained only e1. | The fixture assumes unique event IDs and an identical repeat. In-memory filtering gives no crash guarantee. |

## Alternatives and recommendation

| Approach | Benefit | Cost |
|---|---|---|
| Handwrite the descriptor and policies | Direct and easy to inspect for one consumer | A field rename has to be maintained in the descriptor as well as the model. |
| Infer all choices from field names and types | Shortest declaration | The two policies above have identical input structure. A convention would silently choose one. |
| Derive repeated structural facts and supply policy explicitly | Reuses the model while keeping consequential choices reviewable | Requires explicit policy inputs and a way to diagnose derivation failures. |

Prefer the third approach **when a second use for the same structural fact
exists**. Until then, the handwritten version is the baseline. Compare a field
rename across a descriptor and a validator before adopting any derivation API.
If the derived version requires just as many edits or obscures the error, keep
the simpler implementation.

## Worked declaration

The initial check stopped at in-memory filtering. The follow-up on 2026-12-26
uses the same fixture in a worker. These are explicit choices for the
experiment, with no commitment to a public DSL.

| Author's question | Fixture answer |
|---|---|
| What enters and leaves? | A map of strings becomes an `Entry`, then one signed `Posting` in a ledger. |
| What computes the output? | `post(entry, revision)` returns a rejection or a posting. The worker supplies revision v1. |
| What must hold? | IDs must be present, cents must parse as a Long and the amount must be nonzero. Empty IDs are untested. |
| Which work is this? | One unique event ID per ledger event. A repeat must match the complete posting, including revision. |
| What may be repeated? | Inspect the ledger, insert conditionally if absent, verify the stored posting and only then acknowledge. |
| What limits apply? | One insert attempt per invocation. A mismatch or unknown outcome cannot authorise an overwrite. No global retry budget is implemented. |

The [delivery study](delivery.md) tests the policy against an isolated
destination. The original `distinctBy` comparison remains a negative example
for account identity. The worker never uses it to discard deliveries.

## Reproduction

[Source and assertions](harnesses/Declaration.scala). Tested with Scala CLI
1.20.0, Scala 3.10.1 and JDK 21. The negative compilation check uses
`typeCheckErrors` and verifies that the diagnostic mentions both types.

```sh
bash research/harnesses/check.sh
```

### Observed standard output

```text
Derived fields: eventId, accountId, cents
Compiler rejected Long output connected to String input
Decoder rejected invalid cents and missing eventId
Same -200 cents: charge rejected, signed ledger entry accepted
Retained from 3 deliveries: eventId=2, accountId=1
Recovery: unknown, exhausted, conflicting or changed revision -> stop
Recovery: absent with budget -> insert once, exact match -> acknowledge
```

## Field rename

2026-12-26. [Runnable comparison](harnesses/Rename.scala) using the versions
and command above. The earlier output shows the original checks. The command
now runs the rename checks too.

An engineer renames the input field `cents` to `amountCents`. Does the producer
also change its records? That distinction determines which approach saves work.

The fixture uses the Scala input types for field labels only. Both variants
build the same three keys, inspect them with `describe` and decode a string map
with `read` into the original `Entry`. The output stays fixed at
`Posting("e1", "a1", -200L, "v1")`. The signed amount rule runs separately.

| Change | Shared handwritten keys | Labels from the Scala input type |
|---|---|---|
| Producer changes the name too | Rename the model field and change one key literal | Rename the model field |
| Only the Scala name changes | Rename the model field and leave keys alone | Rename the model field and pin the external name with `copy(amount = "cents")` |
| Inspect the required input offline | Call `describe` on the keys | Same call |

These counts come from comparing the fixture definitions. They exclude test
data, the one-time derivation helper and any migration of stored records.
Neither version duplicates names between the descriptor and validator.
No developer timing or production deployment was measured.

### What the checks caught

- Both new descriptors showed `eventId:String, accountId:String, amountCents:Long`.
  Both readers reported `invalid amountCents` for malformed text and rejected
  zero through the existing business rule.
- The old reader rejected the new record with `missing cents`. The new reader
  rejected the old record with `missing amountCents`. Pinning the old key
  preserved replay of the old record only. Neither reader supports both versions.
- Swapping the first two fields preserved the type sequence. The positional
  reader produced `Posting("a1", "e1", -200L, "v1")`. The harness deliberately
  reproduces this failure and checks that named keys give the expected posting.
  A check of the amount or successful decoding alone would have missed it.

**Working choice.** Keep named keys for this input. The positional helper saves
one literal when the producer changes with the model, but makes declaration
order part of event identity. The next comparison must preserve the complete
posting across a reorder and explain how to handle records carrying both names.

This test covers one flat map, fixed field types and pure calculations. The
offline description covers required input fields only. A real format may offer
other migration options. For example, the [Avro specification on aliases](https://avro.apache.org/docs/1.12.0/specification/#aliases)
makes alias handling optional. Verify the actual reader before promising replay.

## Typed field roles

2026-12-26. [Runnable follow-up](harnesses/Roles.scala), same tools and command.
Can the input model supply field names without tying event identity to position?

```scala
case class Current(eventId: EventId, accountId: AccountId, amountCents: Cents)
val current = Transition(keys[Current], "cents")
```

The author assigns each role and supplies the historical amount name. The
helper locates each role in the model and extracts its label. The resulting
keys feed the same offline description and pure reader as the handwritten
version. The reader still builds an ordinary `Entry`. This measures key
selection only. It does not derive a general decoder or construct `Current`.

| Input or change | Observed outcome |
|---|---|
| Move the amount first and the event ID last | Both model orders produced exactly the handwritten mapping. |
| Read e1 with either amount name | All three readers returned the same posting for e1, a1, -200 and v1. A second event for a1 retained e2. |
| Supply both names | All readers rejected equal, conflicting and malformed pairs. This conservative rule is a fixture choice. Producers writing both names would be blocked. |
| Supply neither name, malformed text or zero | Errors identified both missing alternatives, the malformed field or the business rule respectively. |
| Assign EventId twice | Compilation failed because AccountId was missing. The helper requires exactly three fields. |
| Assign each ID role once but backwards | Compilation succeeded. The posting used a1 as the event ID. Independent expected values caught the mistake. |

An earlier lookup using implicit equality evidence selected the first label
for all three roles in this fixture. Comparing the complete mapping exposed
the fault. The current helper matches the field types directly.

**Cost and decision.** The typed version removes three current key literals
but adds three role types and a compile-time lookup. Both versions require
the historical name and a policy for ambiguous input. Keep named keys as the
baseline while the types exist solely for this experiment. Revisit if the
same types also prevent a real transformation error. This experiment ran in
memory and covers a new reader replaying old records only. It leaves old
readers unchanged.

## From input to posting

2026-12-26. [Runnable comparison](harnesses/Transform.scala) with the same
command and versions. Does deriving keys prevent an ID swap during a
transformation, and how much work does the author save?

The domain input stays fixed for the two typed variants. Only the source of
the keys changes.

```scala
val named = Ledger(Transition(Rename.manualNew, "cents"), Rule.Signed, "v1")
val derived = Ledger(Transition(keys[Current], "cents"), Rule.Signed, "v1")
```

The two lines hide different costs. Here is the full path, counting
product-specific definitions even when an earlier experiment supplied them.
All three use the string map reader, the same historical name, explicit
amount rule, revision, explanation function and final `Posting`.

| Path | Additional author work | Swap ID arguments in the transformation |
|---|---|---|
| Named keys and plain values | Supply three key literals, validate the decoded entry and construct the posting | Compiles and reverses the IDs |
| Named keys and typed values | Keep the literals. Add three role types, a typed input and output, conversion at both boundaries and a typed transformation | Compiler rejects the swap |
| Derived keys and typed values | Remove the three literals. Keep all typed definitions and depend on the three-role lookup | Same compiler rejection |

The typed paths share the exact transformation. The compiler check deliberately
passes an account ID where an event ID belongs. Wrapping the wrong raw string
as an event ID still compiles and produces the wrong posting. The comparison
checks full values against independent expectations. Counts describe source
obligations, not time saved.

### What changes together

The offline explanation for the signed ledger is generated without storage.

```text
eventId:String, accountId:String, amountCents:Long. Exactly one of amountCents or cents required. Reject zero. Publish Posting v1 keyed by eventId.
```

- Changing the rule to a positive charge updates the explanation and rejects
  the same -200 input. Both policies accept the 500 input.
- Changing the external model's event field to `sourceId` updates the derived
  reader and displayed key. An old record now fails with `missing sourceId`.
  Supplying the new key restores the original posting.
- Changing the revision to v2 updates the explanation and output. The pure
  recovery check stops when the stored posting still carries v1.
- The three paths agree on replay, two distinct events for one account,
  malformed amounts, zero, conflicting amount names and a changed account.

The rule description is handwritten alongside its predicate. The explanation
describes intended publication only. The new paths do no I/O and have not
been connected to the database worker.

**Finding.** Distinct ID types prevent a concrete mistake independently of
key derivation. Derivation saves three names when the domain types already
exist. The fixture still decodes into a plain entry and converts twice.
Before adding a public API, try decoding directly into the typed model and
compare both boundary conversions and diagnostics with the named baseline.
