#!/usr/bin/env python3
"""Cut the fresh position sets of the H=512 output-head experiment. Generators, keys and labels are those of stage A and #562, imported.

  h512-general.jsonl          30,000 positions from puzzle games of bucket 19, one per game, Stockfish 18 at 50,000 nodes
  h512-games.jsonl            30,000 positions from seven finished Classical matches, one per game, same labels
  h512-endgame-static.jsonl   9,100 positions, 14 classes, seed 2026122301
  h512-mates.jsonl            1,000 mates in 2 to 5 from bucket 18, and h512-endgame.jsonl, 9,100 positions, seed 2026122302 (engine gates)

usage: cut_h512_sets.py {availability | pilot | labelled | rest | verify} --work DIR --matches DIR [--out DIR]

A position is eligible as in stage A: legal, the game not over, and no mate score or score beyond 10,000 cp from the labeller. A
position from a match is taken after at least one move of the engines. The plies of a game are tried in random order until one is free
of canonical duplicates, so a game gives one position or none. Two finished games with the same opening and the same moves count once.
Games that share an opening are not independent, so every row names its opening, and the evaluation treats an opening as one unit.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import json
import pathlib
import random
import re
import shutil
import sys

import chess
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
INV = HERE.parent
STAGE_A, QUAL = INV / "2026-12-21-vnue-v2-output-head-data", INV / "2026-12-21-empyrean-candidate-qualification-data"
sys.path[:0] = [str(STAGE_A), str(QUAL)]
import cut_qual_sets as q  # noqa: E402
import cut_vnue_v2_sets as v  # noqa: E402

SEED, COUNT, CHUNK, WORKERS = 2026122301, 30_000, 250, 6
MATCHES = {  # finished matches of archived_matches.txt (#562), SHA-256 of the PGN
    "qual-470-20261211": "453d3c377f8628f5", "qual-489-20261210": "baa634a888d3e6c7", "sprt-475-20261213": "c843bab4bcfce898",
    "sprt-egscale-20261209": "7f2642c88f4756f2", "sprt-improving-20261209": "c11256d85200389c", "sprt-spsa480-20261210": "08ddeeb2cac3c7f4",
    "stage0-kingatk-20261215": "b83926789bf46bff"}
EARLIER = [QUAL / "sets/qual-mates.jsonl", QUAL / "sets/qual-endgame.jsonl", STAGE_A / "sets/vnue-v2-general.jsonl", STAGE_A / "sets/vnue-v2-endgame.jsonl",
           STAGE_A / "stage-b/sets/stage-b-mates.jsonl", STAGE_A / "stage-b/sets/stage-b-endgame.jsonl"]
LISTS = ["successor/slice2/exclusions/slice2-exclusion-canon.u64", "successor/slice1/bf-index/train_canon.u64", "successor/slice1/bf-index/holdout_canon.u64",
         "direction-study/exclusions/r2_tm_canon.u64", "direction-study/exclusions/r2_tu_canon.u64", "direction-study/exclusions/r3-exclusion-canon.u64",
         "direction-study/exclusions/r3_extra_excl_canon.u64"]


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write(path, items):
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in items), encoding="utf-8")


class Taken:
    """Canonical keys that a new position may not have: training files, holdout, every earlier set, and what was cut before it."""

    def __init__(self, work, extra=()):
        self.lists = v.SortedU64Set([work / p for p in LISTS])
        self.keys = q.load_v3_canon_keys(q.V3_DIR)
        for path in [*EARLIER, *extra]:
            self.keys.update(v.canon_key(chess.Board(r["fen"])) for r in rows(path))

    def __contains__(self, key):
        return key in self.keys or key in self.lists

    def take(self, board):
        key = v.canon_key(board)
        if key in self:
            return False
        self.keys.add(key)
        return True


def read_games(matches):
    """[(match, index, opening FEN, moves)] of the finished games, identical games once, and the counts."""
    games, seen, count = [], set(), collections.Counter()
    for name, sha in MATCHES.items():
        data = (matches / name / "out/match.pgn").read_bytes()
        assert hashlib.sha256(data).hexdigest().startswith(sha), f"{name}: the PGN is not the recorded one"
        for i, block in enumerate(b for b in re.split(r"(?m)^(?=\[Event )", data.decode("utf-8", "replace").replace("\r", "")) if b.strip()):
            tag = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', block))
            if tag.get("Result") not in ("1-0", "0-1", "1/2-1/2"):
                count["unfinished"] += 1
                continue
            text = re.sub(r"\{[^}]*\}", " ", block.split("\n\n", 1)[1])
            moves = tuple(m for m in re.sub(r"\d+\.+", " ", text).split() if m != tag["Result"])
            count["finished"] += 1
            if (tag["FEN"], moves) in seen:
                count["identical"] += 1
                continue
            seen.add((tag["FEN"], moves))
            games.append((name, i, tag["FEN"], moves))
    count["distinct"], count["openings"] = len(games), len({g[2] for g in games})
    return games, dict(count)


def from_game(game, rng, taken):
    board, boards = chess.Board(game[2]), []
    for move in game[3]:
        board.push_san(move)
        boards.append(board.copy(stack=False))
    for ply in rng.sample(range(len(boards)), len(boards)):
        b = boards[ply]
        if b.is_valid() and not b.is_game_over() and taken.take(b):
            return {"id": f"{game[0]}:{game[1]}", "opening": " ".join(game[2].split()[:4]), "ply": ply + 1, "fen": b.fen()}
    return None


def candidates(args):
    """Both labelled sets before labelling, in their final random order. The same call always gives the same lists."""
    taken, rng = Taken(args.work), random.Random(SEED)
    v.TARGET_BUCKETS = (19,)
    pool, scanned, _ = v.extract_bucket_candidates(args.work / "successor/data/puzzles", rng, cap_per_bucket=40_000)
    general = []
    for _, pid, fen in pool:
        b = chess.Board(fen)
        if b.is_valid() and not b.is_game_over() and taken.take(b):
            general.append({"id": pid, "fen": fen})
    games, count = read_games(args.matches)
    rng.shuffle(games)
    played = [r for r in (from_game(g, rng, taken) for g in games) if r]
    count.update(puzzle_rows=scanned, puzzle_games=len(pool), general_candidates=len(general), game_candidates=len(played),
                 openings_of_candidates=len({r["opening"] for r in played}))
    return general, played, count


def label(job):
    path, chunk = job
    return v.run_sf_labeler(path, [r["fen"] for r in chunk], v.SF_NODES)  # a new Stockfish for each chunk, so the workers do not matter


def labelled(name, items, want, prefix):
    """The first `want` items whose label is no mate and at most 10,000 cp. Chunks are fixed, so the result does not depend on timing."""
    exe = shutil.which("stockfish")
    assert v.sha256_file(pathlib.Path(exe).resolve()) == v.EXPECTED_SF_SHA256
    chunks, out, dropped = [items[i:i + CHUNK] for i in range(0, len(items), CHUNK)], [], 0
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        for at in range(0, len(chunks), 4 * WORKERS):
            for chunk, labels in zip(chunks[at:at + 4 * WORKERS], pool.map(label, [(exe, c) for c in chunks[at:at + 4 * WORKERS]])):
                for r, s in zip(chunk, labels):
                    if len(out) == want:
                        break
                    if s["mate"] is not None or s["cp"] is None or abs(s["cp"]) > 10_000:
                        dropped += 1
                        continue
                    b, mv = chess.Board(r["fen"]), chess.Move.from_uci(s["bestmove"])
                    out.append({"id": f"{prefix}{len(out):05d}", "source": r["id"], **{k: r[k] for k in ("opening", "ply") if k in r}, "fen": r["fen"],
                                "sf_cp_stm": s["cp"], "sf_depth": s["depth"], "move_class": v.move_class(b, mv)})
            print(f"  {name}: {len(out)} kept, {dropped} dropped", flush=True)
            if len(out) == want:
                break
    assert len(out) == want, f"{name}: only {len(out)} of {want}"
    return out, dropped


def endgames(work, taken, seed, prefix):
    import chess.syzygy
    rng, out, skipped = random.Random(seed), [], 0
    with chess.syzygy.open_tablebase(str(work / "successor/data/syzygy-345")) as tables:
        for cls, wp, bp in v.ENDGAME_CLASSES:
            for stm in (True, False):
                got = 0
                while got < 325:
                    b = v.random_legal_board(rng, wp, bp, stm)
                    if b is None:
                        continue
                    if not taken.take(b):
                        skipped += 1
                        continue
                    out.append({"id": f"{prefix}{cls}-{'s' if stm else 'w'}-{got:03d}", "class": cls, "fen": b.fen(), "stronger_to_move": stm, "wdl": v.probe_wdl_safe(tables, b)})
                    got += 1
    return out, skipped


def mates(work, taken):
    """1,000 mates in 2 to 5 from bucket 18, checked and written as in cut_qual_sets.py. The bucket has fewer than 250 mates in 5, so all of them
    are taken and the other three lengths share the rest."""
    import pyarrow.parquet as pq
    rng, found, games, out = random.Random(SEED + 1), {2: [], 3: [], 4: [], 5: []}, set(), []
    for name in v.EXPECTED_PUZZLE_SHAS:
        for batch in pq.ParquetFile(work / "successor/data/puzzles" / name).iter_batches(65536, columns=["PuzzleId", "GameId", "FEN", "Moves", "Themes"]):
            for pid, gid, fen, line, themes in zip(*(c.to_pylist() for c in batch.columns)):
                game = (gid or "").split("#", 1)[0].split("/", 1)[0]
                if v.fnv_bucket(game) != 18 or game in games:
                    continue
                m = next((int(t[-1]) for t in themes or () if t in ("mateIn2", "mateIn3", "mateIn4", "mateIn5")), 0)
                if m and len(line.split()) == 2 * m:  # the opponent's move, then m moves of the attacker and m - 1 replies
                    games.add(game)
                    found[m].append((pid, fen, line.split(), themes))
    for m in (5, 4, 3, 2):
        rng.shuffle(found[m])
        want, got = (250 if m == 5 else (1000 - len(out)) // (m - 1)), 0
        for pid, fen, line, themes in found[m]:
            boards = [chess.Board(fen)]
            for uci in line[:3]:
                boards.append(boards[-1].copy())
                boards[-1].push(boards[-2].parse_uci(uci))
            if got == want or any(v.canon_key(b) in taken for b in boards):
                continue
            assert taken.take(boards[1])
            out.append({"id": f"h5mate-M{m}-{got:03d}-A", "puzzle_id": pid, "bucket": 18, "role": "attacker", "exact_mate_in": m, "fen": boards[1].fen(),
                        "att_move_class": v.move_class(boards[1], chess.Move.from_uci(line[1])), "solution_uci": line[1:], "themes": ",".join(themes)})
            got += 1
    assert len(out) == 1000
    return sorted(out, key=lambda r: r["id"])


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("step", choices=["availability", "pilot", "labelled", "rest", "verify"])
    p.add_argument("--work", type=pathlib.Path, required=True), p.add_argument("--matches", type=pathlib.Path)
    a = p.parse_args()
    large, small = a.work / "h512-heads/sets", HERE / "sets"
    large.mkdir(parents=True, exist_ok=True), small.mkdir(exist_ok=True)
    big = [large / "h512-general.jsonl", large / "h512-games.jsonl"]
    static, mate, endgame = small / "h512-endgame-static.jsonl", small / "h512-mates.jsonl", small / "h512-endgame.jsonl"
    manifest_path = small / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    if a.step in ("availability", "pilot", "labelled"):
        general, played, count = candidates(a)
        print(json.dumps(count, indent=1), flush=True)
        if a.step == "pilot":  # the first 500 of each set, labelled only to learn the cost and the share of dropped positions
            import time
            for name, items in (("general", general), ("games", played)):
                t0, exe = time.monotonic(), shutil.which("stockfish")
                with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
                    marks = [s for part in pool.map(label, [(exe, items[i:i + CHUNK]) for i in range(0, 500, CHUNK)]) for s in part]
                lost = sum(s["mate"] is not None or abs(s["cp"]) > 10_000 for s in marks)
                print(f"pilot {name}: 500 labelled in {time.monotonic() - t0:.1f} s by {500 // CHUNK} workers, {lost} dropped", flush=True)
        if a.step == "labelled":
            manifest = {"seed": SEED, "puzzle_bucket": 19, "matches_pgn_sha256_prefix": MATCHES, "labeler": "Stockfish 18", "labeler_sha256": v.EXPECTED_SF_SHA256,
                        "labeler_nodes": v.SF_NODES, "excluded_lists": [pathlib.Path(x).name for x in LISTS], "excluded_sets": ["the four V3 sets of the direction study", *(x.name for x in EARLIER)],
                        "counts": count}
            for path, items, prefix in ((big[0], general, "h5g-"), (big[1], played, "h5m-")):
                out, dropped = labelled(path.stem, items, COUNT, prefix)
                write(path, out)
                manifest[path.stem] = {"n": len(out), "dropped_mate_or_limit": dropped, "move_classes": dict(collections.Counter(r["move_class"] for r in out)),
                                       **({"openings": len({r["opening"] for r in out}), "positions_per_opening": dict(sorted(collections.Counter(collections.Counter(r["opening"] for r in out).values()).items()))}
                                          if "opening" in out[0] else {})}
    elif a.step == "rest":
        taken = Taken(a.work, big)
        for path, seed, prefix in ((static, SEED, "h5s-"), (endgame, SEED + 1, "h5eg-")):
            out, skipped = endgames(a.work, taken, seed, prefix)
            write(path, out)
            manifest[path.stem] = {"n": len(out), "skipped_as_duplicates": skipped, "seed": seed, "wdl": dict(sorted(collections.Counter(r["wdl"] for r in out).items()))}
        out = mates(a.work, taken)
        write(mate, out)
        manifest[mate.stem] = {"n": len(out), "seed": SEED + 1, "puzzle_bucket": 18, "mate_in": dict(sorted(collections.Counter(r["exact_mate_in"] for r in out).items()))}
    if a.step == "verify":  # from the written files alone: sizes, one per game, no key in any list or earlier set or twice, hashes
        taken, bad = Taken(a.work), 0
        for path in [*big, static, mate, endgame]:
            items = rows(path)
            bad += sum(not taken.take(chess.Board(r["fen"])) for r in items)
            if path in big:
                assert len({r["source"] for r in items}) == len(items) == COUNT
            print(f"{path.name}: {len(items)} rows, {bad} canonical duplicates so far")
        # the lists must cover both training files: 200,000 random records of each training file and all of the holdout have to be in its list
        train = np.memmap(a.work / LISTS[1], dtype="<u8", mode="r")
        hold = np.memmap(a.work / LISTS[2], dtype="<u8", mode="r")
        for name, path, index in (("base", "successor/slice2/base/train.bf", train), ("c1b", "successor/slice2/c1b/train.bf", train), ("holdout", "full/holdout.bf", hold)):
            keys = bf_keys(a.work / path, 1_000_000 if index is hold else 200_000)
            at = np.minimum(np.searchsorted(index, keys), len(index) - 1)
            missing = int((index[at] != keys).sum())
            print(f"{name}: {missing} of {len(keys)} sampled records missing from the list")
            bad += missing
        assert bad == 0
    if a.step in ("labelled", "rest"):
        manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        made = [x for x in [*big, static, mate, endgame] if x.exists()]
        (small / "SHA256SUMS").write_text("".join(f"{v.sha256_file(x)}  {x.name}\n" for x in made), encoding="utf-8")


def bf_keys(path, n):
    """Canonical keys of n records spread over a training file, computed here from the record and not taken from any list."""
    kind = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("rest", "u1", 8)])
    data = np.memmap(path, dtype=kind, mode="r")
    pick = np.sort(np.random.default_rng(SEED).choice(len(data), min(n, len(data)), replace=False)) if len(data) > n else np.arange(len(data))
    r = np.array(data[pick])
    table = np.array([v.mix64(i) for i in range(1024)], dtype=np.uint64)
    bits = np.unpackbits(np.ascontiguousarray(r["occ"]).view("u1").reshape(-1, 8), axis=1, bitorder="little").astype(bool)
    nib = np.stack([r["pcs"] & 15, r["pcs"] >> 4], axis=2).reshape(len(r), 32)
    row, sq = np.nonzero(bits)
    k = np.arange(len(row)) - np.r_[0, np.cumsum(bits.sum(1))[:-1]][row]
    piece = nib[row, k].astype(int)
    a, m = np.zeros(len(r), np.uint64), np.zeros(len(r), np.uint64)
    np.bitwise_xor.at(a, row, table[piece * 64 + sq])
    np.bitwise_xor.at(m, row, table[piece * 64 + (sq ^ 7)])
    z = np.minimum(a, m) + np.uint64(0x9E3779B97F4A7C15)
    z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return z ^ (z >> np.uint64(31))


if __name__ == "__main__":
    main()
