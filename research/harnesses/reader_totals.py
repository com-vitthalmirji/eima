"""Independent SQL control for Readers.scala, using the field addition fixture."""
import json

import duckdb

from field_addition import events

SOURCE = """
FROM events CROSS JOIN UNNEST(results) AS r(product)
WHERE exit_type = 'bounce'
"""
PRODUCT = "product.product_result_type"
BY_PRODUCT = f"SELECT {PRODUCT}, count(DISTINCT event_id) {SOURCE} GROUP BY 1"
UNIQUE = f"SELECT count(DISTINCT event_id) {SOURCE}"
BOTH = f"""
SELECT GROUPING({PRODUCT}), {PRODUCT}, count(DISTINCT event_id)
{SOURCE}
GROUP BY GROUPING SETS (({PRODUCT}), ())
"""


def scanned(db, sql):
    plan = json.loads(db.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql).fetchone()[1])

    def visits(node):
        here = node.get("operator_rows_scanned", 0) if node.get("extra_info", {}).get("Table") == "events" else 0
        return here + sum(visits(child) for child in node["children"])

    return visits(plan)


def verify(db, expected, total, size):
    assert dict(db.execute(BY_PRODUCT).fetchall()) == expected
    assert db.execute(UNIQUE).fetchone() == (total,)
    assert db.execute("SELECT count(*) FROM events").fetchone() == (size,)
    groups = {(0, label, count) for label, count in expected.items()}
    assert set(db.execute(BOTH).fetchall()) == groups | {(1, None, total)}
    reads = [scanned(db, sql) for sql in (BY_PRODUCT, UNIQUE, BOTH)]
    assert reads[0] == reads[1] == reads[2] >= size, reads
    print(expected, total, "rows scanned separately vs together", sum(reads[:2]), reads[2])


with duckdb.connect() as db:
    events(db)
    verify(db, {"a": 1, "b": 1}, 1, 3)
    db.execute("UPDATE events SET results = results[1:1] WHERE event_id = 1")
    db.execute("""INSERT INTO events SELECT * REPLACE (4 AS event_id,
                  [{'product_result_type': 'b'}] AS results) FROM events WHERE event_id = 1""")
    verify(db, {"a": 1, "b": 1}, 2, 4)
    db.execute("UPDATE events SET results = []")
    verify(db, {}, 0, 4)
    # Separate physical history from the four live events.
    db.execute("CREATE OR REPLACE TABLE events AS SELECT * FROM events")
    verify(db, {}, 0, 4)
