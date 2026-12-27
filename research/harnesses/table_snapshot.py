"""Publish the same three report rows as Parquet files and as one Iceberg table."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
from pyiceberg.catalog.sql import SqlCatalog


def report(version, a, b):
    return pa.table({"label": ["A", "B", "unique"], "count": [a, b, 3],
                     "source_version": [version] * 3})


def records(table):
    rows = table.to_pylist()
    assert len(rows) == len({row["label"] for row in rows})
    return {r["label"]: (r["source_version"], r["count"]) for r in rows}


def experiment(root):
    before, after = report(0, 2, 1), report(1, 1, 2)
    old, new = records(before), records(after)
    products, total = root / "products.parquet", root / "total.parquet"
    pq.write_table(before.slice(0, 2), products)
    pq.write_table(before.slice(2), total)
    pq.write_table(after.slice(2), total)
    mixed = pa.concat_tables([pq.read_table(products), pq.read_table(total)])
    assert mixed.schema == after.schema
    assert records(mixed) == {"A": (0, 2), "B": (0, 1), "unique": (1, 3)}
    pq.write_table(after.slice(0, 2), products)
    assert records(pa.concat_tables([pq.read_table(products), pq.read_table(total)])) == new
    print("Parquet: compatible Arrow schemas, mixed versions until the second file changed")

    catalog = SqlCatalog("local", uri=f"sqlite:///{root}/catalog.db",
                         warehouse=(root / "store").as_uri())
    catalog.create_namespace("reports")
    name = "reports.bounces"
    table = catalog.create_table(name, schema=before.schema)
    table.append(before)
    reader = catalog.load_table(name)
    pinned = reader.current_snapshot().snapshot_id
    assert records(reader.scan().to_arrow()) == old
    table.overwrite(after)
    fresh = catalog.load_table(name)
    assert fresh.current_snapshot().snapshot_id != pinned
    assert records(fresh.scan().to_arrow()) == new
    assert records(fresh.scan(snapshot_id=pinned).to_arrow()) == old
    assert records(reader.scan().to_arrow()) == old
    reader.refresh()
    assert records(reader.scan().to_arrow()) == new
    print("Iceberg: retained reader old, refreshed reader new, pinned scan old")
    snapshots = fresh.snapshots()
    sizes = [len(fresh.scan(snapshot_id=s.snapshot_id).to_arrow()) for s in snapshots]
    assert sizes == [3, 0, 3]
    assert snapshots[1].parent_snapshot_id == pinned
    assert snapshots[2].parent_snapshot_id == snapshots[1].snapshot_id
    assert fresh.current_snapshot().snapshot_id == snapshots[2].snapshot_id
    print("Rows by snapshot:", sizes)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        experiment(Path(directory))
