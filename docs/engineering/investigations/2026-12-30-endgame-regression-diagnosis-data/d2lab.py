"""Diagnosis of the KRB v KR first move. Imports lab.py unchanged. Run through run.sh with the lab environment.

    d2lab.py search NODES SPEC...      SPEC is jar/off/only/props, empty parts allowed, props are diag.NAME=VALUE joined by ';'
"""
import re
import sys

import chess

import lab

FEN = "3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1"


def run(jar, nodes, off="", only="", props=(), fen=FEN):
    with lab.engine(jar, off, True, extra=[f"-Ddiag.{p}" for p in props]) as vex:
        vex.uci.send("position fen " + fen)
        vex.uci.send(f"go nodes {nodes}" + (" searchmoves " + only if only else ""))
        lines, best = vex.uci.read_until(lambda s: s.startswith("bestmove"), 900)
    return lines, best


def parse(line):
    w = line.split()
    d = {k: w[w.index(k) + 1] for k in ("depth", "nodes") if k in w}
    d["score"] = w[w.index("score") + 2] if "score" in w else "?"
    d["bound"] = "L" if "lowerbound" in w else "U" if "upperbound" in w else ""
    d["pv"] = w[w.index("pv") + 1:] if "pv" in w else []
    return d


def show(lines, best, first=12, pv=4):
    for d in map(parse, (s for s in lines if " pv " in s)):
        if int(d["depth"]) >= first:
            print(f"  d{d['depth']} {d['score']}{d['bound']} n{int(d['nodes']) / 1e6:.2f}M {' '.join(d['pv'][:pv])}")
    print(" ", best, flush=True)


def variants():
    """The corpus position under the 8 symmetries of a pawnless board, each also with the colours swapped."""
    base = chess.Board(FEN)
    ident = lambda bb: bb
    flips = (chess.flip_vertical, chess.flip_horizontal, chess.flip_diagonal, chess.flip_anti_diagonal)
    half = lambda bb: chess.flip_vertical(chess.flip_horizontal(bb))
    quarter = lambda bb: chess.flip_vertical(chess.flip_diagonal(bb))
    three = lambda bb: chess.flip_horizontal(chess.flip_diagonal(bb))
    local, out = lab.Local(), []
    for k, f in enumerate((ident, half, quarter, three, *flips)):
        board = base.transform(f)
        for colour, b in (("b", board), ("w", board.mirror())):
            draws = [m["uci"] for m in local.get(b.fen())["moves"] if m["category"] == "draw"]
            assert len(draws) == 1, (b.fen(), draws)
            out.append((f"{k}{colour}", b.fen(), draws[0]))
    assert len({fen for _, fen, _ in out}) == 16
    return out


def sym(nodes, specs):
    local = lab.Local()
    for spec in specs:
        jar, off, _, props = (spec.split("/") + ["", "", ""])[:4]
        by_depth, final = {}, []
        with lab.engine(jar, off, True, extra=[f"-Ddiag.{p}" for p in props.split(";") if p]) as vex:
            for name, fen, draw in variants():
                vex.uci.send("ucinewgame")
                vex.uci.send("position fen " + fen)
                vex.uci.send(f"go nodes {nodes}")
                lines, best = vex.uci.read_until(lambda s: s.startswith("bestmove"), 900)
                move = best.split()[1]
                entry = {m["uci"]: m for m in local.get(fen)["moves"]}
                final.append((name, int(entry[move]["category"] == "draw"), move))
                for d in map(parse, (s for s in lines if " pv " in s)):
                    if not d["bound"]:
                        by_depth.setdefault(int(d["depth"]), {})[name] = int(d["pv"][0] == draw)
        print(f"== {spec} nodes {nodes}: draws kept {sum(k for _, k, _ in final)}/16",
              " ".join(f"{n}:{'+' if k else '-'}" for n, k, _ in final))
        print("   right move at completed depth (right/positions that completed it):",
              " ".join(f"d{d} {sum(v.values())}/{len(v)}" for d, v in sorted(by_depth.items()) if d >= 12), flush=True)


def evaluation(vex, fen):
    vex.uci.send("position fen " + fen)
    vex.uci.send("eval")
    vex.uci.send("isready")
    lines, _ = vex.uci.read_until(lambda s: s == "readyok", 60)
    return lines


