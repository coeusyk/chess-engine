#!/usr/bin/env python3
"""Representative Classical tuning corpus from archived Vex self-play PGNs, with leakage controls.

A thin layer over the #181 pipeline (`pgn_pipeline`): replay, match-evidence quarantine, duplicate files, duplicate
games, engine-revision recovery and the quiet-position extractor are all reused. This adds what a tuning corpus
needs on top: reserved confirmation archives, a split by opening group (every game from one opening lands in one
split), position-level exact and colour-mirrored leakage removal, and a provenance record per position.

    classical_corpus.py reserve --runs RUNS.json --root NAME=DIR ... --out RESERVATION.json
    classical_corpus.py build   --runs RUNS.json --root NAME=DIR ... --reservation RESERVATION.json --out-dir DIR

RUNS.json lists `{"id", "root", "path", "role"}` with `path` relative to the named root and `role` either `train`
or `confirm`. A run whose run folder holds no manifest the pipeline can read may carry `engine_identity`
(`commit`, `jar_sha256`, `sides`, `evidence`). It is applied only when the pipeline recovered no identity from a readable
manifest (a recovered one wins, and a disagreement stops the build). The run folder's launcher record must then give the
claimed jar hash for every listed engine side (`new`, `old`). The commit and the evidence go into every provenance row of
that source. `reserve` runs first and records the SHA-256 and game count of every confirmation archive before any
training row exists. `build` refuses to run if a reserved archive is among the training inputs, by id or by hash,
and never uses reserved games to build training rows. The confirmation archives are extracted separately and have
every position that also occurs in the training corpus (exact or mirrored) removed, so they stay an independent check.

A position's key is its FEN4 with an en passant square kept only when a legal capture can use it
(`position_identity.py`). Positions are grouped, deduplicated and written under that exact normalised key, so a position
reached by a double push and the same position reached without one are one row. The mirror-reduced key (the smaller of
the key and its colour mirror) is used only for the split grouping and the confirmation overlap removal. A position and
its mirror image that fall in the same split are both kept, so such pairs remain inside a split (20 in train of the
2026-12-08 build).

Provenance kept per position: the games that observed it (source archive and game index), how many outcomes were
natural and how many were Cute Chess adjudications, and the engine revisions recovered for each source archive.
`data/quiet-labeled.epd` is never read or written, and no output path may point at it.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from pgn_pipeline.archive import (  # noqa: E402
    ReplayedGame, fen4_of, load_archive, resolve_engine_jar, resolve_java, run_pgn_replayer, sha256_file,
)
from pgn_pipeline.extraction import extract_quiet_corpus  # noqa: E402
from position_identity import canonical_key, mirror_fen4, normalise_ep  # noqa: E402,F401

SPLITS = ("train", "validation", "test")
TRAIN_PCT, VALIDATION_PCT = 80, 10
EXTRACT_ARGS = dict(sampling_mode="all-outcomes", conflict_policy="aggregate-mean", deduplicate=True,
                    exclude_adjudicated=False, position_key_fn=normalise_ep)


def split_of(opening: str, seed: int) -> str:
    """Deterministic split of an opening group, so every game from one opening shares it."""
    bucket = int(hashlib.sha256(f"{seed}:{opening}".encode("ascii")).hexdigest()[:8], 16) % 100
    return "train" if bucket < TRAIN_PCT else "validation" if bucket < TRAIN_PCT + VALIDATION_PCT else "test"


def game_uid(g: ReplayedGame) -> str:
    return f"{g.source_relpath}#game-{g.game_index}"


def epd_line(record: Dict[str, Any]) -> str:
    """The same line the extractor emits for one unique position under the aggregate-mean policy."""
    f4 = record["fen4"]
    if not record["has_conflicting_outcomes"]:
        result = "1-0" if record["wins"] else "0-1" if record["losses"] else "1/2-1/2"
        return f'{f4} c9 "{result}";'
    return f"{f4} [{record['empirical_mean_outcome']:.6f}]"


ADMITTED_QUARANTINE_STATE = "INTERRUPTED"


def admitted_sources(reports: Sequence[Any]) -> frozenset:
    """Quarantined sources whose finished games may still be used: only an INTERRUPTED run (an owner-terminated
    run whose finished games are intact). INVALID_EVIDENCE (missing, duplicate, contradictory or unparseable
    evidence) and OVERRUN never qualify."""
    return frozenset(r.relpath for r in reports if r.validation_state == ADMITTED_QUARANTINE_STATE)


def partition(games: Sequence[ReplayedGame], seed: int, admitted_quarantine_sources: frozenset = frozenset(),
              **extract_kwargs: Any) -> Dict[str, Any]:
    """Extract quiet positions from `games` and split them with the leakage controls. Pure, no file access.

    Games from a source the #181 match-evidence check quarantined are left out unless the source is listed in
    `admitted_quarantine_sources` (see `admitted_sources`). From an admitted source only a game with a decided result
    is used. Individual abandoned, unterminated and forfeited games are always left out by the extractor itself."""
    # The extractor skips games flagged quarantined, so an admitted one is un-flagged for it. The manifest still
    # counts quarantined games from the original list.
    decided = ("1-0", "0-1", "1/2-1/2")
    usable = [dataclasses.replace(g, quarantined=False) if g.quarantined else g
              for g in games
              if g.duplicate_of is None
              and (not g.quarantined or (g.source_relpath in admitted_quarantine_sources and g.result in decided))]
    extraction = extract_quiet_corpus(usable, **{**EXTRACT_ARGS, **extract_kwargs})
    opening_of = {game_uid(g): fen4_of(g.start_fen) for g in usable}

    by_canonical: Dict[str, List[Dict[str, Any]]] = {}
    for record in extraction.distribution_records:
        record["splits"] = sorted({split_of(opening_of[u], seed) for u in record["game_uids"]})
        by_canonical.setdefault(canonical_key(record["fen4"]), []).append(record)

    rows: Dict[str, List[Dict[str, Any]]] = {name: [] for name in SPLITS}
    dropped_cross_split = dropped_mirror_cross_split = 0
    for records in by_canonical.values():
        splits = {s for r in records for s in r["splits"]}
        if len(splits) > 1:
            # Either one position seen from openings in different splits, or a position and its mirror image
            # landing in different splits. Neither may sit on both sides of a split, so the group is dropped.
            if any(len(r["splits"]) > 1 for r in records):
                dropped_cross_split += len(records)
            else:
                dropped_mirror_cross_split += len(records)
            continue
        rows[next(iter(splits))].extend(records)
    for name in SPLITS:
        rows[name].sort(key=lambda r: r["fen4"])
    return {"rows": rows, "extraction": extraction, "openings": len(set(opening_of.values())),
            "dropped_cross_split": dropped_cross_split, "dropped_mirror_cross_split": dropped_mirror_cross_split}


def remove_training_overlap(confirm_records: List[Dict[str, Any]], training_fen4: set) -> Tuple[List[Dict[str, Any]], int]:
    """Confirmation positions that also occur in training, exactly or mirrored, are removed. Returns (kept, removed)."""
    training_keys = {canonical_key(f) for f in training_fen4}
    kept = [r for r in confirm_records if canonical_key(r["fen4"]) not in training_keys]
    return kept, len(confirm_records) - len(kept)


def sibling_engine_identity(pgn_path: Path) -> Dict[str, str]:
    """SHA-256 of every engine jar kept beside the PGN, plus the jar hash a launcher recorded for each engine side
    (`launcher-provenance.json`, key `recorded:<side>:<file>` with side `new` or `old`), for run folders whose
    manifests the pipeline cannot read. A commit is never taken from the launcher record: it names the launcher
    script, not the engine."""
    found = {jar.name: sha256_file(jar) for jar in sorted(pgn_path.parent.glob("*.jar"))}
    record = pgn_path.parent / "launcher-provenance.json"
    if record.is_file():
        engines = json.loads(record.read_text(encoding="utf-8-sig")).get("engines", {})
        for side, engine in sorted(engines.items()):
            if engine.get("file") and engine.get("sha256"):
                found[f"recorded:{side}:{engine['file']}"] = engine["sha256"]
    return found


def claimed_identity(run: Dict[str, Any], jars: Dict[str, str]) -> Dict[str, Any]:
    """The engine identity a runs.json entry states for a source whose run folder has no manifest the pipeline reads.
    `sides` names the engine sides the games were played by (`new`, `old`). Each must have its jar hash recorded by the
    run folder's own launcher record and equal to the claimed one, so a claim cannot name a jar that was not played."""
    claim = run["engine_identity"]
    for side in claim["sides"]:
        recorded = {h for k, h in jars.items() if k.startswith(f"recorded:{side}:")}
        if recorded != {claim["jar_sha256"]}:
            raise SystemExit(f"run {run['id']}: the run folder does not record the claimed jar hash {claim['jar_sha256']} "
                             f"for the {side} engine (it records {sorted(recorded) or 'nothing'})")
    return {"status": "recorded_in_runs_json", "control_commit": claim["commit"],
            "control_jar_sha256": claim["jar_sha256"], "sides": list(claim["sides"]), "evidence": claim["evidence"]}


