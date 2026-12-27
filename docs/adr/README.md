# Architecture decision records

Each record explains one choice that future changes must respect or revisit.
Use an ADR for decisions that affect public contracts, module boundaries,
data integrity, recovery or the cost of changing an integration.

## Index

- [0001. Keep business rules and event identity explicit](0001-keep-business-rules-and-event-identity-explicit.md)
- [0002. Start with one Scala report and a checked publication](0002-start-with-one-scala-report.md)
- [0003. Separate public APIs from execution](0003-separate-public-apis-from-execution.md)

## Using research

- If existing evidence answers the question, cite it directly. Open a
  [research note](../../research/README.md) only when an uncertainty could
  change the choice and needs investigation.
- Link the finding in the ADR's Context and link back from the research note
  in the same change. Summarise the implication here and keep the experiment,
  results and limitations together in the note.
- If new evidence challenges a decision, preserve the original observation
  and date the new finding. Revise a proposal in place. If an accepted choice
  needs to change, propose a replacement. The existing decision stays in
  effect until superseded or deprecated.

## Recording a decision

1. Copy [TEMPLATE.md](TEMPLATE.md) to `NNNN-short-title.md` using the next
   four-digit number. Start at `Proposed` and add a link above.
2. Compare the alternatives against the same requirement. Identify what
   remains uncertain and how to verify the choice.
3. Mark the record `Accepted` once the project owner approves the decision.
   Keep decision status only in the ADR. Acceptance does not establish
   that the implementation exists or that its guarantees have been tested.
4. Preserve the reasoning of accepted records. To replace a decision, write
   a new ADR linking back to it. Once the replacement is accepted, change
   only the old record's status to `Superseded by ADR-XXXX` with a link to
   the replacement. Use `Deprecated` for a retired decision without a successor.
