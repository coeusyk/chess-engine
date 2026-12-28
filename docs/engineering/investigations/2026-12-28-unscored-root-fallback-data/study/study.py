#!/usr/bin/env python3
"""The position study of the unscored root fallback (#601, PR #608). Frozen before the run.

The preregistration is ../../2026-12-28-unscored-root-fallback-study.md. It says what every constant below means and why.

    python3 study.py sample --check            rebuild positions.tsv.gz from the repository and compare it byte for byte
    python3 study.py examined --check          rebuild excluded-committed.epd from the commits of examined-commits.txt
    python3 study.py test --stockfish SF --reference-jar A --candidate-jar B --work DIR
                                               the script checks, on positions examined before and on planted cases
    python3 study.py pilot --stockfish SF --work DIR
                                               how the judge's budget was chosen, on positions examined before
    python3 study.py run --frozen-commit SHA --stockfish SF --reference-jar A --candidate-jar B --out DIR
                                               the study. It checks every hash first and refuses otherwise

Needs python-chess (the version is checked), a JDK 21 as "java" and "javac" on the PATH, and the git history of this
repository with the branches the preregistration names.
"""
import argparse
import collections
import concurrent.futures
import gzip
import hashlib
import io
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import threading
import time
import zipfile

import chess

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(HERE)
INVESTIGATIONS = os.path.dirname(DATA)

# ---------------------------------------------------------------- frozen choices

SALT = 'vex-608-position-study-2026-12-28'
N_POSITIONS = 1400
CONTROL = '5+0.05'
BASE_MS, INCREMENT_MS = 5000, 50
UNTIMED_MS = 1.0                      # charge of a move that has no printed time
LOW_CLOCK_MS = 400

BUILDS = ('reference', 'candidate')
EVALUATORS = ('classical', 'nnue')
EARLIER_NODES = (2000, 50000)
CELLS = [(e, n) for e in EVALUATORS for n in EARLIER_NODES]
ENGINE_HASH_MB = 16

JUDGE_HASH_MB = 64
JUDGE_NODES = 1_000_000
REPEAT_FACTOR = 4                     # budget of the repeat of the severe cases
CAP = 1000                            # cp; a mate score is put at the cap
CAP_SENSITIVITY = (500, 2000, 3000)
SEVERE = 300                          # cp
DECIDED = 500                         # cp of the free search, either sign
BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED = 10_000, 608

REFERENCE_COMMIT = 'a417664cbb9fcc1c828ae5528f7d7a8ea82a0dec'
CANDIDATE_COMMIT = 'e8e944375766f4d066a24f7c5b94d49d88160e4c'
REFERENCE_JAR_SHA256 = 'f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1'
CANDIDATE_JAR_SHA256 = '23a3f6af16f95e546c9ae622ceda9dd2039e0b06d4f1d93dcbf9a673f04f517b'
STOCKFISH_SHA256 = '7fecbc0b26454b62be5e3b237b58dc5666401b56e520aeb1b0bf8f53fa8f2ef3'
STOCKFISH_NAME = 'Stockfish 17.1'
NETWORK_PATH = 'networks/empyrean-1/empyrean-1.nnue'
NETWORK_SHA256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
PYTHON_CHESS = '2.1.0'
PUBLISHED_REF = 'refs/remotes/origin/fix/unscored-root-fallback'

# Sources of the positions that were examined before, each pinned.
G1_BLOB = '299eec53a3d1'              # lab/g1/match.pgn of commit 08a2036e on origin/lab/g1-clock
RECORD_COMMIT = CANDIDATE_COMMIT      # this record's documents and data before the preregistration
RECORD_PATHS = ['docs/engineering/investigations/2026-12-28-unscored-root-fallback.md',
                'docs/engineering/investigations/2026-12-28-unscored-root-fallback-data']
CLOCK_COMMIT = '334f0e09a8212948b8a3566fd7f226f1bfc6cde8'     # origin/research/no-increment-clock-limits
CLOCK_PATHS = ['docs/engineering/investigations/2026-12-28-no-increment-clock-limits.md',
               'docs/engineering/investigations/2026-12-28-no-increment-clock-limits-data']
FIXTURE_PATHS = ['engine-core/src/test/java/coeusyk/game/chess/core/search/UnscoredRootFallbackTest.java',
                 'engine-core/src/test/java/coeusyk/game/chess/core/search/FirstIterationTimeLimitTest.java']
OUTSIDE_FILE = os.path.join(HERE, 'excluded-outside-repository.epd')
EXAMINED_COMMITS_FILE = os.path.join(HERE, 'examined-commits.txt')
EXAMINED_FILE = os.path.join(HERE, 'excluded-committed.epd')
FILES_TSV = os.path.join(DATA, 'exposure-files.tsv')
POSITIONS = os.path.join(HERE, 'positions.tsv.gz')
SAMPLE_REPORT = os.path.join(HERE, 'sample-report.txt')
SUMS = os.path.join(HERE, 'SHA256SUMS')

TOKEN = re.compile(r'\{[^}]*\}|\d+\.+|1-0|0-1|1/2-1/2|\*|[^\s{}]+')
SKIP = re.compile(r'\d+\.+|1-0|0-1|1/2-1/2|\*')
PRINTED = re.compile(r'(?:^|\s)(\d+(?:\.\d+)?)(m?)s(?:\s|,|$)')
FEN = re.compile(r'(?<![A-Za-z0-9/])((?:[pnbrqkPNBRQK1-8]{1,8}/){7}[pnbrqkPNBRQK1-8]{1,8}) ([wb]) '
                 r'(-|[KQkq]{1,4}) (-|[a-h][36])')
VEX = re.compile(r'^(Vex|NEW|OLD|Vex-.*)$')
# A position as study files write it: a FEN or EPD, or placement and side alone. The moves that may follow it are UCI.
WRITTEN = re.compile(r'(?<![A-Za-z0-9/])((?:[pnbrqkPNBRQK1-8]{1,8}/){7}[pnbrqkPNBRQK1-8]{1,8})[ _]+([wb])'
                     r'(?:[ _]+(-|[KQkq]{1,4})[ _]+(-|[a-h][36]))?(?![A-Za-z0-9])')
UCI_RUN = re.compile(r'(?<![A-Za-z0-9])[a-h][1-8][a-h][1-8][qrbn]?(?![A-Za-z0-9])'
                     r'(?:[\s,;"\'\[\]]+[a-h][1-8][a-h][1-8][qrbn]?(?![A-Za-z0-9]))*')
UCI_MOVE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?')


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, 'rb') as handle:
        return sha256_bytes(handle.read())


def draw(*parts):
    """The order of a random choice: SHA-256 of the salt and the parts."""
    return hashlib.sha256('|'.join([SALT, *map(str, parts)]).encode()).hexdigest()


def git(*args):
    return subprocess.run(['git', '-C', HERE, *args], capture_output=True, check=True).stdout


def repo_root():
    return git('rev-parse', '--show-toplevel').decode().strip()


def key(board):
    """Placement, side to move, castling rights and an en passant square that can be used."""
    return ' '.join(board.fen(en_passant='legal').split()[:4])


def read_gzip_text(path):
    with gzip.open(path, 'rt', encoding='utf-8') as handle:
        return handle.read()


# ---------------------------------------------------------------- PGN

def pgn_games(text):
    """(tags, [(san, comment)]) of every game."""
    for block in re.split(r'(?=\[Event ")', text.replace('\r', '')):
        if not block.startswith('[Event '):
            continue
        tags = dict(re.findall(r'(?m)^\[(\w+) "((?:\\.|[^"\\])*)"\]', block))
        body = block.split('\n\n', 1)[1] if '\n\n' in block else ''
        if not re.search(r'(1-0|0-1|1/2-1/2|\*)\s*$', body) and body.rfind('{') > body.rfind('}'):
            body = body[:body.rfind('{')]
        tokens = TOKEN.findall(body)
        moves = []
        for i, token in enumerate(tokens):
            if token[0] == '{' or SKIP.fullmatch(token):
                continue
            comment = tokens[i + 1][1:-1] if i + 1 < len(tokens) and tokens[i + 1][0] == '{' else None
            moves.append((token, comment))
        yield tags, moves


def identity(tags, moves):
    return sha256_bytes('\n'.join([tags.get('FEN', chess.STARTING_FEN), ' '.join(s for s, _ in moves)]).encode())[:20]


def spent_ms(comment):
    """The printed time of a move; 0 for a book move, UNTIMED_MS when there is none."""
    if comment is None:
        return UNTIMED_MS
    text = ' '.join(comment.split())
    if text.startswith('book'):
        return 0.0
    found = PRINTED.search(text)
    if not found:
        return UNTIMED_MS
    return float(found[1]) * (1 if found[2] else 1000)


def clocks_before(tags, moves):
    """The rebuilt clock of the side to move before every move. Cute Chess starts a clock at base plus increment."""
    black_first = tags.get('FEN', chess.STARTING_FEN).split()[1] == 'b'
    clock = [BASE_MS + INCREMENT_MS, BASE_MS + INCREMENT_MS]
    out = []
    for ply, (_, comment) in enumerate(moves):
        side = (ply + black_first) % 2
        out.append(clock[side])
        clock[side] += INCREMENT_MS - spent_ms(comment)
    return out


