#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
case "${1:-}" in
  "") run_pg=false ;;
  --postgres|--product) run_pg=true ;;
  *) echo 'Usage: bash research/harnesses/check.sh [--postgres|--product]' >&2; exit 2 ;;
esac
mkdir -p target/research
work=$(mktemp -d "$PWD/target/research/run.XXXXXXXX")
cleanup() {
  if [[ -f "$work/db/postmaster.pid" ]]; then
    pg_ctl -D "$work/db" -m fast -w stop >/dev/null || return 1
  fi
  rm -rf "$work"
}
trap cleanup EXIT
if [[ "${1:-}" == --product ]]; then
  classpath=$(scala-cli compile research/product --server=false --workspace "$work" --print-class-path)
else
  classpath=$(scala-cli compile research/harnesses --server=false --workspace "$work" --print-class-path)
  java -cp "$classpath" investigate
  java -cp "$classpath" checkRename
  java -cp "$classpath" checkRoles
  java -cp "$classpath" checkTransform
  java -cp "$classpath" checkReaders
fi
$run_pg || exit 0

# No ambient connection settings, existing cluster, TCP listener or shared socket.
unset PGSERVICE PGSERVICEFILE PGHOSTADDR PGOPTIONS
export LC_ALL=C PGPORT=5432 PGUSER=postgres PGDATABASE=postgres
initdb -D "$work/db" -U postgres --auth-local=trust --auth-host=reject --no-locale >/dev/null
printf "listen_addresses = ''\nunix_socket_directories = '.'\n" >> "$work/db/postgresql.conf"
export PGHOST="$work/db"
pg_ctl -D "$work/db" -l "$work/server.log" -w start >/dev/null
sql() { psql -XqAt -v ON_ERROR_STOP=1 -c "$1"; }
if [[ "${1:-}" == --product ]]; then
  sql 'CREATE ROLE finance LOGIN'
  java -cp "$classpath" salesDemo --fixture-db
  exit 0
fi
sql 'CREATE TABLE ledger (event_id text PRIMARY KEY, account_id text NOT NULL, cents bigint NOT NULL, revision text NOT NULL)'
rows() { sql 'SELECT event_id, account_id, cents, revision FROM ledger ORDER BY event_id'; }
worker() { java -cp "$classpath" deliver "$PGHOST" "$1" "$2"; }
expect() {
  if [[ "$1" != "$2" ]]; then
    printf 'Expected [%s], observed [%s]\n' "$2" "$1" >&2
    exit 1
  fi
}
check_rows() {
  local observed
  observed=$(rows)
  expect "$observed" "$1"
}
check_worker() {
  local receipt
  receipt=$(worker "$1" none)
  expect "$receipt" "$2"
}
interrupt() {
  local status=0
  worker "$1" "$2" > "$work/receipt" || status=$?
  expect "$status" 75
  [[ ! -s "$work/receipt" ]]
}

interrupt first before
check_rows ""
echo 'Before commit: no row, no ACK'
interrupt first after
first='e1|a1|-200|v1'
check_rows "$first"
echo 'After commit: one row, no ACK'
check_worker first 'ACK e1'
check_rows "$first"
echo 'Redelivery: ACK e1, one unchanged row'
check_worker conflict 'STOP e1'
check_rows "$first"
echo 'Conflicting payload: STOP e1, one unchanged row'
check_worker other-account 'STOP e1'
check_rows "$first"
echo 'Different account: STOP e1, one unchanged row'
check_worker second 'ACK e2'
check_rows "$first"$'\n''e2|a1|500|v1'
echo 'Same account: ACK e2, two distinct rows'

# A missing relation must never be treated as an empty result. It must fail before ACK.
sql 'ALTER TABLE ledger RENAME TO inaccessible'
if worker first none > "$work/receipt" 2> "$work/error"; then
  echo 'Expected a failed read' >&2
  exit 1
fi
grep -q 'relation "ledger" does not exist' "$work/error"
[[ ! -s "$work/receipt" ]]
sql 'ALTER TABLE inaccessible RENAME TO ledger'
check_rows "$first"$'\n''e2|a1|500|v1'
echo 'Unavailable ledger: worker failed, no ACK, rows unchanged'

# Compare two ways finance can read the same approved day.
sql "
  CREATE ROLE finance LOGIN;
  CREATE ROLE refresher LOGIN;
  CREATE TABLE approved (
    day date NOT NULL CHECK (day = DATE '2026-12-25'),
    snapshot text NOT NULL, event text PRIMARY KEY, cents integer NOT NULL
  );
  INSERT INTO approved VALUES
    ('2026-12-25','s16','A',1200), ('2026-12-25','s16','B',-300);
  CREATE VIEW live_sales AS
    SELECT day, snapshot, sum(cents) AS total,
           string_agg(event || '=' || cents, ',' ORDER BY event) AS contributions
    FROM approved GROUP BY day, snapshot;
  CREATE MATERIALIZED VIEW saved_sales AS SELECT * FROM live_sales;
  CREATE MATERIALIZED VIEW downstream_sales AS SELECT * FROM saved_sales;
  GRANT SELECT ON live_sales, saved_sales, downstream_sales TO finance;
  GRANT MAINTAIN ON saved_sales TO refresher;
