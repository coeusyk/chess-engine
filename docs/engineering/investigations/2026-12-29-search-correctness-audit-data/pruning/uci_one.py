import sys
exec(open('@WORK@/work/c4/uci.py').read())
e=E()
for fen,depths in [(sys.argv[1],[int(x) for x in sys.argv[2].split(',')])]:
    for d in depths:
        out=e.go(fen,'depth %d'%d)
        info=[l for l in out if l.startswith('info') and ' score ' in l]
        print(info[-1][:200]); print(out[-1])
e.quit()