def resolve_identity(run: Dict[str, Any], pipeline: Dict[str, Any], jars: Dict[str, str]) -> Dict[str, Any]:
    """The engine identity of a source. A manifest the pipeline recovered wins: a runs.json claim then only has to agree
    with it, and any disagreement stops the build. The claim is applied only when the pipeline recovered nothing."""
    if pipeline.get("status") == "recovered":
        claim = run["engine_identity"]
        commits = {v for k, v in pipeline.items() if k.endswith("_commit") and v}
        hashes = {v for k, v in pipeline.items() if k.endswith("_jar_sha256") and v}
        if (commits and claim["commit"] not in commits) or (hashes and claim["jar_sha256"] not in hashes):
            raise SystemExit(f"run {run['id']}: engine_identity disagrees with the identity the run folder's manifest records")
        return pipeline
    return claimed_identity(run, jars)


def termination_counts(games: Sequence[ReplayedGame]) -> Dict[str, int]:
    return dict(sorted(Counter(g.termination_category for g in games).items()))


def _load_runs(runs_path: Path) -> List[Dict[str, str]]:
    runs = json.loads(runs_path.read_text(encoding="ascii"))["runs"]
    for run in runs:
        if run["role"] not in ("train", "confirm"):
            raise SystemExit(f"run {run['id']}: role must be train or confirm")
    return runs