def blob_content(blob, name):
    """The PGN inside a blob: the blob itself, a gzip of it or a member of a zip."""
    data = git('cat-file', 'blob', blob)
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    if data[:2] == b'PK':
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            data = archive.read(name.split('!', 1)[1])
        if data[:2] == b'\x1f\x8b':
            data = gzip.decompress(data)
    return data


# ---------------------------------------------------------------- exclusions

def fen_keys(text):
    keys = set()
    for found in FEN.finditer(text):
        try:
            keys.add(key(chess.Board(found[0] + ' 0 1')))
        except ValueError:
            pass
    return keys


def tree_files(commit, paths):
    for line in git('-C', repo_root(), 'ls-tree', '-r', commit, '--', *paths).decode().splitlines():
        meta, path = line.split('\t', 1)
        data = git('cat-file', 'blob', meta.split()[2])
        if path.endswith('.gz'):
            data = gzip.decompress(data)
        yield path, data.decode('utf-8', 'replace')


def game_keys(tags, moves):
    board = chess.Board(tags.get('FEN', chess.STARTING_FEN))
    keys = [key(board)]
    for san, _ in moves:
        board.push_san(san)
        keys.append(key(board))
    return keys


def excluded_positions():
    """(set of keys, list of (source, number of keys), identities of the g1 games)."""
    excluded, sources, g1 = set(), [], set()

    def add(source, keys):
        sources.append((source, len(keys)))
        excluded.update(keys)

    keys = set()
    for tags, moves in pgn_games(git('cat-file', 'blob', G1_BLOB).decode('utf-8', 'replace')):
        g1.add(identity(tags, moves))
        keys.update(game_keys(tags, moves))
    add('every position of every game of lab/g1/match.pgn, blob ' + G1_BLOB, keys)
    keys = set()
    for _, text in tree_files(RECORD_COMMIT, RECORD_PATHS):
        keys |= fen_keys(text)
    add('FEN strings in this record and its data folder at ' + RECORD_COMMIT[:8], keys)
    keys = set()
    for path, text in tree_files(CLOCK_COMMIT, CLOCK_PATHS):
        keys |= fen_keys(text)
        if path.endswith('overhead-positions.tsv'):
            for line in text.splitlines():
                if line.startswith('#'):
                    continue
                _, fen, moves, _ = line.split('\t')
                board = chess.Board(fen)
                keys.add(key(board))
                for move in moves.split():
                    board.push_uci(move)
                    keys.add(key(board))
    add('FEN strings and replayed games of the clock study at ' + CLOCK_COMMIT[:8], keys)
    keys = {key(chess.Board())}
    for _, text in tree_files(CANDIDATE_COMMIT, FIXTURE_PATHS):
        keys |= fen_keys(text)
    add('FEN strings of the two test files of the change, and the start position', keys)
    for path in (OUTSIDE_FILE, EXAMINED_FILE):
        with open(path, encoding='utf-8') as handle:
            add(os.path.basename(path), {line.strip() for line in handle if line.strip() and not line.startswith('#')})
    return excluded, sources, g1


