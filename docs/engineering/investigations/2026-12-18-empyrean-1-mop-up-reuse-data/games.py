"""Where the defending king went in the recorded simple-mates games (rules run) and the four lost endgame-assessment wins.

Reads simple-develop-rules.jsonl from step1-results.zip and endgame/{classical,nnue}/results.jsonl from
endgame-results.zip of the qualification data folder (extracted next to this script). Writes games.json.

Usage: python games.py
"""
import json
import statistics as st

import chess

DARK, LIGHT = {chess.A1, chess.H8}, {chess.A8, chess.H1}


def cmd(sq):
    f, r = chess.square_file(sq), chess.square_rank(sq)
    return (3 - f if f <= 3 else f - 4) + (3 - r if r <= 3 else r - 4)


def bishop_corners(board, colour):
    bishops = list(board.pieces(chess.BISHOP, colour))
    if len(bishops) != 1:
        return None
    dark = (chess.square_file(bishops[0]) + chess.square_rank(bishops[0])) % 2 == 0
    return (DARK, LIGHT) if dark else (LIGHT, DARK)


def trace(fen, moves):
    """Per ply after each move: the defender king's centre distance, and for KBNK its distance to each corner type."""
    board = chess.Board(fen)
    attacker = board.turn
    corners = bishop_corners(board, attacker) if len(board.pieces(chess.KNIGHT, attacker)) == 1 else None
    out = []
    for m in moves:
        board.push_uci(m)
        k = board.king(not attacker)
        row = {"cmd": cmd(k)}
        if corners:
            row["right"] = min(chess.square_distance(k, c) for c in corners[0])
            row["wrong"] = min(chess.square_distance(k, c) for c in corners[1])
        out.append(row)
    return out, board


def main():
    result = {"simple": {}, "endgame": {}}
    rows = [json.loads(line) for line in open("simple-develop-rules.jsonl", encoding="utf-8")]
    for family in ("KQK", "KRK", "KBBK", "KBNK"):
        for ev in ("classical", "nnue"):
            games = [r for r in rows if r["family"] == family and r["eval"] == ev]
            stats = {"games": len(games), "mates": sum(r["result"] == "mate" for r in games),
                     "results": sorted({r["result"] for r in games})}
            traces = [trace(r["fen"], r["moves"])[0] for r in games]
            # Share of defender plies on the edge (centre distance 5 or 6) over all plies, and in the last 20.
            allp = [t for tr in traces for t in tr]
            last = [t for tr in traces for t in tr[-20:]]
            stats["edge_share_all"] = round(sum(t["cmd"] >= 5 for t in allp) / len(allp), 3)
            stats["edge_share_last20"] = round(sum(t["cmd"] >= 5 for t in last) / len(last), 3)
            if family == "KBNK":
                stats["near_right_share"] = round(sum(t["right"] <= 1 for t in allp) / len(allp), 3)
                stats["near_wrong_share"] = round(sum(t["wrong"] <= 1 for t in allp) / len(allp), 3)
                fails = [tr for tr, r in zip(traces, games) if r["result"] != "mate"]
                if fails:
                    stats["failed_games_ending_near_wrong"] = sum(tr[-1]["wrong"] <= 1 for tr in fails)
                    stats["failed_games_ending_near_right"] = sum(tr[-1]["right"] <= 1 for tr in fails)
                    stats["failed_games"] = len(fails)
            mates = [r["attacker_moves"] for r in games if r["result"] == "mate"]
            if mates:
                stats["attacker_moves_to_mate_median"] = st.median(mates)
            result["simple"][f"{family}/{ev}"] = stats
    for ev in ("classical", "nnue"):
        for line in open(f"endgame/{ev}/results.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if r["id"] not in ("mate-knbk", "mate-kbbk", "queen-knight-pawn", "imbalance-saavedra"):
                continue
            g = r["game"]
            tr, board = trace(r["fen"], g["moves"])
            scores = [s["score"] for s in r.get("vex_searches", []) if s.get("score_kind") == "cp"]
            entry = {"start": g.get("start"), "result": g.get("result"), "plies": g.get("plies"),
                     "before": g.get("before"), "after": g.get("after"), "final_fen": g.get("final_fen"),
                     "dtz_start": r.get("reference", {}).get("dtz"),
                     "vex_score_first": scores[0] if scores else None, "vex_score_last": scores[-1] if scores else None,
                     "vex_score_min": min(scores) if scores else None, "vex_score_max": max(scores) if scores else None,
                     "searches": len(r.get("vex_searches", [])),
                     "defender_cmd_last": tr[-1]["cmd"] if tr else None,
                     "defender_edge_share": round(sum(t["cmd"] >= 5 for t in tr) / len(tr), 3) if tr else None}
            if tr and "right" in tr[0]:
                entry["final_right_corner"] = tr[-1]["right"]
                entry["final_wrong_corner"] = tr[-1]["wrong"]
            result["endgame"][f"{r['id']}/{ev}"] = entry
    json.dump(result, open("games.json", "w", encoding="utf-8"), indent=1)
    for section, d in result.items():
        print("==", section)
        for k, v in d.items():
            print(k, json.dumps(v))


if __name__ == "__main__":
    main()
