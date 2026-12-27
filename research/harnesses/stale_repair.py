"""Force a second commit between the first writer's decision and overwrite."""
from pathlib import Path
from tempfile import TemporaryDirectory

import deltalake
import pyarrow as pa
from deltalake import DeltaTable, write_deltalake
from deltalake.exceptions import CommitFailedError
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.exceptions import CommitFailedException

from correction import action, OLD, NEW
from table_snapshot import report, records

BASE = report(0, 2, 1)
REPAIR = report(1, 1, 2)
LATEST = report(2, 2, 1)
APPEND = pa.table({"label": ["C"], "count": [1], "source_version": [2]})
WINNER = {"A": (2, 2), "B": (2, 1), "unique": (2, 3)}


def read(handle):
    if isinstance(handle, DeltaTable):
        return records(handle.to_pyarrow_dataset().to_table())
    return records(handle.scan().to_arrow())


def overwrite(handle, rows):
    if isinstance(handle, DeltaTable):
        write_deltalake(handle, rows, mode="overwrite")
    else:
        handle.overwrite(rows)


def replay(engine, case, open_table):
    paused = open_table()
    assert action(read(paused), OLD, NEW) == "repair"
    other = open_table()
    if case == "alone":
        winner = OLD
    elif case == "append":
        if engine == "delta":
            write_deltalake(other, APPEND, mode="append")
        else:
            other.append(APPEND)
        winner = {**OLD, "C": (2, 1)}
    elif case == "same":
        overwrite(other, REPAIR)
        winner = NEW
    else:
        overwrite(other, LATEST)
        winner = WINNER
    assert read(open_table()) == winner

    # Negative control: carry the earlier decision into a new transaction.
    try:
        overwrite(open_table() if case == "reopen" else paused, REPAIR)
        conflict = False
    except (CommitFailedError, CommitFailedException):
        conflict = True

    observed = read(open_table())
    decision = action(observed, OLD, NEW)
    if case == "alone":
        assert not conflict and observed == NEW and decision == "verified"
        outcome = "uncontested repair verified"
    elif case == "reopen":
        assert not conflict and observed == NEW and observed != winner
        outcome = "newer result lost despite exact readback of old target"
    elif case == "append" and engine == "delta":
        assert not conflict and observed == {**NEW, "C": (2, 1)}
        assert decision == "stop"
        outcome = "mixed versions committed, stop after readback"
    else:
        assert conflict and observed == winner
        assert decision == ("verified" if case == "same" else "stop")
        outcome = f"conflict, {decision}, no retry write"
    print(engine, case, outcome)


def experiment(root):
    print("deltalake", deltalake.__version__)
    catalog = SqlCatalog("local", uri=f"sqlite:///{root}/catalog.db",
                         warehouse=(root / "store").as_uri())
    catalog.create_namespace("reports")
    for case in ("alone", "reopen", "retained", "same", "append"):
        path = root / case
        write_deltalake(path, BASE)
        replay("delta", case, lambda: DeltaTable(path))
        name = f"reports.{case}"
        table = catalog.create_table(name, schema=BASE.schema)
        table.append(BASE)
        replay("iceberg", case, lambda: catalog.load_table(name))


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        experiment(Path(directory))