def collect_outside(paths, out):
    """Writes the keys of the positions, written as in written_keys or played in PGN games, of files outside the
    repository."""
    keys, rows = set(), []
    files = []
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                dirs.sort()
                files += [os.path.join(root, n) for n in sorted(names)]
        else:
            files.append(path)
    g1 = sha256_bytes(git('cat-file', 'blob', G1_BLOB))
    top = os.path.commonpath([os.path.abspath(p) for p in paths])      # sources are named from here, not from the root
    for path in files:
        with open(path, 'rb') as handle:
            data = handle.read()
        label = os.path.relpath(os.path.abspath(path), top).replace(os.sep, '/')
        if sha256_bytes(data) == g1:
            rows.append('# %s  sha256 %s  a copy of lab/g1/match.pgn, excluded from the repository\'s blob' % (label, g1))
            continue
        text = data.decode('utf-8', 'replace')
        found = written_keys(text, None, None)
        if path.endswith('.pgn'):
            for tags, moves in pgn_games(text):
                found |= set(game_keys(tags, moves))
        if found:
            rows.append('# %s  sha256 %s  keys %d' % (label, sha256_bytes(data), len(found)))
            keys |= found
    with open(out, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('# Positions examined before in work that is not in the repository: the separate verification run of\n'
                     '# the clock method, the exploration and position sets of the #603 review, and the case and fuzz\n'
                     '# files of later reviews that hold a position the draw could have taken. One line per position\n'
                     '# (placement, side, castling, en passant). Written by "study.py outside". Its sources:\n')
        handle.write('\n'.join(rows) + '\n')
        handle.write('\n'.join(sorted(keys)) + '\n')
    print(len(files), 'files,', len(rows), 'with positions,', len(keys), 'positions')


# ---------------------------------------------------------------- positions written in the repository's study files

def members(name, data):
    """(name, bytes) of a file, or of everything inside it when it is a gzip or a zip."""
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
        name = name[:-3] if name.endswith('.gz') else name
    if data[:4] == b'PK\x03\x04':
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for inner in archive.namelist():
                yield from members(name + '!' + inner, archive.read(inner))
        return
    yield name, data


def written_keys(text, wanted, sides):
    """The keys a file writes: every position in it, and every position reached by playing the UCI moves that stand on
    the same line as the position (or as "startpos"). With wanted and sides, only the keys of wanted."""
    found, done = set(), set()

    def take(board):
        if sides is None or (board.board_fen(), 'w' if board.turn else 'b') in sides:
            position = key(board)
            if wanted is None or position in wanted:
                found.add(position)

    for line in text.split('\n'):
        if '/' not in line and 'startpos' not in line:
            continue
        fens = [(m[1], m[2], m[3] or '-', m[4] or '-') for m in WRITTEN.finditer(line)]
        if 'startpos' in line:
            fens.append(tuple(chess.STARTING_FEN.split()[:4]))
        if not fens:
            continue
        runs = [tuple(UCI_MOVE.findall(run)) for run in UCI_RUN.findall(line)]
        for fen in fens:
            todo = [run for run in [()] + runs if (fen, run) not in done]
            if (fen, ()) in done:
                if not todo:
                    continue
            elif not runs and sides is not None and (fen[0], fen[1]) not in sides:
                continue
            done.update((fen, run) for run in todo)
            try:
                board = chess.Board(' '.join(fen) + ' 0 1')
            except ValueError:
                continue
            take(board)
            for run in todo:
                after = board.copy(stack=False)
                for uci in run:
                    try:
                        move = chess.Move.from_uci(uci)
                    except ValueError:
                        break
                    if not after.is_legal(move):
                        break
                    after.push(move)
                    take(after)
    return found


def eligible_keys_of(games):
    """The keys of every move of these games that the draw could take if nothing were excluded."""
    keys = set()
    for ident, tags, moves in games:
        plies, _ = eligible_plies(ident, tags, moves, frozenset(), collections.Counter())
        keys.update(p[3] for p in plies)
    return keys


def blob_bytes(sha):
    return git('cat-file', 'blob', sha)


def examined_in(item):
    """[(name, keys)] of the files in one blob that hold a wanted key."""
    sha, path, wanted, sides = item
    out = []
    for name, content in members(path, blob_bytes(sha)):
        if not name.endswith('.pgn'):
            found = written_keys(content.decode('utf-8', 'replace'), wanted, sides)
            if found:
                out.append((name, found))
    return out


def set_wanted(wanted, sides):
    global _WANTED, _SIDES
    _WANTED, _SIDES = wanted, sides


def examined_task(task):
    sha, path = task
    return sha, examined_in((sha, path, _WANTED, _SIDES))


def build_examined(workers=3):
    """The text of excluded-committed.epd. Only keys that are an eligible move of a source game can change the draw, so
    only those are kept. PGN files are game records, not study files, and are not read here."""
    records, _ = current_games(g1_games())
    games = [(ident, tags, moves) for record in sorted(records) for ident, _, tags, moves in records[record]]
    with concurrent.futures.ProcessPoolExecutor(workers) as pool:
        wanted = set().union(*pool.map(eligible_keys_of, [games[i::64] for i in range(64)]))
    print(len(games), 'source games,', len(wanted), 'positions the draw could take', file=sys.stderr, flush=True)
    sides = {(k.split()[0], k.split()[1]) for k in wanted}
    with open(EXAMINED_COMMITS_FILE, encoding='utf-8') as handle:
        commits = [line.split()[0] for line in handle if line.strip() and not line.startswith('#')]
    paths = {}
    for line in git('-C', repo_root(), 'rev-list', '--objects', *commits).decode('utf-8', 'replace').split('\n'):
        sha, _, path = line.partition(' ')
        if path:
            paths.setdefault(sha, path)
    checked = git('-C', repo_root(), 'cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)',
                  '--batch-all-objects').decode()
    sizes = {sha: int(size) for sha, kind, size in (line.split() for line in checked.splitlines()) if kind == 'blob'}
    tasks = sorted(((sha, path) for sha, path in paths.items() if sha in sizes and not path.endswith(('.pgn', '.pgn.gz'))),
                   key=lambda t: (-sizes[t[0]], t[0]))
    print(len(tasks), 'files to read', file=sys.stderr, flush=True)
    with concurrent.futures.ProcessPoolExecutor(workers, initializer=set_wanted, initargs=(wanted, sides)) as pool:
        results = dict(pool.map(examined_task, tasks, chunksize=1))
    keys, rows = set(), []
    for sha, path in sorted(tasks, key=lambda t: (t[1], t[0])):
        for name, found in results[sha]:
            rows.append('# %s  blob %s  keys %d' % (name, sha[:12], len(found)))
            keys |= found
    head = ['# Positions written in the study files, tests and tools of this repository that the draw could have taken.',
            '# Written by "study.py examined" from the history of the commits in examined-commits.txt: every file that is',
            '# not a PGN game record, through gzip and zip; every FEN or EPD in it, and every position reached by the UCI',
            '# moves on the same line. Only positions that occur at an eligible move of a source game are listed, since no',
            '# other can change the draw. The files that hold at least one of them:']
    return '\n'.join(head + rows + sorted(keys)) + '\n'


def g1_games():
    """The identities of the games of lab/g1/match.pgn."""
    return {identity(tags, moves) for tags, moves
            in pgn_games(git('cat-file', 'blob', G1_BLOB).decode('utf-8', 'replace'))}


# ---------------------------------------------------------------- sample

def current_games(g1):
    """The games the sample can draw from, by match record, in file order, without copies."""
    with open(FILES_TSV, encoding='utf-8') as handle:
        rows = [line.rstrip('\n').split('\t') for line in handle][1:]
    records = collections.defaultdict(list)
    seen, stats = set(), collections.defaultdict(collections.Counter)
    for _, blob, _, name, digest, group, _, _ in rows:
        if group != 'current' or name == 'lab/g1/match.pgn':
            continue
        record = re.match(r'docs/engineering/investigations/([^/!]+?)(-data)?/', name)[1]
        data = blob_content(blob, name)
        if sha256_bytes(data) != digest:
            raise SystemExit('content of %s differs from exposure-files.tsv' % name)
        for tags, moves in pgn_games(data.decode('utf-8', 'replace')):
            if tags.get('TimeControl') != CONTROL:
                continue
            ident = identity(tags, moves)
            if ident in g1:
                stats[record]['games that are a game of lab/g1/match.pgn'] += 1
            elif ident in seen:
                stats[record]['further copies of a game'] += 1
            else:
                seen.add(ident)
                stats[record]['games'] += 1
                records[record].append((ident, blob, tags, moves))
    return records, stats


def eligible_plies(ident, tags, moves, excluded, stats):
    """(ply, clock, legal moves, key) of every eligible move, and the boards' UCI moves."""
    clocks = clocks_before(tags, moves)
    low = [ply for ply, clock in enumerate(clocks) if ply >= 2 and clock < LOW_CLOCK_MS
           and VEX.match(tags.get('White' if (ply + (tags['FEN'].split()[1] == 'b')) % 2 == 0 else 'Black', ''))]
    if not low:
        return [], []
    board = chess.Board(tags['FEN'])
    ucis, out, wanted = [], [], set(low)
    for ply, (san, _) in enumerate(moves):
        if ply > low[-1]:
            break
        if ply in wanted:
            legal = board.legal_moves.count()
            position = key(board)
            if legal < 2:
                stats['low moves with one legal move'] += 1
            elif position in excluded:
                stats['low moves at an excluded position'] += 1
            else:
                out.append((ply, clocks[ply], legal, position))
        move = board.parse_san(san)
        ucis.append(move.uci())
        board.push(move)
    return out, ucis


def build_sample():
    excluded, sources, g1 = excluded_positions()
    records, stats = current_games(g1)
    order = sorted(records, key=lambda r: draw('record', r))
    queues = {r: sorted(records[r], key=lambda g: draw('game', g[0])) for r in order}
    chosen, openings, positions, used = [], set(), set(), set()
    for one_per_opening in (True, False):
        pointer = {r: 0 for r in order}
        active = list(order)
        while active and len(chosen) < N_POSITIONS:
            for record in list(active):
                if len(chosen) >= N_POSITIONS:
                    break
                queue, found = queues[record], False
                while pointer[record] < len(queue) and not found:
                    ident, blob, tags, moves = queue[pointer[record]]
                    pointer[record] += 1
                    if ident in used:
                        continue
                    opening = key(chess.Board(tags['FEN']))
                    if one_per_opening and opening in openings:
                        stats[record]['games passed over: opening already drawn'] += 1
                        continue
                    plies, ucis = eligible_plies(ident, tags, moves, excluded, stats[record])
                    plies = [p for p in plies if p[3] not in positions]
                    if not plies:
                        stats[record]['games passed over: no eligible move'] += 1
                        continue
                    ply, clock, legal, position = min(plies, key=lambda p: draw('ply', ident, p[0]))
                    chosen.append([record, blob, ident, ply, round(clock), legal, opening, tags['FEN'],
                                   ' '.join(ucis[:ply]), position])
                    used.add(ident)
                    openings.add(opening)
                    positions.add(position)
                    stats[record]['positions drawn'] += 1
                    if not one_per_opening:
                        stats[record]['of these drawn in the second pass'] += 1
                    found = True
                if not found:
                    active.remove(record)
        if len(chosen) >= N_POSITIONS:
            break
    text = 'id\trecord\tblob\tgame\tply\tclock_ms\tlegal\topening\tstart_fen\tmoves\tkey\n' + ''.join(
        's%04d\t%s\n' % (i, '\t'.join(map(str, row))) for i, row in enumerate(chosen))
    packed = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=packed, mtime=0) as handle:
        handle.write(text.encode())

    report = ['Positions of the study, written by "study.py sample". No engine answer was used.', '',
              'Excluded positions by source (the sources overlap):']
    report += ['  %d\t%s' % (n, s) for s, n in sources]
    report += ['  %d\tin all' % len(excluded), '']
    columns = ['games', 'further copies of a game', 'games that are a game of lab/g1/match.pgn',
               'games passed over: opening already drawn', 'games passed over: no eligible move',
               'low moves with one legal move', 'low moves at an excluded position', 'positions drawn',
               'of these drawn in the second pass']
    report += ['By match record. The counts of moves and of games passed over cover only the games the draw looked at.',
               'record\t' + '\t'.join(columns)]
    report += ['%s\t%s' % (r, '\t'.join(str(stats[r][c]) for c in columns)) for r in sorted(stats)]
    clocks = sorted(int(row[4]) for row in chosen)
    plies = sorted(int(row[3]) for row in chosen)
    report += ['', 'positions %d, distinct openings %d, distinct positions %d'
               % (len(chosen), len(openings), len(positions)),
               'rebuilt clock in ms: min %d, median %d, max %d' % (clocks[0], clocks[len(clocks) // 2], clocks[-1]),
               'half moves played before the position: min %d, median %d, max %d'
               % (plies[0], plies[len(plies) // 2], plies[-1]),
               'sha256 of the uncompressed table: ' + sha256_bytes(text.encode())]
    return packed.getvalue(), '\n'.join(report) + '\n'


def load_positions(path=POSITIONS):
    lines = read_gzip_text(path).splitlines()
    head = lines[0].split('\t')
    return [dict(zip(head, line.split('\t'))) for line in lines[1:]]


# ---------------------------------------------------------------- D4, the positions examined before, for checks and pilot

def d4_positions():
    """The 429 positions of D4, rebuilt by the rule of Lab.heldOut, with its ids."""
    out, seen = [], set()
    text = git('cat-file', 'blob', G1_BLOB).decode('utf-8', 'replace')
    for number, (tags, moves) in enumerate(pgn_games(text), 1):
        marks = [200, 250, 310]
        if len(moves) <= marks[0]:
            continue
        board = chess.Board(tags['FEN'])
        ucis = []
        for i, (san, _) in enumerate(moves):
            if marks and i == marks[0]:
                marks = marks[1:]
                fen = key(board) + ' %d %d' % (board.halfmove_clock, board.fullmove_number)
                if board.legal_moves.count() >= 2 and fen not in seen:
                    seen.add(fen)
                    out.append({'id': 'g%d-ply%d' % (number, i), 'start_fen': tags['FEN'], 'moves': ' '.join(ucis),
                                'ply': str(i), 'key': key(board), 'opening': key(chess.Board(tags['FEN'])),
                                'record': 'D4'})
                if not marks:
                    break
            move = board.parse_san(san)
            ucis.append(move.uci())
            board.push(move)
    return out


def d4_answers(name):
    """(id, evaluator, polls) to the answer, from the records of D4."""
    out = {}
    with open(os.path.join(DATA, name), encoding='utf-8') as handle:
        for line in handle:
            f = line.rstrip('\n').split('\t')
            out[f[0], f[1], int(f[2])] = f[3]
    return out


# ---------------------------------------------------------------- engines

class Engine:
    """One UCI process. A read that takes too long kills it, and the step that used it fails."""

    def __init__(self, command, timeout=900):
        self.timeout = timeout
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, bufsize=1)

    def send(self, *lines):
        for line in lines:
            self.process.stdin.write(line + '\n')
        self.process.stdin.flush()

    def until(self, prefix):
        timer = threading.Timer(self.timeout, self.process.kill)
        timer.start()
        try:
            lines = []
            while True:
                line = self.process.stdout.readline()
                if not line:
                    raise RuntimeError('engine ended or timed out, waiting for ' + prefix)
                line = line.rstrip('\n')
                lines.append(line)
                if line.startswith(prefix):
                    return lines
        finally:
            timer.cancel()

    def close(self):
        try:
            self.send('quit')
            self.process.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.process.kill()


def position_command(position, plies=None):
    moves = position['moves'].split()
    moves = moves if plies is None else moves[:plies]
    return 'position fen ' + position['start_fen'] + (' moves ' + ' '.join(moves) if moves else '')


def board_after(position, plies=None):
    board = chess.Board(position['start_fen'])
    moves = position['moves'].split()
    for move in moves if plies is None else moves[:plies]:
        board.push_uci(move)
    return board


def scored_info(lines):
    return [line for line in lines if line.startswith('info ') and ' score ' in line]


def vex(jar, evaluator, network):
    engine = Engine(['java', '-Xmx512m', '-XX:ActiveProcessorCount=1', '--add-modules', 'jdk.incubator.vector',
                     '-jar', jar])
    engine.send('uci')
    engine.until('uciok')
    options = [('Hash', ENGINE_HASH_MB), ('Threads', 1), ('PawnHashSize', 1), ('MultiPV', 1), ('Ponder', 'false'),
               ('OwnBook', 'false'), ('SyzygyOnline', 'false'), ('Contempt', 0), ('NnueDebug', 'false')]
    if evaluator == 'nnue':
        options += [('EvalFile', network), ('EvalType', 'NNUE'), ('StrictNnue', 'true')]
    else:
        options += [('EvalType', 'Classical')]
    engine.send(*['setoption name %s value %s' % o for o in options])
    engine.send('isready')
    engine.until('readyok')
    return engine


ANSWER_FIELDS = ['id', 'answer', 'legal', 'scored', 'earlier_best', 'earlier_depth']


def answer_one(engine, position):
    """The earlier search two plies before, then the search that ends before a root move is scored."""
    engine.send('ucinewgame', 'isready')
    engine.until('readyok')
    plies = len(position['moves'].split())
    engine.send(position_command(position, plies - 2), 'go nodes %d' % position['nodes'])
    earlier = engine.until('bestmove')
    engine.send(position_command(position), 'go nodes 1')
    last = engine.until('bestmove')
    if any('position refused' in line for line in earlier + last):
        raise RuntimeError('position refused for ' + position['id'])
    answer = last[-1].split()[1]
    board = board_after(position)
    legal = any(m.uci() == answer for m in board.legal_moves)
    depths = [re.search(r' depth (\d+) ', line)[1] for line in scored_info(earlier)]
    return [position['id'], answer, int(legal), int(bool(scored_info(last))), earlier[-1].split()[1],
            depths[-1] if depths else '-']


def write_atomic(path, rows, header):
    with open(path + '.tmp', 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('\t'.join(header) + '\n')
        handle.writelines('\t'.join(map(str, row)) + '\n' for row in rows)
    os.replace(path + '.tmp', path)


def read_rows(path):
    with open(path, encoding='utf-8') as handle:
        head = handle.readline().rstrip('\n').split('\t')
        return [dict(zip(head, line.rstrip('\n').split('\t'))) for line in handle]


def run_answers(positions, jars, network, out, workers):
    """One process per build, evaluator and budget of the earlier search."""
    os.makedirs(out, exist_ok=True)

    def one(job):
        build, evaluator, nodes = job
        path = os.path.join(out, '%s-%s-%d.tsv' % job)
        if not os.path.exists(path):
            engine = vex(jars[build], evaluator, network)
            try:
                rows = [answer_one(engine, dict(p, nodes=nodes)) for p in positions]
            finally:
                engine.close()
            write_atomic(path, rows, ANSWER_FIELDS)
        return job, read_rows(path)

    jobs = [(b, e, n) for b in BUILDS for e in EVALUATORS for n in EARLIER_NODES]
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        return {(job[0], job[1], job[2], row['id']): row for job, rows in pool.map(one, jobs) for row in rows}


def run_probe(positions, jars, network, out, workers):
    """TableProbe: the same two searches through the public API of a jar, to see whether the table held a root move."""
    os.makedirs(out, exist_ok=True)
    table = os.path.join(out, 'positions.tsv')
    write_atomic(table, [[p['id'], p['start_fen'], p['moves']] for p in positions], ['id', 'start_fen', 'moves'])

    def one(job):
        build, evaluator, nodes = job
        classes = os.path.join(out, 'classes-' + build + '-' + evaluator + '-' + str(nodes))
        path = os.path.join(out, '%s-%s-%d.tsv' % job)
        if not os.path.exists(path):
            os.makedirs(classes, exist_ok=True)
            subprocess.run(['javac', '-d', classes, '-cp', jars[build], os.path.join(HERE, 'TableProbe.java')],
                           check=True, capture_output=True)
            subprocess.run(['java', '-Xmx512m', '-XX:ActiveProcessorCount=1', '--add-modules', 'jdk.incubator.vector',
                            '-cp', jars[build] + os.pathsep + classes, 'TableProbe', table, evaluator, str(nodes),
                            network, path + '.tmp'], check=True, capture_output=True)
            os.replace(path + '.tmp', path)
        return job, read_rows(path)

    jobs = [(b, e, n) for b in BUILDS for e in EVALUATORS for n in EARLIER_NODES]
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        return {(job[0], job[1], job[2], row['id']): row for job, rows in pool.map(one, jobs) for row in rows}


JUDGE_FIELDS = ['id', 'move', 'kind', 'value', 'depth', 'nodes', 'bound', 'bestmove']


def judge_search(engine, position, move, nodes):
    """One search of the judge with an empty table. move '*' is the free search."""
    engine.send('ucinewgame', 'isready')
    engine.until('readyok')
    engine.send(position_command(position), 'go nodes %d%s' % (nodes, '' if move == '*' else ' searchmoves ' + move))
    lines = engine.until('bestmove')
    scored = [line for line in lines if line.startswith('info ') and ' score ' in line and ' multipv 1 ' in line]
    exact = [line for line in scored if 'lowerbound' not in line and 'upperbound' not in line]
    if not scored:
        raise RuntimeError('judge gave no score for %s %s' % (position['id'], move))
    line = (exact or scored)[-1]
    kind, value = re.search(r' score (cp|mate) (-?\d+)', line).groups()
    best = lines[-1].split()[1]
    if move != '*' and best != move:
        raise RuntimeError('judge searched %s and answered %s in %s' % (move, best, position['id']))
    return [position['id'], move, kind, int(value), re.search(r' depth (\d+) ', line)[1],
            re.search(r' nodes (\d+) ', line)[1], int(not exact), best]


def run_judge(positions, moves_by_id, stockfish, nodes, out, workers, chunks=40):
    """Every listed move of a position and a free search, in chunks that are written whole. No build is known here."""
    os.makedirs(out, exist_ok=True)

    def one(chunk):
        path = os.path.join(out, 'chunk-%02d.tsv' % chunk)
        if not os.path.exists(path):
            engine = Engine([stockfish])
            try:
                engine.send('uci')
                engine.until('uciok')
                engine.send('setoption name Threads value 1', 'setoption name Hash value %d' % JUDGE_HASH_MB, 'isready')
                engine.until('readyok')
                rows = [judge_search(engine, p, move, nodes) for p in positions[chunk::chunks] if p['id'] in moves_by_id
                        for move in ['*'] + sorted(moves_by_id[p['id']])]
            finally:
                engine.close()
            write_atomic(path, rows, JUDGE_FIELDS)
        return read_rows(path)

    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        return {(row['id'], row['move']): row for rows in pool.map(one, range(chunks)) for row in rows}


# ---------------------------------------------------------------- analysis

def capped(row, cap):
    value = int(row['value'])
    if row['kind'] == 'mate':
        return cap if value > 0 else -cap
    return max(-cap, min(cap, value))


def t_quantile(p, df):
    """Student's t, by the Cornish and Fisher expansion about the normal quantile."""
    z = statistics.NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def cluster_mean(values, clusters):
    """(mean, standard error, clusters) of a mean whose observations may share a cluster."""
    n = len(values)
    mean = sum(values) / n
    sums = collections.defaultdict(float)
    for value, cluster in zip(values, clusters):
        sums[cluster] += value - mean
    groups = len(sums)
    variance = groups / (groups - 1) * sum(s * s for s in sums.values()) / (n * n)
    return mean, math.sqrt(variance), groups


def bootstrap_lower(values, clusters):
    groups = collections.defaultdict(lambda: [0.0, 0])
    for value, cluster in zip(values, clusters):
        groups[cluster][0] += value
        groups[cluster][1] += 1
    items = [groups[c] for c in sorted(groups)]
    rng = random.Random(BOOTSTRAP_SEED)
    means = []
    for _ in range(BOOTSTRAP_REPLICATES):
        sample = rng.choices(items, k=len(items))
        means.append(sum(s for s, _ in sample) / sum(c for _, c in sample))
    means.sort()
    return means[int(0.05 * len(means))]


def binomial_interval(k, n):
    """Exact (Clopper and Pearson) two sided 95 percent interval."""
    def at_most(p, k):
        if k < 0:
            return 0.0
        logs = [math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                + i * math.log(p) + (n - i) * math.log1p(-p) for i in range(k + 1)]
        top = max(logs)
        return math.exp(top) * sum(math.exp(v - top) for v in logs)

    def solve(target, k):
        low, high = 1e-12, 1 - 1e-12
        for _ in range(100):
            middle = (low + high) / 2
            low, high = (middle, high) if at_most(middle, k) > target else (low, middle)
        return (low + high) / 2

    return (0.0 if k == 0 else solve(0.975, k - 1)), (1.0 if k == n else solve(0.025, k))


def paired(positions, answers, judge, cell, cap):
    """One row per position of a cell: the two moves, their scores, the reference and the paired difference."""
    evaluator, nodes = cell
    rows = []
    for p in positions:
        dev = answers['reference', evaluator, nodes, p['id']]
        new = answers['candidate', evaluator, nodes, p['id']]
        scored = int(dev['scored']) or int(new['scored'])
        reference = capped(judge[p['id'], '*'], cap)
        s_dev = capped(judge[p['id'], dev['answer']], cap)
        s_new = s_dev if scored else capped(judge[p['id'], new['answer']], cap)
        rows.append({'id': p['id'], 'cluster': p['opening'], 'record': p['record'], 'dev': dev['answer'],
                     'new': new['answer'], 'scored': scored, 'best': reference, 's_dev': s_dev, 's_new': s_new,
                     'd': s_new - s_dev, 'loss_dev': max(0, reference - s_dev), 'loss_new': max(0, reference - s_new)})
    return rows


def validate(positions, answers, judge):
    """What makes the run unusable. Returns a list of complaints; the judge may be None before it has run."""
    problems = []
    for p in positions:
        for evaluator, nodes in CELLS:
            rows = [answers.get((b, evaluator, nodes, p['id'])) for b in BUILDS]
            if None in rows:
                problems.append('missing answer %s %s %d' % (p['id'], evaluator, nodes))
                continue
            for build, row in zip(BUILDS, rows):
                if not int(row['legal']):
                    problems.append('illegal answer of the %s build: %s %s %d %s'
                                    % (build, p['id'], evaluator, nodes, row['answer']))
                elif judge is not None and (p['id'], row['answer']) not in judge:
                    problems.append('missing judge score %s %s' % (p['id'], row['answer']))
            if any(int(r['scored']) for r in rows) and rows[0]['answer'] != rows[1]['answer']:
                problems.append('a scored search answered differently in the two builds: %s %s %d'
                                % (p['id'], evaluator, nodes))
        if judge is not None and (p['id'], '*') not in judge:
            problems.append('missing free search of the judge ' + p['id'])
    return problems


def without_figures(problems):
    """An illegal answer of the candidate fails the study. Any other problem leaves it without a verdict."""
    text = '\n'.join(problems[:200]) + '\n'
    if any(p.startswith('illegal answer of the candidate') for p in problems):
        return 'FAIL', 'VERDICT FAIL: the candidate gave an illegal answer. No figures.\n' + text
    return 'INVALID', 'INVALID, no verdict:\n' + text


def summary(rows):
    values = [r['d'] for r in rows]
    clusters = [r['cluster'] for r in rows]
    mean, error, groups = cluster_mean(values, clusters)
    return {'n': len(rows), 'clusters': groups, 'mean': mean, 'se': error,
            'lower': mean - t_quantile(0.95, groups - 1) * error,
            'severe_dev': sum(r['loss_dev'] >= SEVERE for r in rows),
            'severe_new': sum(r['loss_new'] >= SEVERE for r in rows),
            'loss_dev': sum(r['loss_dev'] for r in rows) / len(rows),
            'loss_new': sum(r['loss_new'] for r in rows) / len(rows)}


def quantile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def analyse(positions, answers, probe, judge, repeat=None, bootstrap=True):
    """(verdict, report text, the two moves of every severe case by position id)."""
    problems = validate(positions, answers, judge)
    if problems:
        return (*without_figures(problems), {})
    out, verdicts, severe = [], [], collections.defaultdict(set)
    for cell in CELLS:
        rows = paired(positions, answers, judge, cell, CAP)
        s = summary(rows)
        n = s['n']
        passed = s['lower'] > 0 and s['severe_new'] <= s['severe_dev']
        verdicts.append(passed)
        out += ['== %s, %d nodes two plies earlier ==' % cell,
                'PRIMARY positions %d, openings %d' % (n, s['clusters']),
                'PRIMARY mean difference %.2f cp, one sided 95 percent lower bound %.2f cp (standard error %.2f)'
                % (s['mean'], s['lower'], s['se']),
                'PRIMARY answers that lose %d cp or more: develop %d (%.2f%%), candidate %d (%.2f%%)'
                % (SEVERE, s['severe_dev'], 100 * s['severe_dev'] / n, s['severe_new'], 100 * s['severe_new'] / n),
                'PRIMARY cell %s' % ('passes' if passed else 'FAILS'), '',
                'Reports that decide nothing:',
                '  mean loss against the free search: develop %.1f, candidate %.1f' % (s['loss_dev'], s['loss_new']),
                '  same move %d, better %d, equal score %d, worse %d'
                % (sum(r['dev'] == r['new'] for r in rows), sum(r['d'] > 0 for r in rows),
                   sum(r['d'] == 0 for r in rows), sum(r['d'] < 0 for r in rows)),
                '  quantiles of the difference 0, 1, 5, 25, 50, 75, 95, 99, 100 percent: '
                + ' '.join(str(quantile([r['d'] for r in rows], q))
                           for q in (0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1)),
                '  searches that had a score before the answer (difference set to 0): %d' % sum(r['scored'] for r in rows)]
        for label, chosen in (('SEVERE REGRESSIONS', [r for r in rows if r['d'] <= -SEVERE]),
                              ('severe improvements', [r for r in rows if r['d'] >= SEVERE])):
            low, high = binomial_interval(len(chosen), n)
            out.append('  %s (difference %d cp or more): %d of %d, %.2f%%, exact 95 percent interval %.2f%% to %.2f%%'
                       % (label, SEVERE, len(chosen), n, 100 * len(chosen) / n, 100 * low, 100 * high))
            for r in chosen:
                severe[r['id']].update((r['dev'], r['new']))
        indicator = [(r['loss_new'] >= SEVERE) - (r['loss_dev'] >= SEVERE) for r in rows]
        mean, error, groups = cluster_mean(indicator, [r['cluster'] for r in rows])
        half = t_quantile(0.975, groups - 1) * error
        out.append('  difference of the shares, candidate minus develop: %.2f points, 95 percent interval %.2f to %.2f'
                   % (100 * mean, 100 * (mean - half), 100 * (mean + half)))
        table = {p['id']: probe.get(('candidate', cell[0], cell[1], p['id'])) for p in positions} if probe else {}
        splits = [('table held a root move', lambda r: table.get(r['id']) and int(table[r['id']]['table_move'])),
                  ('table held none', lambda r: table.get(r['id']) and not int(table[r['id']]['table_move'])),
                  ('decided (free search %d cp or more)' % DECIDED, lambda r: abs(r['best']) >= DECIDED),
                  ('not decided', lambda r: abs(r['best']) < DECIDED)]
        for label, test in splits:
            part = [r for r in rows if test(r)]
            if len({r['cluster'] for r in part}) < 2:
                out.append('  %s: %d positions' % (label, len(part)))
                continue
            t = summary(part)
            out.append('  %s: %d positions, mean difference %.2f (lower bound %.2f), losses of %d or more %d and %d'
                       % (label, t['n'], t['mean'], t['lower'], SEVERE, t['severe_dev'], t['severe_new']))
        for cap in CAP_SENSITIVITY:
            t = summary(paired(positions, answers, judge, cell, cap))
            out.append('  cap %d: mean difference %.2f (lower bound %.2f), losses of %d or more %d and %d'
                       % (cap, t['mean'], t['lower'], SEVERE, t['severe_dev'], t['severe_new']))
        if bootstrap:
            out.append('  cluster bootstrap, %d replicates, seed %d: 5th percentile of the mean %.2f'
                       % (BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED,
                          bootstrap_lower([r['d'] for r in rows], [r['cluster'] for r in rows])))
        by_record = collections.defaultdict(list)
        for r in rows:
            by_record[r['record']].append(r['d'])
        out.append('  mean difference by match record: '
                   + ', '.join('%s %.1f (%d)' % (k, sum(v) / len(v), len(v)) for k, v in sorted(by_record.items())))
        out += ['', '  severe cases: id, develop move and score, candidate move and score, free search score']
        out += ['    %s %s %d %s %d %d' % (r['id'], r['dev'], r['s_dev'], r['new'], r['s_new'], r['best'])
                for r in sorted(rows, key=lambda r: (r['d'], r['id'])) if abs(r['d']) >= SEVERE]
        if repeat is not None:
            for label, sign in (('regressions', -1), ('improvements', 1)):
                chosen = [r for r in rows if sign * r['d'] >= SEVERE]
                again = paired([p for p in positions if p['id'] in {r['id'] for r in chosen}], answers, repeat, cell, CAP)
                out.append('  repeat at %d times the budget, severe %s: %d of %d still differ by %d cp or more, %d by '
                           'the opposite sign' % (REPEAT_FACTOR, label, sum(sign * r['d'] >= SEVERE for r in again),
                                                  len(chosen), SEVERE, sum(sign * r['d'] < 0 for r in again)))
        out.append('')
    above = sum(1 for (ident, move), row in judge.items()
                if move != '*' and capped(row, CAP) > capped(judge[ident, '*'], CAP) + 100)
    moves = sum(1 for _, move in judge if move != '*')
    out.append('judge: %d of %d single move searches score more than 100 cp above the free search; %d scores are bounds'
               % (above, moves, sum(int(r['bound']) for r in judge.values())))
    verdict = 'PASS' if all(verdicts) else 'FAIL'
    out.insert(0, 'VERDICT %s (%d of %d cells pass)\n' % (verdict, sum(verdicts), len(verdicts)))
    return verdict, '\n'.join(out) + '\n', {ident: sorted(moves) for ident, moves in sorted(severe.items())}


def moves_to_judge(positions, answers):
    """Every distinct answer of a position, over all builds and cells. The build is dropped here."""
    return {p['id']: sorted({answers[b, e, n, p['id']]['answer'] for b in BUILDS for e, n in CELLS})
            for p in positions}


def pipeline(positions, jars, network, stockfish, nodes, out, workers, log=print):
    """Answers, probe, judge, analysis, the repeat of the severe cases."""
    started = time.time()
    answers = run_answers(positions, jars, network, os.path.join(out, 'answers'), workers)
    log('answers done after %.0f s' % (time.time() - started))
    problems = validate(positions, answers, None)
    if problems:
        return without_figures(problems)
    probe = run_probe(positions, jars, network, os.path.join(out, 'probe'), workers)
    wrong = [k for k, row in probe.items() if row['answer'] != answers[k]['answer']
             or row['earlier_best'] not in ('-', answers[k]['earlier_best'])]
    for build, evaluator, budget, ident in probe:
        if probe['reference', evaluator, budget, ident]['table_move'] != probe[
                'candidate', evaluator, budget, ident]['table_move']:
            wrong.append((build, evaluator, budget, ident))
    log('probe done after %.0f s, %d rows differ from the UCI answers' % (time.time() - started, len(wrong)))
    judge = run_judge(positions, moves_to_judge(positions, answers), stockfish, nodes, os.path.join(out, 'judge'),
                      workers)
    log('judge done after %.0f s' % (time.time() - started))
    verdict, report, severe = analyse(positions, answers, probe, judge)
    if severe:
        chosen = [p for p in positions if p['id'] in severe]
        repeat = run_judge(chosen, severe, stockfish, REPEAT_FACTOR * nodes, os.path.join(out, 'judge-repeat'), workers)
        log('repeat of %d positions done after %.0f s' % (len(chosen), time.time() - started))
        verdict, report, severe = analyse(positions, answers, probe, judge, repeat)
    report += 'probe rows that differ from the UCI run: %d of %d\n' % (len(wrong), len(probe))
    for row in wrong[:50]:
        report += '  %s\n' % (row,)
    return verdict, report


# ---------------------------------------------------------------- checks before a run

def check_sums():
    with open(SUMS, encoding='utf-8') as handle:
        entries = [line.split() for line in handle if line.strip()]
    for digest, name in entries:
        if sha256_file(os.path.join(HERE, name)) != digest:
            raise SystemExit('REFUSED: %s differs from SHA256SUMS' % name)
    return [name for _, name in entries]


def check_inputs(args, network):
    for label, path, wanted in (('reference jar', args.reference_jar, REFERENCE_JAR_SHA256),
                                ('candidate jar', args.candidate_jar, CANDIDATE_JAR_SHA256),
                                ('Stockfish', args.stockfish, STOCKFISH_SHA256), ('network', network, NETWORK_SHA256)):
        if sha256_file(path) != wanted:
            raise SystemExit('REFUSED: %s %s has not the registered SHA-256 %s' % (label, path, wanted))
    if chess.__version__ != PYTHON_CHESS:
        raise SystemExit('REFUSED: python-chess %s, registered %s' % (chess.__version__, PYTHON_CHESS))
    java = subprocess.run(['java', '-version'], capture_output=True, text=True).stderr
    if not re.search(r'version "21[."]', java):
        raise SystemExit('REFUSED: a JDK 21 is registered, "java -version" says:\n' + java)
    name = subprocess.run([args.stockfish], input='uci\nquit\n', capture_output=True, text=True, timeout=60).stdout
    if 'id name ' + STOCKFISH_NAME + '\n' not in name:
        raise SystemExit('REFUSED: the judge does not call itself ' + STOCKFISH_NAME)
    return java


def check_published(commit, names):
    """The frozen files are those of the given commit, and that commit is on the published branch."""
    root = repo_root()
    for name in names + ['SHA256SUMS']:
        path = os.path.relpath(os.path.join(HERE, name), root).replace(os.sep, '/')
        with open(os.path.join(HERE, name), 'rb') as handle:
            shown = subprocess.run(['git', '-C', root, 'show', '%s:%s' % (commit, path)], capture_output=True)
            if shown.returncode != 0 or shown.stdout != handle.read():
                raise SystemExit('REFUSED: %s differs from the frozen commit %s' % (path, commit))
    if subprocess.run(['git', '-C', root, 'merge-base', '--is-ancestor', commit, PUBLISHED_REF]).returncode != 0:
        raise SystemExit('REFUSED: %s is not on %s. Publish the frozen commit (and fetch) first.' % (commit, PUBLISHED_REF))


def command_run(args):
    network = os.path.join(repo_root(), NETWORK_PATH)
    names = check_sums()
    java = check_inputs(args, network)
    check_published(args.frozen_commit, names)
    positions = load_positions()
    if len(positions) != N_POSITIONS:
        raise SystemExit('REFUSED: %d positions, registered %d' % (len(positions), N_POSITIONS))
    os.makedirs(args.out, exist_ok=True)
    manifest = {'frozen_commit': args.frozen_commit, 'sums': sha256_file(SUMS), 'java': java.strip().splitlines(),
                'python': sys.version, 'python_chess': chess.__version__, 'judge_nodes': JUDGE_NODES,
                'workers': args.workers}
    path = os.path.join(args.out, 'manifest.json')
    if os.path.exists(path):
        with open(path, encoding='utf-8') as handle:
            old = json.load(handle)
        if (old['frozen_commit'], old['sums']) != (manifest['frozen_commit'], manifest['sums']):
            raise SystemExit('REFUSED: %s holds a run of other frozen files' % args.out)
    else:
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(dict(manifest, started=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())), handle, indent=1)
    jars = {'reference': os.path.abspath(args.reference_jar), 'candidate': os.path.abspath(args.candidate_jar)}
    verdict, report = pipeline(positions, jars, network, os.path.abspath(args.stockfish), JUDGE_NODES, args.out,
                               args.workers)
    with open(os.path.join(args.out, 'result.txt'), 'w', encoding='utf-8') as handle:
        handle.write(report)
    print(report.split('\n', 1)[0])
    print('report:', os.path.join(args.out, 'result.txt'))


# ---------------------------------------------------------------- pilot of the judge's budget

PILOT_POSITIONS = 120
PILOT_BUDGETS = (100_000, 250_000, 500_000, 1_000_000, 2_000_000)
PILOT_REFERENCE = 5_000_000


def pilot_cases():
    """D4 positions on which the two builds of D4 answered differently, half of them per evaluator cell."""
    positions = {p['id']: p for p in d4_positions()}
    base, fix = d4_answers('answers-base.tsv'), d4_answers('answers-fix.tsv')
    cases = []
    for number, ident in enumerate(sorted(positions, key=lambda i: draw('pilot', i))):
        cell = ('classical', 2000) if number % 2 == 0 else ('nnue', 50000)
        old, new = base[(ident,) + cell], fix[(ident,) + cell]
        if old != new:
            cases.append((positions[ident], old, new))
        if len(cases) == PILOT_POSITIONS:
            break
    return cases


def command_pilot(args):
    cases = pilot_cases()
    positions = [p for p, _, _ in cases]
    moves = {p['id']: sorted({old, new}) for p, old, new in cases}
    results, seconds = {}, {}
    for nodes in PILOT_BUDGETS + (PILOT_REFERENCE,):
        started = time.time()
        results[nodes] = run_judge(positions, moves, args.stockfish, nodes, os.path.join(args.work, str(nodes)),
                                   args.workers, chunks=12)
        seconds[nodes] = time.time() - started
        print('budget', nodes, 'done in %.0f s' % seconds[nodes], flush=True)

    def values(nodes):
        judge = results[nodes]
        out = []
        for p, old, new in cases:
            r, a, b = (capped(judge[p['id'], m], CAP) for m in ('*', old, new))
            out.append((b - a, max(0, r - a), max(0, r - b)))
        return out

    truth = values(PILOT_REFERENCE)
    lines = ['Judge budget pilot on %d positions of D4 (examined before). Reference budget %d nodes. Cap %d.'
             % (len(cases), PILOT_REFERENCE, CAP),
             'nodes\tmean_difference\tmean_abs_error\tmedian_abs_error\tcorrelation\tsign_agrees\tsevere_class_agrees'
             '\tloss_class_agrees\tmean_depth\tsearches\tsd_difference\tsd_error']
    for nodes in PILOT_BUDGETS + (PILOT_REFERENCE,):
        v = values(nodes)
        errors = [abs(a[0] - b[0]) for a, b in zip(v, truth)]
        sign = lambda d: (d > 20) - (d < -20)
        severe = lambda d: (d >= SEVERE) - (d <= -SEVERE)
        depths = [int(r['depth']) for r in results[nodes].values()]
        lines.append('\t'.join(map(str, [
            nodes, '%.1f' % statistics.mean(x[0] for x in v), '%.1f' % statistics.mean(errors),
            '%.1f' % statistics.median(errors),
            '%.3f' % statistics.correlation([x[0] for x in v], [x[0] for x in truth]),
            '%d/%d' % (sum(sign(a[0]) == sign(b[0]) for a, b in zip(v, truth)), len(v)),
            '%d/%d' % (sum(severe(a[0]) == severe(b[0]) for a, b in zip(v, truth)), len(v)),
            '%d/%d' % (sum((a[1] >= SEVERE) == (b[1] >= SEVERE) for a, b in zip(v, truth))
                       + sum((a[2] >= SEVERE) == (b[2] >= SEVERE) for a, b in zip(v, truth)), 2 * len(v)),
            '%.1f' % statistics.mean(depths), len(depths), '%.0f' % statistics.stdev(x[0] for x in v),
            '%.0f' % statistics.stdev(a[0] - b[0] for a, b in zip(v, truth))])))
    lines.append('sign: a difference within 20 cp counts as equal. severe: the difference is at least %d either way. '
                 'loss: whether an answer loses %d or more against the free search of the same budget.' % (SEVERE, SEVERE))
    text = '\n'.join(lines) + '\n'
    with open(os.path.join(args.work, 'pilot.txt'), 'w', encoding='utf-8') as handle:
        handle.write(text)
    with open(os.path.join(args.work, 'pilot-scores.tsv'), 'w', encoding='utf-8') as handle:
        handle.write('budget\t' + '\t'.join(JUDGE_FIELDS) + '\n')
        for nodes, judge in results.items():
            for k in sorted(judge):
                handle.write('%d\t%s\n' % (nodes, '\t'.join(str(judge[k][f]) for f in JUDGE_FIELDS)))
    print(text)


# ---------------------------------------------------------------- script checks

def expect(condition, label):
    print(('ok    ' if condition else 'FAIL  ') + label)
    if not condition:
        raise SystemExit('a script check failed')


def planted():
    """The analysis on made-up answers and scores, with no engine."""
    positions = [{'id': 'p%d' % i, 'opening': 'o%d' % i, 'record': 'planted'} for i in range(40)]
    judge, answers = {}, {}

    def score(ident, move, value, kind='cp'):
        judge[ident, move] = {'id': ident, 'move': move, 'kind': kind, 'value': str(value), 'bound': '0'}

    def answer(ident, dev, new, scored=(0, 0), legal=(1, 1)):
        for evaluator, nodes in CELLS:
            for build, move, s, ok in zip(BUILDS, (dev, new), scored, legal):
                answers[build, evaluator, nodes, ident] = {'answer': move, 'scored': str(s), 'legal': str(ok)}

    for i, p in enumerate(positions):
        score(p['id'], '*', 50)
        score(p['id'], 'a2a3', -100)
        score(p['id'], 'b2b3', 40 + i % 5)
        answer(p['id'], 'a2a3', 'b2b3')
    verdict, report, severe = analyse(positions, answers, {}, judge, bootstrap=False)
    expect(verdict == 'PASS' and not severe, 'a clear improvement passes')

    answer('p0', 'a2a3', 'a2a3')
    rows = paired(positions, answers, judge, CELLS[0], CAP)
    expect(rows[0]['d'] == 0 and rows[0]['loss_new'] == rows[0]['loss_dev'], 'identical answers: difference 0')

    score('p1', 'b2b3', -3, 'mate')
    score('p2', 'b2b3', 2, 'mate')
    score('p2', '*', 2500)
    rows = paired(positions, answers, judge, CELLS[0], CAP)
    expect(rows[1]['s_new'] == -CAP and rows[1]['d'] == -CAP + 100, 'a mate against the mover is put at minus the cap')
    expect(rows[2]['s_new'] == CAP and rows[2]['best'] == CAP and rows[2]['loss_new'] == 0,
           'a mate for the mover and a score beyond the cap are put at the cap')
    expect(paired(positions, answers, judge, CELLS[0], 3000)[2]['best'] == 2500, 'the cap of a sensitivity run is used')
    verdict, report, severe = analyse(positions, answers, {}, judge, repeat=judge, bootstrap=False)
    expect(severe == {'p1': ['a2a3', 'b2b3'], 'p2': ['a2a3', 'b2b3']}
           and 'SEVERE REGRESSIONS (difference 300 cp or more): 1 of 40' in report,
           'a severe regression and a severe improvement are listed')
    expect(verdict == 'PASS', 'one answer of 40 that loses 300 for each build leaves the shares equal')
    score('p7', 'b2b3', -300)
    verdict, report, _ = analyse(positions, answers, {}, judge, bootstrap=False)
    s = summary(paired(positions, answers, judge, CELLS[0], CAP))
    expect(verdict == 'FAIL' and s['lower'] > 0 and (s['severe_dev'], s['severe_new']) == (1, 2),
           'a larger share of answers that lose 300 fails although the mean is better')
    score('p7', 'b2b3', 42)

    answer('p3', 'a2a3', 'b2b3', scored=(1, 1))
    expect(validate(positions, answers, judge) != [], 'a scored search with two different answers is invalid')
    answer('p3', 'a2a3', 'a2a3', scored=(1, 1))
    rows = paired(positions, answers, judge, CELLS[0], CAP)
    expect(validate(positions, answers, judge) == [] and rows[3]['d'] == 0 and rows[3]['scored'] == 1,
           'a scored answer stays in the denominator with difference 0')

    kept = answers.pop(('candidate', 'nnue', 2000, 'p4'))
    expect(analyse(positions, answers, {}, judge, bootstrap=False)[0] == 'INVALID', 'a missing answer: no verdict')
    answers['candidate', 'nnue', 2000, 'p4'] = kept
    kept = judge.pop(('p5', 'b2b3'))
    expect(analyse(positions, answers, {}, judge, bootstrap=False)[0] == 'INVALID', 'a missing judge score: no verdict')
    judge['p5', 'b2b3'] = kept
    kept = judge.pop(('p5', '*'))
    expect(analyse(positions, answers, {}, judge, bootstrap=False)[0] == 'INVALID', 'a missing free search: no verdict')
    judge['p5', '*'] = kept
    answer('p6', 'a2a3', 'h8h1', legal=(1, 0))
    verdict, report, _ = analyse(positions, answers, {}, judge, bootstrap=False)
    expect(verdict == 'FAIL' and 'illegal answer of the candidate' in report, 'an illegal candidate answer fails')
    answer('p6', 'h8h1', 'b2b3', legal=(0, 1))
    verdict, report, _ = analyse(positions, answers, {}, judge, bootstrap=False)
    expect(verdict == 'INVALID' and 'illegal answer of the reference' in report,
           'an illegal answer of develop: no verdict')
    answer('p6', 'a2a3', 'b2b3')

    for p in positions:
        score(p['id'], 'b2b3', -100)
    expect(analyse(positions, answers, {}, judge, bootstrap=False)[0] == 'FAIL', 'no difference fails')

    mean, error, groups = cluster_mean([1, 2, 3, 4], ['a', 'b', 'c', 'd'])
    expect(abs(error - statistics.stdev([1, 2, 3, 4]) / 2) < 1e-12 and groups == 4,
           'singleton clusters give the ordinary standard error')
    mean, error, groups = cluster_mean([1, 1, 3, 3], ['a', 'a', 'b', 'b'])
    expect(abs(error - 1.0) < 1e-12 and groups == 2, 'two clusters of equal values give the error of two observations')
    expect(abs(t_quantile(0.95, 39) - 1.684875) < 1e-5 and abs(t_quantile(0.975, 1399) - 1.961661) < 1e-5,
           't quantiles')
    low, high = binomial_interval(0, 100)
    expect(low == 0 and abs(high - 0.036217) < 1e-5, 'exact interval of 0 of 100')
    low, high = binomial_interval(5, 100)
    expect(abs(low - 0.016432) < 1e-5 and abs(high - 0.112835) < 1e-5, 'exact interval of 5 of 100')

    def reached(*moves):
        board = chess.Board()
        for uci in moves:
            board.push_uci(uci)
        return key(board)

    start = chess.STARTING_FEN
    expect(written_keys('a\t' + start + '\te2e4 e7e5\n', None, None) == {reached(), reached('e2e4'), reached('e2e4', 'e7e5')},
           'a position and the moves on its line are all found')
    expect(written_keys('position startpos moves d2d4 g8f6', None, None)
           == {reached(), reached('d2d4'), reached('d2d4', 'g8f6')}, 'startpos and its moves are found')
    expect(written_keys('{"moves": ["g1f3"], "fen": "%s"}' % start, None, None) == {reached(), reached('g1f3')},
           'moves written before the position are played too')
    expect(written_keys('x ' + start + ' b3b3 e2e4', None, None) == {reached()}, 'an impossible move ends a move list')
    wanted = {reached('e2e4')}
    sides = {(k.split()[0], k.split()[1]) for k in wanted}
    expect(written_keys(start + ' e2e4 e7e5', wanted, sides) == wanted, 'only wanted positions are kept')
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, 'w') as archive:
        archive.writestr('in.tsv.gz', gzip.compress(start.encode()))
    expect([(n, c) for n, c in members('out.zip', packed.getvalue())] == [('out.zip!in.tsv', start.encode())],
           'a gzip inside a zip is opened')


def command_test(args):
    """End to end on D4 positions, which were examined before, then the planted cases and the refusals."""
    global SUMS
    planted()
    network = os.path.join(repo_root(), NETWORK_PATH)
    jars = {'reference': os.path.abspath(args.reference_jar), 'candidate': os.path.abspath(args.candidate_jar)}
    study = {p['key'] for p in load_positions()} if os.path.exists(POSITIONS) else set()
    positions = sorted(d4_positions(), key=lambda p: draw('script check', p['id']))[:24]
    expect(len(d4_positions()) == 429, 'the 429 positions of D4 are rebuilt')
    expect(not study & {p['key'] for p in d4_positions()}, 'no position of D4 is in the sample')
    for path in (OUTSIDE_FILE, EXAMINED_FILE):
        with open(path, encoding='utf-8') as handle:
            listed = {line.strip() for line in handle if line.strip() and not line.startswith('#')}
        expect(not study & listed, 'no sampled position is listed in ' + os.path.basename(path))

    out = os.path.join(args.work, 'end-to-end')
    verdict, report = pipeline(positions, jars, network, os.path.abspath(args.stockfish), 100_000, out, args.workers)
    with open(os.path.join(args.work, 'end-to-end.txt'), 'w', encoding='utf-8') as handle:
        handle.write(report)
    expect(verdict in ('PASS', 'FAIL'), 'the pipeline runs from answers to verdict (%s on 24 old positions)' % verdict)
    expect('probe rows that differ from the UCI run: 0 of 192' in report,
           'the table probe gives the answers and the earlier moves of the UCI engine')
    answers = run_answers(positions, jars, network, os.path.join(out, 'answers'), args.workers)
    expect(not any(int(r['scored']) for r in answers.values()), 'no go nodes 1 search printed a score')
    differ = sum(answers['reference', e, n, p['id']]['answer'] != answers['candidate', e, n, p['id']]['answer']
                 for p in positions for e, n in CELLS)
    expect(differ > 0, 'the two builds answer differently in %d of %d cases' % (differ, 4 * len(positions)))

    # The same answers in the reverse order and with a fresh process per position.
    for build, evaluator, nodes in [('candidate', 'nnue', 50000), ('reference', 'classical', 2000)]:
        engine = vex(jars[build], evaluator, network)
        rows = [answer_one(engine, dict(p, nodes=nodes)) for p in reversed(positions)]
        engine.close()
        expect(all([str(v) for v in row] == [answers[build, evaluator, nodes, row[0]][f] for f in ANSWER_FIELDS]
                   for row in rows), '%s %s %d: the reverse order gives the same rows' % (build, evaluator, nodes))
        rows = []
        for p in positions[:8]:
            engine = vex(jars[build], evaluator, network)
            rows.append(answer_one(engine, dict(p, nodes=nodes)))
            engine.close()
        expect(all([str(v) for v in row] == [answers[build, evaluator, nodes, row[0]][f] for f in ANSWER_FIELDS]
                   for row in rows), '%s %s %d: a fresh process gives the same rows' % (build, evaluator, nodes))

    moves = moves_to_judge(positions, answers)
    first = run_judge(positions, moves, args.stockfish, 100_000, os.path.join(out, 'judge'), args.workers)
    again = run_judge(list(reversed(positions)), moves, args.stockfish, 100_000, os.path.join(args.work, 'judge-again'),
                      args.workers, chunks=5)
    expect(set(first) == set(again) and all(
        [first[k][f] for f in JUDGE_FIELDS] == [str(again[k][f]) for f in JUDGE_FIELDS] for k in first),
        'the judge gives the same rows in another order')

    mate = {'id': 'planted-mate', 'start_fen': '6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1', 'moves': ''}
    engine = Engine([args.stockfish])
    engine.send('uci')
    engine.until('uciok')
    row = judge_search(engine, mate, 'd1d8', 100_000)
    expect(row[2] == 'mate' and capped(dict(zip(JUDGE_FIELDS, map(str, row))), CAP) == CAP,
           'a mate score of the judge is read and capped')
    engine.close()

    engine = vex(jars['candidate'], 'classical', network)
    engine.send('ucinewgame', 'position startpos', 'go depth 3')
    lines = engine.until('bestmove')
    engine.close()
    expect(bool(scored_info(lines)), 'a search with a score is seen as one')

    good = argparse.Namespace(reference_jar=args.reference_jar, candidate_jar=args.candidate_jar, stockfish=args.stockfish)
    check_inputs(good, network)
    expect(True, 'the registered jars, network, judge, python-chess and Java are accepted')

    changed = os.path.join(args.work, 'changed.jar')
    with open(args.candidate_jar, 'rb') as source, open(changed, 'wb') as target:
        target.write(source.read() + b'x')
    bad = argparse.Namespace(reference_jar=args.reference_jar, candidate_jar=changed, stockfish=args.stockfish)
    try:
        check_inputs(bad, network)
        expect(False, 'a changed jar is refused')
    except SystemExit as refusal:
        expect('REFUSED: candidate jar' in str(refusal), 'a changed jar is refused')
    if os.path.exists(SUMS):
        check_sums()
        expect(True, 'SHA256SUMS matches the files here')
        real = SUMS
        SUMS = os.path.join(args.work, 'wrong-SHA256SUMS')
        with open(real, encoding='utf-8') as source, open(SUMS, 'w', encoding='utf-8', newline='\n') as target:
            text = source.read()
            target.write(('1' if text[0] == '0' else '0') + text[1:])
        try:
            check_sums()
            expect(False, 'a file that differs from SHA256SUMS is refused')
        except SystemExit as refusal:
            expect('REFUSED' in str(refusal), 'a file that differs from SHA256SUMS is refused')
        finally:
            SUMS = real
    print('all script checks passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sample = sub.add_parser('sample')
    sample.add_argument('--check', action='store_true')
    examined = sub.add_parser('examined')
    examined.add_argument('--check', action='store_true')
    outside = sub.add_parser('outside')
    outside.add_argument('paths', nargs='+')
    pilot = sub.add_parser('pilot')
    test = sub.add_parser('test')
    run = sub.add_parser('run')
    for p in (pilot, test, run):
        p.add_argument('--stockfish', required=True)
        p.add_argument('--workers', type=int, default=3, help='processes at a time')
    for p in (pilot, test):
        p.add_argument('--work', required=True)
    for p in (test, run):
        p.add_argument('--reference-jar', required=True)
        p.add_argument('--candidate-jar', required=True)
    run.add_argument('--frozen-commit', required=True)
    run.add_argument('--out', required=True)
    args = parser.parse_args()
    if args.command == 'sample':
        packed, report = build_sample()
        if args.check:
            with open(POSITIONS, 'rb') as handle:
                same = gzip.decompress(handle.read()) == gzip.decompress(packed)
            with open(SAMPLE_REPORT, encoding='utf-8') as handle:
                same = same and handle.read() == report
            print('the committed sample is what the rule gives' if same else 'DIFFERENT')
            sys.exit(0 if same else 1)
        with open(POSITIONS, 'wb') as handle:
            handle.write(packed)
        with open(SAMPLE_REPORT, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(report)
        print(report)
    elif args.command == 'examined':
        text = build_examined()
        if args.check:
            with open(EXAMINED_FILE, encoding='utf-8') as handle:
                same = handle.read() == text
            print('the committed exclusion file is what the rule gives' if same else 'DIFFERENT')
            sys.exit(0 if same else 1)
        with open(EXAMINED_FILE, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        print(sum(1 for line in text.splitlines() if not line.startswith('#')), 'positions')
    elif args.command == 'outside':
        collect_outside(args.paths, OUTSIDE_FILE)
    elif args.command == 'pilot':
        command_pilot(args)
    elif args.command == 'test':
        os.makedirs(args.work, exist_ok=True)
        command_test(args)
    else:
        command_run(args)


if __name__ == '__main__':
    main()