def walk(first, plies):
    """The line after 'first' in which the winner takes the shortest way by the local tables and the loser the longest."""
    local, board = lab.Local(), chess.Board(FEN)
    board.push_uci(first)
    with lab.engine("new", net=True) as vex:
        for ply in range(1, plies + 1):
            text = " ".join(s.replace("info string ", "") for s in evaluation(vex, board.fen()))
            entry = local.get(board.fen())
            print(f"ply {ply:2d} {'w' if board.turn else 'b'} {entry['category']:4s} dtz {entry['dtz']:3} {board.fen().split()[0]:28s} {text[-90:]}")
            if board.is_game_over() or len(board.piece_map()) < 5:
                break
            if entry["category"] == "win":
                options = [m for m in entry["moves"] if m["category"] == "loss"]
                zeroing = [m for m in options if board.is_zeroing(chess.Move.from_uci(m["uci"]))]
                move = (zeroing or sorted(options, key=lambda m: abs(m["dtz"] or 0)))[0]["uci"]
            else:
                move = max(entry["moves"], key=lambda m: abs(m["dtz"] or 0))["uci"]
            print("      ", move)
            board.push_uci(move)


def evals():
    """The static value of the root and of the position after every root move, from the mover's side, with the exact result."""
    local, board = lab.Local(), chess.Board(FEN)
    with lab.engine("new", net=True) as vex:
        print("root", evaluation(vex, FEN)[:-1])
        for m in local.get(FEN)["moves"]:
            board.push_uci(m["uci"])
            text = " ".join(evaluation(vex, board.fen())[:-1])
            found = re.search(r"float32 oracle score\s+([+-][\d.]+)", text)
            # The child is White to move: negate for Black. 'category' is from the child's side.
            print(f"  {m['uci']} child {m['category']:4s} dtz {m['dtz']:3} static for black {-float(found.group(1)):+8.1f}")
            board.pop()


def horizon(nodes, jars):
    """Where on the refutation of b2d2 a search first sees the win: score for White, positions every second White move."""
    local, board = lab.Local(), chess.Board(FEN)
    board.push_uci("b2d2")
    line = []
    for ply in range(1, 28):
        entry = local.get(board.fen())
        if ply % 4 == 1:
            line.append((ply, entry["dtz"], board.fen()))
        if entry["category"] == "win":
            options = [m for m in entry["moves"] if m["category"] == "loss"]
            zeroing = [m for m in options if board.is_zeroing(chess.Move.from_uci(m["uci"]))]
            move = (zeroing or sorted(options, key=lambda m: abs(m["dtz"] or 0)))[0]["uci"]
        else:
            move = max(entry["moves"], key=lambda m: abs(m["dtz"] or 0))["uci"]
        if board.is_capture(chess.Move.from_uci(move)):
            print("  rook falls at ply", ply)
            break
        board.push_uci(move)
    for jar in jars:
        for ply, dtz, fen in line:
            lines, best = run(jar, nodes, fen=fen)
            d = [x for x in map(parse, (s for s in lines if " pv " in s)) if not x["bound"]][-1]
            print(f"  {jar} from ply {ply:2d} (exact: {dtz} plies to the capture) White {d['score']} at d{d['depth']}", flush=True)


def main():
    if sys.argv[1] == "search":
        nodes = int(sys.argv[2])
        for spec in sys.argv[3:]:
            jar, off, only, props = (spec.split("/") + ["", "", ""])[:4]
            print("==", spec, nodes)
            show(*run(jar, nodes, off, only, [p for p in props.split(";") if p]))
    elif sys.argv[1] == "sym":
        sym(int(sys.argv[2]), sys.argv[3:])
    elif sys.argv[1] == "horizon":
        horizon(int(sys.argv[2]), sys.argv[3:])
    elif sys.argv[1] == "evals":
        evals()
    elif sys.argv[1] == "walk":
        walk(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1] == "same":
        nodes, a, b = int(sys.argv[2]), sys.argv[3], sys.argv[4]
        fens = [FEN, *lab.only_draws(int(sys.argv[5]), 77)]
        different = total = 0
        for fen in fens:
            got = []
            for jar in (a, b):
                lines, best = run(jar, nodes, fen=fen)
                got.append([(d["depth"], d["score"], d["bound"], d["nodes"], d["pv"]) for d in map(parse, (s for s in lines if " pv " in s))] + [best])
            total += len(got[0])
            different += got[0] != got[1]
        print(f"positions {len(fens)} lines {total} different positions {different}")


if __name__ == "__main__":
    main()
