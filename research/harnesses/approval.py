"""Run only inside the disposable PostgreSQL cluster started by check.sh."""
import os
from pathlib import Path
from subprocess import PIPE, Popen, check_output
from time import monotonic

PSQL = ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1"]
DAY = "2026-12-25"
WITHDRAW = "UPDATE release_day SET allowed=false WHERE allowed RETURNING request"
PRIOR = f"day = DATE '{DAY}' AND visible='s17'"


def publish(request):
    return f"""UPDATE release_day SET visible=target
        WHERE {PRIOR} AND allowed AND request={request} AND target='s18' RETURNING visible"""


def sql(statement, user="postgres"):
    return check_output([*PSQL, "-U", user, "-c", statement], text=True, timeout=10).strip()


def visible():
    return sql("SELECT * FROM released_sales", "finance")


def reset():
    sql("UPDATE release_day SET visible='s17', target='s18', allowed=true, request=1")
    assert sql("SELECT request FROM release_day WHERE allowed AND target='s18'") == "1"
    assert visible() == before


def race(first, second, expected_first, expected_second):
    reset()
    # Hold the first update open until PostgreSQL confirms the second is waiting.
    with Popen(PSQL, stdin=PIPE, stdout=PIPE, text=True) as holder:
        try:
            holder.stdin.write(f"BEGIN; SELECT pg_backend_pid(); {first};\n")
            holder.stdin.flush()
            pid = int(holder.stdout.readline())
            assert holder.stdout.readline().strip() == expected_first
            with Popen([*PSQL, "-c", second], stdout=PIPE, text=True) as waiter:
                try:
                    deadline = monotonic() + 5
                    while sql(f"""SELECT EXISTS (SELECT FROM pg_stat_activity
                                  WHERE {pid}=ANY(pg_blocking_pids(pid)))""") != "t":
                        if waiter.poll() is not None or monotonic() > deadline:
                            raise RuntimeError("Second update did not wait for the first")
                    assert visible() == before
                    holder.communicate("COMMIT;\n", timeout=5)
                    assert holder.returncode == 0
                    output, _ = waiter.communicate(timeout=5)
                    assert waiter.returncode == 0 and output.strip() == expected_second
                finally:
                    if waiter.poll() is None:
                        waiter.kill()
        finally:
            if holder.poll() is None:
                holder.kill()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run the checks with Python assertions enabled")
    os.environ["PGOPTIONS"] = "-c statement_timeout=10000"
    socket = Path(os.environ["PGHOST"]).resolve()
    if socket.parent.parent != Path("target/research").resolve() or socket.name != "db":
        raise RuntimeError("Run through check.sh --postgres")
    if Path(sql("SHOW data_directory")).resolve() != socket:
        raise RuntimeError("Unexpected database")
    before, after = os.environ["BEFORE"], os.environ["AFTER"]
    sql(f"""
        CREATE TABLE release_day(day date PRIMARY KEY, visible text NOT NULL,
            target text NOT NULL, request int NOT NULL, allowed boolean NOT NULL);
        INSERT INTO release_day VALUES ('{DAY}', 's17', 's18', 1, true);
        CREATE VIEW released_sales AS
          SELECT day, visible, 1000 AS cents,
            CASE visible WHEN 's17' THEN 'A=1200,B=-200'
                         WHEN 's18' THEN 'A=1300,B=-300' END AS events
          FROM release_day;
        GRANT SELECT ON released_sales TO finance;
    """)
    assert sql("SHOW transaction_isolation") == "read committed"
    reset()
    assert sql(WITHDRAW) == "1"
    # Negative control: use the earlier permission and check only the predecessor.
    assert sql(f"UPDATE release_day SET visible='s18' WHERE {PRIOR} RETURNING visible") == "s18"
    assert visible() == after
    print("Saved permission published after withdrawal despite an unchanged predecessor")

    race(WITHDRAW, publish(1), "1", "")
    assert visible() == before and sql("SELECT allowed FROM release_day") == "f"
    print("Withdrawal committed first: no publication, finance kept s17")

    race(publish(1), WITHDRAW, "s18", "1")
    assert visible() == after and sql("SELECT allowed FROM release_day") == "f"
    print("Publication committed first: later withdrawal did not undo s18")

    reset()
    sql("UPDATE release_day SET target='s19'")
    assert sql(publish(1)) == "" and visible() == before
    print("Unexpected target blocked publication under the same request")

    reset()
    assert sql(WITHDRAW) == "1"
    sql("UPDATE release_day SET allowed=true, request=2")
    assert sql(publish(1)) == "" and visible() == before
    current = publish(2)
    assert sql(current) == "s18" and visible() == after
    assert sql(current) == "" and visible() == after
    print("Replacement request blocked the old worker. Current request published once.")
