#!/bin/sh
set -eu
work=$PWD
mkdir -p linux
cp SparkRun*.class *.sql *.expected bad.parquet spark.sh linux
for pass in 1 2; do
  modes="comet spark"
  if [ "$pass" = 2 ]; then modes="spark comet"; fi
  for mode in $modes; do
    echo "Measuring $mode pass $pass"
    docker run --rm --network none --hostname stage --add-host stage:127.0.0.1 --cpus=4 \
      -v "$work/linux:/work" -v "$work/jars:/work/jars:ro" \
      -v "$work/comet.jar:/work/comet.jar:ro" -v "$work/events.csv:/work/events.csv:ro" \
      -v "$work/events.parquet:/work/events.parquet:ro" -v "$work/fees.parquet:/work/fees.parquet:ro" \
      eclipse-temurin:21-jdk@sha256:a23dfdaf46f0fed2a5332565fe504fc02cfe0149ca68f6a58722ab96020cf68d \
      sh /work/spark.sh /work "$mode"
    cp "linux/$mode.log" "linux/$mode-$pass.txt"
    cp "linux/$mode.peak" "linux/$mode-$pass.peak"
  done
done
for format in csv parquet; do
  for stage in core joined; do
    engines="scala rust blood"
    if [ "$stage" = joined ]; then engines=rust; fi
    for engine in $engines; do
      name=$engine-$format-$stage
      /usr/bin/time -l java -Xmx2g -cp '.:jars/*' Host "$engine" "$format" "$stage" >"$name.txt" 2>"$name.log"
    done
  done
done
python3 results.py
python3 publish.py
python3 resources.py
