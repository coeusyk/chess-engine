#!/usr/bin/env python3
"""Count, in every PGN with engine comments that the repository has ever held, the Vex moves without a score.

Usage:
  exposure_count.py list REPO > sources.tsv
      every blob of a .pgn, .pgn.gz or .zip file in the history of any ref: blob, date, commit, path
  exposure_count.py count REPO sources.tsv OUT_DIR [SHARD SHARDS]
      writes OUT_DIR/shard-S.json for the sources of one shard
  exposure_count.py report OUT_DIR
      merges the shards and writes exposure-summary.txt, exposure-moves.tsv and exposure-files.tsv into OUT_DIR

Cute Chess writes no score and depth for a move whose engine sent no info line with a depth: the move has no comment at all,
or a comment that holds only a time or a termination. Vex sends no such line in two cases, a forced move (one legal move,
answered without a search) and a search that ends before it has scored a root move. So a move without a score in a position
with two or more legal moves is the only trace an unscored answer can leave. Needs python-chess (run with 1.11.2).
"""
import collections
import gzip
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import zipfile

VEX = re.compile(r'^(Vex|NEW|OLD|Vex-.*)$')
TOKEN = re.compile(r'\{[^}]*\}|\d+\.+|1-0|0-1|1/2-1/2|\*|[^\s{}]+')
SKIP = re.compile(r'\d+\.+|1-0|0-1|1/2-1/2|\*')
SCORE = re.compile(r'\s*([+-]?M?\d+(?:\.\d+)?)/(\d+)\s+(\d+(?:\.\d+)?)(m?)s')
TIME = re.compile(r'\s*(\d+(?:\.\d+)?)(m?)s')

# Builds with the depth 1 hard stop and the warm-up of #427 and #438 (develop from 2026-12-08, v0.8.0 and later) set and
# enforce a move's limits as develop a417664c does. A source is "current" when both engines are such builds, by the match
# record of its directory. Everything else is "older".
CURRENT = re.compile('|'.join([
    r'2026-12-08-pv-node-tt', r'2026-12-08-spsa-', r'2026-12-09-spsa-', r'2026-12-10-', r'2026-12-11-eval-candidates',
    r'2026-12-15-release-081', r'2026-12-15-stage0', r'2026-12-15-external-assessment', r'2026-12-15-segmented',
    r'2026-12-15-vex-time-odds', r'2026-12-17-', r'2026-12-19-empyrean-1-informational', r'2026-12-20-empyrean-1-external',
    r'2026-12-25-mate-verification', r'^lab/g1/']))


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, check=True).stdout


def list_sources(repo):
    out = git(repo, 'log', '--all', '--raw', '--no-renames', '--no-abbrev', '--format=C %H %ci', '--',
              '*.pgn', '*.pgn.gz', '*.zip').decode()
    rows, commit, date = {}, None, None
    for line in out.splitlines():
        if line.startswith('C '):
            _, commit, date = line.split()[:3]
        elif line.startswith(':'):
            meta, path = line.split('\t', 1)
            blob = meta.split()[3]
            if set(blob) != {'0'} and (blob not in rows or date < rows[blob][0]):
                rows[blob] = (date, commit, path)
    for blob, (date, commit, path) in sorted(rows.items(), key=lambda kv: (kv[1][0], kv[1][2], kv[0])):
        print(blob, date, commit, path, sep='\t')


def members(name, data):
    """Every PGN inside a file: itself, a gzip of it, or the members of a zip."""
    if name.endswith('.gz'):
        yield from members(name[:-3], gzip.decompress(data))
    elif name.endswith('.zip'):
        archive = zipfile.ZipFile(io.BytesIO(data))
        for info in archive.infolist():
            if re.search(r'\.(pgn|pgn\.gz|zip|pgnout)$', info.filename, re.I):
                yield from members(name + '!' + info.filename, archive.read(info))
    elif re.search(r'\.(pgn|pgnout)$', name, re.I):
        yield name, data


def base_inc(tc):
    """(base ms, increment ms) of a sudden death control such as 5+0.05 or 60+0, else None."""
    m = re.fullmatch(r'(\d+(?:\.\d+)?)(?:\+(\d+(?:\.\d+)?))?', tc)
    if not m:
        return None
    return round(float(m[1]) * 1000), round(float(m[2] or 0) * 1000)


