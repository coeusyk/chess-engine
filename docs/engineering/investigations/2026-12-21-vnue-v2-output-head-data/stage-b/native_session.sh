#!/bin/bash
# One native timing session of the stage B protocol (section 5): paired bench, time per evaluation, memory.
# Run it once under one exclusive reservation, for example:
#   flock -x -w 3600 "$VEX_LOCK" bash native_session.sh RUN_DIR TOOLS_DIR SESSION
# RUN_DIR is on a Windows drive and holds engine-960071cb.jar, engine-under-test.jar, bench-classes/ (the compiled
# NnueScoreBenchmark), the networks and score-benchmark-positions.txt. TOOLS_DIR is the repository's tools folder, also on
# a Windows drive. VEX_PWSH names the Windows PowerShell executable. SESSION is the number of the session (1 to 3).
set -eu
run=$1 tools=$2 out=$1/bench/session-$3
here=$(cd "$(dirname "$0")" && pwd)
[ ! -e "$out" ] || { echo "session $3 already exists" >&2; exit 2; }
mkdir -p "$out"
stamp() { date -u +"%Y-%m-%dT%H:%M:%SZ $1" | tee -a "$out/session.txt"; }
w() { wslpath -w "$1"; }
# PowerShell may refuse an unsigned script on a \\wsl.localhost path, so the memory script runs from the Windows drive.
cp "$here/native-memory.ps1" "$run/native-memory.ps1"
stamp "lock acquired"

python3 - "$out/variants.json" "$(w "$run")" <<'EOF'
import json, sys
out, run = sys.argv[1:]
nnue = lambda f: ["--eval-type", "NNUE", "--eval-file", f"{run}\\{f}"]
old, new = "..\\..\\engine-960071cb.jar", "..\\..\\engine-under-test.jar"
rows = [("dev-e1", old, nnue("empyrean-1.nnue")), ("new-e1", new, nnue("empyrean-1.nnue")),
        ("new-e1v2", new, nnue("empyrean-1-v2-ob8.nnue")), ("dev-classical", old, ["--eval-type", "Classical"]),
        ("new-classical", new, ["--eval-type", "Classical"]), ("new-cand", new, nnue("s_screlu_ob8.nnue")),
        ("new-s512", new, nnue("s512_base.nnue"))]
json.dump([{"name": n, "jar": j, "jvmArgs": [], "appArgs": a} for n, j, a in rows], open(out, "w"), indent=2)
EOF

"$VEX_PWSH" -NoProfile -File "$(w "$tools/native-bench-pairs.ps1")" -Variants "$(w "$out/variants.json")" \
  -OutDir "$(w "$out")\\pairs" -Pairs 7 -Depth 13 -MinFreeMiB 4096 > "$out/pairs-console.txt" 2>&1
stamp "paired bench done"

# The gate reads the first file. The second process measures the opponent against the same reference, for information.
score() {
  "$VEX_PWSH" -NoProfile -Command "java --add-modules jdk.incubator.vector -cp '$(w "$run/engine-under-test.jar");$(w "$run/bench-classes")' \
coeusyk.game.chess.core.eval.nnue.NnueScoreBenchmark 'empyrean-1=$(w "$run/empyrean-1.nnue")' '$1=$(w "$run/$1.nnue")' \
'$(w "$run/score-benchmark-positions.txt")'; exit \$LASTEXITCODE" > "$out/score-$1.json" 2> "$out/score-$1.stderr.txt"
}
score s_screlu_ob8
stamp "time per evaluation, candidate, done"
score s512_base
stamp "time per evaluation, opponent, done"

"$VEX_PWSH" -NoProfile -Command "& '$(w "$run/native-memory.ps1")' -Jar '$(w "$run/engine-under-test.jar")' -OutFile '$(w "$out")\\memory.json' \
-Networks @('empyrean-1=$(w "$run/empyrean-1.nnue")', 's_screlu_ob8=$(w "$run/s_screlu_ob8.nnue")', 's512_base=$(w "$run/s512_base.nnue")'); exit \$LASTEXITCODE" \
  > "$out/memory-console.txt" 2>&1
stamp "memory done, lock released next"
