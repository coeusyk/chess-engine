#!/bin/bash
# The rehearsal of the native tooling, about 25 minutes. NOT AUTHORIZED: it needs the owner's explicit word. It uses the released jar, Empyrean I and openings that no
# registered match has. It answers one question: do the scripts start, stop, collect and judge as planned? Every figure in it is thrown away.
#   PY12=... bash prepare_run.sh RUN_DIR OLD_RUN rehearsal; cd RUN_DIR; bash prepare_matches.sh; bash rehearsal.sh        environment as for run_match.sh and verdict.sh
# It runs the same native_session.sh, run_match.sh, watch.sh and verdict.sh as the registered stages, and ends at the first part that does not do what it should.
set -u
run=$(cd "$(dirname "$0")" && pwd); cd "$run"
here=repo/docs/engineering/investigations/2027-01-01-default-network-assessment-data
[ -e REHEARSAL ] || { echo "REFUSED: this is no rehearsal folder" >&2; exit 2; }
fail() { echo "REHEARSAL FAILED: $*"; exit 1; }
has() { for f; do [ -s "$f" ] || fail "$f is missing or empty"; done; }

# 1. The native session, every part once. The file in the place of h512_s8_a is Empyrean I. PASS and FAIL are both fine, a limit is no subject here.
bash native_session.sh 1 > /dev/null; code=$?
word=$(cat native/session-1/verdict.txt); echo "session: exit $code, $word"
case $code:$word in 0:PASS*|1:FAIL*) ;; *) fail "the session has no result";; esac
has native/session-1/{report.json,host.json,pairs/summary.json,plain-bench.txt,peak-results.json,threads-results.json,plain-peak-results.json,plain-threads-results.json,startup-results.json,plain-startup-results.json,heap/new-network-r1.json}
python3 - "$here" <<'E' || fail "decide.py cannot read the session"
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import decide
native = decide.read(Path("."))["native"]
assert set(native["pass"]) == set(native["pass_plain"]) == {decide.E, decide.H}, native
E

# 2 to 4. A match that ends by itself, one that watch.sh has to stop, and a block against an outside engine.
for name in rehearsal-match rehearsal-stop rehearsal-block; do
  sleep "${REST:-90}"  # the load of the checks before has to fade, because one disturbed sample is more than 5 percent of so short a match
  bash run_match.sh "$name" > /dev/null; code=$?
  bash verdict.sh "$name" > /dev/null; judged=$?
  has "$name"/{match.log,match.pgn,arguments.json,monitor/monitor-summary.json} "$name-ops"/{exit.txt,evidence.sha256,evaluator.txt,host.json,verdict.txt,wsl-busy.jsonl,ci-gate.txt,quiet-check.txt}
  word=$(cut -d. -f1 "$name-ops/verdict.txt" | head -1); echo "$name: runner exit $code, verdict exit $judged, $word"
  [ "$judged" = 0 ] || fail "$name has no verdict"
  case $name in
    rehearsal-match) has "$name-ops/adjudication.json"; case $word in UNDECIDED:\ no*|H0*|H1*) ;; *) fail "$name";; esac;;
    rehearsal-stop) has "$name-ops"/{stop-requested.txt,watch.txt}; case $word in UNDECIDED:\ the\ limit\ of\ time*) ;; *) fail "$name was not ended by the limit of time";; esac;;
    rehearsal-block) case $word in *valid,\ 12\ games*) ;; *) fail "$name";; esac;;
  esac
  left=$(VEX_LEFT=$(wslpath -w "$run") WSLENV=VEX_LEFT "$VEX_PWSH" -NoProfile -Command '@(Get-CimInstance Win32_Process | Where-Object { "$($_.CommandLine)".IndexOf($env:VEX_LEFT, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.Name -match "^(cutechess-cli|java)" }).Count' < /dev/null | tr -d '\r')
  [ "$left" = 0 ] || fail "$left processes of $name are left"
done
# What decide.py makes of these verdicts. They are put under the registered names in a folder of their own, which is deleted again.
python3 - "$here" <<'E' || fail "decide.py does not take the verdicts over"
import shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import decide, matches
block = matches.blocks(True)[0][0]
with tempfile.TemporaryDirectory() as folder:
    run = Path(folder)
    for name in ("rehearsal-match", "rehearsal-stop"):
        shutil.copytree(f"{name}-ops", run / "sprt-ops", dirs_exist_ok=True)
        word = (run / "sprt-ops/verdict.txt").read_text().split(":")[0]
        assert decide.read(run) == {"sprt": word}, (name, decide.read(run))
    shutil.copytree("rehearsal-block-ops", run / f"{block}-ops")
    assert decide.read(run) == {"sprt": word}, "a valid block stops nothing"
    (run / f"{block}-ops/verdict.txt").write_text("HELD: made up, from the block of the rehearsal")
    assert "HELD" in decide.read(run)["stop"]
E
# The registered names do not run here.
bash run_match.sh sprt > /dev/null && fail "a registered match started in a rehearsal folder"
echo "REHEARSAL PASSED"
