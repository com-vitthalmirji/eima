"""Read the raw runs and independently check each materialized report."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import csv
import subprocess
import time

if not __debug__:
    raise RuntimeError("Enable Python assertions")

linux = Path("linux")
records = []
wall = defaultdict(list)
cpu = defaultdict(list)
for mode in ("spark", "comet"):
    for n in (1, 2):
        prefix = linux / f"{mode}-{n}"
        lines = prefix.with_suffix(".txt").read_text().splitlines()
        for test in ("guard", "counted"):
            assert f"REJECT {mode}-parquet-{test}" in lines
        print(prefix, "peak MiB", round(int(prefix.with_suffix(".peak").read_text()) / 2**20))
        for line in lines:
            if line.startswith("RUN "):
                _, key, i, elapsed, used = line.split()
                records.append((key, n, i, elapsed, used))
                if int(i) >= 2:
                    wall[key].append(int(elapsed) / 1e6)
                    cpu[key].append(int(used) / 1e6)

for fmt in ("parquet", "csv"):
    for stage in ("core", "joined", "udf", "guard", "counted"):
        suffix = f"{fmt}-{stage}"
        a, b = "spark-" + suffix, "comet-" + suffix
        for key in (a, b):
            assert len(wall[key]) == 10
            oracle = "core" if stage == "core" else "joined"
            assert (linux / (key + ".result")).read_bytes() == Path(oracle + ".expected").read_bytes()
        print(suffix, "wall ms / cpu ms", *(round(median(v), 2) for v in
              [wall[a], wall[b], cpu[a], cpu[b]]), "speedup", round(median(wall[a])/median(wall[b]), 2))
        plan = (linux / (b + ".plan")).read_text()
        if fmt == "parquet" and stage in ("joined", "counted"):
            assert all(x in plan for x in ("CometNativeScan", "CometBroadcastHashJoin",
                                           "CometHashAggregate", "CometNativeShuffle"))
        if fmt == "parquet" and stage == "guard":
            assert "CometColumnarToRow" in plan and "CometHashAggregate" not in plan
        if fmt == "csv":
            assert "FileScan csv" in plan
        print("  Comet:", [op for op in ("NativeScan", "Filter", "BroadcastHashJoin",
              "HashAggregate", "NativeShuffle", "ColumnarToRow") if "Comet" + op in plan])

for fmt in ("parquet", "csv"):
    for engine, stage in [("scala", "core"), ("rust", "core"), ("blood", "core"), ("rust", "joined")]:
        key = f"{engine}-{fmt}-{stage}"
        values = [int(line.split()[3]) / 1e6 for line in Path(key + ".txt").read_text().splitlines()
                  if line.startswith("RUN ")]
        assert len(values) == 7
        records.extend((key, 1, i, round(t * 1e6), "") for i, t in enumerate(values))
        expected = Path(stage + ".expected").read_bytes()
        assert Path(key + ".result").read_bytes() == expected
        print(key, "Scala caller ms", round(median(values[2:]), 2))
        if engine == "scala":
            continue
        command = ["./rust", fmt, stage] if engine == "rust" else ["./bstage", fmt]
        samples = []
        with open(key + ".plan", "wb") as log:
            for i in range(7):
                start = time.perf_counter_ns()
                result = subprocess.check_output(command, stderr=log)
                samples.append((time.perf_counter_ns() - start) / 1e6)
                assert result == expected
        records.extend(("direct-" + key, 1, i, round(t * 1e6), "") for i, t in enumerate(samples))
        print("  direct process ms", round(median(samples[2:]), 2))

with open("samples.csv", "w", newline="") as output:
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["case", "pass", "iteration", "wall_ns", "process_cpu_ns"])
    writer.writerows(records)
