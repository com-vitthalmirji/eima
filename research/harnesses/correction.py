"""One local Delta correction. Sequential writer, separate reader handles."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
from deltalake import DeltaTable, write_deltalake

DAY = "2026-06-04"
OTHER = "2026-06-05"
# Independent expectations include the source version even when the value agrees.
OLD = {"A": (0, 2), "B": (0, 1), "unique": (0, 3)}
NEW = {"A": (1, 1), "B": (1, 2), "unique": (1, 3)}


def read(path, version=None):
    rows = DeltaTable(path, version=version).to_pyarrow_table().to_pylist()
    result = {r["label"]: (r["source_version"], r["count"]) for r in rows}
    assert len(result) == len(rows)
    return result


def publish(path, values):
    rows = [dict(label=k, source_version=v, count=n) for k, (v, n) in values.items()]
    write_deltalake(path, pa.Table.from_pylist(rows), mode="overwrite")


def calculate(rows, version):
    pairs = {(r["product"], r["event"]) for r in rows if r["exit"] == "bounce"}
    counts = {p: (version, sum(k == p for k, _ in pairs)) for p, _ in pairs}
    return counts, {"unique": (version, len({event for _, event in pairs}))}


def source_day(path, version):
    return DeltaTable(path, version=version).to_pyarrow_table(
        partitions=[("day", "=", DAY)]
    ).to_pylist()


def action(observed, prior, expected):
    if observed == expected:
        return "verified"
    return "repair" if observed == prior else "stop"


def recover(path, prior, expected):
    # A single writer and fixed approved source version are assumed for this probe.
    decision = action(read(path), prior, expected)
    if decision != "repair":
        return decision
    publish(path, expected)
    assert read(path) == expected
    return "repaired"


def experiment(root):
    source, products, unique, both = [root / n for n in ("events", "products", "unique", "both")]
    data = pa.table(dict(day=[DAY, DAY, DAY, DAY, OTHER], event=[1, 2, 3, 4, 5],
                         product=["A", "A", "B", "A", "A"],
                         exit=["bounce", "bounce", "bounce", "disable", "bounce"]))
    write_deltalake(source, data, partition_by=["day"],
                    configuration={"delta.enableChangeDataFeed": "true"})
    old_groups, old_total = calculate(source_day(source, 0), 0)
    assert old_groups | old_total == OLD
    for path, values in ((products, old_groups), (unique, old_total), (both, old_groups | old_total)):
        publish(path, values)

    DeltaTable(source).update(predicate=f"day = '{DAY}' AND event = 1", new_values={"product": "B"})
    table = DeltaTable(source)
    assert table.version() == 1
    changes = pa.table(table.load_cdf(starting_version=1, ending_version=1)).to_pylist()
    assert len(changes) == 2
    assert {(r["_change_type"], r["_commit_version"], r["day"], r["event"], r["product"])
            for r in changes} == {("update_preimage", 1, DAY, 1, "A"),
                                   ("update_postimage", 1, DAY, 1, "B")}
    affected_days = {r["day"] for r in changes}
    assert affected_days == {DAY}
    rows = source_day(source, 1)
    groups, total = calculate(rows, 1)
    assert len(rows) == 4 and groups | total == NEW
    print("Source v1: two change images, four rows read for corrected day, five rows overall")

    # Stop between two successful writes. A new reader sees mixed versions.
    publish(unique, total)
    mixed = read(products) | read(unique)
    assert mixed == old_groups | total and mixed != NEW
    assert mixed["unique"] == NEW["unique"]
    print("Interrupted split publication:", mixed)
    # Reopen both inputs separately as an alternative to retaining the shared result.
    separate_groups = source_day(source, 1)
    separate_total = source_day(source, 1)
    assert calculate(separate_groups, 1)[0] | calculate(separate_total, 1)[1] == NEW
    print("Source rows returned separately vs together:", len(separate_groups) + len(separate_total), len(rows))
    assert recover(unique, old_total, total) == "verified"
    assert recover(products, old_groups, groups) == "repaired"
    assert read(products) | read(unique) == NEW
    assert [DeltaTable(p).version() for p in (products, unique)] == [1, 1]

    # Stop before the one commit, then lose the acknowledgement after it.
    pinned = DeltaTable(both).version()
    assert read(both) == OLD
    first = read(both)["A"]
    publish(both, groups | total)
    assert first[0] == 0 and read(both)["unique"][0] == 1
    assert read(both, pinned) == OLD
    assert recover(both, OLD, NEW) == "verified"
    assert read(both) == NEW and DeltaTable(both).version() == 1
    print("Combined publication: pinned reader kept v0, fresh reader saw v1, no retry write")

    # Same version and matching total are insufficient if the groups are wrong.
    publish(both, {**NEW, "A": (1, 2), "B": (1, 1)})
    assert recover(both, OLD, NEW) == "stop" and DeltaTable(both).version() == 2
    print("Mislabeled groups: stopped without overwrite")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        experiment(Path(directory))
