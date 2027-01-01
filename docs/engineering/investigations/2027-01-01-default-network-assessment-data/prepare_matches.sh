#!/bin/bash
# Writes and checks the arguments of the match and of every external block, from the run folder. It starts engines for a handshake only (uci, isready) and plays nothing.
#   VEX_PWSH, VEX_PYTHON_WIN, JAVA, JAVA_HOME_WIN, CUTECHESS and VEX_EXTERNAL_ENGINES set as for run_match.sh and verdict.sh
set -eu
run=$(cd "$(dirname "$0")" && pwd)
here=$run/repo/docs/engineering/investigations/2027-01-01-default-network-assessment-data
cd "$run/repo"
prepare() {  # LAUNCHER NAME
  mkdir -p "$run/$2"
  VEX_RUN_DIR="$(wslpath -w "$run")" VEX_MATCH_NAME=$2 WSLENV="VEX_RUN_DIR:VEX_MATCH_NAME:JAVA:CUTECHESS:VEX_PYTHON_WIN:VEX_EXTERNAL_ENGINES" \
    "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$run/$1")" -Prepare < /dev/null > "$run/$2/prepare.txt" 2>&1 || { echo "FAILED: $2"; tail -5 "$run/$2/prepare.txt"; exit 1; }
  bash "$run/verdict.sh" "$2" preflight > "$run/$2/preflight.txt" 2>&1 || { echo "FAILED: the players of $2 could not be told apart afterwards"; tail -5 "$run/$2/preflight.txt"; exit 1; }
  (cd "$run" && sha256sum "./$2/arguments.json") | tee -a "$run/SHA256SUMS"  # from now on part of the prepared folder
}
if [ -e "$run/REHEARSAL" ]; then for name in rehearsal-match rehearsal-stop rehearsal-block; do prepare launch_rehearsal.ps1 $name; done; exit 0; fi
for name in sprt sprt-2; do prepare launch_sprt.ps1 $name; done
for name in $(python3 "$here/matches.py" blocks with | cut -d' ' -f1); do prepare launch_external.ps1 "$name"; prepare launch_external.ps1 "$name-2"; done
python3 "$here/matches.py" equal "$run"
