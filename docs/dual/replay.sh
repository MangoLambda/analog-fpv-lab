#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Run from the repository root. Keep the final timing sweep on its own.
set -eu
root=${1:-out/replay-dual}
jobs=${JOBS:-6}
if [ "$jobs" -lt 2 ]; then
    echo 'Use at least two workers for quality sweeps. Serial timing is separate.' >&2
    exit 1
fi
mkdir -p "$(dirname "$root")"
mkdir "$root"
d=simulator/experiments/dual
sweep() {
    name=$1
    shift
    python3 -B "$d/sweep.py" --keep-fields --out "$root/$name" --trials rescue dual "$@"
}

sweep weak --scenes steady mixed --cnr -4 -3 -2 -1 0 1 2 3 4 5 8 12 --seeds 92357 48131 70663 8971 --fields 16 --warmup 12 --jobs "$jobs"
sweep confirm --scenes steady --cnr -4 -3 -2 -1 0 1 2 3 4 5 8 12 --seeds 68363 99233 55049 33029 21503 12421 --fields 16 --warmup 12 --jobs "$jobs"
sweep handoff --scenes handoff --cnr -1 2 5 12 24 --seeds 1337 6607 8903 44647 --fields 16 --warmup 12 --jobs "$jobs"
sweep fade --scenes fast fast600 moving onset --cnr -3 0 2 6 15 30 --seeds 7883 24179 59407 --fields 14 --warmup 14 --require-parity --jobs "$jobs"
sweep flight --scenes flight-open flight-forest flight-urban flight-race --nominal --seeds 60433 79241 --fields 108 --warmup 12 --jobs "$jobs"
sweep nominal --scenes unequal burst long echo mixed aligned clicks gap return --nominal --seeds 7801 51473 --fields 20 --warmup 12 --jobs "$jobs"
sweep transitions --scenes handoff --cnr -1 2 5 12 24 --seeds 80749 92173 30713 --fields 20 --warmup 12 --jobs "$jobs"
sweep holdout --scenes steady mixed --cnr -3 -2 -1 0 1 2 3 4 6 12 --seeds 81341 17333 68711 --fields 16 --warmup 12 --jobs "$jobs"
sweep serial --scenes steady mixed fast600 --cnr -1 2 7 --seeds 55343 --fields 24 --warmup 12 --require-parity --jobs 1

python3 -B "$d/compare.py" --out "$root/paired" --require-parity \
    --pair "$root/weak" "$root/weak" \
    --pair "$root/confirm" "$root/confirm" \
    --pair "$root/handoff" "$root/handoff" \
    --pair "$root/fade" "$root/fade" \
    --pair "$root/flight" "$root/flight" \
    --pair "$root/nominal" "$root/nominal" \
    --pair "$root/serial" "$root/serial"
python3 -B "$d/compare.py" --out "$root/validation" \
    --pair "$root/transitions" "$root/transitions" --pair "$root/holdout" "$root/holdout"
python3 -B simulator/lab/rescue_report.py --trial dual --pool-scene steady \
    "$root/weak" "$root/confirm" --out "$root/pooled"
python3 -B "$d/evidence.py" "$root/weak" "$root/confirm" --out "$root/dual.csv"
python3 -B simulator/lab/sensitivity_report.py "$root/dual.csv" \
    --overlay simulator/lab/evidence/rescue.csv --out "$root/dual.html"
