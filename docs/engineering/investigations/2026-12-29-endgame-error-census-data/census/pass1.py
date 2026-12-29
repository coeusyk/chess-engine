#!/usr/bin/env python3
"""Pass 1: replay every committed PGN game once. Usage: pass1.py SHARD NSHARDS OUT.jsonl
One JSON record per game: identity, headers, ending, entry into <=7..<=3 men, and the move tail from the first
position with at most 7 men (start FEN of the tail + UCI moves + engine comments)."""
import chess, chess.pgn, chess.syzygy, gzip, hashlib, io, json, re, subprocess, sys
WT = '@WORK@/wt/d'
shard, n, outp = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
files = [f for f in subprocess.check_output(['git', '-C', WT, 'ls-files', '*.pgn', '*.pgn.gz']).decode().split('\n') if f]

def opener(f):
    if f.endswith('.gz'):
        return io.StringIO(gzip.open(f'{WT}/{f}', 'rt', encoding='utf-8', errors='replace').read())
    return io.StringIO(open(f'{WT}/{f}', encoding='utf-8', errors='replace').read())

def sig(board):
    return chess.syzygy.normalize_tablename(chess.syzygy.calc_key(board))

REASON = re.compile(r'(White mates|Black mates|White wins by adjudication|Black wins by adjudication|Draw by adjudication|'
                    r'Draw by 3-fold repetition|Draw by fifty moves rule|Draw by insufficient mating material|Draw by stalemate|'
                    r'No result|loses on time|disconnects|connection stalls|makes an illegal move)')
for filenum, f in enumerate(files):
    with_ = open(outp, 'a' if filenum else 'w')
    fh = opener(f)
    idx = 0
    while True:
        if (filenum + idx) % n != shard:
            if not chess.pgn.skip_game(fh):
                break
            idx += 1
            continue
        game = chess.pgn.read_game(fh)
        if game is None:
            break
        idx += 1
        h = dict(game.headers)
        board = game.board()
        start_fen = board.fen()
        moves, comments = [], []
        for node in game.mainline():
            moves.append(node.move.uci())
            comments.append(' '.join(node.comments))
        last_comment = comments[-1] if comments else ' '.join(game.comments)
        m = REASON.findall(last_comment)
        entries = {}
        tail_fen, tail_start = None, None
        def note(b, ply):
            global tail_fen, tail_start
            men = chess.popcount(b.occupied)
            if men <= 7 and tail_fen is None:
                tail_fen, tail_start = b.fen(), ply
            for k in (7, 6, 5, 4, 3):
                if men <= k and str(k) not in entries:
                    entries[str(k)] = {'ply': ply, 'fullmove': b.fullmove_number, 'sig': sig(b), 'men': men,
                                       'fen': b.fen(), 'clock': b.halfmove_clock, 'white_key': chess.syzygy.calc_key(b)}
        note(board, 0)
        for i, u in enumerate(moves):
            board.push_uci(u)
            note(board, i + 1)
        rec = {
            'file': f, 'idx': idx, 'headers': h, 'start_fen': start_fen, 'errors': [str(e) for e in game.errors],
            'nplies': len(moves),
            'key': hashlib.sha1(json.dumps([start_fen, moves, comments, h.get('White'), h.get('Black'), h.get('Result'),
                                            h.get('GameStartTime')]).encode()).hexdigest(),
            'movekey': hashlib.sha1(json.dumps([start_fen, moves, h.get('Result')]).encode()).hexdigest(),
            'reason': m[-1] if m else '',
            'entries': entries,
            'tail_start': tail_start, 'tail_fen': tail_fen,
            'tail_moves': moves[tail_start:] if tail_start is not None else [],
            'tail_comments': comments[tail_start:] if tail_start is not None else [],
            'end': {'men': chess.popcount(board.occupied), 'fen': board.fen(), 'clock': board.halfmove_clock,
                    'mate': board.is_checkmate(), 'stalemate': board.is_stalemate(),
                    'insufficient': board.is_insufficient_material(), 'rep3': board.is_repetition(3),
                    'sig': sig(board)},
        }
        with_.write(json.dumps(rec) + '\n')
    with_.close()
