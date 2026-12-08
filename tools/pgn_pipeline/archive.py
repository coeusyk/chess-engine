"""Archive discovery, Cute Chess validation quarantine, dialect detection, and PgnReplayer parsing (#181)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

_TOOLS_DIR = Path(__file__).resolve().parents[1]
_EXPECTED_GAMES_RE = re.compile(r"^Started game \d+ of (\d+)\b", re.MULTILINE)
_ACTIVE_SPRT_RE = re.compile(r"^SPRT:\s", re.MULTILINE)
_INACTIVE_SPRT_RE = re.compile(r"lbound\s+-inf,\s*ubound\s+inf")


def _load_match_validation():
    cached = sys.modules.get("vex_tools_match_validation")
    if cached is not None:
        return cached
    spec = importlib.util.spec_from_file_location("vex_tools_match_validation", _TOOLS_DIR / "match_validation.py")
    if spec is None or spec.loader is None:
        raise ImportError("tools/match_validation.py is missing")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fen4_of(fen: str) -> str:
    return " ".join(fen.split()[:4])


def fen6_of(fen: str) -> str:
    parts = fen.split()
    if len(parts) == 4:
        return f"{fen.strip()} 0 1"
    return " ".join(parts[:6])


def side_to_move(fen: str) -> str:
    parts = fen.split()
    return parts[1] if len(parts) > 1 else "w"


def resolve_java(explicit: Optional[str] = None) -> str:
    if explicit:
        return explicit
    exe = "java.exe" if os.name == "nt" else "java"
    for var in ("JAVA", "JAVA_HOME"):
        val = os.environ.get(var)
        if val:
            candidate = Path(val) / "bin" / exe
            if candidate.is_file():
                return str(candidate)
    found = shutil.which("java")
    return found if found else "java"


def resolve_engine_jar(explicit: Optional[Path], repo_root: Path) -> Path:
    if explicit is not None:
        p = Path(explicit)
        if not p.is_file():
            raise FileNotFoundError(f"Engine JAR not found: {p}")
        return p.resolve()
    target_dir = repo_root / "engine-uci" / "target"
    jars = sorted(
        p for p in target_dir.glob("engine-uci-*.jar")
        if p.is_file() and not p.name.startswith("original-")
    ) if target_dir.is_dir() else []
    if len(jars) == 1:
        return jars[0].resolve()
    if not jars:
        raise FileNotFoundError(
            "No engine-uci JAR found under engine-uci/target; pass --engine-jar explicitly or build engine-uci"
        )
    raise ValueError(f"Multiple engine-uci JARs found ({[j.name for j in jars]}); pass --engine-jar explicitly")


@dataclass(frozen=True)
class ReplayedPly:
    ply: int
    san: str
    uci: str
    fen_before: str
    fen_after: str
    is_capture: bool
    is_check: bool
    piece_count: int
    halfmove_clock: int
    rep_count: int
    flags: Tuple[str, ...]
    score_kind: str
    score_val: Optional[int]
    depth: Optional[int]
    time_s: Optional[float]
    comment_note: str


@dataclass(frozen=True)
class ReplayedGame:
    source_relpath: str
    source_sha256: str
    game_index: int
    white: str
    black: str
    result: str
    termination_raw: str
    termination_category: str
    start_fen: str
    meta: Dict[str, str]
    dialect: str
    annotation_perspective: str
    quarantined: bool
    quarantine_reasons: Tuple[str, ...]
    game_fingerprint: str
    duplicate_of: Optional[str]
    plies: Tuple[ReplayedPly, ...]


@dataclass(frozen=True)
class SkippedGameRecord:
    source_relpath: str
    game_index: int
    reason: str


@dataclass(frozen=True)
class SourceFileReport:
    relpath: str
    sha256: str
    duplicate_of: Optional[str]
    sibling_log_relpath: Optional[str]
    validation_state: str
    quarantined: bool
    validation_reasons: Tuple[str, ...]
    validation_notes: Tuple[str, ...]
    engine_revisions: Dict[str, Any]
    games_parsed: int
    games_skipped: int


@dataclass
class ArchiveReplayResult:
    source_reports: List[SourceFileReport] = field(default_factory=list)
    quarantine_records: List[Dict[str, object]] = field(default_factory=list)
    games: List[ReplayedGame] = field(default_factory=list)
    skipped_games: List[SkippedGameRecord] = field(default_factory=list)
    duplicate_files: int = 0
    duplicate_games: int = 0
    independent_identical_move_games: int = 0


def _label(resolved: Path, base_dir: Path) -> str:
    """The name an input carries in every report. Under `base_dir` it is the relative path. Outside it, only the last two
    components: an absolute path would put the host's directory layout into manifests that get archived and shared."""
    try:
        return resolved.relative_to(base_dir.resolve()).as_posix()
    except ValueError:
        return "external/" + "/".join(resolved.parts[-2:])


