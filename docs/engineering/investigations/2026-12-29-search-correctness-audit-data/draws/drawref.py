import chess, random, subprocess, sys

FENS = [chess.STARTING_FEN,
 "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
 "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
 "4k3/2p1p1p1/8/1P1P1P1P/1p1p1p1p/8/2P1P1P1/4K3 w - - 0 1",
 "8/8/8/8/k1pP3R/8/8/4K3 b - d3 0 1",
 "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
 "r3k2r/1p4p1/8/2P2P2/2p2p2/8/1P4P1/R3K2R w KQkq - 0 1",
 "4k3/8/8/8/8/8/8/R3K2R w KQ - 96 80",
 "4k1n1/8/8/8/8/8/8/1N2K1B1 w - - 90 60",
 "2b1k1b1/8/8/8/8/8/8/2B1K1B1 w - - 0 1",
 "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQK2R w KQkq - 0 5",
 "7k/8/8/8/1p1p4/8/2P1P3/K7 w - - 0 1",
 "8/8/8/2k5/2p2p2/8/1P1PK1P1/b6B w - - 0 1",
 "4k3/8/4r3/8/3pP3/8/8/4K3 b - e3 0 1",
]

def key(b):
    return (b.board_fen(), b.turn, b.clean_castling_rights(), b.ep_square if b.has_legal_en_passant() else None)

class Ref:
    def __init__(self, b):
        self.b = b.copy(); self.keys = [key(b)]; self.floor = 0; self.root = 0; self.nulls = []
    def move(self, m):
        self.b.push(m); self.keys.append(key(self.b))
    def undo(self):
        self.b.pop(); self.keys.pop()
    def snap(self):
        c = len(self.keys) - 1
        first = max(self.floor, c - max(0, self.b.halfmove_clock))
        self.keys = self.keys[first:]; self.floor = 0; self.root = len(self.keys) - 1; self.nulls = []
    def null(self):
        self.nulls.append(self.floor); self.floor = len(self.keys); self.b.push(chess.Move.null())
    def unnull(self):
        self.floor = self.nulls.pop(); self.b.pop()
    def query(self):
        b = self.b; c = len(self.keys) - 1; k = key(b)
        rep = 0; cnt = 0
        if c >= self.floor:
            first = max(self.floor, c - max(0, b.halfmove_clock))
            earlier = 0; cnt = 1
            for i in range(c - 1, first - 1, -1):
                if self.keys[i] == k:
                    cnt += 1
                    if i >= self.root: rep = 1
                    else:
                        earlier += 1
                        if earlier == 2: rep = 1
        three = 1 if sum(1 for x in self.keys if x == k) >= 3 else 0
        return dict(rep=rep, three=three, cnt=cnt, fifty=int(b.halfmove_clock >= 100),
                    insuff=int(b.is_insufficient_material()), mate=int(b.is_checkmate()), stale=int(b.is_stalemate()),
                    clock=b.halfmove_clock, legal=frozenset(m.uci() for m in b.legal_moves))

def pick(rng, b, mine):
    legal = list(b.legal_moves)
    r = rng.random()
    if len(mine) >= 1 and r < 0.6:
        last = mine[-1]
        rev = chess.Move(last.to_square, last.from_square)
        if rev in legal and not b.is_capture(rev) and b.piece_type_at(rev.from_square) != chess.PAWN:
            return rev
    if r < 0.72:
        dp = [m for m in legal if b.piece_type_at(m.from_square) == chess.PAWN and abs(m.to_square - m.from_square) == 16]
        if dp: return rng.choice(dp)
    if r < 0.8:
        ep = [m for m in legal if b.is_en_passant(m) or b.is_castling(m)]
        if ep and rng.random() < 0.7: return rng.choice(ep)
    quiet = [m for m in legal if not b.is_capture(m) and b.piece_type_at(m.from_square) != chess.PAWN]
    if quiet and r < 0.95: return rng.choice(quiet)
    return rng.choice(legal)