def _roots(pairs: Sequence[str]) -> Dict[str, Path]:
    return {name: Path(directory) for name, directory in (p.split("=", 1) for p in pairs)}


def _archive_path(run: Dict[str, str], roots: Dict[str, Path]) -> Path:
    return roots[run["root"]] / run["path"]


def _count_games(path: Path) -> int:
    with open(path, encoding="utf-8", errors="replace") as fh:
        return sum(1 for line in fh if line.startswith("[Result "))


def cmd_reserve(args: argparse.Namespace) -> int:
    roots = _roots(args.root)
    reserved = []
    for run in _load_runs(args.runs):
        if run["role"] == "confirm":
            path = _archive_path(run, roots)
            reserved.append({"id": run["id"], "sha256": sha256_file(path), "games": _count_games(path)})
    if not reserved:
        raise SystemExit("no confirm runs listed")
    args.out.write_text(json.dumps({"reserved_before_training_data_construction": reserved}, indent=2) + "\n",
                        encoding="ascii")
    print(json.dumps(reserved, indent=2))
    return 0


def _replayed(paths: List[Path], root_of: Dict[Path, Path], engine_jar: Path, java: str):
    games: List[ReplayedGame] = []
    reports = []
    for path in paths:
        archive = load_archive([], [path], root_of[path], replay_fn=lambda p: run_pgn_replayer(p, engine_jar, java))
        games.extend(archive.games)
        reports.extend(archive.source_reports)
    seen: Dict[str, str] = {}
    unique: List[ReplayedGame] = []
    duplicates = 0
    for g in games:
        if g.game_fingerprint in seen:
            duplicates += 1
            continue
        seen[g.game_fingerprint] = game_uid(g)
        unique.append(g)
    return unique, reports, duplicates


