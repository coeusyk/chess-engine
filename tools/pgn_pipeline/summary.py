"""Per-engine results, advantage conversion, defensive recovery, phase and time summaries for any Cute Chess PGN.

The names in a PGN decide who is who (`NEW`/`OLD` in an SPRT, `Vex` and an engine id in an external match, a name with spaces
in a manual game), so every figure is keyed by player name and nothing here assumes Vex is one of the sides. Evaluation based
figures use only games whose annotations are inferred to be mover relative (`annotation_perspective == verified_mover_at_ply`;
the flag name is historical, the perspective is inferred from the PGN's tags and then cross-checked against the results per
source, never independently verified). All of it is observed from the PGN, never a confirmed defect, the same standard as
`collect_diagnostics`.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .analysis import classify_phase, result_to_white_score
from .archive import ReplayedGame, ReplayedPly, side_to_move

MATE_CP = 10_000
PHASES = ("opening", "middlegame", "endgame")
STRONG_CP = 300


def _own_cp(p: ReplayedPly) -> Optional[int]:
    if p.score_val is None:
        return None
    if p.score_kind == "cp":
        return p.score_val
    if p.score_kind == "mate" and p.score_val != 0:
        return MATE_CP if p.score_val > 0 else -MATE_CP
    return None


SUSPECT_MIN_STRONG_PLIES = 20
SUSPECT_MAX_SHARE = 0.65


def _suspect_sources(games: Sequence[ReplayedGame], include_quarantined: bool) -> Dict[str, Dict[str, Any]]:
    """Sources whose scores do not behave like mover relative ones. `verified_mover_at_ply` is inferred from the PGN's tags
    (a `TimeControl` tag means Cute Chess), and a White relative file with that tag would pass. Mover relative scores agree with
    the result on strong plies of decisive games almost always, White relative ones about half the time, so a source that falls
    under SUSPECT_MAX_SHARE over at least SUSPECT_MIN_STRONG_PLIES is left out of every evaluation figure. A source with fewer
    strong plies cannot be checked and keeps its inferred flag."""
    tally: Dict[str, List[int]] = defaultdict(lambda: [0, 0])
    for g in games:
        if g.duplicate_of is not None or (g.quarantined and not include_quarantined):
            continue
        white_score = result_to_white_score(g.result)
        if white_score not in (0.0, 1.0) or g.annotation_perspective != "verified_mover_at_ply":
            continue
        for p in g.plies:
            cp = _own_cp(p)
            if cp is None or abs(cp) < STRONG_CP:
                continue
            points = white_score if side_to_move(p.fen_before) == "w" else 1.0 - white_score
            tally[g.source_relpath][0] += 1
            tally[g.source_relpath][1] += int((cp > 0) == (points == 1.0))
    return {
        src: {"strong_plies": n, "agreeing": a, "share": round(a / n, 4)}
        for src, (n, a) in sorted(tally.items()) if n >= SUSPECT_MIN_STRONG_PLIES and a / n < SUSPECT_MAX_SHARE
    }


def _median(sorted_values: Sequence[float]) -> float:
    n = len(sorted_values)
    return sorted_values[n // 2] if n % 2 else (sorted_values[n // 2 - 1] + sorted_values[n // 2]) / 2


def _p95(sorted_values: Sequence[float]) -> float:
    return sorted_values[max(0, math.ceil(0.95 * len(sorted_values)) - 1)]


def _first_sustained(own: Sequence[Tuple[ReplayedPly, int]], keep, sustain: int) -> Optional[ReplayedPly]:
    """The first ply of the first run of `sustain` consecutive own scored moves that all satisfy `keep`."""
    run: List[ReplayedPly] = []
    for p, cp in own:
        run = run + [p] if keep(cp) else []
        if len(run) == sustain:
            return run[0]
    return None


def _underreport(samples: Sequence[Tuple[int, Optional[int], Optional[int], Any]], opponent_ahead_cp: int) -> Optional[Dict[str, Any]]:
    """How much less deficit an engine reports than its opponent does, over the pairs where the opponent's own score is at
    least `opponent_ahead_cp`. Positive means a smaller reported deficit. Search depths ride along because a deeper opponent
    can see a threat earlier without the evaluation being wrong, so the figure alone never names a cause."""
    if not samples:
        return None
    gaps = sorted(s[0] for s in samples)
    own_d = [s[1] for s in samples if s[1] is not None]
    opp_d = [s[2] for s in samples if s[2] is not None]
    return {
        "opponent_ahead_cp": opponent_ahead_cp,
        "pairs": len(samples), "games": len({s[3] for s in samples}),
        "mean_cp": round(sum(gaps) / len(gaps)), "median_cp": _median(gaps),
        "share_at_least_100cp": round(sum(1 for g in gaps if g >= 100) / len(gaps), 4),
        "mean_own_depth": round(sum(own_d) / len(own_d), 1) if own_d else None,
        "mean_opponent_depth": round(sum(opp_d) / len(opp_d), 1) if opp_d else None,
    }


def _blank() -> Dict[str, Any]:
    return {
        "games": 0, "wins": 0, "draws": 0, "losses": 0, "unfinished": 0, "points": 0.0,
        "as_white": {"games": 0, "points": 0.0}, "as_black": {"games": 0, "points": 0.0},
        "losses_by_termination": Counter(),
        "advantage_conversion": {"games": 0, "won": 0, "drawn": 0, "lost": 0},
        "defensive_recovery": {"games": 0, "won": 0, "drawn": 0, "lost": 0},
        "losses_scored": 0, "losses_without_prior_deficit": 0,
        "deficit_onset_phase_in_losses": Counter(), "lead_phase_in_non_wins": Counter(),
        "eval_drops": Counter(),
        "times": [], "phase_times": defaultdict(list),
        "underreport": [],  # (own cp + opponent cp, own depth, opponent depth, game key) for pairs where the opponent is ahead
    }


def summarize(
    games: Sequence[ReplayedGame],
    *,
    advantage_cp: int = 200,
    sustain_plies: int = 3,
    drop_cp: int = 150,
    opponent_ahead_cp: int = 100,
    include_quarantined: bool = False,
) -> Dict[str, Any]:
    acc: Dict[str, Dict[str, Any]] = defaultdict(_blank)
    pairs: Dict[Tuple[str, str], Dict[str, Any]] = {}
    agree: Dict[str, List[int]] = defaultdict(lambda: [0, 0])  # dialect -> [strong plies, agreeing plies]
    suspect = _suspect_sources(games, include_quarantined)

    for g in games:
        if g.duplicate_of is not None or (g.quarantined and not include_quarantined):
            continue
        white_score = result_to_white_score(g.result)
        verified = g.annotation_perspective == "verified_mover_at_ply" and g.source_relpath not in suspect
        pair = (min(g.white, g.black), max(g.white, g.black))
        h2h = pairs.setdefault(pair, {"a": pair[0], "b": pair[1], "games": 0, "unfinished": 0, "a_points": 0.0, "b_points": 0.0})
        h2h["games"] += 1
        if white_score is None:
            h2h["unfinished"] += 1

        for side, name in (("w", g.white), ("b", g.black)):
            e = acc[name]
            e["games"] += 1
            e["as_white" if side == "w" else "as_black"]["games"] += 1
            if white_score is None:
                e["unfinished"] += 1
                points = None
            else:
                points = white_score if side == "w" else 1.0 - white_score
                e["points"] += points
                e["as_white" if side == "w" else "as_black"]["points"] += points
                e["wins" if points == 1.0 else "draws" if points == 0.5 else "losses"] += 1
                if points == 0.0:
                    e["losses_by_termination"][g.termination_category] += 1

            own: List[Tuple[ReplayedPly, int]] = []
            prev_cp: Optional[int] = None
            for p in g.plies:
                if side_to_move(p.fen_before) != side:
                    continue
                phase = classify_phase(p.ply, p.piece_count)
                if p.time_s is not None:
                    e["times"].append(p.time_s)
                    e["phase_times"][phase].append(p.time_s)
                cp = _own_cp(p) if verified else None
                if cp is None:
                    continue
                own.append((p, cp))
                if prev_cp is not None and abs(prev_cp) < MATE_CP and abs(cp) < MATE_CP and cp - prev_cp <= -drop_cp:
                    e["eval_drops"][phase] += 1
                prev_cp = cp
                if points in (0.0, 1.0) and abs(cp) >= STRONG_CP:  # a draw cannot confirm or contradict a sign
                    agree[g.dialect][0] += 1
                    agree[g.dialect][1] += int((cp > 0) == (points == 1.0))

            if verified:
                # Each own move paired with the opponent's reply. The two scores describe the same position one move apart,
                # so own + opponent is how much less deficit this engine reports than its opponent's own score implies.
                for a, b in zip(g.plies, g.plies[1:]):
                    if side_to_move(a.fen_before) != side or a.score_kind != "cp" or b.score_kind != "cp":
                        continue
                    if a.score_val is None or b.score_val is None or b.score_val < opponent_ahead_cp:
                        continue
                    if abs(a.score_val) >= MATE_CP or abs(b.score_val) >= MATE_CP:
                        continue  # some engines print a mate as a huge centipawn score (+327.26), which is not a deficit to compare
                    e["underreport"].append((a.score_val + b.score_val, a.depth, b.depth, (g.source_relpath, g.game_index)))

            if points is None or not own:
                continue
            lead = _first_sustained(own, lambda c: c >= advantage_cp, sustain_plies)
            deficit = _first_sustained(own, lambda c: c <= -advantage_cp, sustain_plies)
            outcome = "won" if points == 1.0 else "drawn" if points == 0.5 else "lost"
            if lead is not None:
                e["advantage_conversion"]["games"] += 1
                e["advantage_conversion"][outcome] += 1
                if points < 1.0:
                    e["lead_phase_in_non_wins"][classify_phase(lead.ply, lead.piece_count)] += 1
            if deficit is not None:
                e["defensive_recovery"]["games"] += 1
                e["defensive_recovery"][outcome] += 1
            if points == 0.0:
                e["losses_scored"] += 1
                if deficit is None:
                    e["losses_without_prior_deficit"] += 1
                else:
                    e["deficit_onset_phase_in_losses"][classify_phase(deficit.ply, deficit.piece_count)] += 1

        if white_score is not None:
            a_is_white = g.white == pair[0]
            a_points = white_score if a_is_white else 1.0 - white_score
            h2h["a_points"] += a_points
            h2h["b_points"] += 1.0 - a_points

    engines: Dict[str, Any] = {}
    for name in sorted(acc):
        e = acc[name]
        times = sorted(e["times"])
        engines[name] = {
            "games": e["games"], "wins": e["wins"], "draws": e["draws"], "losses": e["losses"],
            "unfinished": e["unfinished"], "points": e["points"],
            "as_white": e["as_white"], "as_black": e["as_black"],
            "losses_by_termination": dict(sorted(e["losses_by_termination"].items())),
            "advantage_conversion": e["advantage_conversion"],
            "defensive_recovery": e["defensive_recovery"],
            "losses_scored": e["losses_scored"],
            "losses_without_prior_deficit": e["losses_without_prior_deficit"],
            "deficit_onset_phase_in_losses": dict(sorted(e["deficit_onset_phase_in_losses"].items())),
            "lead_phase_in_non_wins": dict(sorted(e["lead_phase_in_non_wins"].items())),
            "own_eval_drops_by_phase": {ph: e["eval_drops"][ph] for ph in PHASES},
            "deficit_underreport": _underreport(e["underreport"], opponent_ahead_cp),
            "time_per_move_s": {
                "moves": len(times),
                "mean": round(sum(times) / len(times), 4), "median": round(_median(times), 4),
                "p95": round(_p95(times), 4), "max": times[-1],
                "share_up_to_10ms": round(sum(1 for t in times if t <= 0.01) / len(times), 4),
            } if times else None,
            "mean_time_per_move_by_phase_s": {
                ph: round(sum(v) / len(v), 4) for ph in PHASES if (v := e["phase_times"].get(ph))
            },
        }

    return {
        "schema": "pgn-engine-summary/1",
        "parameters": {"advantage_cp": advantage_cp, "sustain_plies": sustain_plies, "drop_cp": drop_cp, "opponent_ahead_cp": opponent_ahead_cp},
        "note": "Observed from PGN annotations. A sustained run is sustain_plies consecutive own scored moves at or beyond advantage_cp.",
        "engines": engines,
        "head_to_head": [pairs[k] for k in sorted(pairs)],
        "perspective_suspect_sources": suspect,
        "perspective_check": {
            d: {"strong_plies": n, "agreeing": a, "share": round(a / n, 4)} for d, (n, a) in sorted(agree.items()) if n
        },
    }
