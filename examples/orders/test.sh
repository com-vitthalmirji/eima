#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
blood lint eima orders
for engine in native vm; do
  BLOOD_NO_VERDICT_CACHE=1 blood test eima orders --engine "$engine"
done
blood build orders.main --release -o "$work/orders"
cp Columns.scala DailyOrders.scala "$work"
cp -R sample "$work"
cd "$work"
cp=$(scala-cli compile DailyOrders.scala Columns.scala --scala 3.10.1 --server=false --print-class-path)
contract=$(java -cp "$cp" DailyOrders)
test "$contract" = "position order_id,bill_to,ship_to"
java -cp "$cp" DailyOrders ./orders sample/expected.csv > result
grep -Fx 'COMPATIBLE reader=position rows=1 columns=3' result
status=0
java -cp "$cp" DailyOrders ./orders sample/swapped.csv > result || status=$?
test "$status" = 2
grep -Fx 'HOLD reader=position rows=1 columns=3' result
grep -Fx 'MOVED bill_to expected=2 observed=3' result
grep -Fx 'MOVED ship_to expected=3 observed=2' result
./orders name order_id,bill_to,ship_to sample/swapped.csv >result
grep -Fx 'COMPATIBLE reader=name rows=1 columns=3' result

reject() {
  want=$1
  shift
  status=0
  ./orders "$@" >result 2>error || status=$?
  test "$status" = "$want" && test ! -s result && test -s error || exit 1
}
reject 4 name a,b missing.csv
reject 3 unknown a,b sample/expected.csv
reject 3 name a,a sample/expected.csv
for bad in 'a,a' 'a,' 'a,"b"' 'a, b'; do
  printf '%s\n1,2\n' "$bad" >bad.csv
  reject 3 name a,b bad.csv
done
printf 'a,b\n1,2\n3,4,5\n' >bad.csv
reject 3 position a,b bad.csv
grep -F 'line 3 expected 2 fields, found 3' error
printf 'a,b\n1,"2"\n' >bad.csv
reject 3 position a,b bad.csv
printf 'a,b\n' >bad.csv
reject 3 name a,b bad.csv
