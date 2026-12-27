"""One private working directory per account, day and payout. Synthetic data only."""
import os
from pathlib import Path
import select
import signal
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

if not __debug__:
    raise RuntimeError("Run with Python assertions enabled")

worker = sys.argv[1]
items = "po,A,EUR,12.00,sale\npo,B,EUR,-2.00,refund\n"
approved = "po,B,EUR,-2.00,ledger\npo,A,EUR,12.00,ledger\n"
corrected = "po,A,EUR,13.00,sale\npo,B,EUR,-3.00,refund\n"
expected = b"po,EUR,A,1200\npo,EUR,B,-200\npo,EUR,net,1000\n"
report = Path("report.csv")


def setup(name):
    Path(name).mkdir()
    os.chdir(name)
    Path("items.csv").write_text(items)
    Path("approved.csv").write_text(approved)
    Path("deposit.txt").write_text("10.00")


def run(stop=None, status=0, message="", race=False, times=None):
    stages = []
    start = perf_counter_ns()
    with subprocess.Popen([worker], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as proc:
        try:
            while True:
                assert select.select([proc.stdout], [], [], 5)[0], "worker timeout"
                line = proc.stdout.readline()
                if not line:
                    break
                stage = line.decode().strip()
                if times is not None:
                    times.append(perf_counter_ns() - start)
                stages.append(stage)
                if stage == stop:
                    proc.kill()
                    break
                if stage == "staged" and race:
                    report.write_bytes(b"other publisher")
                proc.stdin.write(b"y")
            code = proc.wait(timeout=5)
            elapsed = perf_counter_ns() - start
            error = proc.stderr.read().decode()
            assert code == (-signal.SIGKILL if stop else status), (code, error, stages)
            assert message in error, error
        finally:
            if proc.poll() is None:
                proc.kill()
    return stages, elapsed


def consume():
    # A separate reader with a fixed expectation, independent of the worker.
    start = perf_counter_ns()
    seen = report.read_bytes()
    assert seen == expected, seen
    return perf_counter_ns() - start


full = ["staged", "published"]
for stop in full:
    setup(stop)
    stages, _ = run(stop)
    assert stages == full[:full.index(stop) + 1]
    if stop == "staged":
        assert not report.exists()
    else:
        consume()
        before = report.stat()
    retry, _ = run()
    assert retry == (full if stop == "staged" else [])
    consume()
    if stop == "published":
        assert (report.stat().st_ino, report.stat().st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    print(stop, "one restart, one publication, consumer verified, acknowledged")
    os.chdir("..")

setup("refusals")
for data, reason in [(corrected, "A 100, B -100"), (items + items, "invalid"),
                     (items.replace("-2.00", "-2.01"), "deposit gap"),
                     (items.splitlines()[0], "incomplete"), (items + 'po,B,EUR,"', "")]:
    Path("items.csv").write_text(data)
    assert run(status=2, message=reason)[0] == []
    assert not report.exists()
Path("items.csv").write_text(items)
Path("approved.csv").unlink()
assert run(status=3)[0] == [] and not report.exists()
Path("approved.csv").write_text(approved)
assert run(race=True, status=3)[0] == ["staged"]
assert report.read_bytes() == b"other publisher"
assert run(status=2, message="conflicts")[0] == []
assert report.read_bytes() == b"other publisher"
os.chdir("..")

setup("reader")
assert run()[0] == full
report.rename("hidden")
try:
    consume()
except FileNotFoundError:
    print("reader unavailable, acknowledgement withheld")
else:
    raise AssertionError("reader should have failed")
Path("hidden").rename(report)
assert run()[0] == []
consume()
os.chdir("..")

samples = []
for i in range(21):
    setup(str(i))
    marks = []
    first, publish = run(times=marks)
    assert first == full
    read = consume()
    repeated, verify = run()
    assert repeated == []
    consume()
    samples.append((publish, marks[0], marks[1] - marks[0], publish - marks[1], verify, read))
    os.chdir("..")
Path("0/items.csv").write_text(corrected)
Path("0/approved.csv").write_text(corrected)
os.chdir("0")
assert run(status=2, message="conflicts")[0] == []
consume()
print("refusals and conflicting writer preserved the destination")
print("median microseconds over 21 runs including worker launch")
for name, series in zip(("first publication", "start to staged", "staged to published",
                         "published to exit", "repeat verification", "reader only"), zip(*samples)):
    print(name, median(series) / 1000)
