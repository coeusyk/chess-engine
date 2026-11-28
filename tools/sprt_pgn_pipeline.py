#!/usr/bin/env python3
"""Cross-platform SPRT and manual PGN post-processing pipeline (#181).

Reuses `engine-core/.../PgnReplayer.java` for legal SAN replay and board/history
flags, `tools/match_validation.py` for Cute Chess match-evidence quarantine, and
`tools/uci_driver.py` for optional deterministic Stockfish reference labeling.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

_TOOLS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TOOLS_DIR.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import uci_driver as ud  # noqa: E402
from pgn_pipeline.analysis import collect_diagnostics, compute_coverage  # noqa: E402
from pgn_pipeline.archive import (  # noqa: E402
    ReplayedGame,
    ReplayedPly,
    load_archive,
    resolve_engine_jar,
    resolve_java,
    run_pgn_replayer,
    sha256_bytes,
    side_to_move,
)
from pgn_pipeline.extraction import (  # noqa: E402
    ReferenceEvalCache,
    extract_pre_blunders,
    extract_quiet_corpus,
)

DEFAULT_MODES = ("validate", "stats", "diagnostics", "quiet-corpus", "blunder-corpus", "all")


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def _csv_text(fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue()


def _jsonl_text(records: Sequence[Dict[str, Any]]) -> str:
    if not records:
        return ""
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in records)


def _sf_to_white_eval(result: ud.LabelResult, target_fen: str) -> Dict[str, Any]:
    if result.eval_mate is not None:
        return {"is_mate": True, "white_cp": 0, "eval_mate": result.eval_mate}
    assert result.eval_cp is not None
    white_cp = result.eval_cp if side_to_move(target_fen) == "w" else -result.eval_cp
    return {"is_mate": False, "white_cp": white_cp, "eval_mate": None}


def run_pipeline(
    args: argparse.Namespace,
    *,
    replay_fn: Optional[Callable[[Path], Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    pgn_dirs = [Path(p) for p in (args.pgn_dir or [])]
    pgn_files = [Path(p) for p in (args.pgn_file or [])]
    if not pgn_dirs and not pgn_files:
        pgn_dirs = [_TOOLS_DIR / "results"]

    base_dir = Path(args.base_dir) if args.base_dir else _REPO_ROOT
    out_dir = Path(args.out_dir) if args.out_dir else (_TOOLS_DIR / "output" / "pgn-pipeline")

    if replay_fn is None:
        engine_jar = resolve_engine_jar(Path(args.engine_jar) if args.engine_jar else None, _REPO_ROOT)
        java_cmd = resolve_java(args.java)
        replay_fn = lambda pgn_path: run_pgn_replayer(pgn_path, engine_jar, java_cmd)  # noqa: E731

    archive = load_archive(
        pgn_dirs,
        pgn_files,
        base_dir,
        replay_fn=replay_fn,
        include_quarantined=args.include_quarantined,
    )

    modes = (
        {"validate", "stats", "diagnostics", "quiet-corpus", "blunder-corpus"}
        if args.mode == "all"
        else {args.mode}
    )

    sf_path: Optional[Path] = None
    sf_engine: Optional[ud.UciEngine] = None
    sf_config: Optional[ud.StockfishLabelConfig] = None
    sf_cache: Optional[ReferenceEvalCache] = None

    def _respawn_sf_engine() -> None:
        nonlocal sf_engine
        if sf_path is None or sf_config is None:
            return
        if sf_engine is not None:
            try:
                sf_engine.close()
            except Exception:
                pass
        sf_engine = ud.UciEngine(sf_path, options=sf_config.effective_options())
        sf_engine.start()
        if sf_cache is not None and (
            (sf_engine.engine_binary_sha256 or "") != sf_cache.engine_binary_sha256
            or (sf_engine.uci_id_name or "unknown") != sf_cache.engine_uci_id
        ):
            raise RuntimeError("Stockfish identity changed after timeout")

    if args.stockfish:
        sf_path = Path(args.stockfish)
        sf_config = ud.StockfishLabelConfig(
            engine_path=sf_path,
            depth=args.sf_depth if args.sf_nodes is None else None,
            nodes=args.sf_nodes,
            timeout_seconds=args.sf_timeout_seconds,
        )
        _respawn_sf_engine()
        assert sf_engine is not None
        sf_cache = ReferenceEvalCache(
            engine_binary_sha256=sf_engine.engine_binary_sha256 or "",
            engine_uci_id=sf_engine.uci_id_name or "unknown",
            effective_options=sf_config.effective_options(),
            search_budget=sf_config.go_command(),
        )

    outputs: Dict[str, str] = {}
    summary: Dict[str, Any] = {
        "schema": "sprt-pgn-pipeline/2",
        "mode": args.mode,
        "dry_run": bool(args.dry_run),
        "inputs": [
            {
                "relpath": r.relpath,
                "sha256": r.sha256,
                "duplicate_of": r.duplicate_of,
                "sibling_log": r.sibling_log_relpath,
                "validation_state": r.validation_state,
                "quarantined": r.quarantined,
                "engine_revisions": r.engine_revisions,
                "games_parsed": r.games_parsed,
                "games_skipped": r.games_skipped,
            }
            for r in archive.source_reports
        ],
        "deduplication_summary": {
            "duplicate_files": archive.duplicate_files,
            "duplicate_games": archive.duplicate_games,
            "independent_identical_move_games": archive.independent_identical_move_games,
            "malformed_skipped_games": len(archive.skipped_games),
        },
        "quarantine_count": len(archive.quarantine_records),
        "games_total": len([
            g for g in archive.games
            if g.duplicate_of is None and (args.include_quarantined or not g.quarantined)
        ]),
    }

    try:
        def eval_fen6(target_fen: str) -> Optional[Dict[str, Any]]:
            if sf_engine is None or sf_config is None or sf_cache is None:
                return None

            def _do() -> Dict[str, Any]:
                assert sf_engine is not None and sf_config is not None
                try:
                    res = sf_engine.evaluate(target_fen, sf_config)
                    return _sf_to_white_eval(res, target_fen)
                except ud.EngineTimeoutError:
                    _respawn_sf_engine()
                    return {"error": True}
                except ud.EngineProtocolError:
                    return {"error": True}

            cached = sf_cache.get_or_eval(history_mode="fen6", fen_or_start=target_fen, eval_fn=_do)
            return None if cached.get("error") else cached

        def eval_with_optional_history(
            game: ReplayedGame, target_fen: str, moves_seq: Sequence[str], rep_sensitive: bool
        ) -> Optional[Dict[str, Any]]:
            if sf_engine is None or sf_config is None or sf_cache is None:
                return None
            if rep_sensitive and moves_seq:
                def _do_hist() -> Dict[str, Any]:
                    assert sf_engine is not None and sf_config is not None
                    try:
                        res = sf_engine.evaluate(game.start_fen, sf_config, moves=moves_seq)
                        return _sf_to_white_eval(res, target_fen)
                    except ud.EngineTimeoutError:
                        _respawn_sf_engine()
                        return {"error": True}
                    except ud.EngineProtocolError:
                        return {"error": True}

                cached = sf_cache.get_or_eval(
                    history_mode="full_history",
                    fen_or_start=game.start_fen,
                    moves_uci=moves_seq,
                    eval_fn=_do_hist,
                )
                return None if cached.get("error") else cached
            return eval_fen6(target_fen)

        validation_report = {
            "source_reports": summary["inputs"],
            "quarantined": archive.quarantine_records,
            "skipped_games": [
                {"source_relpath": s.source_relpath, "game_index": s.game_index, "reason": s.reason}
                for s in archive.skipped_games
            ],
        }
        outputs["validation_report.json"] = json.dumps(validation_report, indent=2, sort_keys=True) + "\n"
        if archive.quarantine_records:
            outputs["quarantine_report.json"] = json.dumps(archive.quarantine_records, indent=2, sort_keys=True) + "\n"

        if "stats" in modes or "validate" in modes:
            cov = compute_coverage(archive.games, include_quarantined=args.include_quarantined)
            summary["coverage"] = {
                "distinct_openings": len(cov.opening_rows),
                "engine_identities": cov.engine_identities,
                "result_breakdown": cov.result_breakdown,
                "termination_breakdown": cov.termination_breakdown,
                "natural_vs_adjudicated": cov.natural_vs_adjudicated,
                "piece_count_histogram": cov.piece_count_histogram,
            }
            if "stats" in modes:
                outputs["sprt_opening_stats.csv"] = _csv_text(
                    [
                        "opening_key", "opening_label", "count", "white_wins", "draws", "black_wins",
                        "unfinished", "natural_count", "adjudicated_count", "excluded_termination_count",
                        "avg_result", "avg_length_plies",
                    ],
                    cov.opening_rows,
                )
                outputs["phase_coverage.csv"] = _csv_text(
                    ["phase", "ply_count", "unique_fen4_count", "piece_count_min", "piece_count_max"],
                    cov.phase_rows,
                )

        if "diagnostics" in modes:
            diag_sf_fn: Optional[Callable[[ReplayedGame, ReplayedPly], Optional[int]]] = None
            if sf_engine is not None:
                def _diag_sf(g: ReplayedGame, p: ReplayedPly) -> Optional[int]:
                    ev = eval_fen6(p.fen_before)
                    return None if ev is None or ev["is_mate"] else ev["white_cp"]
                diag_sf_fn = _diag_sf
            diag = collect_diagnostics(
                archive.games,
                advantage_cp=args.advantage_cp,
                moderate_advantage_cp=args.moderate_advantage_cp,
                eval_gap_threshold_cp=args.eval_gap_threshold_cp,
                include_quarantined=args.include_quarantined,
                optional_sf_eval_fn=diag_sf_fn,
            )
            summary["diagnostics"] = diag["summary"]
            outputs["pgn_diagnostics.jsonl"] = _jsonl_text(diag["events"])
            outputs["pgn_diagnostics_summary.json"] = json.dumps(diag["summary"], indent=2, sort_keys=True) + "\n"

        if "quiet-corpus" in modes:
            qres = extract_quiet_corpus(
                archive.games,
                sampling_mode=args.sampling_mode,
                conflict_policy=args.conflict_policy,
                deduplicate=args.deduplicate,
                exclude_adjudicated=args.exclude_adjudicated,
                skip_open_plies=args.skip_open_plies,
                min_quiet_plies=args.min_quiet_plies,
                min_ply_gap=args.min_ply_gap,
                max_per_game=args.max_per_game,
                max_abs_eval_cp=args.max_abs_eval_cp,
                blunder_threshold_cp=args.blunder_threshold_cp,
                sf_eval_fn=eval_fen6 if sf_engine is not None else None,
            )
            summary["quiet_corpus"] = qres.metrics
            outputs["quiet-outcomes-sprt.epd"] = "".join(line + "\n" for line in qres.epd_lines)
            outputs["outcome_distributions.jsonl"] = _jsonl_text(qres.distribution_records)
            if qres.sf_csv_rows:
                outputs["quiet-sf-sprt.csv"] = "".join(line + "\n" for line in qres.sf_csv_rows)

        if "blunder-corpus" in modes:
            bres = extract_pre_blunders(
                archive.games,
                skip_open_plies=args.skip_open_plies,
                blunder_threshold_cp=args.blunder_threshold_cp,
                include_quarantined=args.include_quarantined,
                sf_eval_fn=eval_with_optional_history if sf_engine is not None else None,
            )
            summary["blunder_corpus"] = {
                "record_count": len(bres["records"]),
                "oracle": "stockfish_reference" if sf_engine is not None else "pgn_self_eval",
            }
            outputs["pre_blunders.jsonl"] = _jsonl_text(bres["records"])
            outputs["pre_blunders.epd"] = "".join(line + "\n" for line in bres["epd_lines"])

        if sf_cache is not None:
            summary["reference_cache"] = sf_cache.stats()

        summary["output_hashes"] = {
            name: sha256_bytes(content.encode("utf-8"))
            for name, content in sorted(outputs.items())
        }
        manifest_text = json.dumps(summary, indent=2, sort_keys=True) + "\n"
        outputs["manifest.json"] = manifest_text
        if args.manifest_out and not args.dry_run:
            _atomic_write_text(Path(args.manifest_out), manifest_text)

        if not args.dry_run:
            for name, content in outputs.items():
                _atomic_write_text(out_dir / name, content)
    finally:
        if sf_engine is not None:
            sf_engine.close()

    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cross-platform SPRT & manual PGN post-processing pipeline (#181).")
    p.add_argument("--mode", choices=DEFAULT_MODES, required=True)
    p.add_argument("--pgn-dir", action="append", default=None, help="Directory scanned recursively for .pgn files.")
    p.add_argument("--pgn-file", action="append", default=None, help="Explicit .pgn file to include.")
    p.add_argument("--base-dir", default=None, help="Root for deterministic relative input labels.")
    p.add_argument("--engine-jar", default=None, help="engine-uci JAR used solely to invoke PgnReplayer.")
    p.add_argument("--java", default=None, help="Java executable override.")
    p.add_argument("--out-dir", default=None, help="Output directory (never points at tools/quiet-labeled.epd).")
    p.add_argument("--manifest-out", default=None, help="Optional extra path to write manifest.json.")
    p.add_argument("--stockfish", default=None, help="Optional Stockfish UCI binary for reference evaluations.")
    p.add_argument("--sf-depth", type=int, default=16, help="Fixed Stockfish depth when --sf-nodes is omitted.")
    p.add_argument("--sf-nodes", type=int, default=None, help="Fixed Stockfish node budget (overrides --sf-depth).")
    p.add_argument("--sf-timeout-seconds", type=float, default=30.0)
    p.add_argument("--sampling-mode", choices=("all-outcomes", "draw-only"), default="all-outcomes")
    p.add_argument("--conflict-policy", choices=("aggregate-mean", "keep-per-game", "drop-conflicts"),
                   default="aggregate-mean")
    p.add_argument("--deduplicate", dest="deduplicate", action="store_true", default=True)
    p.add_argument("--no-deduplicate", dest="deduplicate", action="store_false")
    p.add_argument("--exclude-adjudicated", action="store_true", default=False)
    p.add_argument("--include-quarantined", action="store_true", default=False)
    p.add_argument("--skip-open-plies", type=int, default=20)
    p.add_argument("--min-quiet-plies", type=int, default=4)
    p.add_argument("--min-ply-gap", type=int, default=2)
    p.add_argument("--max-per-game", type=int, default=12)
    p.add_argument("--blunder-threshold-cp", type=int, default=150)
    p.add_argument("--max-abs-eval-cp", type=int, default=500)
    p.add_argument("--advantage-cp", type=int, default=200)
    p.add_argument("--moderate-advantage-cp", type=int, default=100)
    p.add_argument("--eval-gap-threshold-cp", type=int, default=200)
    p.add_argument("--dry-run", action="store_true", default=False)
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    summary = run_pipeline(args)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
