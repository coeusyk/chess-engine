#!/usr/bin/env python3
"""Deterministic integrity audit of a Classical self-play tuning corpus (#354, Signal initiative #404).

Read-only on its inputs, standard library only, one core. It re-checks a finished corpus build (the EPD files, their
provenance rows and, where the source PGN is available, the game record) without rebuilding anything:

  python tools/corpus_audit.py --corpus <corpus_dir> [--out report.json] [--seed 22]
      [--runs tools/corpus/classical-2026-12-02/runs.json] [--reservation tools/corpus/classical-2026-12-02/reservation.json]
      [--pgn <source relpath>=<match.pgn> ...]

Checks (the id is the key in the report):
  F1 structure    every file exists, parses, and the EPD and provenance files have the same rows in the same order
  F2 labels       counts add up, the EPD label is the one the counts imply, one observation per listed game
  F3 duplicates   a position occurs once per split. "Exact" everywhere below means equal after an en passant square
                  that no legal capture can use is dropped (tools/position_identity.py, the builder's rule)
  L1 leakage      no exact position shared between train, validation and test
  L2 leakage      the same with the colour-flipped mirror image
  L3 leakage      every game contributes to exactly one split, and the row's own split field agrees
  L4 leakage      no confirmation position occurs in training, exactly or mirrored. Only the position keys of the
                  confirmation EPD are read: its labels and provenance are never parsed or summarised
  L5 sources      training rows cite only training archives, and the reservation matches the manifest
  E1 identity     per source, whether the engine commits and jar hashes were recovered. A source with none is a finding
                  (listed, as the criterion allows), rows of one source that disagree are a failure
  K1 ep keys      finding when a row carries an en passant square that no legal capture (pins included) can use.
                  A corrected build has none: the builder drops such squares before keying
  G6              with two or more `--pgn`: rows that cite games of several archives, checked against all of them.
                  A row citing an archive with no PGN is a finding, and with fewer than two PGNs G6 is "not run"
  G1..G5          need `--pgn`: the PGN against the log, each row against the game record (result, termination
                  class, opening split), a replay of the Cute Chess adjudication rule over every game, and
                  duplicate games that were counted more than once

Exit status: 0 when no check failed, 1 when at least one check failed, 2 when an input is missing or malformed.
The report records inputs by file name relative to the corpus directory, never by absolute path.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from position_identity import canonical_key, ep_capturable, mirror_fen4, normalise_ep  # noqa: E402,F401

SPLITS = ("train", "validation", "test")
TOOL_VERSION = "corpus_audit/2"
EXAMPLES = 5

EPD_RE = re.compile(r'^(\S+ [wb] \S+ \S+) (?:c9 "(1-0|0-1|1/2-1/2)";|\[([0-9]+\.[0-9]+)\])$')
RESULT_WORDS = ("1-0", "0-1", "1/2-1/2", "*")
HEADER_RE = re.compile(r'^\[(\w+) "(.*)"\]\s*$')
TOKEN_RE = re.compile(r"\{[^}]*\}|\$\d+|\d+\.(?:\.\.)?|\S+")
COMMENT_RE = re.compile(r"^\{\s*([+-]?)(?:M(\d+)|(\d+(?:\.\d+)?))/(\d+)")
LOG_RE = re.compile(r"^Finished game (\d+) \((\w+) vs (\w+)\): (1-0|0-1|1/2-1/2|\*)\s*(\{[^}]*\})?", re.M)
MATE_CP = 10000


class CorpusFormatError(Exception):
    """An input is missing, unreadable or not in the corpus format. The audit cannot say anything about it."""


# ---------------------------------------------------------------------------------------------------------------
# keys
# ---------------------------------------------------------------------------------------------------------------

def split_of(opening_fen4: str, seed: int, train_pct: int = 80, validation_pct: int = 10) -> str:
    """Opening group to split, the rule of the corpus builder (sha256 of 'seed:opening', first 8 hex digits mod 100)."""
    bucket = int(hashlib.sha256(f"{seed}:{opening_fen4}".encode("ascii")).hexdigest()[:8], 16) % 100
    return "train" if bucket < train_pct else "validation" if bucket < train_pct + validation_pct else "test"


# ---------------------------------------------------------------------------------------------------------------
# corpus files
# ---------------------------------------------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise CorpusFormatError(f"{path.name}: file not found")
    except ValueError as exc:
        raise CorpusFormatError(f"{path.name}: not valid JSON ({exc})")


def read_epd(path: Path, keep_labels: bool = True) -> List[Tuple[str, Any]]:
    """(fen4, label) per row. The label is the result string, or the float mean of a conflicting-outcome row.
    With keep_labels=False the label is parsed for format only and dropped."""
    rows = []
    try:
        with open(path, encoding="ascii") as fh:
            for n, line in enumerate(fh, 1):
                m = EPD_RE.match(line.rstrip("\r\n"))
                if not m:
                    raise CorpusFormatError(f"{path.name}:{n}: not a row of the corpus EPD format")
                label = (m.group(2) if m.group(2) else float(m.group(3))) if keep_labels else None
                rows.append((m.group(1), label))
    except FileNotFoundError:
        raise CorpusFormatError(f"{path.name}: file not found")
    except UnicodeDecodeError as exc:
        raise CorpusFormatError(f"{path.name}: not ASCII ({exc})")
    return rows


class Row:
    __slots__ = ("fen4", "fen6", "total", "wins", "draws", "losses", "natural", "adjudicated", "conflict", "mean",
                 "uids", "splits", "identity")

    def __init__(self, d: Dict[str, Any], where: str):
        try:
            self.fen4 = d["fen4"]
            self.fen6 = d["representative_fen6"]
            self.total, self.wins, self.draws, self.losses = (int(d[k]) for k in ("total", "wins", "draws", "losses"))
            self.natural, self.adjudicated = int(d["natural_count"]), int(d["adjudicated_count"])
            self.conflict = bool(d["has_conflicting_outcomes"])
            self.mean = float(d["empirical_mean_outcome"])
            self.uids = tuple(d["game_uids"])
            self.splits = tuple(d["splits"])
            self.identity = tuple(sorted((src, identity_class(rev)) for src, rev in d["source_engine_revisions"].items()))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise CorpusFormatError(f"{where}: provenance row is missing or has a malformed field ({exc!r})")


def identity_class(rev: Dict[str, Any]) -> str:
    """full: an engine commit and a jar hash. commit_only, jar_only, or unrecovered."""
    pipeline = rev.get("pipeline") or {}
    commits = [v for k, v in pipeline.items() if k.endswith("_commit") and v]
    jars = [v for k, v in pipeline.items() if k.endswith("_jar_sha256") and v] + list((rev.get("jars") or {}).values())
    return "full" if commits and jars else "commit_only" if commits else "jar_only" if jars else "unrecovered"


def read_provenance(path: Path) -> List[Row]:
    rows = []
    try:
        with open(path, encoding="ascii") as fh:
            for n, line in enumerate(fh, 1):
                try:
                    d = json.loads(line)
                except ValueError as exc:
                    raise CorpusFormatError(f"{path.name}:{n}: not valid JSON ({exc})")
                rows.append(Row(d, f"{path.name}:{n}"))
    except FileNotFoundError:
        raise CorpusFormatError(f"{path.name}: file not found")
    except UnicodeDecodeError as exc:
        raise CorpusFormatError(f"{path.name}: not ASCII ({exc})")
    return rows


# ---------------------------------------------------------------------------------------------------------------
# result bookkeeping
# ---------------------------------------------------------------------------------------------------------------

class Violations:
    """Counts per named violation and the first few examples of each."""

    def __init__(self) -> None:
        self.count: collections.Counter = collections.Counter()
        self.examples: Dict[str, List[str]] = collections.defaultdict(list)

    def add(self, name: str, example: str) -> None:
        self.count[name] += 1
        if len(self.examples[name]) < EXAMPLES:
            self.examples[name].append(example)

    def result(self, **extra: Any) -> Dict[str, Any]:
        out = {"status": "fail" if self.count else "pass", **extra}
        if self.count:
            out["violations"] = dict(self.count)
            out["examples"] = dict(self.examples)
        return out


def outcome_word(row: Row) -> Optional[str]:
    if row.conflict:
        return None
    return "1-0" if row.wins else "0-1" if row.losses else "1/2-1/2"


# ---------------------------------------------------------------------------------------------------------------
# corpus checks
# ---------------------------------------------------------------------------------------------------------------

def check_alignment_and_labels(split: str, epd: Sequence[Tuple[str, Any]], prov: Sequence[Row], f1: Violations,
                               f2: Violations) -> None:
    if len(epd) != len(prov):
        f1.add("row_count_mismatch", f"{split}.epd has {len(epd)} rows, {split}.provenance.jsonl has {len(prov)}")
    for i, ((fen4, label), r) in enumerate(zip(epd, prov), 1):
        here = f"{split} row {i}"
        if fen4 != r.fen4:
            f1.add("fen4_differs_between_epd_and_provenance", here)
        if not r.fen6.startswith(r.fen4 + " ") or len(r.fen6.split()) != 6:
            f1.add("representative_fen6_does_not_extend_fen4", here)
        ok_counts = (min(r.total, r.wins, r.draws, r.losses, r.natural, r.adjudicated) >= 0 and r.total > 0
                     and r.wins + r.draws + r.losses == r.total and r.natural + r.adjudicated == r.total)
        if not ok_counts:
            f2.add("counts_do_not_add_up", here)
            continue
        if len(r.uids) != r.total or len(set(r.uids)) != len(r.uids):
            f2.add("observations_differ_from_distinct_game_ids", here)
        mean = (r.wins + 0.5 * r.draws) / r.total
        if abs(mean - r.mean) > 5e-7:                # the provenance rounds the mean to six decimals
            f2.add("mean_outcome_differs_from_counts", here)
        distinct = (r.wins > 0) + (r.draws > 0) + (r.losses > 0)
        if r.conflict != (distinct > 1):
            f2.add("conflict_flag_differs_from_counts", here)
        word = outcome_word(r)
        if word is not None and label != word:
            f2.add("epd_result_differs_from_counts", here)
        if word is None and not (isinstance(label, float) and abs(label - mean) <= 5e-7):
            f2.add("epd_mean_differs_from_counts", here)


def check_leakage(keys: Dict[str, List[str]], rows: Dict[str, List[Row]]) -> Dict[str, Dict]:
    out: Dict[str, Dict] = {}
    dup = Violations()
    # "Exact" means equal after the en passant square is normalised (position_identity), the builder's identity rule.
    for s in SPLITS:
        extra = len(keys[s]) - len({normalise_ep(k) for k in keys[s]})
        if extra:
            dup.add(f"{s}_repeated_position_keys", f"{extra} extra rows")
    out["F3"] = dup.result(rows={s: len(keys[s]) for s in SPLITS})

    raw = {s: {normalise_ep(k) for k in keys[s]} for s in SPLITS}
    canon = {s: {canonical_key(k) for k in keys[s]} for s in SPLITS}
    pairs = list(itertools.combinations(SPLITS, 2))
    l1, l2 = Violations(), Violations()
    exact, mirrored = {}, {}
    for a, b in pairs:
        exact[f"{a}&{b}"] = len(raw[a] & raw[b])
        mirrored[f"{a}&{b}"] = len(canon[a] & canon[b])
        if exact[f"{a}&{b}"]:
            l1.add(f"{a}_and_{b}_share_a_position", str(exact[f"{a}&{b}"]))
        if mirrored[f"{a}&{b}"]:
            l2.add(f"{a}_and_{b}_share_a_position_or_its_mirror", str(mirrored[f"{a}&{b}"]))
    out["L1"] = l1.result(shared_positions=exact)
    out["L2"] = l2.result(shared_positions_or_mirrors=mirrored,
                          mirror_pairs_inside_one_split={s: len(raw[s]) - len(canon[s]) for s in SPLITS})

    l3 = Violations()
    owner: Dict[str, str] = {}
    for s in SPLITS:
        for r in rows[s]:
            if r.splits != (s,):
                l3.add("row_split_field_differs_from_its_file", f"{s}: {r.splits}")
            for uid in r.uids:
                if owner.setdefault(uid, s) != s:
                    l3.add("game_contributes_to_two_splits", uid)
    out["L3"] = l3.result(games_per_split={s: len({u for r in rows[s] for u in r.uids}) for s in SPLITS})
    return out


def check_confirmation(conf_keys: Sequence[str], keys: Dict[str, List[str]]) -> Dict[str, Any]:
    """Keys only. The confirmation labels were not parsed."""
    train_raw = {normalise_ep(k) for k in keys["train"]}
    train_canon = {canonical_key(k) for k in keys["train"]}
    exact = sum(normalise_ep(k) in train_raw for k in conf_keys)
    mirrored = sum(canonical_key(k) in train_canon for k in conf_keys)
    v = Violations()
    if exact:
        v.add("confirmation_position_in_training", str(exact))
    if mirrored:
        v.add("confirmation_position_or_mirror_in_training", str(mirrored))
    other = {}
    for s in ("validation", "test"):
        canon = {canonical_key(x) for x in keys[s]}
        other[s] = sum(canonical_key(k) in canon for k in conf_keys)
    return v.result(confirmation_rows=len(conf_keys), exact_in_training=exact, exact_or_mirrored_in_training=mirrored,
                    info_shared_with_validation_or_test_up_to_mirror=other, read="position keys only, no labels")


def check_sources(rows: Dict[str, List[Row]], manifest: Dict[str, Any], runs: Optional[Dict], reservation: Optional[Dict],
                  reservation_sha: Optional[str]) -> Dict[str, Any]:
    v = Violations()
    cited = collections.Counter(u.rpartition("#game-")[0] for s in SPLITS for r in rows[s] for u in r.uids)
    info: Dict[str, Any] = {"sources_cited_by_rows": dict(sorted(cited.items()))}
    if reservation_sha is not None and manifest.get("reservation_sha256") not in (None, reservation_sha):
        v.add("reservation_file_differs_from_the_one_in_the_manifest", reservation_sha)
    if runs is not None:
        by_role = collections.defaultdict(set)
        for run in runs["runs"]:
            by_role[run["role"]].add(run["path"])
        for src in cited:
            if src in by_role["confirm"]:
                v.add("training_row_cites_a_reserved_archive", src)
            elif src not in by_role["train"]:
                v.add("training_row_cites_an_unlisted_archive", src)
        info["archives_listed_for_training_and_unused"] = sorted(by_role["train"] - set(cited))
    if reservation is not None:
        reserved = {x["id"]: x["sha256"] for x in reservation["reserved_before_training_data_construction"]}
        for t in manifest.get("training_inputs", []):
            if t.get("id") in reserved or t.get("sha256") in reserved.values():
                v.add("training_input_is_a_reserved_archive", str(t.get("id")))
    return v.result(**info)


def check_identity(rows: Dict[str, List[Row]], manifest: Dict[str, Any]) -> Dict[str, Any]:
    per_source: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for s in SPLITS:
        for r in rows[s]:
            for src, klass in r.identity:
                per_source[src][klass] += 1
    sources = {}
    for src, c in sorted(per_source.items()):
        sources[src] = {"rows_by_identity_class": dict(c), "consistent": len(c) == 1}
    manifest_jars = {t["id"]: bool(t.get("engine_jars")) for t in manifest.get("training_inputs", []) if "id" in t}
    bad = [src for src, d in sources.items() if "unrecovered" in d["rows_by_identity_class"]]
    mixed = [src for src, d in sources.items() if not d["consistent"]]
    # An unrecovered source is listed as a finding (the criterion allows it); rows of one source that disagree are a failure.
    out = {"status": "fail" if mixed else "finding" if bad else "pass", "sources": sources,
           "sources_with_unrecovered_identity": bad, "sources_with_mixed_identity_rows": mixed,
           "manifest_training_inputs_with_no_engine_jars": sorted(k for k, v in manifest_jars.items() if not v)}
    return out


def check_ep_keys(keys: Dict[str, List[str]], confirmation: Sequence[str]) -> Dict[str, Any]:
    per = {}
    for s in SPLITS:
        ks = keys[s]
        bad = [k for k in ks if not ep_capturable(k)]
        with_ep = [k for k in ks if k.split(" ")[3] != "-"]
        norm = {normalise_ep(k) for k in ks}
        per[s] = {"rows": len(ks), "with_ep_square": len(with_ep), "ep_square_not_capturable": len(bad),
                  "rows_collapsing_into_another_row_when_the_square_is_dropped": len(set(ks)) - len(norm)}
    norm_c = {s: {canonical_key(normalise_ep(k)) for k in keys[s]} for s in SPLITS}
    cross = {f"{a}&{b}": len(norm_c[a] & norm_c[b]) for a, b in itertools.combinations(SPLITS, 2)}
    train_n = norm_c["train"]
    conf = sum(canonical_key(normalise_ep(k)) in train_n for k in confirmation)
    finding = any(v["ep_square_not_capturable"] for v in per.values())
    return {"status": "finding" if finding else "pass", "per_split": per,
            "cross_split_overlap_after_dropping_uncapturable_ep_up_to_mirror": cross,
            "confirmation_overlap_with_training_after_dropping_uncapturable_ep_up_to_mirror": conf}


# ---------------------------------------------------------------------------------------------------------------
# PGN and log
# ---------------------------------------------------------------------------------------------------------------

class Game:
    __slots__ = ("index", "headers", "plies", "fingerprint")

    def __init__(self, index: int, headers: Dict[str, str], plies: List[Tuple[str, Optional[int], int]]):
        self.index, self.headers, self.plies = index, headers, plies
        src = headers.get("FEN", "") + "|" + " ".join(p[0] for p in plies) + "|" + headers.get("Result", "")
        self.fingerprint = hashlib.sha256(src.encode("utf-8")).hexdigest()

    @property
    def result(self) -> str:
        return self.headers.get("Result", "*")

    @property
    def start_fen(self) -> str:
        return self.headers.get("FEN", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")

    @property
    def start_ply(self) -> int:
        parts = self.start_fen.split()
        return 2 * (int(parts[5]) - 1) + (1 if parts[1] == "b" else 0) if len(parts) >= 6 else (1 if parts[1] == "b" else 0)


def parse_comment(text: str) -> Tuple[Optional[int], int]:
    """(score in centipawns from the mover's point of view, depth). Depth 0 means a forced or book move."""
    m = COMMENT_RE.match(text)
    if not m:
        return None, 0
    if m.group(2) is not None:
        score = MATE_CP if m.group(1) != "-" else -MATE_CP
    else:
        score = int(round(float(m.group(3)) * 100))
        score = -score if m.group(1) == "-" else score
    return score, int(m.group(4))


def parse_pgn(path: Path) -> List[Game]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r", "")
    except FileNotFoundError:
        raise CorpusFormatError(f"{path.name}: file not found")
    games = []
    for chunk in re.split(r"(?m)^(?=\[Event )", text):
        if not chunk.strip():
            continue
        headers: Dict[str, str] = {}
        body: List[str] = []
        for line in chunk.split("\n"):
            m = HEADER_RE.match(line) if not body else None
            if m:
                headers[m.group(1)] = m.group(2)
            elif line.strip():
                body.append(line)
        plies: List[Tuple[str, Optional[int], int]] = []
        for tok in TOKEN_RE.findall(" ".join(body)):
            if tok.startswith("{"):
                if plies:
                    plies[-1] = (plies[-1][0],) + parse_comment(tok)
            elif tok in RESULT_WORDS or tok.startswith("$") or re.match(r"\d+\.", tok):
                continue
            else:
                plies.append((tok, None, 0))
        games.append(Game(len(games) + 1, headers, plies))
    return games


def read_log(path: Path) -> Dict[int, Tuple[str, str, str, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r", "")
    except FileNotFoundError:
        raise CorpusFormatError(f"{path.name}: file not found")
    return {int(m.group(1)): (m.group(2), m.group(3), m.group(4), (m.group(5) or "").strip("{}")) for m in LOG_RE.finditer(text)}


def class_from_pgn(g: Game) -> str:
    term = g.headers.get("Termination", "").strip().lower()
    if "unterminated" in term or g.result == "*":
        return "unterminated"
    if "adjudication" in term:
        return "adjudication"
    if term in ("", "normal"):
        return "natural"
    return "other"


def class_from_log(reason: str, result: str) -> str:
    r = reason.lower()
    if result == "*" or "no result" in r:
        return "unterminated"
    if "adjudication" in r:
        return "adjudication"
    if any(w in r for w in ("mates", "3-fold", "stalemate", "fifty", "insufficient")):
        return "natural"
    return "other"


def adjudication_from_manifest(path: Path) -> Dict[str, Tuple[int, ...]]:
    """-resign movecount score and -draw movenumber movecount score of a recorded Cute Chess command line."""
    args = read_json(path).get("Arguments", [])
    out: Dict[str, Tuple[int, ...]] = {}
    for flag, keys in (("-resign", ("movecount", "score")), ("-draw", ("movenumber", "movecount", "score"))):
        if flag in args:
            kv = dict(a.split("=", 1) for a in args[args.index(flag) + 1:args.index(flag) + 1 + 4] if "=" in a and not a.startswith("-"))
            if all(k in kv for k in keys):
                out[flag[1:]] = tuple(int(kv[k]) for k in keys)
    return out


def replay_adjudicator(g: Game, resign: Optional[Tuple[int, int]], draw: Optional[Tuple[int, int, int]]) -> Optional[Tuple[int, str]]:
    """The first ply at which Cute Chess 1.5.1 (GameAdjudicator::addEval, ChessGame::onMoveMade) would adjudicate this
    game, as (1-based ply, result word). A move without an engine score and depth is a forced move and resets the
    counters of its side. A capture or pawn move resets the draw counter before the score is counted. The last ply of a
    game that ended on the board is not offered to the adjudicator."""
    base = g.start_ply
    draw_count, resign_count = 0, [0, 0]
    last = len(g.plies) - (0 if class_from_pgn(g) == "adjudication" else 1)
    for i in range(last):
        san, score, depth = g.plies[i]
        mover = (base + i) % 2                      # 0 white, 1 black
        if san[0] in "abcdefgh" or "x" in san:
            draw_count = 0                           # reversibleMoveCount() == 0: a pawn move or a capture
        if depth <= 0 or score is None:
            draw_count, resign_count[mover] = 0, 0
            continue
        if draw is not None and draw[0] > 0:
            draw_count = draw_count + 1 if abs(score) <= draw[2] else 0
            if (base + i + 1) // 2 >= draw[0] and draw_count >= draw[1] * 2:
                return i + 1, "1/2-1/2"
        if resign is not None and resign[0] > 0:
            resign_count[mover] = resign_count[mover] + 1 if score <= -resign[1] else 0
            if resign_count[mover] >= resign[0]:
                return i + 1, "0-1" if mover == 0 else "1-0"
    return None


def check_archive_hash(source: str, digest: str, manifest: Dict[str, Any], runs: Optional[Dict]) -> Dict[str, Any]:
    """The PGN handed to the audit is the archive the build read: its sha256 equals the one the manifest recorded."""
    if runs is None:
        return {"status": "skipped", "reason": "no runs.json, the archive id is unknown"}
    ids = [r["id"] for r in runs["runs"] if r["path"] == source]
    recorded = [t.get("sha256") for t in manifest.get("training_inputs", []) if t.get("id") in ids]
    if not recorded:
        return {"status": "skipped", "reason": "the manifest records no hash for this archive"}
    v = Violations()
    if digest not in recorded:
        v.add("pgn_differs_from_the_archive_the_build_read", f"{digest} against {recorded}")
    return v.result(sha256=digest)


def check_games(games: Sequence[Game], log: Optional[Dict[int, Tuple[str, str, str, str]]],
                adjudication: Dict[str, Tuple[int, ...]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    g1 = Violations()
    if log is None:
        out["pairing"] = "no log given, PGN and log not compared"
    elif sorted(log) != list(range(1, len(log) + 1)) or len(log) != len(games):
        g1.add("log_and_pgn_do_not_list_the_same_games", f"{len(log)} in the log, {len(games)} in the PGN")
    else:
        for g in games:
            w, b, r, reason = log[g.index]
            if (g.headers.get("White"), g.headers.get("Black"), g.result) != (w, b, r):
                g1.add("pgn_order_differs_from_log_game_number", f"game {g.index}")
            if class_from_log(reason, r) != class_from_pgn(g):
                g1.add("termination_class_differs_between_log_and_pgn", f"game {g.index}")
    for g in games:
        pc = g.headers.get("PlyCount")
        if pc is not None and int(pc) != len(g.plies):
            g1.add("plycount_tag_differs_from_move_count", f"game {g.index}")
    res1 = g1.result(**out, games=len(games), classes=dict(collections.Counter(class_from_pgn(g) for g in games)))

    g4 = Violations()
    resign, draw = adjudication.get("resign"), adjudication.get("draw")
    checked = collections.Counter()
    if resign is None and draw is None:
        res4: Dict[str, Any] = {"status": "skipped", "reason": "no -resign or -draw settings given or found"}
    else:
        for g in games:
            klass = class_from_pgn(g)
            if klass not in ("adjudication", "natural"):
                continue
            hit = replay_adjudicator(g, resign, draw)
            checked[klass] += 1
            if klass == "adjudication":
                if hit is None:
                    g4.add("adjudicated_game_the_rule_would_not_end", f"game {g.index}")
                elif hit[0] != len(g.plies):
                    g4.add("rule_would_end_the_game_earlier", f"game {g.index} at ply {hit[0]} of {len(g.plies)}")
                elif hit[1] != g.result:
                    g4.add("rule_gives_a_different_result", f"game {g.index}: {hit[1]} against {g.result}")
            elif hit is not None:
                g4.add("natural_game_the_rule_would_have_ended", f"game {g.index} at ply {hit[0]}")
        res4 = g4.result(resign_movecount_score=resign, draw_movenumber_movecount_score=draw, games_replayed=dict(checked),
                         reading="Cute Chess v1.5.1 gameadjudicator.cpp and chessgame.cpp")

    g5: Dict[str, Any]
    groups: Dict[str, List[int]] = collections.defaultdict(list)
    for g in games:
        groups[g.fingerprint].append(g.index)
    dup = {k: v for k, v in groups.items() if len(v) > 1}
    g5 = {"status": "info", "duplicate_groups": len(dup), "games_in_duplicate_groups": sum(len(v) for v in dup.values()),
          "extra_copies": sum(len(v) - 1 for v in dup.values()),
          "reading": "same opening FEN, same move list and same result, whatever the Round tag"}
    return {"G1": res1, "G4": res4, "G5": g5, "_dup_groups": dup}


def _verify_row(s: str, here: str, r: Row, gs: Sequence[Game], seed: int, g2: Violations) -> None:
    """One row against the games it cites: outcome counts, termination classes, ply bound and opening split."""
    res = collections.Counter(g.result for g in gs)
    if (res["1-0"], res["1/2-1/2"], res["0-1"]) != (r.wins, r.draws, r.losses):
        g2.add("row_result_counts_differ_from_the_game_record", here)
    kinds = collections.Counter(class_from_pgn(g) for g in gs)
    if (kinds["natural"], kinds["adjudication"]) != (r.natural, r.adjudicated):
        g2.add("row_termination_counts_differ_from_the_game_record", here)
    parts = r.fen6.split()
    ply = 2 * (int(parts[5]) - 1) + (1 if parts[1] == "b" else 0)
    for g in gs:
        if ply > g.start_ply + len(g.plies):
            g2.add("position_is_later_than_the_end_of_its_game", f"{here}: game {g.index}")
        opening = " ".join(g.start_fen.split()[:4])
        if split_of(opening, seed) != s:
            g2.add("opening_group_is_in_another_split", f"{here}: game {g.index}")


def check_cross_archive_rows(games_by_source: Dict[str, Sequence[Game]], rows: Dict[str, List[Row]],
                             seed: int) -> Dict[str, Any]:
    """G6: rows that cite games of more than one archive. The per-archive pass cannot see them, because each archive
    holds only part of the games a row cites. With every cited archive loaded they are verified like any other row."""
    g6 = Violations()
    verified = unresolved = 0
    listing: List[Dict[str, Any]] = []
    for s in SPLITS:
        for n, r in enumerate(rows[s], 1):
            cited = [(u.rpartition("#game-")[0], int(u.rpartition("#game-")[2])) for u in r.uids]
            if len({src for src, _ in cited}) < 2:
                continue
            here = f"{s} row {n}"
            if any(src not in games_by_source for src, _ in cited):
                unresolved += 1
                listing.append({"row": here, "sources": sorted({src for src, _ in cited}), "outcome": "no PGN for a cited archive"})
                continue
            if any(not 1 <= i <= len(games_by_source[src]) for src, i in cited):
                g6.add("row_cites_a_game_number_outside_the_pgn", here)
                continue
            _verify_row(s, here, r, [games_by_source[src][i - 1] for src, i in cited], seed, g6)
            verified += 1
            listing.append({"row": here, "sources": sorted({src for src, _ in cited}), "outcome": "checked"})
    out = g6.result(rows_citing_more_than_one_archive=verified + unresolved, rows_verified=verified,
                    rows_unresolved_no_pgn=unresolved, rows=listing)
    if unresolved and out["status"] == "pass":
        out["status"] = "finding"      # a row that could not be checked is reported, not passed
    return out


def g6_not_run(rows: Dict[str, List[Row]], loaded: int) -> Dict[str, Any]:
    """G6 needs the PGNs of at least two archives. Without them the cross-archive rows are unchecked, and it says so."""
    cross = sum(len({u.rpartition("#game-")[0] for u in r.uids}) > 1 for s in SPLITS for r in rows[s])
    return {"status": "not run", "reason": f"{loaded} PGN given, at least 2 are needed",
            "rows_citing_more_than_one_archive": cross, "rows_verified": 0}


def check_rows_against_games(source: str, games: Sequence[Game], rows: Dict[str, List[Row]], seed: int,
                             dup_groups: Dict[str, List[int]]) -> Dict[str, Any]:
    g2 = Violations()
    verified = skipped = 0
    dup_rows = 0
    later_copies = {i for v in dup_groups.values() for i in v[1:]}
    for s in SPLITS:
        for n, r in enumerate(rows[s], 1):
            here = f"{s} row {n}"
            mine = [u for u in r.uids if u.rpartition("#game-")[0] == source]
            if len(mine) != len(r.uids):
                skipped += 1
                continue
            idx = [int(u.rpartition("#game-")[2]) for u in r.uids]
            if any(not 1 <= i <= len(games) for i in idx):
                g2.add("row_cites_a_game_number_outside_the_pgn", here)
                continue
            verified += 1
            gs = [games[i - 1] for i in idx]
            _verify_row(s, here, r, gs, seed, g2)
            if any(i in later_copies for i in idx):
                dup_rows += 1
    return g2.result(rows_verified_against_the_game_record=verified, rows_skipped_no_pgn_for_a_cited_game=skipped,
                     rows_citing_a_later_copy_of_a_duplicate_game=dup_rows,
                     not_verified="that the position occurs at that ply of the game (needs a board replay)")


# ---------------------------------------------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------------------------------------------

def audit(corpus: Path, seed: Optional[int] = None, runs: Optional[Path] = None, reservation: Optional[Path] = None,
          pgns: Optional[Dict[str, Path]] = None, resign: Optional[Tuple[int, int]] = None,
          draw: Optional[Tuple[int, int, int]] = None, confirmation: bool = True) -> Dict[str, Any]:
    manifest = read_json(corpus / "manifest.json")
    seed = seed if seed is not None else manifest.get("seed", 22)
    epd = {s: read_epd(corpus / f"{s}.epd") for s in SPLITS}
    rows = {s: read_provenance(corpus / f"{s}.provenance.jsonl") for s in SPLITS}
    keys = {s: [k for k, _ in epd[s]] for s in SPLITS}
    inputs = {f"{s}.epd": sha256_file(corpus / f"{s}.epd") for s in SPLITS}
    inputs.update({f"{s}.provenance.jsonl": sha256_file(corpus / f"{s}.provenance.jsonl") for s in SPLITS})
    inputs["manifest.json"] = sha256_file(corpus / "manifest.json")

    checks: Dict[str, Any] = {}
    f1, f2 = Violations(), Violations()
    for s in SPLITS:
        check_alignment_and_labels(s, epd[s], rows[s], f1, f2)
    checks["F1"] = f1.result(rows={s: len(epd[s]) for s in SPLITS})
    checks["F2"] = f2.result(rows={s: len(rows[s]) for s in SPLITS},
                             conflicting_rows={s: sum(r.conflict for r in rows[s]) for s in SPLITS})
    checks.update(check_leakage(keys, rows))

    conf_keys: List[str] = []
    if confirmation and (corpus / "confirmation.epd").exists():
        conf_keys = [k for k, _ in read_epd(corpus / "confirmation.epd", keep_labels=False)]
        inputs["confirmation.epd"] = sha256_file(corpus / "confirmation.epd")
        checks["L4"] = check_confirmation(conf_keys, keys)
    else:
        checks["L4"] = {"status": "skipped", "reason": "no confirmation.epd"}

    runs_d = read_json(runs) if runs else None
    res_d = read_json(reservation) if reservation else None
    checks["L5"] = check_sources(rows, manifest, runs_d, res_d, sha256_file(reservation) if reservation else None)
    checks["E1"] = check_identity(rows, manifest)
    checks["K1"] = check_ep_keys(keys, conf_keys)

    parsed: Dict[str, List[Game]] = {}
    for source, path in sorted((pgns or {}).items()):
        games = parsed[source] = parse_pgn(path)
        log_path = path.with_name("match.log") if path.with_name("match.log").exists() else None
        adj = dict(adjudication_from_manifest(path.with_name("argument-manifest.json"))) if path.with_name("argument-manifest.json").exists() else {}
        if resign:
            adj["resign"] = resign
        if draw:
            adj["draw"] = draw
        res = check_games(games, read_log(log_path) if log_path else None, adj)
        res["G2_G3"] = check_rows_against_games(source, games, rows, seed, res.pop("_dup_groups"))
        inputs[f"pgn:{source}"] = digest = sha256_file(path)
        res["G0"] = check_archive_hash(source, digest, manifest, runs_d)
        checks.setdefault("games", {})[source] = res

    checks["G6"] = check_cross_archive_rows(parsed, rows, seed) if len(parsed) > 1 else g6_not_run(rows, len(parsed))

    failed = sorted(k for k, v in checks.items() if k != "games" and v.get("status") == "fail")
    for src, d in checks.get("games", {}).items():
        failed += sorted(f"{src}:{k}" for k, v in d.items() if isinstance(v, dict) and v.get("status") == "fail")
    findings = sorted(k for k, v in checks.items() if k != "games" and v.get("status") == "finding")
    return {"tool": TOOL_VERSION, "seed": seed, "inputs_sha256": inputs,
            "rows": {s: len(rows[s]) for s in SPLITS}, "checks": checks,
            "verdict": "FAIL" if failed else "PASS", "failed_checks": failed, "findings": findings}


def summary_lines(report: Dict[str, Any]) -> Iterable[str]:
    yield f"corpus audit {report['verdict']}  rows {report['rows']}"
    for k, v in report["checks"].items():
        if k == "games":
            for src, d in v.items():
                for kk, vv in d.items():
                    if isinstance(vv, dict) and "status" in vv:
                        yield f"  {kk:6s} {vv['status']:8s} {src}"
        else:
            yield f"  {k:6s} {v.get('status', ''):8s}"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--corpus", required=True, type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--runs", type=Path)
    ap.add_argument("--reservation", type=Path)
    ap.add_argument("--pgn", action="append", default=[], metavar="SOURCE=PATH")
    ap.add_argument("--resign", help="movecount:score, when the run folder has no argument-manifest.json")
    ap.add_argument("--draw", help="movenumber:movecount:score, when the run folder has no argument-manifest.json")
    ap.add_argument("--no-confirmation", action="store_true", help="do not open confirmation.epd at all")
    a = ap.parse_args(argv)
    try:
        pgns = {}
        for item in a.pgn:
            source, sep, path = item.partition("=")
            if not sep:
                raise CorpusFormatError(f"--pgn expects SOURCE=PATH, got {item!r}")
            pgns[source] = Path(path)
        report = audit(a.corpus, a.seed, a.runs, a.reservation, pgns,
                       tuple(int(x) for x in a.resign.split(":")) if a.resign else None,
                       tuple(int(x) for x in a.draw.split(":")) if a.draw else None, not a.no_confirmation)
    except CorpusFormatError as exc:
        print(f"corpus audit cannot run: {exc}", file=sys.stderr)
        return 2
    if a.out:
        a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="ascii")
    print("\n".join(summary_lines(report)))
    return 1 if report["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