def discover_pgn_files(pgn_dirs: Sequence[Path], pgn_files: Sequence[Path], base_dir: Path) -> List[Tuple[str, Path]]:
    discovered: Dict[Path, str] = {}
    for d in pgn_dirs:
        root = Path(d)
        if not root.is_dir():
            raise FileNotFoundError(f"PGN directory not found: {root}")
        for f in sorted(root.rglob("*.pgn")):
            if f.is_file():
                resolved = f.resolve()
                discovered[resolved] = _label(resolved, base_dir)
    for f in pgn_files:
        p = Path(f)
        if not p.is_file():
            raise FileNotFoundError(f"PGN file not found: {p}")
        resolved = p.resolve()
        discovered[resolved] = _label(resolved, base_dir)
    # Two inputs outside base_dir can share their last two components. A label must name one source, so the later ones get
    # a short digest of their own location (the digest, not the location, is what a report carries).
    taken: Dict[str, Path] = {}
    for path in sorted(discovered):
        label = discovered[path]
        if label in taken:
            label = f"{label}~{hashlib.sha256(str(path).encode('utf-8')).hexdigest()[:8]}"
            discovered[path] = label
        taken[label] = path
    return sorted(((rel, path) for path, rel in discovered.items()), key=lambda item: item[0])


def find_sibling_log(pgn_path: Path) -> Optional[Path]:
    candidates = [pgn_path.with_suffix(".log")]
    if pgn_path.name == "06b-sprt-authoritative.pgn":
        candidates.append(pgn_path.with_name("06a-sprt-authoritative.log"))
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def validate_sibling_log(log_path: Optional[Path], pgn_path: Path) -> Tuple[str, Tuple[str, ...], Tuple[str, ...], bool]:
    if log_path is None:
        return "standalone_pgn", (), (), False
    mv = _load_match_validation()
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    pgn_text = pgn_path.read_text(encoding="utf-8", errors="replace")
    has_sprt = bool(_ACTIVE_SPRT_RE.search(log_text)) and not bool(_INACTIVE_SPRT_RE.search(log_text))
    expected_games = None
    if not has_sprt:
        m = _EXPECTED_GAMES_RE.search(log_text)
        if m:
            expected_games = int(m.group(1))
    verdict = mv.classify_run(log_text, pgn_text, expected_games=expected_games, sprt=has_sprt)
    quarantined = verdict.state in (mv.INVALID_EVIDENCE, mv.OVERRUN, mv.INTERRUPTED)
    return verdict.state, tuple(verdict.reasons), tuple(verdict.notes), quarantined


def classify_termination(termination_raw: str, result: str, plies: Sequence[ReplayedPly]) -> str:
    term = termination_raw.strip().lower()
    note = plies[-1].comment_note.strip().lower() if plies else ""
    flags = set(plies[-1].flags) if plies else set()

    if "time forfeit" in term or "forfeit" in note or "on time" in note:
        return "time_forfeit"
    if "rules infraction" in term or "infraction" in note:
        return "rules_infraction"
    if "abandoned" in term or "disconnect" in note:
        return "abandoned"
    if "unterminated" in term or result == "*":
        return "unterminated"
    if "adjudication" in term or "by adjudication" in note:
        return "adjudication"
    if (
        term == "normal"
        or "mates" in note
        or "3-fold" in note
        or "threefold" in note
        or "stalemate" in note
        or "fifty" in note
        or "insufficient" in note
        or bool(flags & {"checkmate", "stalemate", "threefold", "fifty_move", "insufficient_material"})
    ):
        return "natural"
    return "unknown"