def printed(value, ms_unit):
    """(milliseconds, half a unit of the last printed digit) of a time as Cute Chess prints it."""
    digits = len(value.split('.')[1]) if '.' in value else 0
    scale = 1 if ms_unit else 1000
    unit = scale * 10 ** -digits
    return float(value) * scale, 0.0 if unit <= 1 else unit / 2


def parse(block):
    tags = dict(re.findall(r'(?m)^\[(\w+) "((?:\\.|[^"\\])*)"\]', block))
    body = block.split('\n\n', 1)[1] if '\n\n' in block else ''
    truncated = not re.search(r'(1-0|0-1|1/2-1/2|\*)\s*$', body)
    if truncated and body.rfind('{') > body.rfind('}'):
        body = body[:body.rfind('{')]
    tokens = TOKEN.findall(body)
    moves = []
    for i, token in enumerate(tokens):
        if token[0] == '{' or SKIP.fullmatch(token):
            continue
        comment = tokens[i + 1][1:-1] if i + 1 < len(tokens) and tokens[i + 1][0] == '{' else None
        moves.append((token, comment))
    if truncated and moves and moves[-1][1] is None:
        # A game cut off in the middle of its last move or comment: what that move's comment was is unknown.
        moves.pop()
    return tags, moves


def classify(comment):
    """(kind, depth, score, ms, half unit). kind is score, book, none, time or other."""
    if comment is None:
        return 'none', None, None, None, 0.0
    text = ' '.join(comment.split())
    if text.startswith('book'):
        return 'book', None, None, None, 0.0
    m = SCORE.match(text)
    if m:
        return ('score', int(m[2]), m[1], *printed(m[3], m[4]))
    m = TIME.match(text)
    if m:
        return ('time', None, None, *printed(m[1], m[2]))
    return 'other', None, None, None, 0.0


def count_game(tags, moves, group, chess):
    """The counts of one game, or None when no Vex move carries a score."""
    fen = tags.get('FEN', chess.STARTING_FEN)
    black_first = fen.split()[1] == 'b'
    first_number = int(fen.split()[5]) if len(fen.split()) > 5 else 1
    names = [tags.get('White', ''), tags.get('Black', '')]
    controls = [tags.get(c + 'TimeControl', tags.get('TimeControl', '?')) for c in ('White', 'Black')]
    parsed = [classify(c) for _, c in moves]
    sides = [(i + black_first) % 2 for i in range(len(moves))]
    if not any(p[0] == 'score' and VEX.match(names[s]) for p, s in zip(parsed, sides)):
        return None
    clock = [base_inc(controls[0]), base_inc(controls[1])]
    remaining = [c[0] if c else None for c in clock]
    error = [0.0, 0.0]
    untimed = [0, 0]
    out = collections.defaultdict(lambda: collections.defaultdict(int))
    lowest, events, board, replayed, broken = {}, [], None, 0, False
    for ply, ((san, _), (kind, depth, score, ms, half), side) in enumerate(zip(moves, parsed, sides)):
        vex = VEX.match(names[side]) is not None
        key = controls[side] + '|' + group
        before = remaining[side]
        move_number = first_number + (ply + black_first) // 2
        if vex and kind != 'book':
            c = out[key]
            c['moves'] += 1
            if before is not None:
                low = lowest.get(key)
                if low is None or before < low[0]:
                    lowest[key] = (before, error[side], untimed[side], move_number)
                for limit in (100, 250, 500, 1000):
                    if before < limit:
                        c['below_%d' % limit] += 1
            if kind == 'score':
                c['scored'] += 1
                if depth == 1:
                    c['depth1'] += 1
                    events.append([key, 'depth1', ply, move_number, san, names[side], score, ms, before, None, None])
            else:
                if board is None:
                    board = chess.Board(fen)
                try:
                    while replayed < ply:
                        board.push_san(moves[replayed][0])
                        replayed += 1
                    legal = board.legal_moves.count()
                except ValueError:
                    broken, legal = True, 0
                label = 'unscored_forced' if legal == 1 else 'unscored_choice' if legal > 1 else 'unscored_unknown'
                c[label] += 1
                c['unscored_' + kind] += 1
                if legal != 1:
                    events.append([key, label, ply, move_number, san, names[side], kind, ms, before, legal,
                                   None if broken else board.fen()])
        if remaining[side] is not None and kind != 'book':
            if ms is None:
                untimed[side] += 1
            remaining[side] = before - (ms or 0.0) + clock[side][1]
            error[side] += half
    for key, c in out.items():
        c['games'] = 1
        c['games_unscored_choice'] = int(c.get('unscored_choice', 0) > 0)
        c['games_depth1'] = int(c.get('depth1', 0) > 0)
    identity = hashlib.sha256(json.dumps([names, fen, tags.get('GameStartTime'), tags.get('Date'), tags.get('Round'),
                                          [san for san, _ in moves], [c for _, c in moves]]).encode()).hexdigest()
    return {'id': identity, 'counts': out, 'lowest': lowest, 'events': events, 'date': tags.get('Date', '?'),
            'ended': group + '\t' + tags.get('Termination', 'no tag')}


