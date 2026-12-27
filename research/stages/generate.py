"""Generate exact signed cents and an independent Python integer oracle."""
from pathlib import Path
import pyarrow as pa
import pyarrow.csv as csv
import pyarrow.parquet as pq

rows = 1 << 20
fees = [1, 3, 5, 7]
totals = [[0, 0, 0] for _ in fees]
schema = pa.schema([(name, pa.int64()) for name in ("event", "payout", "cents", "eligible")])
with pq.ParquetWriter("events.parquet", schema, compression="snappy",
                      use_dictionary=False) as out, csv.CSVWriter(
        "events.csv", schema, write_options=csv.WriteOptions(include_header=False)) as text:
    for start in range(0, rows, 65536):
        columns = [[], [], [], []]
        for i in range(start, start + 65536):
            group = i % 4
            amount = (i * 37 % 10000 + 100) * (-1 if i % 11 == 0 else 1)
            eligible = int(i % 5 != 0)
            for column, value in zip(columns, (i, group, amount, eligible)):
                column.append(value)
            if eligible:
                totals[group][0] += 1
                totals[group][1] += amount
                totals[group][2] += amount - fees[group]
        table = pa.Table.from_arrays(columns, schema=schema)
        out.write_table(table)
        text.write_table(table)
pq.write_table(pa.table({"id": range(4), "fee": fees}), "fees.parquet")
for plan, index in [("core", 1), ("joined", 2)]:
    Path(plan + ".expected").write_text("".join(
        f"{g},{r[0]},{r[index]}\n" for g, r in enumerate(totals)))
bad = pa.table({"event": [0, 1], "payout": [0, 0],
                "cents": [1200, 10101], "eligible": [1, 1]})
pq.write_table(bad, "bad.parquet")
