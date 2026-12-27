#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R ledger caller workspace.blood blood.c caller.rs Caller.java Payout.java \
  ../scala-rust/sum.rs ../scala-rust/bridge.c ScalaCaller.scala "$work/"
cd "$work"
jdk=$(/usr/libexec/java_home -v 21)
export JAVA_HOME="$jdk"
blood --version
BLOOD_NO_VERDICT_CACHE=1 blood test caller
blood build ledger --release --emit cdylib --emit-header ledger.h -o libbloodsum.dylib
rustc --edition 2024 -O --crate-name ledger --crate-type rlib,staticlib sum.rs
rustc --edition 2024 caller.rs -o caller_bin --extern ledger=libledger.rlib
./caller_bin
build_bridge() {
  clang -std=c11 -Wall -Wextra -Werror -O2 -dynamiclib -I"$jdk/include" -I"$jdk/include/darwin" \
    -DJava_Ledger_sum=Java_report_Payout_nativeSum bridge.c "$@"
}
build_bridge libledger.a -o librust.dylib
build_bridge blood.c -L. -lbloodsum -Wl,-rpath,@loader_path -o libblood.dylib
mkdir classes
"$jdk/bin/javac" -d classes Caller.java Payout.java
cp=$(scala-cli compile ScalaCaller.scala --classpath classes --scala 3.10.1 --server=false --jvm system --print-class-path)
for engine in jvm rust blood; do
  set --
  if [ "$engine" != jvm ]; then set -- "-Dpayout.library=$work/lib$engine.dylib"; fi
  "$jdk/bin/java" -Xcheck:jni "$@" -cp "classes:$cp" Caller
  "$jdk/bin/java" -Xcheck:jni "$@" -cp "classes:$cp" demo.ScalaCaller
  "$jdk/bin/java" "$@" -cp "classes:$cp" Caller "$engine"
done
