#!/bin/bash
# Builds the run folder of the qualification. It copies and checks files, and starts no engine.
#   PY12=... bash prepare_run.sh RUN_DIR NEW_JAR OLD_JAR TABLES CANDIDATE_COMMIT
# RUN_DIR is a new folder on a Windows drive. It is run from the checkout of the registration, whose commit has to be on GitHub. CANDIDATE_COMMIT is the full SHA
# of the frozen commit on develop. The three pinned files and the new jar are checked against the hashes that launch.ps1 has.
set -eu
run=$1 new=$2 old=$3 tables=$4 candidate=$5
here=$(cd "$(dirname "$0")" && pwd); root=$(git -C "$here" rev-parse --show-toplevel); i=$root/docs/engineering/investigations
[ ! -e "$run" ] || { echo "$run exists" >&2; exit 2; }
(cd "$here" && sha256sum -c --quiet SHA256SUMS)
# Every file is compared with the hash that launch.ps1 has for this very name.
pinned() { [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$(grep -F "\\$2\"" "$here/launch.ps1" | grep -oE "'[0-9a-f]{64}'" | tr -d "'")" ] || { echo "$1 is not the registered $2" >&2; exit 3; }; }
pinned "$new" new.jar; pinned "$old" old.jar
[ -z "$(git -C "$root" status --porcelain)" ] || { echo "the checkout has changes that are not committed" >&2; exit 2; }
registration=$(git -C "$root" rev-parse HEAD)
git -C "$root" merge-base --is-ancestor "$candidate" "$registration" || { echo "the registration does not contain the candidate" >&2; exit 2; }
git -C "$root" diff --quiet "$candidate" "$registration" -- 'engine-*' pom.xml networks NOTICE LICENSE licenses || { echo "the engine changed after the candidate" >&2; exit 2; }
if grep -q '@@NEW_JAR@@' "$here/launch.ps1"; then echo "launch.ps1 has no hash of the new jar yet" >&2; exit 2; fi
mkdir -p "$run"/{tools,tables,A,B,C}
git clone -q --no-hardlinks --config core.autocrlf=false "$root" "$run/repo"; git -C "$run/repo" checkout -q --detach "$registration"; git -C "$run/repo" remote remove origin
cp "$new" "$run/new.jar"; cp "$old" "$run/old.jar"; cp "$root/networks/empyrean-1/empyrean-1.nnue" "$run/"
cp "$root/tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd" "$run/"
sums=$i/2026-12-29-local-syzygy-probing-data/stage1/tables.sha256
while read -r _ f; do cp "$tables/${f#\*}" "$run/tables/"; done < "$sums"; (cd "$run/tables" && sha256sum -c --quiet "$sums")
"${PY12:?}" "$i/2026-12-23-h512-s8a-production-qualification-data/prepare.py" "$run"
cp "$i/2026-12-29-local-syzygy-probing-data/stage1/syzygy_check.py" \
   "$i/2026-12-29-local-syzygy-probing-data/stage1/syzygy-positions.json" "$i/2026-12-29-late-move-cost-data/no_increment.py" \
   "$i/2026-12-29-draw-rules-candidate-data/screen/watch_match.sh" "$here"/{checks.sh,verify_run.sh,run_match.sh,mem-series.ps1,heap_growth.py} "$run/"
cp "$root/tools/run_with_monitor.py" "$root/tools/native-bench-pairs.ps1" "$run/tools/"
for m in A B C; do cp "$here/launch.ps1" "$run/$m/"; done
# The gate on the checks of GitHub asks for the registration, the candidate and v0.9.0.
printf '%s\n' "$registration" "$candidate" d6e7c94d4842c8c8ec58dae30edf0b13a9a100be > "$run/commits.txt"
cd "$run"
for f in new.jar old.jar empyrean-1.nnue noob_3moves.epd; do
  pinned "$f" "$f"
done
sha256sum mates.tsv threads.fens | cut -c1-16 | tr '\n' ' ' | grep -qx '34b62389a52f22a2 d335a81511c9855f ' || { echo "the positions are not the registered ones" >&2; exit 3; }
find . -path ./repo -prune -o -type f ! -name SHA256SUMS -print | sort | xargs sha256sum > SHA256SUMS
bash verify_run.sh
echo "ready: registration $registration, candidate $candidate, $(wc -l < SHA256SUMS) files"