def detect_dialect_and_perspective(
    white: str,
    black: str,
    meta: Dict[str, str],
    plies: Sequence[ReplayedPly],
) -> Tuple[str, str]:
    has_tc = "TimeControl" in meta
    has_manual_tc = "WhiteTimeControl" in meta or "BlackTimeControl" in meta
    is_operator_label = white.startswith("Operator ") or black.startswith("Operator ")

    if has_tc and not has_manual_tc:
        dialect = "cutechess"
    elif has_manual_tc or is_operator_label or any(p.score_kind == "time_only" for p in plies):
        dialect = "manual_chesscom"
    else:
        dialect = "unknown"

    score_plies = [p for p in plies if p.score_kind in ("cp", "mate")]
    if not score_plies:
        if any(p.score_kind == "time_only" for p in plies):
            return dialect, "time_only"
        return dialect, "missing"

    if dialect in ("cutechess", "manual_chesscom"):
        return dialect, "verified_mover_at_ply"
    return dialect, "ambiguous_perspective"


def parse_replayer_output(
    stdout_text: str,
    stderr_text: str,
    *,
    source_relpath: str,
    source_sha256: str,
    quarantined: bool,
    quarantine_reasons: Tuple[str, ...],
) -> Tuple[List[ReplayedGame], List[SkippedGameRecord]]:
    raw_games: List[Tuple[int, str, str, str, str, str, Dict[str, str], List[ReplayedPly]]] = []
    by_idx: Dict[int, int] = {}

    for line in stdout_text.splitlines():
        if not line.strip():
            continue
        fields = line.split("\t")
        tag = fields[0]
        if tag == "SCHEMA":
            if len(fields) < 2 or fields[1] != "pgn-replayer/2":
                raise ValueError(f"Unsupported PgnReplayer schema line: {line!r}")
        elif tag == "GAME":
            if len(fields) < 8:
                raise ValueError(f"Malformed GAME record: {line!r}")
            idx = int(fields[1])
            meta = json.loads(fields[7]) if fields[7] else {}
            pos = len(raw_games)
            raw_games.append((idx, fields[2], fields[3], fields[4], fields[5], fields[6], meta, []))
            by_idx[idx] = pos
        elif tag == "PLY":
            if len(fields) < 18:
                raise ValueError(f"Malformed PLY record ({len(fields)} cols): {line!r}")
            idx = int(fields[1])
            if idx not in by_idx:
                raise ValueError(f"PLY record for unknown game index {idx}")
            flags = tuple(f for f in fields[12].split(",") if f)
            score_kind = fields[13]
            score_val = int(fields[14]) if fields[14] else None
            depth = int(fields[15]) if fields[15] else None
            time_s = float(fields[16]) if fields[16] else None
            ply = ReplayedPly(
                ply=int(fields[2]),
                san=fields[3],
                uci=fields[4],
                fen_before=fields[5],
                fen_after=fields[6],
                is_capture=(fields[7].lower() == "true"),
                is_check=(fields[8].lower() == "true"),
                piece_count=int(fields[9]),
                halfmove_clock=int(fields[10]),
                rep_count=int(fields[11]),
                flags=flags,
                score_kind=score_kind,
                score_val=score_val,
                depth=depth,
                time_s=time_s,
                comment_note=fields[17],
            )
            raw_games[by_idx[idx]][7].append(ply)

    games: List[ReplayedGame] = []
    for idx, white, black, result, term_raw, start_fen, meta, plies in raw_games:
        term_cat = classify_termination(term_raw, result, plies)
        dialect, persp = detect_dialect_and_perspective(white, black, meta, plies)
        fp_src = f"{start_fen}\n{' '.join(p.uci for p in plies)}\n{result}".encode("utf-8")
        games.append(ReplayedGame(
            source_relpath=source_relpath,
            source_sha256=source_sha256,
            game_index=idx,
            white=white,
            black=black,
            result=result,
            termination_raw=term_raw,
            termination_category=term_cat,
            start_fen=start_fen,
            meta=meta,
            dialect=dialect,
            annotation_perspective=persp,
            quarantined=quarantined,
            quarantine_reasons=quarantine_reasons,
            game_fingerprint=sha256_bytes(fp_src),
            duplicate_of=None,
            plies=tuple(plies),
        ))

    skipped: List[SkippedGameRecord] = []
    for line in stderr_text.splitlines():
        if line.startswith("SKIP\t"):
            parts = line.split("\t", 2)
            idx = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else -1
            reason = parts[2] if len(parts) > 2 else "unknown skip reason"
            skipped.append(SkippedGameRecord(source_relpath=source_relpath, game_index=idx, reason=reason))

    return games, skipped


