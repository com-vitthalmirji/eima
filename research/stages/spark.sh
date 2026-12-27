#!/bin/sh
set -eu
cd "$1"
export SPARK_LOCAL_IP=127.0.0.1
mode=$2
cp='.:jars/*'
if [ "$mode" = comet ]; then cp="comet.jar:$cp"; fi
java -Xmx3g -XX:ActiveProcessorCount=4 --add-modules=jdk.incubator.vector \
  --add-opens=java.base/java.nio=ALL-UNNAMED --add-opens=java.base/sun.nio.ch=ALL-UNNAMED \
  --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED \
  --add-opens=java.base/java.lang.invoke=ALL-UNNAMED -cp "$cp" SparkRun "$mode" >"$mode.log" 2>&1
cat /sys/fs/cgroup/memory.peak > "$mode.peak"
