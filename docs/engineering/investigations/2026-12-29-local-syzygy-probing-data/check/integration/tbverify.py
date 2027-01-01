# usage: tbverify.py JSONL MAXPLY LIMIT : AND-OR proof of tablebase score claims (python-chess)
import sys, json, chess, chess.syzygy, collections, time, chess.polyglot
S = '@SHARED@/tb'
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
class Timeout(Exception): pass
def forced(b, winner, d, ply, seen, memo, deadline):
    if b.is_checkmate(): return b.turn != winner
    if b.halfmove_clock >= 100 or b.is_insufficient_material() or b.is_stalemate(): return False
    if ply and b.halfmove_clock == 0 and chess.popcount(b.occupied) <= 5 and not b.castling_rights:
        w = tb.get_wdl(b)
        if w is not None: return w == (2 if b.turn == winner else -2)
    if d == 0: return False
    k = (b._transposition_key(), b.halfmove_clock if b.halfmove_clock + d >= 100 else -1)
    hit = memo.get(k)
    if hit is not None:
        if hit[0] is True and hit[1] <= d: return True
        if hit[0] is False and hit[1] >= d: return False
    if k[0] in seen: return False
    if time.time() > deadline: raise Timeout()
    seen.add(k[0])
    moves = sorted(b.legal_moves, key=lambda m: (not b.is_capture(m), not b.gives_check(m), b.piece_type_at(m.from_square) != chess.PAWN))
    if b.turn == winner:
        res = False
        for m in moves:
            b.push(m); r = forced(b, winner, d - 1, ply + 1, seen, memo, deadline); b.pop()
            if r: res = True; break
    else:
        res = True
        for m in moves:
            b.push(m); r = forced(b, winner, d - 1, ply + 1, seen, memo, deadline); b.pop()
            if not r: res = False; break
    seen.discard(k[0])
    memo[k] = (res, d)
    return res
def main():
    st = collections.Counter(); maxply = int(sys.argv[2]); limit = int(sys.argv[3]); start = time.time()
    plies = collections.Counter()
    for line in open(sys.argv[1]):
        r = json.loads(line)
        claims = {v for d, k, v, pv in r['infos'] if k == 'cp' and abs(v) >= 99616}
        if not claims: continue
        final = r['infos'][-1]
        if time.time() - start > limit: st['not-run'] += 1; continue
        done = {}
        for v in sorted(claims, key=abs, reverse=True):
            sign = 1 if v > 0 else -1
            ply = 99744 - abs(v); plies[ply] += 1
            if sign in done: continue
            if ply > maxply: st['deep'] += 1; continue
            b = chess.Board(r['fen'])
            winner = b.turn if sign > 0 else not b.turn
            memo = {}; ok = False
            dl = time.time() + 8
            try:
                for d in range(max(1, ply - 2), min(maxply, ply + 4) + 1):
                    if (d - ply) % 2: continue
                    if forced(b, winner, d, 0, set(), memo, dl): ok = d; break
            except Timeout:
                st['timeout'] += 1; continue
            if ok:
                done[sign] = ok; st['proved' if ok <= ply else 'proved-longer'] += 1
                if ok > ply and st['proved-longer'] <= 8: print('LONGER', r['fen'], v, 'ply', ply, 'ok', ok, 'best', r['best'], final[:3], ' '.join(final[3]))
            else:
                st['UNPROVED'] += 1
                if st['UNPROVED'] <= 20: print('UNPROVED', r['fen'], v, 'ply', ply, 'final', final[:3], ' '.join(final[3]), 'best', r['best'], flush=True)
    print(dict(st)); print('claimed plies', sorted(plies.items()))
main()
