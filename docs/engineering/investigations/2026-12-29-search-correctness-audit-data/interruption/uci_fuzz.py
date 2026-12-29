import sys, random, time, chess
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *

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

def one(e, rng, stats, threads, multipv):
    b, cmd = rand_pos(rng)
    e.send(cmd)
    kind = rng.choice(["nodes","nodes","depth","movetime","clock","infinite","ponder","ponder","mate"])
    sm = None
    smtext = ""
    legal = [m.uci() for m in b.legal_moves]
    if legal and rng.random() < 0.2:
        sm = set(rng.sample(legal, rng.randint(1, min(3, len(legal)))))
        extra = rng.choice(["", " a1a1 zz", " e2e5"])
        smtext = " searchmoves " + " ".join(sm) + extra
    if kind == "nodes": go = f"go nodes {rng.choice([1,2,3,5,10,30,100,300,1000,5000,20000])}"
    elif kind == "depth": go = f"go depth {rng.choice([0,1,2,3,4,6,-3])}"
    elif kind == "movetime": go = f"go movetime {rng.choice([-5,0,1,2,31,35,80])}"
    elif kind == "clock":
        go = f"go wtime {rng.choice([-100,0,1,10,29,31,60,500,3000])} btime {rng.choice([-100,0,1,10,31,500,3000])}"
        if rng.random()<0.5: go += f" winc {rng.choice([0,-10,10,100])} binc {rng.choice([0,10,100])}"
    elif kind == "infinite": go = "go infinite"
    elif kind == "ponder": go = "go ponder " + rng.choice(["wtime 1000 btime 1000 winc 10 binc 10","movetime 50","nodes 500","depth 3","wtime 1 btime 1"])
    else: go = f"go mate {rng.choice([1,2,0,-1])}" + rng.choice([""," depth 3"," nodes 2000"])
    go += smtext
    lines = []
    t0 = time.time()
    e.send(go)
    action = None
    if kind in ("infinite","ponder","mate"):
        delay = rng.choice([0,0,0.001,0.01,0.05,0.2])
        time.sleep(delay)
        if rng.random() < 0.3:
            e.send("isready"); l = e.wait("readyok", 10, lines)
            if l is None: stats["probs"].append(f"isready unanswered during {cmd} | {go}")
        if kind == "ponder":
            action = rng.choice(["stop","ponderhit","ponderhit+stop","ponderhit x2"])
            if action == "stop": e.send("stop")
            elif action == "ponderhit":
                e.send("ponderhit")
                if "depth" in go or "movetime" in go or "wtime" in go: pass
                else: time.sleep(0.05); e.send("stop")
            elif action == "ponderhit+stop": e.send("ponderhit"); e.send("stop")
            else: e.send("ponderhit"); e.send("ponderhit")
            if action in ("ponderhit x2",) and "nodes" in go: e.send("stop")
        else:
            e.send("stop")
    if not any(x.startswith("bestmove") for x in lines):
        l = e.wait("bestmove", 30, lines)
        if l is None:
            stats["probs"].append(f"NO bestmove for {cmd} | {go} | {action}")
            return False
    el = time.time() - t0
    e.barrier(lines)
    p = check_answer(b, lines, sm)
    stats["n"] += 1
    stats[kind] = stats.get(kind,0)+1
    if p: stats["probs"].append(f"{p[:3]} :: {cmd} | {go} | T={threads} mpv={multipv}")
    if el > 8: stats["slow"].append(f"{el:.1f}s {go}")
    return True

def main():
    seed = int(sys.argv[1]); n = int(sys.argv[2])
    rng = random.Random(seed)
    stats = {"n":0,"probs":[], "slow":[]}
    configs = [(1,1,"Classical"),(4,1,"Classical"),(1,3,"Classical"),(3,4,"NNUE"),(1,1,"NNUE")]
    per = n // len(configs)
    for threads, mpv, ev in configs:
        e = Eng(opts=[("Threads",threads),("MultiPV",mpv),("EvalType",ev),("Hash",16)])
        for i in range(per):
            if rng.random() < 0.05: e.send("ucinewgame")
            if not one(e, rng, stats, threads, mpv):
                e.close(); e = Eng(opts=[("Threads",threads),("MultiPV",mpv),("EvalType",ev),("Hash",16)])
        e.send("quit")
        try: e.p.wait(10)
        except Exception: stats["probs"].append("quit did not exit"); e.p.kill()
        if e.p.returncode != 0: stats["probs"].append(f"exit code {e.p.returncode}")
        errs = [x for x in e.err if "Exception" in x or "Error" in x]
        if errs: stats["probs"].append("stderr: " + " / ".join(errs[:5]))
    print({k:v for k,v in stats.items() if k not in ("probs","slow")})
    print("problems", len(stats["probs"]))
    for p in stats["probs"][:40]: print("  ", p)
    print("slow", len(stats["slow"]), stats["slow"][:5])
main()
