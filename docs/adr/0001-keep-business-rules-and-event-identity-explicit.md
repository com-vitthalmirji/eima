# 0001. Keep business rules and event identity explicit

## Status

Proposed

## Context

The [Scala experiment](../../research/declaration.md#observations) used the same entry
type for two purposes. A charge policy rejected −200 cents. A signed ledger
policy accepted it. The compiler saw a valid `Long` in both cases.

The same account received events e1, e2 and a repeat of e1. Using the
account ID as the key discarded e2. Using the event ID preserved both
events under the fixture's assumption that each event ID is unique.
The [PostgreSQL follow-up](../../research/delivery.md#observations) also
showed why key equality alone is insufficient. A changed amount under e1
required a different response from an identical repeat.

Inferring policy from field names saves typing but cannot distinguish these
uses. Handwriting every field description keeps choices visible but repeats
structural facts when several consumers need them.

The [field rename experiment](../../research/declaration.md#field-rename)
saved one repeated name with derivation. Binding by position also allowed two
string fields to exchange roles and changed the event key without an error.

The [typed role comparison](../../research/declaration.md#typed-field-roles)
preserved identity across a reorder and rejected a missing role at compile
time. Assigning both roles backwards still compiled. Reading historical
records required an explicit mapping in both versions.

The [transformation comparison](../../research/declaration.md#from-input-to-posting)
isolated the benefit of distinct ID types. They rejected swapped arguments
with either key mapping. Assigning the wrong raw string to a role still
compiled, so the input boundary needs independent examples.

The [library comparison](../../research/review.md#4-transformation) mapped
reordered identifiers by name and required one explicit rename. The
[decoder](../../research/review.md#2-renames) accepted contradictory amount
fields. A successful mapping leaves the conflict policy unresolved.

## Decision

Require the author to supply business rules and, when a workflow needs
deduplication, the identity that defines a repeat. Express these choices as
pure functions over decoded values and explicit context. Leave external
reads, durable recording and publication to the execution boundary.

Reuse an existing contract or library mapping where it preserves the required
meaning. Compare it with named fields before adding custom derivation. Keep
the public declaration syntax open.

## Consequences

Authors must supply more information than a record type alone. They can
test policy changes without storage access. They can still select the wrong
key, so tests must include distinct events for one account and a redelivery.

Consider custom derivation only if it reduces edits while preserving
field roles, useful diagnostics and the intended
compatibility with stored records. Check the complete posting after reordering
fields of the same type.

The [fixture](../../research/declaration.md#reproduction) tests the policy
without storage. The delivery experiment covers one immutable table and
a simulated source. A real broker, concurrent writers and other destinations
require separate evidence. This proposal selects no storage protocol.