"
report() { PGUSER=finance psql -XqAt -v ON_ERROR_STOP=1 -c "SELECT * FROM $1"; }
check_report() {
  local observed
  observed=$(report "$1")
  expect "$observed" "$2"
}
# Fixed synthetic examples, with no quoting or embedded commas.
finance_example() {
  awk -F, -v snapshot="$1" '
    $2 == snapshot && NF == 5 {
      count++
      print $1 "|" $2 "|" $3 "|A=" $4 ",B=" $5
    }
    END { if (count != 1) exit 1 }
  ' research/harnesses/finance.csv
}
old=$(finance_example s16)
corrected=$(finance_example s17)
latest=$(finance_example s18)
check_report live_sales "$old"
check_report saved_sales "$old"
sql "UPDATE approved SET snapshot='s17', cents=CASE WHEN event='B' THEN -200 ELSE cents END"
check_report live_sales "$corrected"
check_report saved_sales "$old"
echo 'Committed correction: live report 1000 cents, saved report still 900'

# Full refresh is forbidden in the original scenario. Rehearse a separate
# policy allowing one refresh of this single-day view only.
repair_report() {
  local permission=$1 previous=$2 target=$3 observed approved
  observed=$(report saved_sales) || return 1
  approved=$(report live_sales) || return 1
  if [[ "$approved" != "$target" ]]; then
    echo 'Changed source'
    return
  fi
  if [[ "$observed" == "$target" ]]; then
    echo 'Already verified'
    return
  fi
  if [[ "$permission" != allow-once || "$observed" != "$previous" ]]; then
    echo 'Stopped'
    return
  fi
  PGUSER=refresher psql -XqAt -v ON_ERROR_STOP=1 -c 'REFRESH MATERIALIZED VIEW saved_sales' || return 1
  observed=$(report saved_sales) || return 1
  expect "$observed" "$target" || return 1
  echo 'Refreshed and verified'
}
check_repair() {
  local receipt
  receipt=$(repair_report "$1" "$2" "$3")
  expect "$receipt" "$4"
}
check_repair deny "$old" "$corrected" 'Stopped'
check_report saved_sales "$old"
check_repair allow-once "$old" "$corrected" 'Refreshed and verified'
check_repair allow-once "$old" "$corrected" 'Already verified'
echo 'Denied refresh preserved s16. One permitted refresh verified s17. Repeat skipped.'

# Same total, different contributing events and a new approved snapshot.
sql "UPDATE approved SET snapshot='s18', cents=CASE WHEN event='A' THEN 1300 ELSE -300 END"
check_report live_sales "$latest"
check_repair allow-once "$old" "$corrected" 'Changed source'
check_repair allow-once "$old" "$latest" 'Stopped'
check_repair deny "$corrected" "$latest" 'Stopped'
check_report saved_sales "$corrected"
echo 'Both totals 1000 cents, but saved report has the wrong version and contributions'

sql 'REVOKE SELECT ON saved_sales FROM finance'
if repair_report allow-once "$corrected" "$latest" > "$work/receipt" 2> "$work/error"; then
  echo 'Expected a failed report read' >&2
  exit 1
fi
grep -q 'permission denied' "$work/error"
[[ ! -s "$work/receipt" ]]
sql 'GRANT SELECT ON saved_sales TO finance'
check_report saved_sales "$corrected"
check_repair allow-once "$corrected" "$latest" 'Refreshed and verified'
check_report saved_sales "$latest"
echo 'Unreadable report blocked repair. After access returned, finance verified s18.'

# The downstream copy was never authorised for refresh.
check_report downstream_sales "$old"
echo 'Nested copy still showed s16 after its parent reached s18'

# A set comparison loses multiplicity. Check a duplicate of the whole result.
difference=$(sql "
  WITH actual AS (SELECT * FROM live_sales UNION ALL SELECT * FROM live_sales),
  missing AS (SELECT * FROM live_sales EXCEPT SELECT * FROM actual),
  extra AS (SELECT * FROM actual EXCEPT SELECT * FROM live_sales),
  extra_rows AS (SELECT * FROM actual EXCEPT ALL SELECT * FROM live_sales)
  SELECT (SELECT count(*) FROM missing), (SELECT count(*) FROM extra),
         (SELECT count(*) FROM extra_rows)")
expect "$difference" '0|0|1'
echo 'Two-way EXCEPT missed a duplicate. EXCEPT ALL found one extra row.'

BEFORE="$corrected" AFTER="$latest" python3 -B research/harnesses/approval.py

# Each process receives the same sealed IDs. The optional argument is a local
# replay of the ten IDs, never a path or a SQL fragment.
compare_report() {
  java -cp "$classpath" compareReports "$path_name" "$1" "${REPORT_IDS:-1,2,3,4,5,6,7,8,9,10}"
}
for path_name in native contract report; do
  sql "CREATE TABLE trial(slot int PRIMARY KEY DEFAULT 1 CHECK (slot=1), events bigint NOT NULL,
          attempt bigint GENERATED ALWAYS AS IDENTITY);
       GRANT SELECT ON trial TO finance"
  compare_report before
  sql 'ALTER TABLE trial ADD COLUMN bounces bigint NOT NULL'
  for phase in staged committed; do
    status=0
    compare_report "$phase" || status=$?
    expect "$status" 75
    if [[ "$phase" == staged ]]; then
      compare_report denied
      compare_report spent
      expect "$(report trial)" ''
      compare_report retry
    fi
    compare_report readback
    # Sequence values survive rollback. Even a suppressed insert uses a value.
    attempts=1
    if [[ "$phase" == staged ]]; then attempts=2; fi
    expect "$(report trial)" "1|10|$attempts|2"
    expect "$(sql 'SELECT last_value FROM trial_attempt_seq')" "$attempts"
    sql 'TRUNCATE trial RESTART IDENTITY'
  done
  sql 'INSERT INTO trial(events,bounces) VALUES (10,1)'
  compare_report wrong
  expect "$(report trial)" '1|10|1|1'
  expect "$(sql 'SELECT last_value FROM trial_attempt_seq')" 1
  sql 'DROP TABLE trial'
done
