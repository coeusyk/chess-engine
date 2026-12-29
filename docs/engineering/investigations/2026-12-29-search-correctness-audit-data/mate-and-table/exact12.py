import chess, chess.syzygy
exec(open('thrown.py').read().split('def gen(rng):')[0])
cases=[eval(l) for l in open('../out/find4.txt')]
for fen,fake,wins in cases:
    b=chess.Board(fen)
    f=[keeps(b,chess.Move.from_uci(m)) for m in fake]; w=[keeps(b,chess.Move.from_uci(m)) for m in wins]
    print(fen,'fake keeps win',f,'| winning keeps',w)
