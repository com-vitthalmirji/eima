# Did the supplier move the shipping address?

[DailyOrders.scala](DailyOrders.scala) declares the column names once.
`Columns.of[Order](Reader.Position)` takes them in declaration order.
The author chooses how the downstream reader binds fields. Use
`Reader.Name` only if it actually looks up each field by header.

Try the synthetic files from the repository root with Blood 0.0.25.

```sh
blood run orders.main -- position order_id,bill_to,ship_to examples/orders/sample/swapped.csv
```

This exits with code 2 and shows where the columns went.

```text
HOLD reader=position rows=1 columns=3
MOVED bill_to expected=2 observed=3
MOVED ship_to expected=3 observed=2
```

Change `position` to `name` to see the same moves with a compatible result.
Both modes hold extra or missing columns. A rename appears as both.
To pass the contract directly from Scala, run the following from the root.

```sh
sh examples/orders/test.sh
```

The test builds the worker, checks the arguments derived by Scala 3.10.1
using Scala CLI and runs both files through the Scala entry point.
It also runs the pure Blood checks on the VM and native engine.
[Columns.scala](Columns.scala) starts one process per file. The worker
reads the whole file into memory and calls [review](blood/main.blood).
Only the worker reads the data. Neither program changes it.

| Exit | Meaning |
| --- | --- |
| 0 | Column layout and row widths are compatible |
| 2 | Valid input with an incompatible layout |
| 3 | Invalid arguments, contract or extract |
| 4 | Worker I/O or decoding failure |

Use one small UTF-8 file with an unquoted header and at least one data row.
Names are unique, case-sensitive and use only ASCII letters, digits and
underscores. Each row must have exactly the header width. Quotes and blank
records are rejected. Empty fields can pass. The check cannot detect two
values swapped under an unchanged header, validate types or authorize a load.
