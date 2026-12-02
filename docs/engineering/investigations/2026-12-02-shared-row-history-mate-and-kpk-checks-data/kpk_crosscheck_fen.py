def fen_of(wk, bk, p):
    b = [["1"] * 8 for _ in range(8)]
    for s, ch in ((wk, "K"), (bk, "k"), (p, "P")):
        b[s // 8][s % 8] = ch
    rows = []
    for r in range(7, -1, -1):
        out, run = "", 0
        for c in b[r]:
            if c == "1":
                run += 1
            else:
                out += (str(run) if run else "") + c
                run = 0
        rows.append(out + (str(run) if run else ""))
    return "/".join(rows) + " w - - 0 1"
