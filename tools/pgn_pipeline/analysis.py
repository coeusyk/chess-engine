"""Coverage statistics and history-sensitive PGN diagnostics (#181)."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .archive import ReplayedGame, ReplayedPly, fen4_of, fen6_of, side_to_move

STANDARD_START_FEN4 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"


def mover_to_white_cp(score_val: int, fen_before: str) -> int:
    """Convert mover-relative score (side-to-move of `fen_before`) to White-relative cp."""
    return score_val if side_to_move(fen_before) == "w" else -score_val


def result_to_white_score(result: str) -> Optional[float]:
    if result == "1-0":
        return 1.0
    if result == "0-1":
        return 0.0
    if result == "1/2-1/2":
        return 0.5
    return None


def classify_phase(ply_num: int, piece_count: int) -> str:
    if ply_num <= 20 and piece_count >= 24:
        return "opening"
    if piece_count <= 12:
        return "endgame"
    return "middlegame"


@dataclass
class CoverageSummary:
    opening_rows: List[Dict[str, Any]]
    phase_rows: List[Dict[str, Any]]
    piece_count_histogram: Dict[str, int]
    termination_breakdown: Dict[str, int]
    result_breakdown: Dict[str, int]
    engine_identities: List[str]
    natural_vs_adjudicated: Dict[str, Dict[str, int]]


def compute_coverage(games: Sequence[ReplayedGame], include_quarantined: bool = False) -> CoverageSummary:
    active_games = [
        g for g in games
        if g.duplicate_of is None and (include_quarantined or not g.quarantined)
    ]
    opening_groups: Dict[str, Dict[str, Any]] = {}
    phase_plies: Dict[str, int] = Counter()
    phase_fens: Dict[str, set] = defaultdict(set)
    phase_pieces: Dict[str, List[int]] = defaultdict(list)
    piece_hist: Counter = Counter()
    term_counts: Counter = Counter()
    result_counts: Counter = Counter()
    engines: set = set()
    nat_vs_adj: Dict[str, Counter] = {"natural": Counter(), "adjudication": Counter()}

    for g in active_games:
        engines.add(g.white)
        engines.add(g.black)
        term_counts[g.termination_category] += 1
        result_counts[g.result] += 1
        if g.termination_category in nat_vs_adj:
            nat_vs_adj[g.termination_category][g.result] += 1

        open_key = fen4_of(g.start_fen)
        label = g.meta.get("Opening", g.meta.get("ECO", ""))
        if open_key not in opening_groups:
            opening_groups[open_key] = {
                "opening_key": open_key,
                "opening_label": label,
                "count": 0,
                "white_wins": 0,
                "draws": 0,
                "black_wins": 0,
                "unfinished": 0,
                "natural_count": 0,
                "adjudicated_count": 0,
                "excluded_termination_count": 0,
                "result_sum": 0.0,
                "decisive_or_draw_count": 0,
                "length_sum": 0,
            }
        grp = opening_groups[open_key]
        grp["count"] += 1
        grp["length_sum"] += len(g.plies)
        if g.result == "1-0":
            grp["white_wins"] += 1
        elif g.result == "0-1":
            grp["black_wins"] += 1
        elif g.result == "1/2-1/2":
            grp["draws"] += 1
        else:
            grp["unfinished"] += 1
        ws = result_to_white_score(g.result)
        if ws is not None:
            grp["result_sum"] += ws
            grp["decisive_or_draw_count"] += 1
        if g.termination_category == "natural":
            grp["natural_count"] += 1
        elif g.termination_category == "adjudication":
            grp["adjudicated_count"] += 1
        elif g.termination_category in ("time_forfeit", "rules_infraction", "abandoned", "unterminated"):
            grp["excluded_termination_count"] += 1

        for p in g.plies:
            phase = classify_phase(p.ply, p.piece_count)
            phase_plies[phase] += 1
            phase_fens[phase].add(fen4_of(p.fen_after))
            phase_pieces[phase].append(p.piece_count)
            piece_hist[str(p.piece_count)] += 1

    opening_rows = []
    for k in sorted(opening_groups):
        grp = opening_groups[k]
        denom = grp["decisive_or_draw_count"]
        opening_rows.append({
            "opening_key": grp["opening_key"],
            "opening_label": grp["opening_label"],
            "count": grp["count"],
            "white_wins": grp["white_wins"],
            "draws": grp["draws"],
            "black_wins": grp["black_wins"],
            "unfinished": grp["unfinished"],
            "natural_count": grp["natural_count"],
            "adjudicated_count": grp["adjudicated_count"],
            "excluded_termination_count": grp["excluded_termination_count"],
            "avg_result": round(grp["result_sum"] / denom, 4) if denom else "",
            "avg_length_plies": round(grp["length_sum"] / grp["count"], 1),
        })

    phase_rows = []
    for phase in ("opening", "middlegame", "endgame"):
        pcs = phase_pieces[phase]
        phase_rows.append({
            "phase": phase,
            "ply_count": phase_plies[phase],
            "unique_fen4_count": len(phase_fens[phase]),
            "piece_count_min": min(pcs) if pcs else 0,
            "piece_count_max": max(pcs) if pcs else 0,
        })

    return CoverageSummary(
        opening_rows=opening_rows,
        phase_rows=phase_rows,
        piece_count_histogram={k: piece_hist[k] for k in sorted(piece_hist, key=int)},
        termination_breakdown=dict(sorted(term_counts.items())),
        result_breakdown=dict(sorted(result_counts.items())),
        engine_identities=sorted(engines),
        natural_vs_adjudicated={
            cat: dict(sorted(cnt.items())) for cat, cnt in nat_vs_adj.items()
        },
    )


def collect_diagnostics(
    games: Sequence[ReplayedGame],
    *,
    advantage_cp: int = 200,
    moderate_advantage_cp: int = 100,
    eval_gap_threshold_cp: int = 200,
    include_quarantined: bool = False,
    optional_sf_eval_fn: Optional[Callable[[ReplayedGame, ReplayedPly], Optional[int]]] = None,
) -> Dict[str, Any]:
    """Emit history-sensitive observed diagnostics strictly separated from confirmed defects."""
    events: List[Dict[str, Any]] = []
    telemetry = {
        "sub10ms_plies_total": 0,
        "sub10ms_with_mate_score": 0,
        "sub10ms_by_player": Counter(),
        "ambiguous_perspective_games": 0,
        "missing_annotation_plies": 0,
        "time_only_plies": 0,
        "score_verified_plies": 0,
    }

    for g in games:
        if g.duplicate_of is not None or (g.quarantined and not include_quarantined):
            continue

        verified = g.annotation_perspective == "verified_mover_at_ply"
        if g.annotation_perspective == "ambiguous_perspective":
            telemetry["ambiguous_perspective_games"] += 1

        # Track per-side state when annotations have verified mover-relative perspective
        best_cp_by_side: Dict[str, int] = {"w": -100_000, "b": -100_000}
        saw_mate_by_side: Dict[str, Optional[int]] = {"w": None, "b": None}
        mate_reported_by_side: Dict[str, bool] = {"w": False, "b": False}
        had_sub10ms_mate: Dict[str, bool] = {"w": False, "b": False}
        moves_so_far: List[str] = []

        for p in g.plies:
            moves_so_far.append(p.uci)
            mover = side_to_move(p.fen_before)
            player = g.white if mover == "w" else g.black

            if p.score_kind in ("cp", "mate"):
                telemetry["score_verified_plies" if verified else "missing_annotation_plies"] += 1
            elif p.score_kind == "time_only":
                telemetry["time_only_plies"] += 1
            else:
                telemetry["missing_annotation_plies"] += 1

            is_fast = p.time_s is not None and p.time_s <= 0.01
            if is_fast:
                telemetry["sub10ms_plies_total"] += 1
                telemetry["sub10ms_by_player"][player] += 1
                if p.score_kind == "mate":
                    telemetry["sub10ms_with_mate_score"] += 1
                    had_sub10ms_mate[mover] = True

            if verified and p.score_val is not None:
                if p.score_kind == "mate" and p.score_val > 0:
                    mate_reported_by_side[mover] = True
                    prev_m = saw_mate_by_side[mover]
                    if prev_m is not None and p.score_val >= prev_m + 2:
                        events.append({
                            "diagnostic_type": "observed_mate_conversion_failure",
                            "classification_tier": "observed_anomaly",
                            "reason": "mate_distance_rebounded",
                            "source_file": g.source_relpath,
                            "game_index": g.game_index,
                            "ply": p.ply,
                            "player": player,
                            "side": mover,
                            "start_fen": g.start_fen,
                            "moves_uci": list(moves_so_far),
                            "fen_before": p.fen_before,
                            "game_result": g.result,
                            "termination_category": g.termination_category,
                            "annotation_perspective": g.annotation_perspective,
                            "prev_mate_moves": prev_m,
                            "curr_mate_moves": p.score_val,
                            "fast_move_context": is_fast,
                        })
                    saw_mate_by_side[mover] = p.score_val
                    best_cp_by_side[mover] = 10_000
                elif p.score_kind == "cp":
                    if p.score_val > best_cp_by_side[mover]:
                        best_cp_by_side[mover] = p.score_val
                    if saw_mate_by_side[mover] is not None and p.ply > 20:
                        events.append({
                            "diagnostic_type": "observed_mate_conversion_failure",
                            "classification_tier": "observed_anomaly",
                            "reason": "mate_dropped_to_cp",
                            "source_file": g.source_relpath,
                            "game_index": g.game_index,
                            "ply": p.ply,
                            "player": player,
                            "side": mover,
                            "start_fen": g.start_fen,
                            "moves_uci": list(moves_so_far),
                            "fen_before": p.fen_before,
                            "game_result": g.result,
                            "termination_category": g.termination_category,
                            "annotation_perspective": g.annotation_perspective,
                            "prev_mate_moves": saw_mate_by_side[mover],
                            "curr_cp": p.score_val,
                            "fast_move_context": is_fast,
                        })
                        saw_mate_by_side[mover] = None

                    side_failed_to_win = (mover == "w" and g.result != "1-0") or (mover == "b" and g.result != "0-1")
                    thresh = min(advantage_cp, moderate_advantage_cp) if moderate_advantage_cp > 0 else advantage_cp
                    if g.result in ("1-0", "0-1", "1/2-1/2") and p.ply > 20 and p.score_val >= thresh and side_failed_to_win:
                        severity = "substantial" if p.score_val >= advantage_cp else "moderate"
                        events.append({
                            "diagnostic_type": "observed_eval_outcome_divergence",
                            "classification_tier": "observed_anomaly",
                            "severity": severity,
                            "source_file": g.source_relpath,
                            "game_index": g.game_index,
                            "ply": p.ply,
                            "player": player,
                            "side": mover,
                            "start_fen": g.start_fen,
                            "moves_uci": list(moves_so_far),
                            "fen_before": p.fen_before,
                            "game_result": g.result,
                            "termination_category": g.termination_category,
                            "annotation_perspective": g.annotation_perspective,
                            "mover_cp": p.score_val,
                            "vex_mover_cp": p.score_val,  # legacy name, kept for existing consumers: it is the mover's score whoever moved
                            "fast_move_context": is_fast,
                        })

                if optional_sf_eval_fn is not None and p.score_kind == "cp" and p.ply > 20:
                    sf_white_cp = optional_sf_eval_fn(g, p)
                    if sf_white_cp is not None:
                        vex_white_cp = mover_to_white_cp(p.score_val, p.fen_before)
                        if abs(vex_white_cp - sf_white_cp) >= eval_gap_threshold_cp:
                            events.append({
                                "diagnostic_type": "observed_eval_disagreement",
                                "classification_tier": "observed_eval_disagreement",
                                "note": "Reference disagreement is diagnostic context only, not an eval target or confirmed defect.",
                                "source_file": g.source_relpath,
                                "game_index": g.game_index,
                                "ply": p.ply,
                                "player": player,
                                "side": mover,
                                "start_fen": g.start_fen,
                                "moves_uci": list(moves_so_far),
                                "fen_before": p.fen_before,
                                "engine_white_cp": vex_white_cp,
                                "vex_white_cp": vex_white_cp,  # legacy name, see mover_cp above
                                "sf_white_cp": sf_white_cp,
                                "signed_gap_cp": vex_white_cp - sf_white_cp,
                                "game_result": g.result,
                            })

            if verified and (p.rep_count >= 2 or "threefold" in p.flags or "rep_draw" in p.flags) and g.result == "1/2-1/2":
                advantaged = [s for s in ("w", "b") if best_cp_by_side[s] >= advantage_cp or mate_reported_by_side[s]]
                if advantaged:
                    events.append({
                        "diagnostic_type": "observed_repetition_after_advantage",
                        "classification_tier": "observed_anomaly",
                        "source_file": g.source_relpath,
                        "game_index": g.game_index,
                        "ply": p.ply,
                        "advantaged_sides": advantaged,
                        "rep_count": p.rep_count,
                        "flags": list(p.flags),
                        "start_fen": g.start_fen,
                        "moves_uci": list(moves_so_far),
                        "fen_before": p.fen_before,
                        "fen_after": p.fen_after,
                        "game_result": g.result,
                        "termination_category": g.termination_category,
                        "annotation_perspective": g.annotation_perspective,
                        "fast_move_context": any(had_sub10ms_mate[s] for s in advantaged) or is_fast,
                    })

        if verified and g.result in ("1-0", "0-1", "1/2-1/2"):
            for s in ("w", "b"):
                won = (s == "w" and g.result == "1-0") or (s == "b" and g.result == "0-1")
                if mate_reported_by_side[s] and not won:
                    events.append({
                        "diagnostic_type": "observed_mate_conversion_failure",
                        "classification_tier": "observed_anomaly",
                        "reason": "reported_mate_without_win",
                        "source_file": g.source_relpath,
                        "game_index": g.game_index,
                        "ply": len(g.plies),
                        "player": g.white if s == "w" else g.black,
                        "side": s,
                        "start_fen": g.start_fen,
                        "moves_uci": list(moves_so_far),
                        "fen_before": g.plies[-1].fen_before if g.plies else g.start_fen,
                        "game_result": g.result,
                        "termination_category": g.termination_category,
                        "annotation_perspective": g.annotation_perspective,
                        "fast_move_context": had_sub10ms_mate[s],
                    })

    by_type = Counter(e["diagnostic_type"] for e in events)
    telemetry_out = dict(telemetry)
    telemetry_out["sub10ms_by_player"] = dict(sorted(telemetry["sub10ms_by_player"].items()))
    return {
        "events": events,
        "summary": {
            "total_events": len(events),
            "by_type": dict(sorted(by_type.items())),
            "classification_note": "All findings from PGN or optional Stockfish deltas are observed anomalies/telemetry, never confirmed defects.",
            "timing_telemetry": telemetry_out,
        },
    }
