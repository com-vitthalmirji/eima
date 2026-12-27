#!/bin/sh
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R blood sample *.scala "$work/"
(
    cd "$work/blood"
    blood --version
    blood lint payout
    BLOOD_NO_VERDICT_CACHE=1 blood test payout --engine native
    BLOOD_NO_VERDICT_CACHE=1 blood test payout --engine vm
    blood build payout.main --release -o "$work/payout"
)
rustc -O --edition 2024 reference.rs -o "$work/reference"
cp check.py "$work/"
cd "$work"
cp=$(scala-cli compile Payout.scala DailyPayout.scala --scala 3.10.1 --server=false --print-class-path)
python3 check.py "$cp"
