"""One publisher for every engine. Controlled process exits on a local disk."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Enable Python assertions")


def publish(folder, source, stop):
    candidate = folder / "candidate"
    final = folder / "visible"
    data = source.read_bytes()
    if not final.exists():
        candidate.write_bytes(data)
        if stop == "before":
            os._exit(10)
        os.link(candidate, final)
        if stop == "after":
            os._exit(11)
        return 0
    return 0 if final.read_bytes() == data else 12


if len(sys.argv) > 1:
    sys.exit(publish(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]))

sources = sorted(Path("linux").glob("*.result")) + sorted(Path(".").glob("*.result"))
assert len(sources) == 28
for source in sources:
    name = "core" if source.stem.endswith("-core") else "joined"
    expected = Path(name + ".expected").read_bytes()
    assert source.read_bytes() == expected
    for phase in ("before", "after"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            visible = root / "visible"
            cmd = [sys.executable, __file__, tmp, str(source)]
            assert subprocess.run([*cmd, phase]).returncode == (10 if phase == "before" else 11)
            if phase == "before":
                assert not visible.exists()
            else:
                assert visible.read_bytes() == expected
                prior = visible.stat()
            subprocess.run([*cmd, "retry"], check=True)
            assert visible.read_bytes() == expected
            if phase == "after":
                assert (prior.st_ino, prior.st_mtime_ns) == (visible.stat().st_ino, visible.stat().st_mtime_ns)
            other = "joined.expected" if name == "core" else "core.expected"
            assert publish(root, Path(other), "conflict") == 12
            assert visible.read_bytes() == expected
print("Verified 28 outputs, 56 publication restarts and 56 refused replacements")
