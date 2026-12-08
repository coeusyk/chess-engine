"""Separate reference-search cache, layered corpus dedup, and quiet/blunder extractors (#181)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .analysis import mover_to_white_cp, result_to_white_score
from .archive import ReplayedGame, ReplayedPly, fen4_of, fen6_of, side_to_move

EXCLUDED_TUNING_TERMINATIONS = frozenset({"time_forfeit", "rules_infraction", "abandoned", "unterminated", "unknown"})


class ReferenceEvalCache:
    """Reference-search cache strictly separated from corpus deduplication.

    Never accepts bare FEN4 keys: callers must declare `history_mode="fen6"` (for
    history-free static reference lookups) or `history_mode="full_history"` (for
    complete `start_fen + moves_uci` lookups), paired with full engine identity,
    effective options, and fixed search budget.
    """

    def __init__(self, engine_binary_sha256: str, engine_uci_id: str,
                 effective_options: Sequence[Tuple[str, str]], search_budget: str) -> None:
        self.engine_binary_sha256 = engine_binary_sha256
        self.engine_uci_id = engine_uci_id
        self.effective_options = tuple(sorted((k, str(v)) for k, v in effective_options))
        self.search_budget = search_budget
        self._store: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0

    def _make_key(self, history_mode: str, fen_or_start: str, moves_uci: Sequence[str] = ()) -> Tuple[Any, ...]:
        if history_mode not in ("fen6", "full_history"):
            raise ValueError(f"Unsupported history_mode {history_mode!r}; bare fen4 caching is forbidden")
        if history_mode == "fen6" and moves_uci:
            raise ValueError("fen6 cache key must not carry non-empty moves_uci; use history_mode='full_history'")
        norm_fen = fen6_of(fen_or_start) if history_mode == "fen6" else fen_or_start.strip()
        return (
            history_mode,
            norm_fen,
            tuple(moves_uci),
            self.engine_binary_sha256,
            self.engine_uci_id,
            self.effective_options,
            self.search_budget,
        )

    def get_or_eval(
        self,
        *,
        history_mode: str,
        fen_or_start: str,
        moves_uci: Sequence[str] = (),
        eval_fn: Callable[[], Dict[str, Any]],
    ) -> Dict[str, Any]:
        key = self._make_key(history_mode, fen_or_start, moves_uci)
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        val = eval_fn()
        self._store[key] = val
        return val

    def stats(self) -> Dict[str, Any]:
        return {
            "engine_binary_sha256": self.engine_binary_sha256,
            "engine_uci_id": self.engine_uci_id,
            "effective_options": [list(item) for item in self.effective_options],
            "search_budget": self.search_budget,
            "entries": len(self._store),
            "hits": self.hits,
            "misses": self.misses,
        }


def _outcome_bucket(result: str) -> Optional[str]:
    if result == "1-0":
        return "wins"
    if result == "0-1":
        return "losses"
    if result == "1/2-1/2":
        return "draws"
    return None


@dataclass
class QuietExtractionResult:
    epd_lines: List[str] = field(default_factory=list)
    sf_csv_rows: List[str] = field(default_factory=list)
    distribution_records: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


def extract_quiet_corpus(
    games: Sequence[ReplayedGame],
    *,
    sampling_mode: str = "all-outcomes",
    conflict_policy: str = "aggregate-mean",
    deduplicate: bool = True,
    exclude_adjudicated: bool = False,
    skip_open_plies: int = 20,
    min_quiet_plies: int = 4,
    min_ply_gap: int = 2,
    max_per_game: int = 12,
    max_abs_eval_cp: int = 500,
    blunder_threshold_cp: int = 150,
    sf_eval_fn: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None,
    position_key_fn: Optional[Callable[[str], str]] = None,
) -> QuietExtractionResult:
    """Extract quiet game-outcome EPD (loadEpd) and optional separate SF CSV (loadCsv).

    `position_key_fn` maps a ply's fen4 to the identity the positions are grouped, deduplicated and emitted under
    (None keeps the raw fen4). The corpus builder passes the en passant normaliser so two spellings of one position
    share a record and its outcome counts."""
    if sampling_mode not in ("all-outcomes", "draw-only"):
        raise ValueError(f"Unknown sampling_mode: {sampling_mode}")
    if conflict_policy not in ("aggregate-mean", "keep-per-game", "drop-conflicts"):
        raise ValueError(f"Unknown conflict_policy: {conflict_policy}")

    excluded_by_reason: Dict[str, int] = {
        "quarantined": 0,
        "duplicate_game": 0,
        "ineligible_termination": 0,
        "adjudicated_excluded": 0,
        "sampling_mode_filtered": 0,
    }
    within_game_repeats_collapsed = 0
    candidate_observations: List[Tuple[str, str, str, str, str]] = []  # (fen4, fen6, result, term_cat, game_id)
    piece_hist: Dict[int, int] = {}
    contributing_games = 0

    for g in games:
        if g.quarantined:
            excluded_by_reason["quarantined"] += 1
            continue
        if g.duplicate_of is not None:
            excluded_by_reason["duplicate_game"] += 1
            continue
        if g.result not in ("1-0", "0-1", "1/2-1/2") or g.termination_category in EXCLUDED_TUNING_TERMINATIONS:
            excluded_by_reason["ineligible_termination"] += 1
            continue
        if exclude_adjudicated and g.termination_category == "adjudication":
            excluded_by_reason["adjudicated_excluded"] += 1
            continue
        if sampling_mode == "draw-only" and g.result != "1/2-1/2":
            excluded_by_reason["sampling_mode_filtered"] += 1
            continue

        seen_in_game = set()
        quiet_streak = 0
        taken_this_game = 0
        last_taken_ply = -1000
        game_uid = f"{g.source_relpath}#game-{g.game_index}"

        for p in g.plies:
            is_promo = len(p.uci) == 5
            if p.is_capture or p.is_check or is_promo:
                quiet_streak = 0
            else:
                quiet_streak += 1

            if (
                p.ply <= skip_open_plies
                or quiet_streak < min_quiet_plies
                or p.piece_count > 32
                or "checkmate" in p.flags
                or "stalemate" in p.flags
                or (p.ply - last_taken_ply) < min_ply_gap
                or taken_this_game >= max_per_game
            ):
                continue

            f4 = fen4_of(p.fen_after)
            if position_key_fn is not None:
                f4 = position_key_fn(f4)
            if f4 in seen_in_game:
                within_game_repeats_collapsed += 1
                continue

            if sf_eval_fn is not None:
                ev_after = sf_eval_fn(p.fen_after)
                if ev_after is None or ev_after["is_mate"] or abs(ev_after["white_cp"]) > max_abs_eval_cp:
                    continue
                ev_before = sf_eval_fn(p.fen_before)
                if ev_before is not None:
                    if ev_before["is_mate"]:
                        continue
                    if abs(ev_after["white_cp"] - ev_before["white_cp"]) >= blunder_threshold_cp:
                        continue

            seen_in_game.add(f4)
            f6 = fen6_of(p.fen_after)
            if position_key_fn is not None:
                f6 = " ".join([f4] + f6.split()[4:])      # the clocks stay, the position fields follow the key
            candidate_observations.append((f4, f6, g.result, g.termination_category, game_uid))
            piece_hist[p.piece_count] = piece_hist.get(p.piece_count, 0) + 1
            taken_this_game += 1
            last_taken_ply = p.ply

        if taken_this_game > 0:
            contributing_games += 1

    grouped: Dict[str, Dict[str, Any]] = {}
    for f4, f6, res, term_cat, game_uid in candidate_observations:
        if f4 not in grouped:
            grouped[f4] = {
                "fen4": f4,
                "representative_fen6": f6,
                "wins": 0,
                "draws": 0,
                "losses": 0,
                "natural_count": 0,
                "adjudicated_count": 0,
                "observations": [],
            }
        entry = grouped[f4]
        entry[_outcome_bucket(res)] += 1
        if term_cat == "natural":
            entry["natural_count"] += 1
        elif term_cat == "adjudication":
            entry["adjudicated_count"] += 1
        entry["observations"].append((res, term_cat, game_uid))

    epd_lines: List[str] = []
    sf_csv_rows: List[str] = ["fen,sf_cp,game_result"]
    distributions: List[Dict[str, Any]] = []
    conflicting_fen4_count = 0
    conflicts_dropped = 0

    for f4 in sorted(grouped):
        entry = grouped[f4]
        total = entry["wins"] + entry["draws"] + entry["losses"]
        mean_out = (entry["wins"] * 1.0 + entry["draws"] * 0.5) / total
        distinct_outcomes = sum(1 for c in (entry["wins"], entry["draws"], entry["losses"]) if c > 0)
        has_conflict = distinct_outcomes > 1
        if has_conflict:
            conflicting_fen4_count += 1

        dist_rec = {
            "fen4": f4,
            "representative_fen6": entry["representative_fen6"],
            "total": total,
            "wins": entry["wins"],
            "draws": entry["draws"],
            "losses": entry["losses"],
            "empirical_mean_outcome": round(mean_out, 6),
            "natural_count": entry["natural_count"],
            "adjudicated_count": entry["adjudicated_count"],
            "has_conflicting_outcomes": has_conflict,
            # Which games observed this position, so a caller can split by game or opening without re-parsing.
            "game_uids": [uid for _, _, uid in entry["observations"]],
        }
        distributions.append(dist_rec)

        if not deduplicate:
            for res, _, _ in entry["observations"]:
                epd_lines.append(f'{f4} c9 "{res}";')
        elif conflict_policy == "drop-conflicts":
            if has_conflict:
                conflicts_dropped += 1
            else:
                only_res = entry["observations"][0][0]
                epd_lines.append(f'{f4} c9 "{only_res}";')
        elif conflict_policy == "keep-per-game":
            for res, _, _ in entry["observations"]:
                epd_lines.append(f'{f4} c9 "{res}";')
        else:  # aggregate-mean: equal 1/N per-FEN weight, preserving conflicting outcome ratios
            if not has_conflict:
                only_res = entry["observations"][0][0]
                epd_lines.append(f'{f4} c9 "{only_res}";')
            else:
                epd_lines.append(f"{f4} [{mean_out:.6f}]")

        if sf_eval_fn is not None and not (deduplicate and conflict_policy == "drop-conflicts" and has_conflict):
            ev = sf_eval_fn(entry["representative_fen6"])
            if ev is not None and not ev["is_mate"] and abs(ev["white_cp"]) <= max_abs_eval_cp:
                sf_csv_rows.append(f'"{f4}",{ev["white_cp"]},{mean_out:.6f}')

    outcome_counts = {"1-0": 0, "1/2-1/2": 0, "0-1": 0}
    for _, _, res, _, _ in candidate_observations:
        outcome_counts[res] += 1

    weighting_notes = {
        "aggregate-mean": "Equal 1/M weight per unique FEN4; conflicting independent games preserve empirical (W + 0.5*D)/N mean in [outcome] bracketed format.",
        "keep-per-game": "Equal weight per independent contributing game; repeats within a single game are collapsed to 1 before emission.",
        "drop-conflicts": "Equal weight per unambiguous FEN4; FEN4s with conflicting independent game outcomes are omitted from EPD but retained in outcome_distributions.jsonl.",
    }

    return QuietExtractionResult(
        epd_lines=epd_lines,
        sf_csv_rows=sf_csv_rows if (sf_eval_fn is not None and len(sf_csv_rows) > 1) else [],
        distribution_records=distributions,
        metrics={
            "sampling_mode": sampling_mode,
            "conflict_policy": conflict_policy,
            "aggregation_weighting_semantics": weighting_notes[conflict_policy],
            "deduplicate": deduplicate,
            "exclude_adjudicated": exclude_adjudicated,
            "contributing_games": contributing_games,
            "candidate_observations": len(candidate_observations),
            "unique_fen4_count": len(grouped),
            "within_game_repeats_collapsed": within_game_repeats_collapsed,
            "conflicting_fen4_count": conflicting_fen4_count,
            "conflicts_dropped": conflicts_dropped,
            "emitted_epd_lines": len(epd_lines),
            "emitted_sf_csv_rows": max(0, len(sf_csv_rows) - 1) if sf_eval_fn is not None else 0,
            "excluded_games": excluded_by_reason,
            "selection_bias_metrics": {
                "raw_observation_outcomes": outcome_counts,
                "piece_count_histogram": {str(k): piece_hist[k] for k in sorted(piece_hist)},
            },
        },
    )


def extract_pre_blunders(
    games: Sequence[ReplayedGame],
    *,
    skip_open_plies: int = 20,
    blunder_threshold_cp: int = 150,
    include_quarantined: bool = False,
    sf_eval_fn: Optional[Callable[[ReplayedGame, str, Sequence[str], bool], Optional[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """Extract history-preserving pre-blunder candidates (`observed_poor_move` only)."""
    records: List[Dict[str, Any]] = []
    epd_lines: List[str] = []

    for g in games:
        if g.duplicate_of is not None or (g.quarantined and not include_quarantined):
            continue
        verified = g.annotation_perspective == "verified_mover_at_ply"
        moves_prefix: List[str] = []
        last_cp_by_side: Dict[str, Optional[int]] = {"w": None, "b": None}
        prev_rep_count = 1

        for p in g.plies:
            mover = side_to_move(p.fen_before)
            rep_sensitive = (
                prev_rep_count >= 2
                or p.rep_count >= 2
                or bool(set(p.flags) & {"threefold", "rep_draw"})
            )
            if p.ply > skip_open_plies:
                if sf_eval_fn is not None:
                    ev_before = sf_eval_fn(g, p.fen_before, tuple(moves_prefix), rep_sensitive)
                    ev_after = sf_eval_fn(g, p.fen_after, tuple(moves_prefix + [p.uci]), rep_sensitive)
                    if (
                        ev_before is not None
                        and ev_after is not None
                        and not ev_before["is_mate"]
                        and not ev_after["is_mate"]
                    ):
                        mb = ev_before["white_cp"] if mover == "w" else -ev_before["white_cp"]
                        ma = ev_after["white_cp"] if mover == "w" else -ev_after["white_cp"]
                        swing = ma - mb
                        if swing <= -blunder_threshold_cp:
                            f4 = fen4_of(p.fen_before)
                            records.append({
                                "classification_tier": "observed_poor_move",
                                "oracle_source": "stockfish_reference",
                                "source_file": g.source_relpath,
                                "game_index": g.game_index,
                                "ply": p.ply,
                                "san": p.san,
                                "uci": p.uci,
                                "side": mover,
                                "player": g.white if mover == "w" else g.black,
                                "start_fen": g.start_fen,
                                "moves_uci_before": list(moves_prefix),
                                "fen_before": p.fen_before,
                                "sf_before_mover_cp": mb,
                                "sf_after_mover_cp": ma,
                                "swing_cp": swing,
                                "game_result": g.result,
                                "termination_category": g.termination_category,
                            })
                            epd_lines.append(f"{f4} ; sf_drop {swing}; game_result {g.result}; ply {p.ply};")
                elif verified and p.score_kind == "cp" and p.score_val is not None:
                    prev_cp = last_cp_by_side[mover]
                    if prev_cp is not None and (p.score_val - prev_cp) <= -blunder_threshold_cp:
                        swing = p.score_val - prev_cp
                        f4 = fen4_of(p.fen_before)
                        records.append({
                            "classification_tier": "observed_poor_move",
                            "oracle_source": "pgn_self_eval",
                            "source_file": g.source_relpath,
                            "game_index": g.game_index,
                            "ply": p.ply,
                            "san": p.san,
                            "uci": p.uci,
                            "side": mover,
                            "player": g.white if mover == "w" else g.black,
                            "start_fen": g.start_fen,
                            "moves_uci_before": list(moves_prefix),
                            "fen_before": p.fen_before,
                            "pgn_prev_mover_cp": prev_cp,
                            "pgn_curr_mover_cp": p.score_val,
                            "swing_cp": swing,
                            "game_result": g.result,
                            "termination_category": g.termination_category,
                        })
                        epd_lines.append(f"{f4} ; pgn_drop {swing}; game_result {g.result}; ply {p.ply};")

            if verified and p.score_kind == "cp" and p.score_val is not None:
                last_cp_by_side[mover] = p.score_val
            elif verified and p.score_kind == "mate":
                last_cp_by_side[mover] = None
            prev_rep_count = p.rep_count
            moves_prefix.append(p.uci)

    return {"records": records, "epd_lines": epd_lines}
