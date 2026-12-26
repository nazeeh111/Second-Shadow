#!/bin/bash
# Compile and test ERFA in a new project-local directory, then replay every row.
set -euo pipefail
cd "$(dirname "$0")/.."
base=$PWD
mkdir -p .work/sky
work=$(mktemp -d "$base/.work/sky/replay-XXXXXX")
cd "$work"
git clone --quiet --depth 1 --branch v2.0.1 https://github.com/liberfa/erfa.git erfa
test "$(git -C erfa rev-parse HEAD)" = 9915ba38c9365f8b0738269b8c2ac1fdd5f8dee3
git -C erfa diff --exit-code HEAD
mkdir objects
for src in erfa/src/*.c; do
    file="${src##*/}"
    case "$file" in erfaversion.c|t_erfa_c*.c) continue;; esac
    cc -O1 -std=c99 -c "$src" -o "objects/${file%.c}.o"
done
cc -Ierfa/src -std=c99 -O1 erfa/src/t_erfa_c.c objects/*.o -lm -o tests
./tests
cc -Ierfa/src -std=c99 -O1 -Wall -Werror "$base/cadence/verify_sky.c" objects/*.o -lm -o sky
cc -Ierfa/src -std=c99 -O1 -Wall -Wextra -Werror "$base/cadence/east/frame/convert.c" objects/*.o -lm -o paired
cd "$base"
python3 -B -m cadence.east.frame.compare --binary "$work/paired"
python3 -IB cadence/east/frame/check.py
python3 -m cadence.visibility
python3 -m cadence.verify_sky "$work/sky"
