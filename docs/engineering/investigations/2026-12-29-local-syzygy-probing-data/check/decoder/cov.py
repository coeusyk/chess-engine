import sys, chess, chess.syzygy
tb = chess.syzygy.open_tablebase(sys.argv[1])
for d in sys.argv[2:]:
    tb.add_directory(d)
under = epmatter = epn = fewer = promo_pos = cursed = 0
for line in open("pos.txt"):
    fen, tag, name = line.strip().split("|")
    b = chess.Board(fen)
    stm = bin(b.occupied_co[b.turn]).count("1")
    opp = bin(b.occupied_co[not b.turn]).count("1")
    if stm < opp:
        fewer += 1
    if tag == "p7" and promo_pos < 4000:
        ups = [m for m in b.legal_moves if m.promotion]
        if ups:
            promo_pos += 1
            res = {}
            for m in ups:
                b.push(m); res.setdefault((m.from_square, m.to_square), {})[m.promotion] = -tb.probe_wdl(b); b.pop()
            if any(r.get(chess.QUEEN, -9) < 2 and max(v for k, v in r.items() if k != chess.QUEEN) == 2 for r in res.values()) and tb.probe_wdl(b) == 2:
                under += 1
    if tag == "ep" and epn < 5000:
        epn += 1
        w = tb.probe_wdl(b); d = tb.probe_dtz(b)
        c = b.copy(); c.ep_square = None
        if (w, d) != (tb.probe_wdl(c), tb.probe_dtz(c)):
            epmatter += 1
print("underpromotion-only-winning", under, "of", promo_pos, "promotion positions")
print("ep changes answer", epmatter, "of", epn)
print("side with fewer pieces to move", fewer)
