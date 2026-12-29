import sys, subprocess
sys.path.insert(0,'@WORK@/work/c4-verify/h')
import uci
P = '@WORK@/work/c4-verify/patched'
J = uci.JAR
orig = subprocess.Popen
def run_patched(position, depths, jvm=(), opts=()):
    def Popen(cmd, **kw):
        cmd = cmd[:cmd.index('-jar')] + ['-cp', P + ':' + J, 'coeusyk.game.chess.uci.UciApplication']
        return orig(cmd, **kw)
    uci.subprocess.Popen = Popen
    try: return uci.run(position, depths, jvm, opts)
    finally: uci.subprocess.Popen = orig
KID='position startpos moves d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8 f1e2 e7e5 d4e5 d6e5'
P1='position fen k7/B5p1/2ppp3/3Qrn2/P5P1/5P1B/1Pq5/3R3K w - - 0 1'
P2='position fen k4B2/2p5/p7/1p1p4/2R2P2/P1P1rP1R/3QP1P1/2K2q2 w - - 0 1'
for name,pos in (('KID',KID),('P1',P1),('P2',P2)):
    print(name, 'develop   ', *uci.run(pos, range(1,7)), sep='\n    ')
    print(name, 'queen=1200', *run_patched(pos, range(1,7)), sep='\n    ')
