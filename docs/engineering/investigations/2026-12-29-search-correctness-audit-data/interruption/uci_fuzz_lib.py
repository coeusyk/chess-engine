import random, chess
def rand_game(rng):
    b = chess.Board(); moves = []
    for _ in range(rng.choice([0,1,2,5,10,20,40,80,120,200])):
        if b.is_game_over(): break
        m = rng.choice(list(b.legal_moves)); b.push(m); moves.append(m.uci())
    return b, moves

FENS = ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/P1k5/8/8/8/8/6pp/4K3 w - - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
        "8/8/4k3/8/8/4K3/4R3/8 w - - 99 80",
        "7k/8/6Q1/8/8/8/8/K7 b - - 0 1",
        "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1",
        "4k3/8/8/8/8/8/3q4/4K2R w K - 0 1",
        "1rb2r1k/pp1Nb1p1/2pp2Q1/6Np/3P3P/4P1P1/PP3P2/R1B1K2R b KQ - 0 14"]

def rand_pos(rng):
    r = rng.random()
    if r < 0.25:
        f = rng.choice(FENS); b = chess.Board(f); moves = []
        for _ in range(rng.choice([0,0,1,2,6])):
            if b.is_game_over(): break
            m = rng.choice(list(b.legal_moves)); b.push(m); moves.append(m.uci())
        cmd = f"position fen {f}" + (f" moves {' '.join(moves)}" if moves else "")
        return b, cmd
    b, moves = rand_game(rng)
    return b, "position startpos" + (f" moves {' '.join(moves)}" if moves else "")

