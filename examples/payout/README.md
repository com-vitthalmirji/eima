# Which entries changed behind a matching payout?

A local, read-only review for one EUR payout. Try the included synthetic
files with [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25).
The program uses the local [eima library](../../blood/eima) and the Blood standard library. Run it from a checkout with the workspace file.

From the repository root:

```sh
cd examples/payout/blood
blood run payout.main -- review-v1 po_17 EUR ../sample/items.csv ../sample/approved.csv ../sample/deposit.csv
```

The example intentionally exits with code 2. The deposit matches and two
transactions changed. Amounts below are signed cents. The numbers after
the file names are line numbers, counting the header as line 1.

```text
HOLD po_17 EUR cents | deposit=1000 items=1000 approved=1000 rows=2
CHANGED txn_A approved:2=1200 items:3=1300
CHANGED txn_B approved:3=-200 items:2=-300
```

To see a match, run this from the same directory. The rows are reordered.

```sh
blood run payout.main -- review-v1 po_17 EUR ../sample/matched.csv ../sample/approved.csv ../sample/deposit.csv
```

## Bring a small example

Supply three independent, stable UTF-8 files for the same account and
payout. Follow the exact header order in the samples. This is a narrow
unquoted CSV projection. Extract the fields first. A full provider export,
quotes, embedded commas, blank rows and currency conversion are unsupported.

1. [Items](sample/items.csv) lists every transaction in the payout.
2. [Approved](sample/approved.csv) lists the independently expected entries.
3. [Deposit](sample/deposit.csv) contains one expected bank amount.

Replace the payout ID and paths in the command. IDs allow 1 to 128 ASCII
letters, digits, underscores or hyphens. Each list must be nonempty and
transaction IDs unique within it. Use EUR with an optional minus sign,
one to seven whole digits and exactly two fractional digits. Zero is valid.
The program reads all files into memory. Treat the inputs as trusted local
snapshots. It cannot verify their provenance or approval authority.

| Exit | Meaning | Next action |
| --- | --- | --- |
| 0 | MATCH | All transaction IDs, amounts and the deposit agree. |
| 2 | HOLD | Check CHANGED, EXTRA, MISSING or GAP against the source records. |
| 3 | INVALID | Correct the request, duplicate ID or malformed evidence. |
| 4 | ERROR | Check file access and UTF-8. Treat any incomplete output as unusable. |

No verdict moves money, replaces an approved report or acknowledges a delivery.
This is an experimental data product. Keep real financial records out of Git.

## Inspect the same review from Scala

[DailyPayout.scala](DailyPayout.scala) names the payout, currency and three
inputs. [Payout.scala](Payout.scala) explains the request offline and passes
the same arguments to either worker. Each worker reads the files directly.
The request selects a known operation. It cannot compile an arbitrary
Scala function to native code.

From the repository root with Scala CLI, JDK 21, Blood and Rust on Unix:

```sh
cd examples/payout
scala-cli run Payout.scala DailyPayout.scala --scala 3.10.1 --server=false
work=$(mktemp -d)
(cd blood && blood build payout.main --release -o "$work/payout")
rustc --edition 2024 -O reference.rs -o "$work/reference"
scala-cli run Payout.scala DailyPayout.scala --scala 3.10.1 --server=false -- "$work/payout"
scala-cli run Payout.scala DailyPayout.scala --scala 3.10.1 --server=false -- "$work/reference"
```

The last two commands return HOLD on the sample. Use only a trusted worker.
The Scala caller checks the status and report prefix. It does not recompute
the answer. The [Rust reference](reference.rs) uses a sorted map while
Blood sorts and walks both lists.

Run `sh test.sh` from this directory with Python 3 to check the two workers,
the Scala caller, bad inputs and independent expected reports. The test
uses a temporary copy and leaves the sample files intact.
