#!/usr/bin/env python3
"""Write (or check) this folder's copy of the direction study evidence from the study commit.

The study was recorded on the branch research/empyrean-direction-study at 1d5f7746, whose files name absolute local
paths. The copy on develop replaces them with paths relative to the repository root and changes nothing else. The two
experimental Java edits of that commit (the raw-network diagnostic property) are not imported.

Two results that the study's SHA256SUMS lists, engine/diag-tests.log and prep-r3.log, were never committed, because git
ignores *.log. They were taken from the study's worktree, checked against the recorded hashes, and stored as .txt.

    python3 import_evidence.py STUDY_WORKTREE    write the files and the new checksums
    python3 import_evidence.py --check           compare the committed files with the study commit, exit 1 on a difference

Run from the repository root of a clone that has the study commit. The report and the plan carry a status note that was
added on import, so --check requires the study's lines in the study's order and allows the added ones.
"""
import hashlib
import pathlib
import re
import subprocess
import sys

COMMIT = "1d5f7746"
BASE = "00d418dc"
DATA = "docs/engineering/investigations/2026-12-20-empyrean-direction-study-data"
RESULTS = f"{DATA}/results"
NOTED = {"docs/engineering/investigations/2026-12-20-empyrean-direction-study.md",
         "docs/superpowers/plans/2026-12-20-empyrean-direction-study.md"}
IGNORED_LOGS = {"engine/diag-tests.log", "prep-r3.log"}
RULES = [(re.compile(rb"/home/[^/\s]+/projects/"), b"../"),
         (re.compile(rb"/home/[^/\s]+/\.local/bin/"), b""),
         (re.compile(rb"/mnt/[a-z]/Tools/"), b"")]


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def redact(blob):
    for pattern, repl in RULES:
        blob = pattern.sub(repl, blob)
    return blob


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def stored(rel):
    return rel.replace(".log", ".txt") if rel in IGNORED_LOGS else rel


def main(argv):
    check = argv == ["--check"]
    if not check and len(argv) != 1:
        raise SystemExit(__doc__)
    names = [n for n in git("diff", "--name-only", BASE, COMMIT).decode().splitlines() if n.startswith("docs/")]
    original = {n: git("show", f"{COMMIT}:{n}") for n in names}
    study_sums = original.pop(f"{RESULTS}/SHA256SUMS")
    listed = [line.split(maxsplit=1) for line in study_sums.decode().splitlines()]
    copy = {n: redact(b) for n, b in original.items()}
    for digest, rel in listed:
        if rel in IGNORED_LOGS:
            path = f"{RESULTS}/{stored(rel)}"
            if check:
                copy[path] = pathlib.Path(path).read_bytes()  # nothing in git to compare with
                continue
            blob = (pathlib.Path(argv[0]) / RESULTS / rel).read_bytes()
            copy[path] = redact(blob)
        else:
            blob = original[f"{RESULTS}/{rel}"]
        if sha(blob) != digest:
            raise SystemExit(f"the study's checksum does not hold for {rel}")
    copy[f"{RESULTS}/SHA256SUMS.study"] = study_sums
    copy[f"{RESULTS}/SHA256SUMS"] = "".join(
        f"{sha(copy[f'{RESULTS}/{stored(rel)}'])}  {stored(rel)}\n" for _, rel in listed).encode()
    bad = 0
    for name, blob in copy.items():
        path = pathlib.Path(name)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
            continue
        have = path.read_bytes() if path.exists() else b""
        if name in NOTED:
            lines = iter(have.splitlines())
            same = all(line in lines for line in blob.splitlines())
        else:
            same = have == blob
        if not same:
            bad += 1
            print("DIFFERS", name)
    changed = sum(redact(b) != b for b in original.values())
    print(f"{len(copy)} files, {changed} with a redacted path, {len(listed)} study checksums, {bad} differences")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
