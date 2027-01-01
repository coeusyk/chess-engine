#!/bin/bash
# Builds the run folder. It copies and checks files. It starts no search and no game.
#   PY12=... bash prepare_run.sh RUN_DIR OLD_RUN H512.nnue
#   PY12=... bash prepare_run.sh RUN_DIR OLD_RUN rehearsal       a folder for rehearsal.sh alone. Empyrean I stands in the place of h512_s8_a, and no suite is copied
# RUN_DIR is a new folder on a Windows drive. OLD_RUN is the run folder of the qualification of v0.10.0 (2026-12-31), which has both jars, the book, the tables and the
# cache of the tablebase. SYZYGY: the absolute path of the folder with the 290 files of 3 to 5 men and their SHA256SUMS. Run from the checkout of the registration, whose commit has to be on GitHub, because every match asks for its checks.
set -eu
run=$1 old=$2 h512=$3
here=$(cd "$(dirname "$0")" && pwd); root=$(git -C "$here" rev-parse --show-toplevel); i=$root/docs/engineering/investigations
release=$i/2026-12-31-release-0100-second-qualification-data
[ ! -e "$run" ] || { echo "$run exists" >&2; exit 2; }
[ -z "$(git -C "$root" status --porcelain)" ] || { echo "the checkout has changes that are not committed" >&2; exit 2; }
tag=6f3edc0646d6a135f6de2bc9c64c24a968e891a1 registration=$(git -C "$root" rev-parse HEAD)
git -C "$root" diff --quiet "$tag" "$registration" -- 'engine-*' pom.xml networks || { echo "the engine differs from v0.10.0" >&2; exit 2; }
mkdir -p "$run"/{tools,tables,openings,stage1/saved}
git clone -q --no-hardlinks --config core.autocrlf=false "$root" "$run/repo"; git -C "$run/repo" checkout -q --detach "$registration"; git -C "$run/repo" remote remove origin
cp "$old"/{new.jar,old.jar,empyrean-1.nnue} "$run/"
if [ "$h512" = rehearsal ]; then cp "$old/empyrean-1.nnue" "$run/h512_s8_a.nnue"; cp "$here/rehearsal.epd" "$run/openings/"; cp "$here/rehearsal.sh" "$here/launch_rehearsal.ps1" "$run/"; echo "tooling only, no result" > "$run/REHEARSAL"
else cp "$old"/{noob_3moves.epd,tablebase-cache.jsonl} "$here/fresh-mates.tsv" "$run/"; cp "$h512" "$run/h512_s8_a.nnue"; fi
sums=$i/2026-12-29-local-syzygy-probing-data/stage1/tables.sha256
while read -r _ f; do cp "$old/tables/${f#\*}" "$run/tables/"; done < "$sums"; (cd "$run/tables" && sha256sum -c --quiet "$sums")
# tables/ has the 20 endings of the memory session. The check of adjudications needs every ending of 3 to 5 men, in the run folder, because the Windows Stockfish needs a path of Windows.
echo "606cf99a8ecbe993f916ef5364c256bdedff26b558f1f605e951dc25c5eb2f55  $SYZYGY/SHA256SUMS" | sha256sum -c --quiet
mkdir "$run/adjudication-tables"; cp "$SYZYGY"/*.rtb[wz] "$run/adjudication-tables/"; (cd "$run/adjudication-tables" && sha256sum -c --quiet "$SYZYGY/SHA256SUMS")
if [ "$h512" != rehearsal ]; then
"$PY12" "$i/2026-12-23-h512-s8a-production-qualification-data/prepare.py" "$run"
python3 "$here/matches.py" openings "$run/noob_3moves.epd" "$run/openings" > /dev/null
cmp "$run/openings/openings.json" "$here/openings.json"
# The saved results of the same jar. Only the rows of Classical go into the registered suite, the network of those rows is Empyrean I.
python3 - "$i/2026-12-31-release-0100-second-qualification-results/records.zip" "$run/stage1/saved" <<'E'
import json, sys, zipfile
from pathlib import Path
z, out = zipfile.ZipFile(sys.argv[1]), Path(sys.argv[2])
rows = [r for r in z.read("results/tactics/new.jsonl").decode().splitlines() if json.loads(r)["eval"] == "classical"]
assert len(rows) == 1070
(out / "tactics-classical.jsonl").write_bytes(("\n".join(rows) + "\n").encode())
for source, name in (("results/endgames/new-classical/summary.json", "endgames-classical.json"), ("results/endgames/new-network/summary.json", "endgames-empyrean-1.json"),
                     ("results/threads/network.jsonl", "threads-empyrean-1.jsonl")):
    (out / name).write_bytes(z.read(source))
E
fi
cp "$here"/{stage1.sh,native_session.sh,native.py,prepare_matches.sh,run_match.sh,campaign.sh,watch.sh,verdict.sh,launch_sprt.ps1,launch_external.ps1} "$release"/{verify_run.sh,mem-series.ps1,heap_growth.py} "$run/"
cp "$root/tools/run_with_monitor.py" "$root/tools/native-bench-pairs.ps1" "$run/tools/"
printf '%s\n' "$registration" "$tag" > "$run/commits.txt"
cd "$run"
if [ "$h512" = rehearsal ]; then grep -E '  (new.jar|old.jar|empyrean-1.nnue)$' "$here/identities.SHA256SUMS" | sha256sum -c --quiet; cmp empyrean-1.nnue h512_s8_a.nnue
else sha256sum -c --quiet "$here/identities.SHA256SUMS"; fi
# What a step writes later is not part of the prepared folder.
find . -path ./repo -prune -o -type f ! -name SHA256SUMS ! -name tablebase-cache.jsonl -print | sort | xargs sha256sum > SHA256SUMS
bash verify_run.sh
echo "ready: registration $registration, $(wc -l < SHA256SUMS) files"
echo "next, still without a game: bash prepare_matches.sh writes the arguments of every match"
