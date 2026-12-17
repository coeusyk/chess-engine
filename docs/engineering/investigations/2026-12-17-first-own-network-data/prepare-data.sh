#!/bin/bash
# The whole export to the final training files. Usage: prepare-data.sh PREP_PROGRAM SHARD_DIR YARDSTICK_FENS WORK_DIR(new)
set -eu
mkdir "$4"; test "$(ls "$2"/data_*.parquet | wc -l)" = 20
{ "$1" bucket "$4" "$3" 4 "$2"/data_*.parquet; "$1" finish "$4" 1000000; "$1" check "$4" "$3"; } | tee "$4/audit.txt"
rm -r "$4/buckets"
sha256sum "$4/train.bf" "$4/holdout.bf" | sed "s|$4/||" | tee "$4/SHA256SUMS"
