# Compare unique keys in Blood

From this checkout, depend on the local eima package as the
[payout example](../../examples/payout/blood/package.blood) does.
Run `blood test eima` with Blood 0.0.25.

Pass `eima.Keys { expected: ..., observed: ... }` to `eima.align`.
For expected keys [b, a] and observed keys [a, c], the result in key order is
`Both { expected: 1, observed: 0 }`, `Missing(0)`, `Extra(1)`.
Use these zero-based positions to look up original records. Neither list changes.

Keys match exactly. Empty lists are valid. A repeated key fails with
`Duplicate { side, key }` before any result is returned. The caller decides
what a move means and which record values to check. No file access is needed.

This experimental package sorts two index lists and merges them in memory.
For n and m keys it uses O(n log n + m log m) key comparisons and O(n + m)
additional indices and results. Account separately for the strings supplied
by the caller.
