#!/usr/bin/env python3
"""Prints the exact launch commands of the #412 strength screens from arms.json. It launches nothing and reads no jar.

    python docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/arm_commands.py [--arms lmp,lmr] [--tier core]
        [--driver linux|ps1|fixed] [--jar PATH] [--run-dir DIR]

The settings are the ones frozen in the experiments section of 2026-12-07-horizon-ablation-arms.md. Every arm is the same
jar on both sides: NEW carries the arm's -Dvex.off, OLD carries nothing. The same opening seed is used for every arm so all
arms see the same opening order.
"""
import argparse
import json
from pathlib import Path

DATA = Path("docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data")
BOOK = "tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd"
BOOK_SHA256 = "2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347"
SEED = 4120001
TC = "10+0.1"
CONCURRENCY = 6
ELO0, ELO1, ALPHA, BETA = -10, 0, 0.05, 0.05
MAX_GAMES = 20000
FIXED_GAMES = 4000


def jvm(arm):
    return f"-Dvex.off={','.join(arm['keys'])}"


def linux(arm, jar, run_dir):
    n = arm["name"]
    return (f"python tools/sprt_linux.py --new {jar} --old {jar} --new-jvm-arg={jvm(arm)} --tag horizon-{n} "
            f"--elo0 {ELO0} --elo1 {ELO1} --alpha {ALPHA} --beta {BETA} --tc {TC} --concurrency {CONCURRENCY} "
            f"--engine-threads 1 --max-games {MAX_GAMES} --openings-file {BOOK} --opening-order random --seed {SEED} "
            f"--new-option Hash=16 --old-option Hash=16 --new-option EvalType=Classical --old-option EvalType=Classical "
            f"--log-path {run_dir}/{n}.log --pgn-path {run_dir}/{n}.pgn --provenance-path {run_dir}/{n}.provenance.json")


def ps1(arm, jar, run_dir):
    n = arm["name"]
    # Typed at a PowerShell prompt in the project root: with `pwsh -File` the comma lists would arrive as one string.
    return (f".\\tools\\sprt.ps1 -New {jar} -Old {jar} -NewJvmArgs '{jvm(arm)}' -Tag horizon-{n} "
            f"-Elo0 {ELO0} -Elo1 {ELO1} -Alpha {ALPHA} -Beta {BETA} -TC {TC} -Concurrency {CONCURRENCY} -EngineThreads 1 "
            f"-MaxGames {MAX_GAMES} -StrictInputs -OpeningsFile {BOOK} -OpeningOrder random -Seed {SEED} "
            f"-NewOptions 'Hash=16','EvalType=Classical' -OldOptions 'Hash=16','EvalType=Classical' "
            f"-LogPath {run_dir}/{n}.log -PgnPath {run_dir}/{n}.pgn")


def fixed(arm, jar, run_dir):
    n = arm["name"]
    return (f"python tools/fixed_count_match.py --new {jar} --old {jar} --new-jvm-arg={jvm(arm)} --games {FIXED_GAMES} "
            f"--seed {SEED} --tc {TC} --concurrency {CONCURRENCY} --engine-threads 1 --openings-file {BOOK} "
            f"--opening-order random --new-option Hash=16 --old-option Hash=16 --new-option EvalType=Classical "
            f"--old-option EvalType=Classical --log-path {run_dir}/{n}.log --pgn-path {run_dir}/{n}.pgn "
            f"--provenance-path {run_dir}/{n}.provenance.json")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--arms", default="")
    p.add_argument("--tier", default="")
    p.add_argument("--driver", choices=("linux", "ps1", "fixed"), default="linux",
                   help="linux: sprt_linux.py (WSL, qualified). ps1: sprt.ps1 at a PowerShell prompt (native). fixed: fixed_count_match.py.")
    p.add_argument("--jar", default="<JAR>")
    p.add_argument("--run-dir", default="<RUN_DIR>")
    a = p.parse_args()
    cfg = json.loads((DATA / "arms.json").read_text())
    pick = {"linux": linux, "ps1": ps1, "fixed": fixed}[a.driver]
    for arm in cfg["arms"]:
        if a.arms and arm["name"] not in a.arms.split(","):
            continue
        if a.tier and arm["tier"] != a.tier:
            continue
        print(pick(arm, a.jar, a.run_dir))


if __name__ == "__main__":
    main()
