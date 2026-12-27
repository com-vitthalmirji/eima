#!/bin/sh
set -eu
cd "$(dirname "$0")"
here=$PWD
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git -C "${BLOOD_SOURCE:?Set BLOOD_SOURCE to the Blood source checkout}" archive \
  427981f4d5a53da52eaa1f70b75170bd23c2de46 pkg/csv > "$work/csv.tar"
tar -xf "$work/csv.tar" -C "$work"
mkdir "$work/report"
cp ./*.blood "$work/report"
cd "$work"
echo 'Workspace { members: ["pkg/csv", "report"] }' > workspace.blood
blood --version
BLOOD_NO_VERDICT_CACHE=1 blood test report --engine native
BLOOD_NO_VERDICT_CACHE=1 blood test report --engine vm
blood build report.main -o "$work/payout"
python3 "$here/walk.py" "$work/payout"
