#!/usr/bin/env python3
"""Generate and freeze the two Stage A validation sets for VNUE v2 output-head selection.

Sets written under --out-dir:
  - vnue-v2-endgame.jsonl  (9,100: 14 classes x 650, balanced STM, seed 2026122104, Syzygy 3-5 man WDL)
  - vnue-v2-general.jsonl  (3,000 non-mate pre-blunder FENs, puzzle game buckets 10-13, Stockfish 18 at 50k nodes)
  - manifest.json          (relative provenance, counts, labeler identity, no absolute local paths)
  - SHA256SUMS

Enforces zero canonical overlap with:
  - slice2-exclusion-canon.u64
  - r3-exclusion-canon.u64
  - r3_extra_excl_canon.u64 (V3 sets and 1-ply neighbors)
  - r2_train_canon.u64, r2_tm_canon.u64, r2_tu_canon.u64
  - cross-set uniqueness between vnue-v2-endgame.jsonl and vnue-v2-general.jsonl

Puzzle bucket selection uses the exact formula from prep_r3.rs:
  base_game_id = game_id.split('#')[0].split('/')[0]
  bucket = vexnet::mix(FNV-1a-64(base_game_id)) % 20

Run with:
  uv run --offline --with chess --with numpy --with pyarrow python cut_vnue_v2_sets.py ...
"""
import argparse
import hashlib
import json
import pathlib
import random
import subprocess
from collections import Counter

import chess
import chess.syzygy
import numpy as np
import pyarrow.parquet as pq

SEED = 2026122104
TARGET_BUCKETS = (10, 11, 12, 13)
EXPECTED_SF_SHA256 = "65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5"
EXPECTED_PUZZLE_SHAS = {
    "train-00000-of-00003.parquet": "5352e3bff4d6163851c07a0cc922b1ff72875cc6f75d994bdfc3272a37ca9e87",
    "train-00001-of-00003.parquet": "e14fbdbe36691a075d3ee37673111d03d208c17d536b9d52142a8a7e1d7c0715",
    "train-00002-of-00003.parquet": "9fa25137dae8918eeb132c4bb0aaff01b3c5525e6a45f6c06b01fd00a77f10f1",
}
SF_NODES = 50_000
GENERAL_COUNT = 3000
GENERAL_CAND_BUFFER = 3600

MASK64 = (1 << 64) - 1
PT_MAP = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 2, chess.ROOK: 3, chess.QUEEN: 4, chess.KING: 5}
CHAR_TO_PT = {"P": chess.PAWN, "N": chess.KNIGHT, "B": chess.BISHOP, "R": chess.ROOK, "Q": chess.QUEEN}

ENDGAME_CLASSES = [
    ("KPK", "P", ""),
    ("KPPK", "PP", ""),
    ("KPvKP", "P", "p"),
    ("KRK", "R", ""),
    ("KRPKR", "RP", "r"),
    ("KRKP", "R", "p"),
    ("KQK", "Q", ""),
    ("KQKR", "Q", "r"),
    ("KBNK", "BN", ""),
    ("KBBK", "BB", ""),
    ("KRKB", "R", "b"),
    ("KRKN", "R", "n"),
    ("KPPKP", "PP", "p"),
    ("KBPKB", "BP", "b"),
]


def mix64(z: int) -> int:
    z = (z + 0x9E3779B97F4A7C15) & MASK64
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return (z ^ (z >> 31)) & MASK64


def fnv_bucket(base_game_id: str) -> int:
    h = 0xCBF29CE484222325
    for b in base_game_id.encode("utf-8"):
        h = ((h ^ b) * 0x0100000001B3) & MASK64
    return mix64(h) % 20


def canon_key(board: chess.Board) -> int:
    stm_w = board.turn == chess.WHITE
    a = 0
    m = 0
    for sq, piece in board.piece_map().items():
        theirs = 0 if ((piece.color == chess.WHITE) == stm_w) else 1
        rel_sq = sq if stm_w else (sq ^ 56)
        pc = (theirs << 3) | PT_MAP[piece.piece_type]
        a ^= mix64(pc * 64 + rel_sq)
        m ^= mix64(pc * 64 + (rel_sq ^ 7))
    return mix64(min(a, m))


