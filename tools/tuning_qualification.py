#!/usr/bin/env python3
"""Acceptance rules for qualifying a game-based tuning loop (#410), fixed before any game is played.

A tuning loop is qualified by two runs whose right answers are known: a null match (two identical builds, so the true
score is 50 percent) and a planted defect (one parameter moved by at least 100 Elo, so the loop has a known effect to
recover). This module holds the numbers and the verdict for both, and it accepts a match only through
`tools/match_validation.py`, so a run in which Cute Chess played no game, lost an engine or stopped early can never count
as evidence. It plays nothing and reads only the log and PGN of a finished match.

Pre-registered numbers (issue #410):
  one game has a standard deviation of about 285 Elo, so a score over n games has a standard error of 285 / sqrt(n) Elo
  null match: 1,000 games, the score of the candidate side within 2.6 percentage points of 50 percent, and both sides run
    the same command line (same jar, same parameter file or none, nothing applied to one side only)
  planted defect, confirmation: 100 games of the defective build against production show a deficit of at least 3.5
    standard errors (about 100 Elo)
  planted defect, result: a fresh 400-game match of the end vector against production shows that at least half of the
    defect is recovered, and the end vector is within 2 standard errors (about 28 Elo) of equal or better

Usage:
  python tuning_qualification.py null --log LOG --pgn PGN --candidate NAME
  python tuning_qualification.py planted --confirm-log LOG --confirm-pgn PGN --end-log LOG --end-pgn PGN
      --confirm-candidate NAME --end-candidate NAME
The candidate names are required: the first engine of the Score line must be the candidate, so that a Score line from the
production side cannot be read as the candidate's. The match sizes (1,000, 100 and 400 games) are fixed by this module and
cannot be lowered from the command line.
Exit status 0 only when the match is valid and the criterion is met; 1 for a failed criterion; 2 for a match that is not valid
evidence (the criterion is then not evaluated) or for a missing argument.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import match_validation as mv  # noqa: E402

ELO_SD_PER_GAME = 285.0
NULL_GAMES = 1000
NULL_TOLERANCE_PP = 2.6
CONFIRM_GAMES = 100
CONFIRM_STANDARD_ERRORS = 3.5
END_GAMES = 400
END_STANDARD_ERRORS = 2.0
RECOVERED_FRACTION = 0.5


class NotValidEvidence(Exception):
    """The match is not a complete, normal match of the expected size, so it says nothing about the harness."""


@dataclass(frozen=True)
class MatchResult:
    """Validated counts of the candidate side, in the order Cute Chess prints them."""
    wins: int
    losses: int
    draws: int

    @property
    def games(self) -> int:
        return self.wins + self.losses + self.draws

    @property
    def score(self) -> float:
        return (self.wins + self.draws / 2.0) / self.games

    @property
    def elo(self) -> float:
        """Elo of the candidate side from the score, as the logistic model gives it. Needs a score strictly between 0 and 1."""
        s = self.score
        if not 0.0 < s < 1.0:
            raise NotValidEvidence(f"score {s} has no finite Elo")
        return -400.0 * math.log10(1.0 / s - 1.0)


def standard_error_elo(games: int) -> float:
    return ELO_SD_PER_GAME / math.sqrt(games)


def from_validated(verdict: mv.RunVerdict, expected_games: int, candidate: str) -> MatchResult:
    """The counts of a match that match_validation accepted as complete with exactly `expected_games` games.

    Raises NotValidEvidence otherwise, naming the reason. `candidate` names the engine whose side is wanted and is required:
    the first engine of the Score line must be it, so that the sides cannot be swapped silently (a Score line from the
    production side would turn a deficit into an apparent gain)."""
    if not candidate:
        raise NotValidEvidence("the candidate engine name is required, so that the side of the Score line is checked")
    if not verdict.success or verdict.score is None:
        raise NotValidEvidence(verdict.describe())
    engine, wins, losses, draws = verdict.score
    result = MatchResult(wins, losses, draws)
    if result.games != expected_games:
        raise NotValidEvidence(f"{result.games} games, expected {expected_games}")
    if engine != candidate:
        raise NotValidEvidence(f"the Score line is from '{engine}', expected the candidate '{candidate}'")
    return result


@dataclass(frozen=True)
class Verdict:
    passed: bool
    detail: str


def null_match_verdict(result: MatchResult, games: int = NULL_GAMES, tolerance_pp: float = NULL_TOLERANCE_PP) -> Verdict:
    if result.games != games:
        raise NotValidEvidence(f"{result.games} games, expected {games}")
    deviation_pp = (result.score - 0.5) * 100.0
    ok = abs(deviation_pp) <= tolerance_pp + 1e-9  # 526 of 1,000 is exactly +2.6 and must not fail on rounding
    return Verdict(ok, f"score {result.score * 100:.2f} percent ({deviation_pp:+.2f} points from 50, limit {tolerance_pp} points) "
                       f"over {result.games} games: {result.wins} wins, {result.losses} losses, {result.draws} draws")


def defect_confirmation_verdict(defective_vs_production: MatchResult) -> Verdict:
    """The planted defect must show as a deficit of at least 3.5 standard errors over the 100 confirmation games."""
    r = defective_vs_production
    if r.games != CONFIRM_GAMES:
        raise NotValidEvidence(f"{r.games} games, expected {CONFIRM_GAMES}")
    need = CONFIRM_STANDARD_ERRORS * standard_error_elo(CONFIRM_GAMES)
    deficit = -r.elo
    return Verdict(deficit >= need, f"defect deficit {deficit:.1f} Elo over {r.games} games, needs at least {need:.1f} "
                                    f"({CONFIRM_STANDARD_ERRORS} standard errors)")


def planted_defect_verdict(defect_deficit_elo: float, end_vs_production: MatchResult) -> Verdict:
    """`defect_deficit_elo` is the confirmed deficit of the defective build (positive). The end vector is the
    tuner's result; its 400-game match against production must show at least half of the defect recovered and a score within
    2 standard errors of equal or better."""
    if defect_deficit_elo <= 0:
        raise NotValidEvidence("the defect deficit must be positive")
    r = end_vs_production
    if r.games != END_GAMES:
        raise NotValidEvidence(f"{r.games} games, expected {END_GAMES}")
    end_elo = r.elo
    recovered = defect_deficit_elo + end_elo
    need = RECOVERED_FRACTION * defect_deficit_elo
    floor = -END_STANDARD_ERRORS * standard_error_elo(END_GAMES)
    ok_recovery = recovered >= need
    ok_floor = end_elo >= floor
    return Verdict(ok_recovery and ok_floor,
                   f"end vector {end_elo:+.1f} Elo against production over {r.games} games; recovered {recovered:.1f} of "
                   f"{defect_deficit_elo:.1f} (needs {need:.1f}, {'met' if ok_recovery else 'not met'}); floor {floor:.1f} "
                   f"({'met' if ok_floor else 'not met'})")


def engine_args_differences(a: Sequence[str], b: Sequence[str]) -> List[str]:
    """What differs between the `-engine` argument lists of the two sides of a null match, ignoring `name=`.
    An empty list means both sides are started identically (same command, jar and parameter file, or none)."""
    strip = lambda args: [x for x in args if not x.startswith("name=")]  # noqa: E731
    a, b = strip(a), strip(b)
    if a == b:
        return []
    out = [f"side A has '{x}' and side B has no such argument" for x in a if x not in b]
    out += [f"side B has '{x}' and side A has no such argument" for x in b if x not in a]
    return out or ["the arguments are in a different order"]


def _validate(log: str, pgn: str, games: int, candidate: str) -> MatchResult:
    verdict = mv.classify_files(log, pgn, games)
    return from_validated(verdict, games, candidate)


def main(argv: Optional[Sequence[str]] = None) -> int:
    # The match sizes are the pre-registered constants of this module and have no command line option, so a run cannot
    # lower them. Tests that need a small fixture patch the module constants, which is the only way to change them.
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="stage", required=True)
    n = sub.add_parser("null")
    n.add_argument("--log", required=True)
    n.add_argument("--pgn", required=True)
    n.add_argument("--candidate", required=True, help="Engine name whose side of the Score line is scored.")
    d = sub.add_parser("planted")
    d.add_argument("--confirm-log", required=True)
    d.add_argument("--confirm-pgn", required=True)
    d.add_argument("--end-log", required=True)
    d.add_argument("--end-pgn", required=True)
    d.add_argument("--confirm-candidate", required=True, help="Engine name of the defective build in the confirmation match.")
    d.add_argument("--end-candidate", required=True, help="Engine name of the end vector in the 400-game match.")
    args = p.parse_args(argv)
    try:
        if args.stage == "null":
            verdict = null_match_verdict(_validate(args.log, args.pgn, NULL_GAMES, args.candidate), NULL_GAMES)
        else:
            confirmed = _validate(args.confirm_log, args.confirm_pgn, CONFIRM_GAMES, args.confirm_candidate)
            confirm = defect_confirmation_verdict(confirmed)
            print(("PASS " if confirm.passed else "FAIL ") + "defect confirmation: " + confirm.detail)
            if not confirm.passed:
                return 1
            end = _validate(args.end_log, args.end_pgn, END_GAMES, args.end_candidate)
            verdict = planted_defect_verdict(-confirmed.elo, end)
    except NotValidEvidence as e:
        print(f"NOT VALID EVIDENCE: {e}")
        return 2
    print(("PASS " if verdict.passed else "FAIL ") + verdict.detail)
    return 0 if verdict.passed else 1


if __name__ == "__main__":
    sys.exit(main())
