import sys, random, time, chess
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *
from uci_fuzz_lib import rand_pos

def run(seed, rounds):
    rng = random.Random(seed)
    probs = []
    total_go = 0
    for r in range(rounds):
        e = Eng(opts=[("Hash", 4)])
        board = chess.Board(); gos = []  # (board, searchmoves)
        cmds = []
        for i in range(rng.randint(10, 60)):
            x = rng.random()
            if x < 0.25:
                b, cmd = rand_pos(rng); board = b; e.send(cmd); cmds.append(cmd)
            elif x < 0.55:
                kind = rng.choice(["go infinite","go","go ponder wtime 300 btime 300","go nodes 2000","go depth 3","go movetime 20","go wtime 200 btime 200","go mate 1","go depth 30","go nodes 1"])
                gos.append((board.copy(), kind)); e.send(kind); cmds.append(kind)
            elif x < 0.65: e.send("stop"); cmds.append("stop")
            elif x < 0.70: e.send("ponderhit"); cmds.append("ponderhit")
            elif x < 0.75: e.send("isready"); cmds.append("isready")
            elif x < 0.93:
                opt = rng.choice([("Hash",rng.choice([1,2,8])),("Threads",rng.choice([1,2,4])),("MultiPV",rng.choice([1,3,7])),
                    ("EvalType",rng.choice(["NNUE","Classical"])),("Contempt",50),("PawnHashSize",2),("MoveOverhead",rng.choice([0,10,5000])),
                    ("OwnBook",rng.choice(["true","false"])),("BookVariance",10),("NnueDebug",rng.choice(["true","false"])),("SyzygyOnline","false"),("Ponder","true")])
                c = f"setoption name {opt[0]} value {opt[1]}"; e.send(c); cmds.append(c)
            elif x < 0.96: e.send("ucinewgame"); board = chess.Board(); e.send("position startpos"); cmds.append("ucinewgame")
            else:
                c = rng.choice(["eval","nnue verify","nnue acc","debug on","register later","xyzzy", "position fen 8/8/8/8/8/8/8/8 w - - 0 1","setoption name Foo","setoption","position"]); e.send(c); cmds.append(c)
            if rng.random() < 0.6: time.sleep(rng.choice([0,0.001,0.005,0.03,0.1]))
        e.send("stop")
        e.send("isready")
        # collect until all bestmoves and the final readyok
        end = time.time() + 40
        while time.time() < end:
            n = sum(1 for _, l in e.log if l.startswith("bestmove"))
            if n >= len(gos): break
            time.sleep(0.05)
        time.sleep(0.2)
        bms = [l for _, l in e.log if l.startswith("bestmove")]
        alive = e.p.poll() is None
        e.close()
        total_go += len(gos)
        if not alive: probs.append(f"seed {seed} round {r}: engine died {e.err[-5:]} cmds={cmds[-6:]}")
        if len(bms) != len(gos):
            probs.append(f"seed {seed} round {r}: {len(bms)} bestmoves for {len(gos)} go; cmds={cmds}")
        else:
            for (b, kind), bm in zip(gos, bms):
                p = check_answer(b, [bm])
                if p: probs.append(f"seed {seed} round {r}: {p} {kind} {b.fen()} cmds={cmds}")
        errs = [x for x in e.err if "Exception" in x or "Error " in x]
        if errs: probs.append(f"seed {seed} round {r}: stderr {errs[:5]}")
    print("rounds", rounds, "go commands", total_go, "problems", len(probs))
    for p in probs[:10]: print("  ", p[:1500])

run(int(sys.argv[1]), int(sys.argv[2]))