def count(repo, sources, out_dir, shard, shards):
    import chess
    result = {'files': [], 'games': []}
    seen_files = set()
    rows = [line.rstrip('\n').split('\t') for line in open(sources, encoding='utf-8')]
    for index, (blob, date, commit, path) in enumerate(rows):
        if index % shards != shard:
            continue
        for name, data in members(path, git(repo, 'cat-file', 'blob', blob)):
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen_files:
                continue
            seen_files.add(digest)
            group = 'current' if CURRENT.search(name) else 'older'
            text = data.decode('utf-8', 'replace').replace('\r', '')
            # Split wherever a header starts, also inside a line: some self-play files were cut off and appended to.
            blocks = [b for b in re.split(r'(?=\[Event ")', text) if b.startswith('[Event ')]
            used = 0
            for block in blocks:
                tags, moves = parse(block)
                game = count_game(tags, moves, group, chess)
                if game:
                    used += 1
                    game['file'] = index
                    result['games'].append(game)
            result['files'].append([index, blob, commit, name, digest, group, len(blocks), used])
    with open('%s/shard-%d.json' % (out_dir, shard), 'w', encoding='utf-8') as f:
        json.dump(result, f, separators=(',', ':'))
    print('shard', shard, 'files', len(result['files']), 'games with a scored Vex move', len(result['games']))


def upper(k, n, alpha):
    """Exact (Clopper Pearson) upper limit for k events in n trials: the share p at which P(at most k) is alpha."""
    if k >= n:
        return 1.0 if n else float('nan')
    if k == 0:
        return -math.expm1(math.log(alpha) / n)
    choose = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) for i in range(k + 1)]

    def at_most_k(p):
        terms = [c + i * math.log(p) + (n - i) * math.log1p(-p) for i, c in enumerate(choose)]
        top = max(terms)
        return math.exp(top) * sum(math.exp(t - top) for t in terms)

    low, high = k / n, 1.0 - 1e-12
    for _ in range(200):
        middle = (low + high) / 2
        low, high = (middle, high) if at_most_k(middle) > alpha else (low, middle)
    return high