class SortedU64Set:
    def __init__(self, paths):
        self.arrs = [np.memmap(p, dtype="<u8", mode="r") for p in paths]

    def __contains__(self, x: int) -> bool:
        val = np.uint64(x)
        for a in self.arrs:
            i = int(np.searchsorted(a, val))
            if i < len(a) and a[i] == val:
                return True
        return False

    def __len__(self) -> int:
        return sum(len(a) for a in self.arrs)


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def random_legal_board(rng: random.Random, w_pieces: str, b_pieces: str, stm_white: bool):
    for _ in range(500):
        sqs = rng.sample(range(64), 2 + len(w_pieces) + len(b_pieces))
        b = chess.Board.empty()
        b.turn = chess.WHITE if stm_white else chess.BLACK
        b.set_piece_at(sqs[0], chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(sqs[1], chess.Piece(chess.KING, chess.BLACK))
        idx = 2
        ok = True
        for ch in w_pieces:
            pt = CHAR_TO_PT[ch]
            sq = sqs[idx]
            idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False
                break
            b.set_piece_at(sq, chess.Piece(pt, chess.WHITE))
        if not ok:
            continue
        for ch in b_pieces:
            pt = CHAR_TO_PT[ch.upper()]
            sq = sqs[idx]
            idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False
                break
            b.set_piece_at(sq, chess.Piece(pt, chess.BLACK))
        if not ok or not b.is_valid() or b.is_checkmate() or b.is_stalemate():
            continue
        return b
    return None


def probe_wdl_safe(tb, b: chess.Board) -> int:
    if b.is_insufficient_material():
        return 0
    return int(tb.probe_wdl(b))


def move_class(board: chess.Board, mv: chess.Move) -> str:
    if board.is_check():
        return "in_check"
    if mv.promotion is not None:
        return "promotion"
    if board.is_capture(mv):
        return "capture"
    return "quiet"


def run_sf_labeler(sf_bin: str, fens: list[str], nodes: int) -> list[dict]:
    p = subprocess.Popen(
        [sf_bin],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )

    def send(s: str):
        p.stdin.write(s + "\n")
        p.stdin.flush()

    send("uci")
    while True:
        raw = p.stdout.readline()
        if not raw:
            raise RuntimeError("Stockfish died during uci")
        if raw.strip() == "uciok":
            break
    send("setoption name Threads value 1")
    send("setoption name Hash value 64")
    send("isready")
    while True:
        raw = p.stdout.readline()
        if not raw:
            raise RuntimeError("Stockfish died during isready")
        if raw.strip() == "readyok":
            break

    out = []
    for i, fen in enumerate(fens):
        send(f"position fen {fen}")
        send(f"go nodes {nodes}")
        last_cp = None
        last_mate = None
        last_depth = None
        best = None
        while True:
            raw = p.stdout.readline()
            if not raw:
                raise RuntimeError(f"Stockfish died at index {i}")
            line = raw.strip()
            if line.startswith("info ") and " score " in line:
                parts = line.split()
                if "depth" in parts:
                    last_depth = int(parts[parts.index("depth") + 1])
                si = parts.index("score")
                if parts[si + 1] == "cp":
                    last_cp = int(parts[si + 2])
                    last_mate = None
                elif parts[si + 1] == "mate":
                    last_mate = int(parts[si + 2])
                    last_cp = None
            elif line.startswith("bestmove "):
                best = line.split()[1]
                break
        out.append({"cp": last_cp, "mate": last_mate, "depth": last_depth, "bestmove": best})
        if (i + 1) % 500 == 0:
            print(f"  SF18 labeled {i + 1}/{len(fens)}", flush=True)
    send("quit")
    p.wait(timeout=10)
    return out


def extract_bucket_candidates(parquet_dir: pathlib.Path, rng: random.Random, cap_per_bucket: int = 6250):
    """Reservoir-free deterministic first-pass dedup per base game ID capped at 25,000 total (matching prep_r3.rs)."""
    seen_games = set()
    kept = []
    bucket_counts = Counter()
    total_rows = 0
    for fname, want_sha in EXPECTED_PUZZLE_SHAS.items():
        fpath = parquet_dir / fname
        got_sha = sha256_file(fpath)
        assert got_sha == want_sha, f"{fname}: sha mismatch {got_sha} != {want_sha}"
        pf = pq.ParquetFile(fpath)
        for batch in pf.iter_batches(batch_size=65536, columns=["PuzzleId", "GameId", "FEN", "Themes"]):
            pids = batch.column(0).to_pylist()
            gids = batch.column(1).to_pylist()
            fens = batch.column(2).to_pylist()
            themes_col = batch.column(3).to_pylist()
            for pid, gid, fen, themes in zip(pids, gids, fens, themes_col):
                total_rows += 1
                if not gid or not fen:
                    continue
                base_g = gid.split("#", 1)[0].split("/", 1)[0]
                bk = fnv_bucket(base_g)
                if bk not in TARGET_BUCKETS:
                    continue
                if bucket_counts[bk] >= cap_per_bucket:
                    continue
                if base_g in seen_games:
                    continue
                if themes and any(isinstance(t, str) and t.startswith("mate") for t in themes):
                    continue
                seen_games.add(base_g)
                bucket_counts[bk] += 1
                kept.append((bk, pid, fen))
        print(f"  scanned {fname}: total_rows={total_rows:,} kept={dict(sorted(bucket_counts.items()))}", flush=True)
    rng.shuffle(kept)
    return kept, total_rows, dict(sorted(bucket_counts.items()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", type=pathlib.Path, required=True, help="Path to vex-nnue-work")
    ap.add_argument("--sf-bin", default="stockfish")
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()

    import shutil
    sf_path = shutil.which(args.sf_bin) or args.sf_bin
    sf_sha = sha256_file(pathlib.Path(sf_path))
    assert sf_sha == EXPECTED_SF_SHA256, f"Stockfish SHA mismatch: {sf_sha} != {EXPECTED_SF_SHA256}"

    work = args.work_dir
    syz_dir = work / "successor/data/syzygy-345"
    puzzle_dir = work / "successor/data/puzzles"
    excl_paths = [
        work / "successor/slice2/exclusions/slice2-exclusion-canon.u64",
        work / "direction-study/exclusions/r3-exclusion-canon.u64",
        work / "direction-study/exclusions/r3_extra_excl_canon.u64",
        work / "direction-study/exclusions/r2_train_canon.u64",
        work / "direction-study/exclusions/r2_tm_canon.u64",
        work / "direction-study/exclusions/r2_tu_canon.u64",
    ]
    for p in excl_paths:
        assert p.exists(), f"missing exclusion file: {p}"

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    print("Loading exclusion sets...", flush=True)
    excl = SortedU64Set(excl_paths)
    print(f"Loaded {len(excl):,} total entries across {len(excl_paths)} sorted .u64 files.", flush=True)

    used_canon = set()
    manifest = {
        "seed": SEED,
        "puzzle_buckets": list(TARGET_BUCKETS),
        "puzzle_hf_revision": (puzzle_dir / "hf-revision.txt").read_text().strip(),
        "puzzle_parquet_sha256": EXPECTED_PUZZLE_SHAS,
        "labeler_name": "Stockfish 18 (native Linux)",
        "labeler_sha256": sf_sha,
        "labeler_nodes": SF_NODES,
        "exclusion_files": [p.name for p in excl_paths],
        "exclusion_entries_sum": len(excl),
    }

    # 1. Endgame set (9,100: 14 classes x 650, balanced STM, Syzygy 3-5 man WDL)
    tb = chess.syzygy.open_tablebase(str(syz_dir))
    eg_rows = []
    eg_skipped_excl = 0
    for cls, wp, bp in ENDGAME_CLASSES:
        for stm_w in (True, False):
            got = 0
            while got < 325:
                b = random_legal_board(rng, wp, bp, stm_w)
                if b is None:
                    continue
                ck = canon_key(b)
                if ck in excl or ck in used_canon:
                    eg_skipped_excl += 1
                    continue
                wdl = probe_wdl_safe(tb, b)
                used_canon.add(ck)
                eg_rows.append({
                    "id": f"v2eg-{cls}-{'s' if stm_w else 'w'}-{got:03d}",
                    "class": cls,
                    "fen": b.fen(),
                    "stronger_to_move": stm_w,
                    "wdl": wdl,
                })
                got += 1
        print(f"  vnue-v2-endgame {cls}: 650 ok", flush=True)
    tb.close()
    assert len(eg_rows) == 9100
    manifest["endgame"] = {
        "file": "vnue-v2-endgame.jsonl",
        "n": len(eg_rows),
        "skipped_excl": eg_skipped_excl,
        "wdl_counts": dict(sorted(Counter(r["wdl"] for r in eg_rows).items())),
    }

    # 2. General set (3,000 non-mate pre-blunder FENs, puzzle game buckets 10-13, SF18 50k nodes)
    print("Extracting non-mate puzzle candidates from buckets 10-13...", flush=True)
    pool, scanned_rows, pool_bk_counts = extract_bucket_candidates(puzzle_dir, rng)
    gen_cands = []
    gen_skip_excl = 0
    gen_skip_invalid = 0
    for bk, pid, fen in pool:
        if len(gen_cands) >= GENERAL_CAND_BUFFER:
            break
        try:
            b0 = chess.Board(fen)
            if not b0.is_valid() or b0.is_game_over():
                gen_skip_invalid += 1
                continue
        except Exception:
            gen_skip_invalid += 1
            continue
        ck = canon_key(b0)
        if ck in excl or ck in used_canon:
            gen_skip_excl += 1
            continue
        used_canon.add(ck)
        gen_cands.append((bk, pid, fen))
    assert len(gen_cands) >= GENERAL_COUNT, f"only found {len(gen_cands)} candidates"
    print(f"Labeling {len(gen_cands)} general candidates with persistent Stockfish 18 ({SF_NODES} nodes)...", flush=True)
    sf_res = run_sf_labeler(sf_path, [x[2] for x in gen_cands], SF_NODES)
    gen_rows = []
    gen_skip_mate = 0
    gen_classes = Counter()
    gen_buckets = Counter()
    for (bk, pid, fen), sr in zip(gen_cands, sf_res):
        if sr["mate"] is not None or sr["cp"] is None or abs(sr["cp"]) > 10_000:
            gen_skip_mate += 1
            continue
        if len(gen_rows) >= GENERAL_COUNT:
            break
        b = chess.Board(fen)
        bm = chess.Move.from_uci(sr["bestmove"])
        mc = move_class(b, bm) if bm in b.legal_moves else "unknown"
        gen_classes[mc] += 1
        gen_buckets[bk] += 1
        gen_rows.append({
            "id": f"v2gen-{len(gen_rows):04d}",
            "puzzle_id": pid,
            "bucket": bk,
            "fen": fen,
            "sf_cp_stm": int(sr["cp"]),
            "sf_depth": sr["depth"],
            "sf_bestmove": sr["bestmove"],
            "sf_move_class": mc,
            "men": len(b.piece_map()),
        })
    assert len(gen_rows) == GENERAL_COUNT, f"only got {len(gen_rows)} non-mate general rows"
    manifest["general"] = {
        "file": "vnue-v2-general.jsonl",
        "n": len(gen_rows),
        "parquet_rows_scanned": scanned_rows,
        "pool_bucket_counts": pool_bk_counts,
        "candidates_labeled": len(gen_cands),
        "skipped_invalid": gen_skip_invalid,
        "skipped_excl": gen_skip_excl,
        "skipped_mate_or_limit": gen_skip_mate,
        "kept_bucket_counts": dict(sorted(gen_buckets.items())),
        "move_classes": dict(sorted(gen_classes.items())),
        "mean_depth": round(sum(r["sf_depth"] for r in gen_rows) / len(gen_rows), 2),
        "disclosure": "Pre-blunder Lichess puzzle positions (game buckets 10-13), Stockfish 18 at 50k nodes (shallower than holdout.bf mean depth 25.5); skews sharper than uniform game positions.",
    }

    for fname, rows in (
        ("vnue-v2-endgame.jsonl", eg_rows),
        ("vnue-v2-general.jsonl", gen_rows),
    ):
        with open(out_dir / fname, "w") as f:
            for r in rows:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")

    sums = [f"{sha256_file(out_dir / fn)}  {fn}" for fn in ("vnue-v2-endgame.jsonl", "vnue-v2-general.jsonl")]
    (out_dir / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("DONE! Wrote vnue-v2-endgame.jsonl, vnue-v2-general.jsonl, manifest.json, SHA256SUMS", flush=True)
    print("\n".join(sums))


if __name__ == "__main__":
    main()