def run_pgn_replayer(pgn_path: Path, engine_jar: Path, java_cmd: str, timeout: Optional[float] = None) -> Tuple[str, str]:
    try:
        proc = subprocess.run(
            [java_cmd, "-cp", str(engine_jar), "coeusyk.game.chess.core.tools.PgnReplayer", str(pgn_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"PgnReplayer did not finish within {timeout:g} s on {pgn_path}") from error
    if proc.returncode != 0:
        raise RuntimeError(f"PgnReplayer exited {proc.returncode} on {pgn_path}: {proc.stderr.strip()}")
    return proc.stdout, proc.stderr


def recover_engine_revisions(pgn_path: Path) -> Dict[str, Any]:
    """Recover engine revision commits and JAR hashes from sibling experiment manifests."""
    parent = pgn_path.parent
    # Informal hand-played games (tools/stamp_manual_games.py): build.json sits in the build folder, one level above the
    # session folder that holds the PGN files.
    for build_file in (parent / "build.json", parent.parent / "build.json"):
        if build_file.is_file():
            try:
                build = json.loads(build_file.read_text(encoding="utf-8")).get("build", {})
                return {
                    "status": "recovered",
                    "manifest_file": build_file.name,
                    "kind": "informal",
                    "vex_commit": build.get("commit"),
                    "vex_jar_sha256": build.get("jar_sha256"),
                }
            except Exception:
                pass
    prov = parent / "provenance.json"
    if prov.is_file():
        try:
            data = json.loads(prov.read_text(encoding="utf-8-sig"))
            engines = data.get("engines", {})
            return {
                "status": "recovered",
                "manifest_file": prov.name,
                "new_commit": data.get("launcher", {}).get("git_commit"),
                "new_jar_sha256": engines.get("new", {}).get("sha256"),
                "old_jar_sha256": engines.get("old", {}).get("sha256"),
            }
        except Exception:
            pass

    ident = parent / "identity.json"
    if ident.is_file():
        try:
            data = json.loads(ident.read_text(encoding="utf-8-sig"))
            cfg = data.get("Config", {})
            sources = {s.get("Arm"): s for s in data.get("Sources", []) if isinstance(s, dict)}
            return {
                "status": "recovered",
                "manifest_file": ident.name,
                "candidate_commit": cfg.get("CandidateCommit") or sources.get("candidate", {}).get("Commit"),
                "control_commit": cfg.get("ControlCommit") or sources.get("control", {}).get("Commit"),
                "candidate_jar_sha256": sources.get("candidate", {}).get("JarSha256"),
                "control_jar_sha256": sources.get("control", {}).get("JarSha256"),
            }
        except Exception:
            pass

    env_file = parent / "05-environment.json"
    if env_file.is_file():
        try:
            data = json.loads(env_file.read_text(encoding="utf-8"))
            return {
                "status": "recovered",
                "manifest_file": env_file.name,
                "candidate_commit": data.get("candidate_actual_commit") or data.get("candidate_frozen_commit"),
                "baseline_commit": data.get("baseline_actual_commit") or data.get("baseline_frozen_commit"),
                "candidate_jar_sha256": data.get("candidate_jar_sha256"),
                "baseline_jar_sha256": data.get("baseline_jar_sha256"),
            }
        except Exception:
            pass

    git_state = parent / "01-git-state.txt"
    if git_state.is_file():
        kv = {}
        for line in git_state.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        if kv:
            return {
                "status": "recovered",
                "manifest_file": git_state.name,
                "candidate_commit": kv.get("candidate_actual_commit") or kv.get("candidate_frozen_commit"),
                "baseline_commit": kv.get("baseline_actual_commit") or kv.get("baseline_frozen_commit"),
                "candidate_jar_sha256": kv.get("candidate_jar_sha256"),
                "baseline_jar_sha256": kv.get("baseline_jar_sha256"),
            }

    return {"status": "not_recorded_in_pgn_dir"}


def load_archive(
    pgn_dirs: Sequence[Path],
    pgn_files: Sequence[Path],
    base_dir: Path,
    *,
    replay_fn: Callable[[Path], Tuple[str, str]],
    include_quarantined: bool = False,
) -> ArchiveReplayResult:
    """Discover, validate, replay, and fingerprint PGN inputs deterministically."""
    entries = discover_pgn_files(pgn_dirs, pgn_files, base_dir)
    if not entries:
        raise FileNotFoundError("No .pgn files found in supplied inputs")

    result = ArchiveReplayResult()
    seen_file_sha: Dict[str, str] = {}
    seen_move_sequences_across_sources: Dict[str, str] = {}

    for relpath, path in entries:
        file_sha = sha256_file(path)
        revisions = recover_engine_revisions(path)
        if file_sha in seen_file_sha:
            result.duplicate_files += 1
            result.source_reports.append(SourceFileReport(
                relpath=relpath,
                sha256=file_sha,
                duplicate_of=seen_file_sha[file_sha],
                sibling_log_relpath=None,
                validation_state="duplicate_file",
                quarantined=False,
                validation_reasons=(f"identical byte content to {seen_file_sha[file_sha]}",),
                validation_notes=(),
                engine_revisions=revisions,
                games_parsed=0,
                games_skipped=0,
            ))
            continue
        seen_file_sha[file_sha] = relpath

        sibling_log = find_sibling_log(path)
        log_rel: Optional[str] = None
        if sibling_log is not None:
            log_rel = _label(sibling_log.resolve(), base_dir)

        val_state, val_reasons, val_notes, quarantined = validate_sibling_log(sibling_log, path)
        if quarantined and not include_quarantined:
            result.quarantine_records.append({
                "relpath": relpath,
                "sha256": file_sha,
                "sibling_log": log_rel,
                "state": val_state,
                "reasons": list(val_reasons),
            })

        stdout_text, stderr_text = replay_fn(path)
        games, skipped = parse_replayer_output(
            stdout_text,
            stderr_text,
            source_relpath=relpath,
            source_sha256=file_sha,
            quarantined=(quarantined and not include_quarantined),
            quarantine_reasons=val_reasons,
        )
        if skipped:
            result.quarantine_records.append({
                "relpath": relpath,
                "sha256": file_sha,
                "sibling_log": log_rel,
                "state": "malformed_games",
                "reasons": [f"game {s.game_index}: {s.reason}" for s in skipped],
            })

        # Deduplicate only exact duplicate replays within the same source file and round/players;
        # preserve independent games across files or distinct rounds that happen to play identical moves.
        seen_within_file: Dict[Tuple[str, str, str, str], str] = {}
        deduped_games: List[ReplayedGame] = []
        for g in games:
            intra_key = (g.game_fingerprint, g.meta.get("Round", ""), g.white, g.black)
            dup_of = seen_within_file.get(intra_key)
            if dup_of is not None:
                result.duplicate_games += 1
                deduped_games.append(ReplayedGame(
                    source_relpath=g.source_relpath,
                    source_sha256=g.source_sha256,
                    game_index=g.game_index,
                    white=g.white,
                    black=g.black,
                    result=g.result,
                    termination_raw=g.termination_raw,
                    termination_category=g.termination_category,
                    start_fen=g.start_fen,
                    meta=g.meta,
                    dialect=g.dialect,
                    annotation_perspective=g.annotation_perspective,
                    quarantined=g.quarantined,
                    quarantine_reasons=g.quarantine_reasons,
                    game_fingerprint=g.game_fingerprint,
                    duplicate_of=dup_of,
                    plies=g.plies,
                ))
            else:
                seen_within_file[intra_key] = f"{relpath}#game-{g.game_index}"
                if g.game_fingerprint in seen_move_sequences_across_sources:
                    result.independent_identical_move_games += 1
                else:
                    seen_move_sequences_across_sources[g.game_fingerprint] = f"{relpath}#game-{g.game_index}"
                deduped_games.append(g)

        result.games.extend(deduped_games)
        result.skipped_games.extend(skipped)
        result.source_reports.append(SourceFileReport(
            relpath=relpath,
            sha256=file_sha,
            duplicate_of=None,
            sibling_log_relpath=log_rel,
            validation_state=val_state,
            quarantined=(quarantined and not include_quarantined),
            validation_reasons=val_reasons,
            validation_notes=val_notes,
            engine_revisions=revisions,
            games_parsed=len(deduped_games),
            games_skipped=len(skipped),
        ))

    return result
