#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp Check.scala "$work/"
jdk=$(/usr/libexec/java_home -v 21)
rustc --edition 2024 -O --crate-type staticlib sum.rs -o "$work/libsum.a"
clang -std=c11 -Wall -Wextra -Werror -dynamiclib -I"$jdk/include" -I"$jdk/include/darwin" \
  bridge.c "$work/libsum.a" -o "$work/libledger.dylib"
cd "$work"
JAVA_HOME="$jdk" scala-cli run Check.scala --scala 3.10.1 --server=false --jvm system \
  --java-opt -Xcheck:jni -- "$work/libledger.dylib"
