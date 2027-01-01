"""Find a game history after which the tablebase server's first move completes a threefold."""
import random, sys, collections
import chess
sys.path.insert(0, sys.argv[2])   # own scripts directory
sys.argv = [sys.argv[0], sys.argv[1]]
import oracle

def key(b): return " ".join(b.fen().split()[:4])

start = "8/8/8/8/8/4k3/8/Q3K3 w - - 0 1"
best_cache = {}
def best(b):
    k = b.fen()
    if k not in best_cache:
        best_cache[k] = oracle.ranked_moves(b)[0][1]
    return best_cache[k]

rng = random.Random(1)
for trial in range(200000):
    b = chess.Board(start)
    seen = collections.Counter([key(b)])
    moves = []
    for ply in range(14):
        if b.turn == chess.WHITE:
            m = chess.Move.from_uci(best(b)) if ply >= 8 and rng.random() < 0.2 else rng.choice(
                [x for x in b.legal_moves if b.piece_type_at(x.from_square) == chess.QUEEN and x.from_square in (chess.A1, chess.B1, chess.A2, chess.B2)
                 and x.to_square in (chess.A1, chess.B1, chess.A2, chess.B2)] or list(b.legal_moves))
        else:
            m = rng.choice([x for x in b.legal_moves if x.to_square in (chess.E3, chess.D3, chess.D4, chess.E4)] or list(b.legal_moves))
        moves.append(m.uci())
        b.push(m)
        seen[key(b)] += 1
        if seen[key(b)] >= 3 or b.is_game_over() or b.is_attacked_by(chess.BLACK, b.king(chess.WHITE) if False else chess.A1) and False:
            break
        if b.turn == chess.WHITE:
            x = best(b)
            mv = chess.Move.from_uci(x)
            b.push(mv)
            k = key(b)
            n = seen[k]
            b.pop()
            if n >= 2 and b.piece_at(mv.from_square) is not None:
                print("moves", " ".join(moves))
                print("fen at decision", b.fen())
                print("server first move", x, "-> occurrences after it:", n + 1)
                print("winning non-repeating alternatives exist:",
                      [y.uci() for y in b.legal_moves if y.uci() != x and (b.push(y) or True) and (seen[key(b)] == 0 and oracle.TB.probe_wdl(b) == -2) | (b.pop() is None) and False])
                alts = []
                for y in list(b.legal_moves):
                    b.push(y)
                    try:
                        if seen[key(b)] == 0 and oracle.TB.probe_wdl(b) == -2:
                            alts.append(y.uci())
                    except Exception:
                        pass
                    b.pop()
                print("winning alternatives to unseen positions:", len(alts), alts[:6])
                sys.exit(0)
print("none found")
