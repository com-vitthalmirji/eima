#!/bin/sh
# macOS arm64 host, JDK 21, Maven, Python with pyarrow, Rust, Blood and Docker.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
echo "Results in $work"
cd "$here"
target=${CARGO_TARGET_DIR:-"$work/target"}
CARGO_TARGET_DIR="$target" cargo build --locked --release
cp "$target/release/payout-stage" "$work/rust"
git -C "${BLOOD_SOURCE:?Set BLOOD_SOURCE to the Blood source checkout}" archive \
  427981f4d5a53da52eaa1f70b75170bd23c2de46 pkg/csv pkg/parquet pkg/snappy > "$work/packages.tar"
cp -R blood "$work/bloodstage"
cp *.sql *.scala *.py spark.sh measure.sh pom.xml "$work"
cd "$work"
tar xf packages.tar
echo 'Workspace { members: ["pkg/**", "bloodstage"] }' > workspace.blood
blood --version
blood build stage.main --release -o "$work/bstage"
mvn -B dependency:copy-dependencies -DoutputDirectory=jars > maven.log
curl -fsSL https://repo.maven.apache.org/maven2/org/apache/datafusion/comet-spark-spark4.1_2.13/1.3.0/comet-spark-spark4.1_2.13-1.3.0.jar -o comet.jar
echo '31b7dc8e3ecb941109ab2d2bbe7748cd8a86beca1c8d99688fbac4320c659e01  comet.jar' | shasum -a 256 -c -
java -cp 'jars/*' scala.tools.nsc.Main -usejavacp Host.scala SparkRun.scala
python3 generate.py
sh measure.sh
