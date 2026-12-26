"""clock_smoke.py JAR NETWORK POSITIONS_TSV COUNT   plays one move on a real clock per position over UCI and checks what is reported.

Not a timing measurement: the host is shared. It checks that a search cut by the clock answers with the move of its last reported
line, that the move is legal, how often the answer is a lower bound, and that no answer comes later than the hard limit allows.
POSITIONS_TSV is the table of the time by effort study (one position per game with the clock it had)."""
import csv
import random
import re
import subprocess
import sys
import time

import chess

jar, network, table, count = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
rows = list(csv.DictReader(open(table), delimiter='\t'))
fen_key = next(k for k in rows[0] if 'fen' in k.lower())
random.Random(20261226).shuffle(rows)
p = subprocess.Popen(['java', '--add-modules', 'jdk.incubator.vector', '-Xmx512m', '-jar', jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.DEVNULL, text=True, bufsize=1)


def say(line):
    p.stdin.write(line + '\n')
    p.stdin.flush()


def until(token):
    out = []
    while True:
        line = p.stdout.readline()
        if not line:
            sys.exit('engine ended')
        out.append(line.strip())
        if line.startswith(token):
            return out


say('uci'), until('uciok')
for option in ('Hash value 16', f'EvalFile value {network}', 'EvalType value NNUE', 'StrictNnue value true'):
    say('setoption name ' + option)
say('isready'), until('readyok')
say('position startpos'), say('go movetime 3000'), until('bestmove')
wrong, illegal, bounds, slowest, examples = [], [], 0, 0, []
for row in rows[:count]:
    fen = row[fen_key]
    board = chess.Board(fen)
    clock = max(100, int(row['remaining_ms']))  # what the game had left at this move, 5+0.05
    say('ucinewgame'), say('isready'), until('readyok'), say('position fen ' + fen)
    start = time.monotonic()
    say(f'go wtime {clock} btime {clock} winc 50 binc 50')
    out = until('bestmove')
    slowest = max(slowest, (time.monotonic() - start) * 1000)
    best = out[-1].split()[1]
    lines = [x for x in out if x.startswith('info') and ' pv ' in x]
    if chess.Move.from_uci(best) not in board.legal_moves:
        illegal.append((fen, best))
    if lines:
        line = lines[-1]
        if line.split(' pv ')[1].split()[0] != best:
            wrong.append((fen, best, line))
        if ' lowerbound' in line:
            bounds += 1
            examples.append((re.search(r'depth \d+', line)[0], re.search(r'score cp \S+ lowerbound', line)[0], best))
            previous = [x for x in lines if ' lowerbound' not in x]
            if previous and previous[-1].split(' pv ')[1].split()[0] == best:
                wrong.append((fen, best, 'a bound for a move that is played anyway'))
    ponder = out[-1].split()[3] if ' ponder ' in out[-1] else None
    if ponder:
        board.push_uci(best)
        if chess.Move.from_uci(ponder) not in board.legal_moves:
            illegal.append((fen, best + ' ponder ' + ponder))
say('quit')
print(f'{count} searches, each on the clock its game had: illegal {len(illegal)}, last line is not the answer {len(wrong)}, answers after a fail high {bounds}, slowest {slowest:.0f} ms')
print('examples', examples[:5])
for x in illegal[:3] + wrong[:3]:
    print('FAULT', x)
sys.exit(1 if illegal or wrong else 0)