def cmd_build(args: argparse.Namespace) -> int:
    roots = _roots(args.root)
    runs = _load_runs(args.runs)
    reservation = json.loads(args.reservation.read_text(encoding="ascii"))["reserved_before_training_data_construction"]
    reserved_ids = {r["id"] for r in reservation}
    reserved_shas = {r["sha256"] for r in reservation}
    train_runs = [r for r in runs if r["role"] == "train"]
    confirm_runs = [r for r in runs if r["role"] == "confirm"]
    if {r["id"] for r in confirm_runs} != reserved_ids:
        raise SystemExit("the confirm runs do not match the reservation")
    for run in train_runs:
        if run["id"] in reserved_ids or sha256_file(_archive_path(run, roots)) in reserved_shas:
            raise SystemExit(f"training input {run['id']} is a reserved confirmation archive")
    if args.out_dir.exists() or "quiet-labeled" in str(args.out_dir):
        raise SystemExit("out-dir must be new and must not be the original corpus")

    jar = resolve_engine_jar(Path(args.engine_jar) if args.engine_jar else None, _TOOLS_DIR.parent)
    java = resolve_java(args.java)
    train_paths = [_archive_path(r, roots) for r in train_runs]
    confirm_paths = [_archive_path(r, roots) for r in confirm_runs]
    root_of = {_archive_path(r, roots): roots[r["root"]] for r in runs}
    root_of_path = {str(_archive_path(r, roots).relative_to(roots[r["root"]])): _archive_path(r, roots) for r in runs}

    train_games, train_reports, train_dups = _replayed(train_paths, root_of, jar, java)
    confirm_games, confirm_reports, confirm_dups = _replayed(confirm_paths, root_of, jar, java)
    admitted = admitted_sources(train_reports + confirm_reports) if args.admit_interrupted else frozenset()
    result = partition(train_games, args.seed, admitted_quarantine_sources=admitted)
    training_fen4 = {r["fen4"] for rows in result["rows"].values() for r in rows}
    training_fen4 |= {r["fen4"] for r in result["extraction"].distribution_records}

    confirm = partition(confirm_games, args.seed, admitted_quarantine_sources=admitted)
    confirm_all = [r for rows in confirm["rows"].values() for r in rows]
    confirm_kept, confirm_removed = remove_training_overlap(confirm_all, training_fen4)

    revisions = {rep.relpath: {"pipeline": rep.engine_revisions,
                               "jars": sibling_engine_identity(root_of_path[rep.relpath])}
                 for rep in train_reports + confirm_reports}
    for run in runs:
        if "engine_identity" in run:
            path = _archive_path(run, roots)
            rel = str(path.relative_to(roots[run["root"]]))
            revisions[rel] = {"pipeline": resolve_identity(run, revisions[rel]["pipeline"], revisions[rel]["jars"]),
                              "jars": revisions[rel]["jars"]}
    args.out_dir.mkdir(parents=True)

    def write(name: str, records: List[Dict[str, Any]]) -> None:
        (args.out_dir / f"{name}.epd").write_text("".join(epd_line(r) + "\n" for r in records), encoding="ascii")
        with open(args.out_dir / f"{name}.provenance.jsonl", "w", encoding="ascii", newline="\n") as fh:
            for r in records:
                sources = sorted({u.split("#")[0] for u in r["game_uids"]})
                fh.write(json.dumps({**r, "source_engine_revisions": {s: revisions.get(s) for s in sources}}) + "\n")

    for name in SPLITS:
        write(name, result["rows"][name])
    write("confirmation", confirm_kept)
    manifest = {
        "seed": args.seed, "split_percent": {"train": TRAIN_PCT, "validation": VALIDATION_PCT, "test": 100 - TRAIN_PCT - VALIDATION_PCT},
        "admit_interrupted_sources": args.admit_interrupted,
        "admitted_quarantine_sources": sorted(admitted),
        "excluded_quarantined_sources": sorted(rep.relpath for rep in train_reports + confirm_reports
                                               if rep.quarantined and rep.relpath not in admitted),
        "source_validation": [{"source": rep.relpath, "state": rep.validation_state, "quarantined": rep.quarantined,
                               "reasons": list(rep.validation_reasons), "games_parsed": rep.games_parsed}
                              for rep in train_reports + confirm_reports],
        "position_identity": "en passant square kept only when a legal capture exists (tools/position_identity.py)",
        "replayer_jar_sha256": sha256_file(jar),
        "reservation_sha256": hashlib.sha256(args.reservation.read_bytes()).hexdigest(),
        "training_inputs": [{"id": r["id"], "sha256": sha256_file(_archive_path(r, roots)),
                             "engine_jars": sibling_engine_identity(_archive_path(r, roots))} for r in train_runs],
        "confirmation_inputs": reservation,
        "training": {"games_after_dedup": len(train_games), "duplicate_games_removed": train_dups,
                     "games_from_quarantined_sources": sum(1 for g in train_games if g.quarantined),
                     "terminations": termination_counts(train_games), "openings": result["openings"],
                     "positions_per_split": {n: len(result["rows"][n]) for n in SPLITS},
                     "dropped_cross_split": result["dropped_cross_split"],
                     "dropped_mirror_cross_split": result["dropped_mirror_cross_split"],
                     "extraction_metrics": result["extraction"].metrics},
        "confirmation": {"games_after_dedup": len(confirm_games), "duplicate_games_removed": confirm_dups,
                         "games_from_quarantined_sources": sum(1 for g in confirm_games if g.quarantined),
                         "terminations": termination_counts(confirm_games), "positions_before_overlap_removal": len(confirm_all),
                         "positions_removed_as_training_overlap": confirm_removed, "positions_kept": len(confirm_kept)},
    }
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="ascii")
    print(json.dumps({k: manifest[k] for k in ("training", "confirmation")}, indent=2)[:4000])
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("reserve", cmd_reserve), ("build", cmd_build)):
        p = sub.add_parser(name)
        p.add_argument("--runs", type=Path, required=True)
        p.add_argument("--root", action="append", required=True, metavar="NAME=DIR")
        p.set_defaults(func=func)
        if name == "reserve":
            p.add_argument("--out", type=Path, required=True)
        else:
            p.add_argument("--reservation", type=Path, required=True)
            p.add_argument("--out-dir", type=Path, required=True)
            p.add_argument("--seed", type=int, default=22)
            p.add_argument("--admit-interrupted", action="store_true",
                           help="use the finished games of sources the match-evidence check classed INTERRUPTED "
                                "(owner-terminated runs). INVALID_EVIDENCE and OVERRUN sources stay excluded. "
                                "Each source's state is recorded in the manifest")
            p.add_argument("--engine-jar", default=None)
            p.add_argument("--java", default=None)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
