"""Isolate native process CPU and resident memory on macOS, outside the wall-time sample."""
import re
import subprocess
from pathlib import Path
from statistics import median

for fmt in ("csv", "parquet"):
    for engine, stage in [("rust", "core"), ("rust", "joined"), ("blood", "core")]:
        cmd = ["./rust", fmt, stage] if engine == "rust" else ["./bstage", fmt]
        samples = []
        for _ in range(5):
            p = subprocess.run(["/usr/bin/time", "-l", *cmd], capture_output=True, check=True)
            if p.stdout != Path(stage + ".expected").read_bytes():
                raise ValueError("unexpected report")
            log = p.stderr.decode()
            cpu = re.search(r"([0-9.]+) user\s+([0-9.]+) sys", log)
            rss = re.search(r"(\d+)\s+maximum resident set size", log)
            samples.append((sum(map(float, cpu.groups())), int(rss[1]) / 2**20))
        print(engine, fmt, stage, "CPU seconds and RSS MiB", *[round(median(v), 3) for v in zip(*samples)])
