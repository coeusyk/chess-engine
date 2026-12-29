"""Refuses a match launch until every check on the commits of its builds has completed and passed.

Usage: ci_gate.py COMMIT [COMMIT ...]     full SHAs that are on GitHub: the registered head of the change, then the reference

Exit 0 when each commit has at least one check run and all of them ended as success, neutral or skipped. Exit 1 otherwise, also when
GitHub cannot be asked, so a launch script stops at every doubt. Reads through `gh`. The rule is item 8 of "Before any match launches"
in docs/engineering/strength-testing-policy.md.
"""
import json
import re
import subprocess
import sys

PASSED = {"success", "neutral", "skipped"}


def check_runs(commit):
    """The newest check run of each name on the commit, as GitHub reports them."""
    out = subprocess.run(["gh", "api", "--paginate", "--slurp", f"repos/{{owner}}/{{repo}}/commits/{commit}/check-runs?filter=latest&per_page=100"],
                         capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError(out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "gh failed")
    return [run for page in json.loads(out.stdout) for run in page["check_runs"]]


def problems(runs):
    """What keeps these check runs from being a pass. Empty when nothing does."""
    if not runs:
        return ["no check has run on it"]
    return [f"{r['name']}: {r['conclusion'] if r['status'] == 'completed' else r['status']}"
            for r in runs if r["status"] != "completed" or r["conclusion"] not in PASSED]


def main(commits):
    if not commits:
        print(__doc__)
        return 1
    ok = True
    for commit in commits:
        try:
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise RuntimeError("not a full commit SHA")
            found = problems(check_runs(commit))
        except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
            found = [f"cannot be checked: {error}"]
        print(f"{commit[:8]} {'PASS' if not found else 'REFUSED: ' + '; '.join(found)}")
        ok &= not found
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
