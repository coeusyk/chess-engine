#!/usr/bin/env python3
"""Build symmetric D8 and 1-ply sensitivity masks across ALL actual training files
(base, tm, tu, te, tm1, cap5, cap22, tm11_soft) for V3-endgame and V3-defence.
Reuses vexnet canonical key formula + all 8 dihedral symmetries of the board.

Run with: uv run --offline --with chess --with numpy python build_r3_sensitivity.py
"""
import argparse
import json
import pathlib

import chess
import numpy as np

MASK64 = (1 << 64) - 1
PT_MAP = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 2, chess.ROOK: 3, chess.QUEEN: 4, chess.KING: 5}

def mix64(z: int) -> int:
    z = (z + 0x9e3779b97f4a7c15) & MASK64
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & MASK64
    return (z ^ (z >> 31)) & MASK64

def canon_from_pieces(pieces_stm_rel) -> int:
    a = 0
    m = 0
    for pc, sq in pieces_stm_rel:
        a ^= mix64(pc * 64 + sq)
        m ^= mix64(pc * 64 + (sq ^ 7))
    return mix64(min(a, m))

def d8_keys(board: chess.Board) -> set[int]:
    stm_w = board.turn == chess.WHITE
    has_pawns = bool(board.pawns)
    base = []
    for sq, piece in board.piece_map().items():
        theirs = 0 if ((piece.color == chess.WHITE) == stm_w) else 1
        rel_sq = sq if stm_w else (sq ^ 56)
        pc = (theirs << 3) | PT_MAP[piece.piece_type]
        base.append((pc, rel_sq))
    keys = {canon_from_pieces(base)}
    if not has_pawns:
        for t in range(8):
            xf = []
            for pc, sq in base:
                f, r = sq & 7, sq >> 3
                if t & 1: f = 7 - f
                if t & 2: r = 7 - r
                if t & 4: f, r = r, f
                xf.append((pc, (r << 3) | f))
            keys.add(canon_from_pieces(xf))
    return keys

def canon_key(board: chess.Board) -> int:
    stm_w = board.turn == chess.WHITE
    return canon_from_pieces([
        (((0 if ((p.color == chess.WHITE) == stm_w) else 1) << 3) | PT_MAP[p.piece_type],
         sq if stm_w else (sq ^ 56))
        for sq, p in board.piece_map().items()
    ])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--union-le7-u64", type=pathlib.Path, required=True)
    ap.add_argument("--v3-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-json", type=pathlib.Path, required=True)
    args = ap.parse_args()

    arr = np.memmap(args.union_le7_u64, dtype="<u8", mode="r")
    def has_key(k: int) -> bool:
        val = np.uint64(k)
        i = int(np.searchsorted(arr, val))
        return i < len(arr) and arr[i] == val

    eg_rows = [json.loads(l) for l in (args.v3_dir / "v3-endgame.jsonl").read_text().splitlines() if l.strip()]
    vd_rows = [json.loads(l) for l in (args.v3_dir / "v3-defence.jsonl").read_text().splitlines() if l.strip()]

    eg_d8, eg_1p = [], []
    for r in eg_rows:
        b = chess.Board(r["fen"])
        if any(has_key(k) for k in d8_keys(b)):
            eg_d8.append(r["id"])
        hit1 = False
        for mv in b.legal_moves:
            b.push(mv)
            if has_key(canon_key(b)):
                hit1 = True
                b.pop()
                break
            b.pop()
        if hit1:
            eg_1p.append(r["id"])

    vd_d8 = []
    for r in vd_rows:
        if r["class"] == "tactical_refutation":
            continue
        b = chess.Board(r["fen"])
        if any(has_key(k) for k in d8_keys(b)):
            vd_d8.append(r["id"])

    out = {
        "union_le7_keys": int(len(arr)),
        "v3_endgame_d8_dirty_count": len(eg_d8),
        "v3_endgame_1ply_dirty_count": len(eg_1p),
        "v3_defence_d8_dirty_count": len(vd_d8),
        "v3_endgame_d8_dirty_ids": eg_d8,
        "v3_endgame_1ply_dirty_ids": eg_1p,
        "v3_defence_d8_dirty_ids": vd_d8,
    }
    args.out_json.write_text(json.dumps(out, indent=2) + "\n")
    print(f"sensitivity: union_le7={len(arr):,} eg_d8={len(eg_d8)} eg_1ply={len(eg_1p)} vd_d8={len(vd_d8)}")

if __name__ == "__main__":
    main()
