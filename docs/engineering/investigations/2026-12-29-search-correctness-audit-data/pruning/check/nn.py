import sys; sys.path.insert(0,'@WORK@/work/c4-verify/h')
from uci import run
KID='position startpos moves d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8 f1e2 e7e5 d4e5 d6e5'
for jvm in ((), ('-Dvex.off=q_delta',)):
    print(jvm or 'nnue default', *run(KID, range(1,7), jvm=jvm, opts=[('EvalType','NNUE')]), sep='\n  ')
