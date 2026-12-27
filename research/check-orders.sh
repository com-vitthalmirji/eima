#!/bin/sh
# Use the same Spark dependency set as the stage comparison.
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp ReaderCheck.scala ../examples/orders/sample/*.csv "$work/"
mvn -B -f stages/pom.xml dependency:copy-dependencies -DoutputDirectory="$work/jars" > "$work/maven.log" || {
    tail -25 "$work/maven.log" >&2
    exit 1
}
cd "$work"
java -cp 'jars/*' scala.tools.nsc.Main -usejavacp ReaderCheck.scala
SPARK_LOCAL_IP=127.0.0.1 java --add-opens=java.base/sun.nio.ch=ALL-UNNAMED \
  -cp '.:jars/*' ReaderCheck expected.csv swapped.csv >spark.log 2>&1 || {
    tail -35 spark.log >&2
    exit 1
}
grep '^original=' spark.log
