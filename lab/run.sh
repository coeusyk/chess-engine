#!/usr/bin/env bash
# Each failing singular assertion of the candidate d03b78c4 stops its test before later assertions run.
# The singular assertions alone are removed here, in a throwaway checkout, so that the hidden ones execute.
set -euo pipefail
top=$PWD
git worktree add -q --detach ../cand-src d03b78c4
cd ../cand-src
python3 - <<'PY'
import pathlib
base = pathlib.Path("engine-core/src/test/java/coeusyk/game/chess/core/search")
def edit(name, old, new, count):
    path = base / name
    text = path.read_text()
    assert text.count(old) == count, (name, old, text.count(old))
    path.write_text(text.replace(old, new))
skip = "PARTIAL_ROOT || f == Feature.SINGULAR)"
edit("SearchSwitchEffectTest.java", "assertTrue(productionDeep.singularApplied() > 0);", "", 1)
edit("SearchSwitchEffectTest.java", "f == Feature.PARTIAL_ROOT)", "f == Feature." + skip, 1)
edit("SearchSwitchEffectTest.java", "Feature.values().length - 1, seen.size()", "Feature.values().length - 2, seen.size()", 1)
edit("SearchSwitchExclusivityTest.java", "f == Feature.PARTIAL_ROOT)", "f == Feature." + skip, 2)
PY
git diff --stat
mvn -B -ntp -pl engine-core test -Dtest='SearchSwitchEffectTest,SearchSwitchExclusivityTest' -Dmaven.test.failure.ignore=true > "$top/lab-out/mvn-test.txt" 2>&1
grep -E "BUILD|Tests run:|FAIL|AssertionFailedError|^\[ERROR\]|Test\.java:" "$top/lab-out/mvn-test.txt" | tail -40