def game(rng, fen, plies, ops, exps):
    ref = Ref(chess.Board(fen)); ops.append("NEW " + fen)
    def q(tag):
        ops.append("Q"); e = ref.query(); e['tag'] = tag; e['fen'] = ref.b.fen(); exps.append(e)
    q("start")
    hist = {chess.WHITE: [], chess.BLACK: []}
    depth_after = []  # moves made since last snap / null, undoable
    searching = False
    for ply in range(plies):
        if ref.b.is_game_over(claim_draw=False) and ref.b.is_checkmate() or not any(ref.b.legal_moves):
            break
        x = rng.random()
        if x < 0.02:
            ops.append("SNAP"); ref.snap(); searching = True; depth_after = []; q("snap")
        elif searching and x < 0.05 and not ref.b.is_check():
            # null-move subtree: null, a few moves, unwind
            ops.append("NULL"); ref.null(); q("null")
            made = 0
            saved = {k: list(v) for k, v in hist.items()}
            for _ in range(rng.randint(1, 14)):
                if not any(ref.b.legal_moves): break
                if rng.random() < 0.08 and not ref.b.is_check():
                    break
                m = pick(rng, ref.b, hist[ref.b.turn]); hist[ref.b.turn].append(m)
                ops.append("M " + m.uci()); ref.move(m); made += 1; q("innull")
            for _ in range(made):
                ops.append("UNDO"); ref.undo()
            ops.append("UNNULL"); ref.unnull(); hist = saved; q("unnull")
        elif searching and x < 0.12 and depth_after:
            n = rng.randint(1, len(depth_after))
            for _ in range(n):
                ops.append("UNDO"); ref.undo(); mv, col = depth_after.pop(); hist[col].pop()
            q("undo")
        m = None
        if not any(ref.b.legal_moves): break
        m = pick(rng, ref.b, hist[ref.b.turn]); hist[ref.b.turn].append(m); depth_after.append((m, ref.b.turn))
        ops.append("M " + m.uci()); ref.move(m); q("move")

def main(seed, ngames, plies):
    rng = random.Random(seed); ops = []; exps = []
    for g in range(ngames):
        fen = FENS[g % len(FENS)]
        game(rng, fen, plies, ops, exps)
    p = subprocess.run(["java", "-cp", "@WORK@/work/c2/java:@WORK@/wt/c2/engine-core/target/classes", "DrawHarness"],
                       input="\n".join(ops) + "\n", capture_output=True, text=True)
    lines = [l for l in p.stdout.split("\n") if l]
    ill = [l for l in lines if l.startswith("ILLEGAL")]
    if ill: print("ILLEGAL", ill[:3])
    lines = [l for l in lines if not l.startswith("ILLEGAL")]
    if len(lines) != len(exps):
        print("count mismatch", len(lines), len(exps), p.stderr[-2000:]); return
    bad = {}; examples = {}
    zob = {}
    collisions = 0; splits = 0; k2z = {}
    stats = dict(rep=0, three=0, fifty=0, insuff=0, mate=0, stale=0, epleg=0)
    for l, e in zip(lines, exps):
        z, fen, rep, three, cnt, fifty, insuff, mate, stale, rz, clock, lm = l.split(";")
        got = dict(rep=int(rep), three=int(three), cnt=int(cnt), fifty=int(fifty), insuff=int(insuff), mate=int(mate),
                   stale=int(stale), clock=int(clock), legal=frozenset(x for x in lm.split(",") if x))
        for f in got:
            if got[f] != e[f]:
                bad[f] = bad.get(f, 0) + 1; examples.setdefault(f, (e['tag'], e['fen'], fen, got[f], e[f]))
        if rz != "1":
            bad['rehash'] = bad.get('rehash', 0) + 1; examples.setdefault('rehash', (e['tag'], e['fen'], fen))
        b = chess.Board(e['fen']); k = key(b)
        if k in k2z and k2z[k] != z: splits += 1; examples.setdefault('split', (e['fen'], k2z[k], z))
        k2z.setdefault(k, z)
        if z in zob and zob[z] != k: collisions += 1; examples.setdefault('coll', (e['fen'], zob[z], k))
        zob.setdefault(z, k)
        for f in ('rep', 'three', 'fifty', 'insuff', 'mate', 'stale'):
            stats[f] += e[f]
        if b.has_legal_en_passant(): stats['epleg'] += 1
    print("seed", seed, "queries", len(exps), "distinct", len(k2z), "mismatch", bad, "split", splits, "collision", collisions, "positives", stats)
    for k, v in examples.items(): print(k, v)

main(int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