def report(out_dir):
    files, games = [], []
    import glob
    for path in sorted(glob.glob(out_dir + '/shard-*.json')):
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        files += data['files']
        games += data['games']
    files.sort(key=lambda r: r[0])
    games.sort(key=lambda g: g['file'])
    unique, seen = [], set()
    for g in games:
        if g['id'] not in seen:
            seen.add(g['id'])
            unique.append(g)
    total = collections.defaultdict(lambda: collections.defaultdict(int))
    lowest, events, dates = {}, [], collections.defaultdict(set)
    for g in unique:
        for key, c in g['counts'].items():
            for k, v in c.items():
                total[key][k] += v
            dates[key].add(g['date'])
        for key, low in g['lowest'].items():
            if key not in lowest or low[0] < lowest[key][0]:
                lowest[key] = low + [g['file']]
        events += [[g['file'], g['id'][:12], *e] for e in g['events']]
    with open(out_dir + '/exposure-files.tsv', 'w', encoding='utf-8') as f:
        f.write('index\tblob\tcommit\tpath\tsha256\tgroup\tgames_in_file\tgames_with_a_scored_vex_move\n')
        for r in files:
            f.write('\t'.join(map(str, r)) + '\n')
    with open(out_dir + '/exposure-moves.tsv', 'w', encoding='utf-8') as f:
        f.write('file\tgame\tcontrol|group\tkind\tply\tmove_number\tmove\tengine\tscore_or_comment\tms\tclock_before_ms\tlegal\tfen\n')
        for e in events:
            f.write('\t'.join('' if v is None else str(v) for v in e) + '\n')
    by_index = {r[0]: r[3] for r in files}
    matches = collections.defaultdict(lambda: collections.defaultdict(int))
    match_low = {}
    for g in unique:
        name = by_index[g['file']]
        folder = re.match(r'docs/engineering/investigations/([^/]+?)(-data)?/', name)
        folder = folder[1] if folder else name.split('!')[0]
        for key, c in g['counts'].items():
            for k, v in c.items():
                matches[folder, key][k] += v
        for key, low in g['lowest'].items():
            if (folder, key) not in match_low or low[0] < match_low[folder, key][0]:
                match_low[folder, key] = low
    columns = ['games', 'moves', 'scored', 'depth1', 'unscored_forced', 'unscored_choice', 'unscored_unknown',
               'games_unscored_choice', 'games_depth1']
    lines = ['Vex moves of every committed PGN with engine comments, each game counted once',
             'files read %d, files with such games %d, games counted %d, further copies of counted games left out %d'
             % (len(files), sum(1 for r in files if r[7]), len(unique), len(games) - len(unique)), '',
             'control|group\t' + '\t'.join(columns) + '\tlowest_clock_ms\tplus_minus_ms\tuntimed_moves_before\tat_move'
             + '\tbelow_100\tbelow_250\tbelow_500\tbelow_1000\tdates']
    for key in sorted(total, key=lambda k: (k.split('|')[1], k)):
        low = lowest.get(key)
        lines.append('\t'.join([key] + [str(total[key].get(c, 0)) for c in columns]
                               + (['%.0f' % low[0], '%.0f' % low[1], str(low[2]), str(low[3])] if low else ['-'] * 4)
                               + [str(total[key].get('below_%d' % x, 0)) for x in (100, 250, 500, 1000)]
                               + ['%s..%s' % (min(dates[key]), max(dates[key]))]))
    lines += ['', 'The same by match record. The 2,000 games of lab/g1/match.pgn are the Empyrean I screen of 2026-12-25 and are'
              ' counted there.', 'record\tcontrol|group\t' + '\t'.join(columns) + '\tlowest_clock_ms\tplus_minus_ms']
    for folder, key in sorted(matches):
        low = match_low.get((folder, key))
        lines.append('\t'.join([folder, key] + [str(matches[folder, key].get(c, 0)) for c in columns]
                               + (['%.0f' % low[0], '%.0f' % low[1]] if low else ['-', '-'])))
    lines += ['', 'Exact upper limits for the share of unscored answers. A trial is a move with two or more legal moves, or a game.',
              'control|group\tchoice_moves\tunscored_choice\tone_sided_95_by_move\ttwo_sided_95_by_move\tgames'
              '\tgames_with_one\tone_sided_95_by_game\ttwo_sided_95_by_game']
    pooled = {'all 5+0.05 current': ['5+0.05|current'],
              'all clock controls current': [k for k in total if k.endswith('|current') and base_inc(k.split('|')[0])]}
    for key in sorted(total, key=lambda k: (k.split('|')[1], k)) + list(pooled):
        parts = pooled.get(key, [key])
        choice = sum(total[k]['scored'] + total[k].get('unscored_choice', 0) for k in parts)
        hits = sum(total[k].get('unscored_choice', 0) for k in parts)
        if key in pooled:
            keyed = [g for g in unique if any(k in g['counts'] for k in parts)]
            n_games = len(keyed)
            hit_games = sum(1 for g in keyed if any(g['counts'][k].get('unscored_choice', 0) for k in parts if k in g['counts']))
        else:
            n_games = total[key]['games']
            hit_games = total[key].get('games_unscored_choice', 0)
        limits = lambda k, n: ['%.3g' % upper(k, n, 0.05), '%.3g' % upper(k, n, 0.025)]
        lines.append('\t'.join([key, str(choice), str(hits)] + limits(hits, choice)
                               + [str(n_games), str(hit_games)] + limits(hit_games, n_games)))
    lines += ['', 'How the games ended, by the Termination tag. Cute Chess does not record a move that arrives after the flag has'
              ' fallen.', 'group\ttermination\tgames']
    lines += ['%s\t%d' % kv for kv in sorted(collections.Counter(g['ended'] for g in unique).items())]
    with open(out_dir + '/exposure-summary.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    command = sys.argv[1]
    if command == 'list':
        list_sources(sys.argv[2])
    elif command == 'count':
        count(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 0,
              int(sys.argv[6]) if len(sys.argv) > 6 else 1)
    elif command == 'report':
        report(sys.argv[2])
    else:
        sys.exit(__doc__)
