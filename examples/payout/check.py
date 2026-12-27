"""Cross-check CLI decisions against independent literals in a temporary directory."""
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise RuntimeError("Enable assertions")

scala = ["java", "-cp", sys.argv[1], "DailyPayout"]
sample = Path("sample")
items = sample / "items.csv"
approved = sample / "approved.csv"
deposit = sample / "deposit.csv"
args = ["review-v1", "po_17", "EUR", items, approved, deposit]
title = "po_17 EUR cents | deposit=1000 items=1000 approved=1000 rows=2\n"
hold = ("HOLD " + title +
        "CHANGED txn_A approved:2=1200 items:3=1300\n"
        "CHANGED txn_B approved:3=-200 items:2=-300\n")
match = "MATCH " + title
workers = ["./payout", "./reference"]


def run(cmd, code, output):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    assert (p.returncode, p.stdout) == (code, output), (cmd, p)
    if code in (3, 4):
        assert p.stderr.strip(), cmd


def both(code, output="", request=args):
    for worker in workers:
        run([worker, *request], code, output)


# Explain without opening any input files.
items.rename("saved")
plan = subprocess.check_output(scala, text=True)
assert "review-v1 po_17 EUR" in plan and str(items.resolve()) in plan
both(4)
Path("saved").rename(items)
for worker in workers:
    run([*scala, worker], 2, hold)
both(2, hold)
original = (sample / "matched.csv").read_text()
items.write_text(original)
both(0, match)
for worker in workers:
    run([*scala, worker], 0, match)
    run([*scala, worker], 0, match)
items.write_bytes(original.replace("\n", "\r\n").encode())
both(0, match)
both(3, request=["unknown", *args[1:]])
both(3, request=[*args[:2], "USD", *args[3:]])
Path("alias").hardlink_to(approved)
both(3, request=[*args[:3], "alias", approved, deposit])
items.write_text(original.replace("txn_B", "txn_C"))
both(2, "HOLD " + title + "MISSING txn_B approved:3=-200\nEXTRA txn_C items:2=-200\n")
items.write_text(original)
deposit.write_text("payout_id,currency,net\npo_17,EUR,10.01\n")
both(2, "HOLD " + title.replace("deposit=1000", "deposit=1001") + "GAP deposit=1001 items=1000\n")
deposit.write_text("payout_id,currency,net\npo_17,EUR,10.00\n")
for bad in ("", original.splitlines()[0], original.replace("txn_A", "txn_B"),
            original.replace("EUR", "USD"), original.replace("po_17", "po_18"),
            original.replace("txn_A", ""), original + "late,bad,row\n",
            *(original.replace("12.00", v) for v in ("12", "12.0", "12.000", "NaN", "1e2", "10000000.00"))):
    items.write_text(bad)
    both(3)
items.write_bytes(b"\xff")
both(4)
items.write_text(original)
approved.write_text(original + "po_17,txn_A,EUR,12.00\n")
both(3)

# Avoid a fixture-only implementation that always expects two IDs.
header = original.splitlines()[0] + "\n"
rows = [f"po_17,t{i},EUR,0.01\n" for i in range(1000)]
items.write_text(header + "".join(rows))
approved.write_text(header + "".join(reversed(rows)))
both(0, match.replace("rows=2", "rows=1000"))

fake = Path("wrong-status")
fake.write_text("#!/bin/sh\necho 'HOLD po_17 EUR cents | inconsistent'\nexit 0\n")
fake.chmod(0o700)
p = subprocess.run([*scala, fake], capture_output=True, text=True, timeout=15)
assert p.returncode != 0 and not p.stdout and "inconsistent review" in p.stderr, p
print("Payout checks passed for Blood, Rust and Scala")
