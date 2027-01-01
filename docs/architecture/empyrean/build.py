"""Generator for the Empyrean visual artifacts (standard library only).

Reads committed records, writes the figures, the benchmark report, the roadmap
SVG, the resolved deck and the manifest. Every number shown anywhere comes from
the registry built in build_facts(), which names the record and the location.

  python build.py                    refuse on a changed record hash, then write all outputs
  python build.py --update-manifest  accept the current record hashes (prints what changed)
  python build.py --check            fail on a record hash change or on any output that differs
  python build.py --pdf              also print the PDF with headless Chromium
                                     (binary from --chromium or the VEX_CHROMIUM variable)
  python build.py --evidence         print the number index as a Markdown table
"""
import argparse
import hashlib
import io
import json
import re
import statistics
import subprocess
import sys
import textwrap
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = 'docs/architecture/empyrean/'
AS_OF = '2026-12-20'
DECISION_DATE = '2026-12-18'

INV = 'docs/engineering/investigations/'
FON = INV + '2026-12-17-first-own-network.md'
FOND = INV + '2026-12-17-first-own-network-data/'
PSD = INV + '2026-12-17-playing-strength-direction.md'
PSDD = INV + '2026-12-17-playing-strength-direction-data/'
E1 = 'docs/architecture/research/nnue/empyrean-1.md'
FMV = INV + '2026-12-23-nnue-engine-responsibilities-data/four-men/run/verdict.json'
QR = INV + '2026-12-18-empyrean-1-qualification.md'
QRD = INV + '2026-12-18-empyrean-1-qualification-data/'
QP = 'docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md'
SA = INV + '2026-11-27-nnue-strength-assessment.md'
KC = INV + '2026-12-18-empyrean-1-kpk-conflict.md'
MU = INV + '2026-12-18-empyrean-1-mop-up-reuse.md'
MUD = INV + '2026-12-18-empyrean-1-mop-up-reuse-data/'
SMP = INV + '2026-12-18-empyrean-1-short-mates-and-pruning.md'
SMPD = INV + '2026-12-18-empyrean-1-short-mates-and-pruning-data/'
RIP = 'docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md'
RF = INV + '2026-12-19-empyrean-1-reliability-fixes.md'
RFS = INV + '2026-12-19-empyrean-1-reliability-fixes-data/summary.json'
RA = INV + '2026-12-19-empyrean-1-razoring-ablation.md'
RAS = INV + '2026-12-19-empyrean-1-razoring-ablation-data/summary.json'
IM = INV + '2026-12-19-empyrean-1-informational-match.md'
IMR = INV + '2026-12-19-empyrean-1-informational-match-data/match/result.json'
EM = INV + '2026-12-20-empyrean-1-external-matches.md'
EMJ = INV + '2026-12-20-empyrean-1-external-matches-data/analysis/external.json'
V8R = INV + '2026-12-19-empyrean-1-v8-full-engine.md'
V8D = INV + '2026-12-19-empyrean-1-v8-full-engine-data/m3/'
AP = INV + '2026-12-20-empyrean-1-adoption-policies.md'
AR = INV + '2026-12-20-empyrean-1-adoption-recommendation.md'
DRR = INV + '2026-12-20-empyrean-1-distribution-readiness.md'
FL2 = INV + '2026-12-20-flux-phase2-slice2-candidates.md'
SDR = INV + '2026-12-20-empyrean-successor-slice2-slice3-result.md'
DSV = INV + '2026-12-21-empyrean-direction-study-verification.md'
CQ = INV + '2026-12-21-empyrean-candidate-qualification.md'
SB = INV + '2026-12-21-vnue-v2-stage-b.md'
SBM = INV + '2026-12-21-vnue-v2-output-head-data/stage-b/results/match/match-summary.json'
H5 = INV + '2026-12-22-h512-output-heads.md'
H5R = INV + '2026-12-22-h512-output-heads-data/results/match-1/recomputed.json'
H5A = INV + '2026-12-22-h512-output-heads-data/results/match-1/adjudication.json'

RECORDS = [
    (FON, 'Empyrean I training report: recipe, gates, match, cost', 'read and transcribed'),
    (FOND + 'match/result.json', 'Empyrean I match: games, Elo, intervals, pair points', 'read'),
    (FOND + 'match/native-nps.txt', 'Native bench of the training match, Classical and network', 'read'),
    (FOND + 'candidate/offline-gate.txt', 'Offline gate lines with intervals', 'read'),
    (FOND + 'candidate/frozen.json', 'Network identity and output scale', 'read'),
    (FOND + 'candidate/parity.txt', 'Integer parity check', 'read'),
    (FOND + 'candidate/accumulators.txt', 'Accumulator desync check', 'read'),
    (FOND + 'run/accepted.json', 'Training run: seconds, batches, mean loss per superbatch', 'read'),
    (FOND + 'run/holdout-by-checkpoint.txt', 'Holdout loss per checkpoint', 'read'),
    (PSD, 'Leorik feasibility report: offline table, direction analysis', 'transcribed'),
    (PSDD + 'match/result.json', 'Leorik feasibility match: games, Elo, intervals, pair points', 'read'),
    (E1, 'Network identity, shape, recipe, licences, recovery', 'transcribed'),
    (QR, 'Production qualification report', 'transcribed'),
    (QRD + 'step1-results.zip', 'Tactics, research, simple mates, threads and KPK records', 'read'),
    (QRD + 'endgame-results.zip', 'Endgame assessment summaries for both evaluators', 'read'),
    (QRD + 'draws-classification.json', 'Classification of the 16 drawn games', 'read'),
    (QP, 'Qualification plan: registered rules, milestone name', 'transcribed'),
    (SA, 'Earlier NNUE screen: Stage 1 result and cutoff', 'transcribed'),
    (KC, 'KPK follow-up: network scores in KPK, promotion case, proposed treatment', 'transcribed'),
    (MU, 'Mop-up follow-up: network and Classical scores by defending king position', 'transcribed'),
    (MUD + 'gradient.json', 'Mop-up follow-up: mean scores by centre distance', 'read'),
    (SMP, 'Short mates follow-up: attribution, scale correction, proposed experiments', 'transcribed'),
    (SMPD + 'attribution.txt', 'Short mates follow-up: static evaluation below alpha on the mating line', 'read'),
    (RIP, 'Reliability investigations plan, revisions 2 to 6 and their execution records', 'transcribed'),
    (RF, 'Reliability fixes report: gates, changes, step 4, short mates still missed, limits', 'transcribed'),
    (RFS, 'Reliability fixes: tactics, simple mates, KPK, endgame and step 4 summary', 'read'),
    (RA, 'Razoring ablation report: question, decision rule, results', 'transcribed'),
    (RAS, 'Razoring ablation: counts for the registered set', 'read'),
    (IM, 'Internal match of the V8 candidate against Classical, and its protocol deviation', 'transcribed'),
    (IMR, 'Internal match: games, Elo, intervals, pair points', 'read'),
    (EM, 'External matches of the V8 candidate against chess22k 1.14 and Carballo 1.8', 'transcribed'),
    (EMJ, 'External matches: per opponent scores, baselines and paired differences', 'read'),
    (V8R, 'V8 in the full engine: step 4 rules and the peak memory result', 'transcribed'),
    (V8D + 'startup-memory-c.json', 'Step 4 start-up and peak working set, candidate C, same session as V8', 'read'),
    (V8D + 'startup-memory-v8.json', 'Step 4 start-up and peak working set, V8 candidate', 'read'),
    (AP, 'Proposed resource contract and tactical policy, with their effect on V8', 'transcribed'),
    (AR, 'Adoption recommendation: options A, B and C', 'transcribed'),
    (DRR, 'Distribution, licensing and backup readiness: open owner decisions', 'transcribed'),
    (FL2, 'Throughput phase: native time of the retained change', 'transcribed'),
    (SDR, 'Successor data research: all enriched arms failed the offline gate', 'transcribed'),
    (DSV, 'Direction study, verified on develop: mate moves, cost of the width', 'transcribed'),
    (CQ, 'Qualification of the wider network against Empyrean I, with its match', 'transcribed'),
    (SB, 'The second network format, its qualification and its match', 'transcribed'),
    (SBM, 'Match of the smaller network with the new head: score and test values', 'read'),
    (H5, 'Output heads at H=512: offline comparison, engine checks and match', 'transcribed'),
    (H5R, 'Match of the H=512 network with the new head: score', 'read'),
    (H5A, 'Match of the H=512 network with the new head: test values', 'read'),
]

FONT = '"DejaVu Sans", "Segoe UI", Verdana, sans-serif'
MONO = '"DejaVu Sans Mono", Consolas, monospace'
SURF, PANEL, GRID, AXIS = '#191919', '#232323', '#303030', '#474747'
TEXT, SEC = '#efefef', '#9c9c9c'
EMP, CLS, LEO, EARLY = '#338ced', '#e76624', '#00a888', '#8a8a8a'
PASS, FAIL = '#0aac23', '#dc3c3d'
EMP_L, CLS_L = '#2a5b8f', '#8a4220'

KINDS = {
    'a': 'Leorik feasibility (borrowed network, self-play against Classical)',
    'b': 'Empyrean I training and offline gates',
    'c': 'Empyrean I self-play against Classical',
    'd': 'Production qualification on develop (failed gates, no match played on develop)',
    'x': 'Context: earlier networks and the reason for the work',
    'e': 'Reliability investigations (record-only measurements, no behaviour change)',
    'f': 'Reliability fixes on unmerged branches (gates re-run; no match on candidates A and C)',
    'g': 'Competitive measurements of the integrated V8 candidate (two parts, never combined)',
    'g1': 'Self-play against Classical on the same jar (relative to Vex\'s own evaluator)',
    'g2': 'External matches against chess22k 1.14 and Carballo 1.8 (paired with the v0.8.1 baselines)',
}

# ---------------------------------------------------------------- records

_CACHE = {}


def rd(path):
    if path not in _CACHE:
        _CACHE[path] = (REPO / path).read_bytes()
    return _CACHE[path]


def txt(path):
    return rd(path).decode('utf-8')


def jsn(path):
    return json.loads(txt(path), parse_float=Decimal)


def zjson(zpath, name):
    z = zipfile.ZipFile(io.BytesIO(rd(zpath)))
    return [json.loads(line) for line in z.read(name).decode('utf-8').splitlines() if line.strip()]


def zjson1(zpath, name):
    z = zipfile.ZipFile(io.BytesIO(rd(zpath)))
    return json.loads(z.read(name).decode('utf-8'))


def sha(path):
    return hashlib.sha256(rd(path)).hexdigest()


# ---------------------------------------------------------------- registry

FACTS = {}
V = {}
USED = {}
CUR = ['']


def comma(n):
    return f'{int(n):,}'


def rnd(x, nd=0):
    q = Decimal(1).scaleb(-nd)
    s = str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))
    return s


def fact(key, display, rec, loc, how, value=None):
    FACTS[key] = (display, rec, loc, how)
    V[key] = value if value is not None else display


def tx(key, display, rec, needle=None, value=None):
    needle = display if needle is None else needle
    lines = txt(rec).splitlines()
    for i, line in enumerate(lines, 1):
        if needle in line:
            fact(key, display, rec, f'line {i}', 'transcribed', value)
            return
    raise SystemExit(f'transcribed fact {key}: "{needle}" not found in {rec}')


def F(key):
    USED.setdefault(key, set()).add(CUR[0])
    return FACTS[key][0]


def build_facts():
    FACTS.clear()
    V.clear()
    # --- the two matches, read from result.json
    for tag, path, label in (('c', FOND + 'match/result.json', 'Empyrean I'),
                             ('a', PSDD + 'match/result.json', 'Leorik 3.0'),
                             ('g', IMR, 'V8 candidate, internal match')):
        r = jsn(path)
        p = f'm_{tag}.'
        fact(p + 'games', comma(r['games']), path, 'games', 'read', int(r['games']))
        fact(p + 'wins', comma(r['wins']), path, 'wins', 'read', int(r['wins']))
        fact(p + 'draws', comma(r['draws']), path, 'draws', 'read', int(r['draws']))
        fact(p + 'losses', comma(r['losses']), path, 'losses', 'read', int(r['losses']))
        fact(p + 'pairs', comma(r['complete_pairs']), path, 'complete_pairs', 'read', int(r['complete_pairs']))
        fact(p + 'elo', rnd(r['elo']), path, 'elo', 'read', r['elo'])
        fact(p + 'elo_lo', rnd(r['elo_95'][0]), path, 'elo_95[0]', 'read', r['elo_95'][0])
        fact(p + 'elo_hi', rnd(r['elo_95'][1]), path, 'elo_95[1]', 'read', r['elo_95'][1])
        fact(p + 'score', rnd(r['score'] * 100, 1), path, 'score', 'read', r['score'] * 100)
        fact(p + 'score_lo', rnd(r['score_95'][0] * 100, 1), path, 'score_95[0]', 'read', r['score_95'][0] * 100)
        fact(p + 'score_hi', rnd(r['score_95'][1] * 100, 1), path, 'score_95[1]', 'read', r['score_95'][1] * 100)
        fact(p + 'white', rnd(r['white_score_new'] * 100, 1), path, 'white_score_new', 'read')
        fact(p + 'black', rnd(r['black_score_new'] * 100, 1), path, 'black_score_new', 'read')
        for k, name in (('2.0', 'pp2'), ('1.5', 'pp15'), ('1.0', 'pp1'), ('0.5', 'pp05'), ('0.0', 'pp0')):
            fact(p + name, comma(r['pair_points'][k]), path, f'pair_points["{k}"]', 'read', int(r['pair_points'][k]))
        fact(p + 'mates', comma(r['endings']['mates']), path, 'endings.mates', 'read')
        assert r.get('verdict', 'SUCCESS') == 'SUCCESS' and r['completion'] == 'COMPLETE_CAP'
    # the report prints these two results to one decimal, so the registry must agree
    assert F_raw('m_c.white') == '85.3' and F_raw('m_c.black') == '86.3'
    assert F_raw('m_c.score') == '85.8' and F_raw('m_c.score_lo') == '82.6' and F_raw('m_c.score_hi') == '88.9'
    assert (F_raw('m_c.elo'), F_raw('m_c.elo_lo'), F_raw('m_c.elo_hi')) == ('312', '270', '362')
    assert (F_raw('m_a.elo'), F_raw('m_a.elo_lo'), F_raw('m_a.elo_hi')) == ('446', '394', '517')
    assert F_raw('m_a.score') == '92.9' and F_raw('m_a.score_lo') == '90.6' and F_raw('m_a.score_hi') == '95.1'
    assert F_raw('m_a.white') == '93.8' and F_raw('m_a.black') == '92.0'

    # --- offline gates
    gate = FOND + 'candidate/offline-gate.txt'
    pat = re.compile(r'^(eval|10000)\s+rows (\d+) games (\d+)\s+classical (\d+) \(K ([\d.]+)\)\s+network (\d+) '
                     r'\(K ([\d.]+)\)\s+difference (-?\d+) \((-?\d+) to (-?\d+)\)\s+(PASS|FAIL)$')
    for line in txt(gate).splitlines():
        m = pat.match(line.strip())
        t = 's' if m.group(1) == 'eval' else 'n'
        p = f'og.{t}.'
        fact(p + 'rows', comma(m.group(2)), gate, f'{m.group(1)} line, rows', 'read', int(m.group(2)))
        fact(p + 'games', comma(m.group(3)), gate, f'{m.group(1)} line, games', 'read')
        fact(p + 'cls', comma(m.group(4)), gate, f'{m.group(1)} line, classical', 'read', int(m.group(4)))
        fact(p + 'net', comma(m.group(6)), gate, f'{m.group(1)} line, network', 'read', int(m.group(6)))
        fact(p + 'diff', comma(m.group(8)).replace('-', '-'), gate, f'{m.group(1)} line, difference', 'read', int(m.group(8)))
        fact(p + 'lo', comma(m.group(9)), gate, f'{m.group(1)} line, interval low', 'read', int(m.group(9)))
        fact(p + 'hi', comma(m.group(10)), gate, f'{m.group(1)} line, interval high', 'read', int(m.group(10)))
        assert m.group(11) == 'PASS'
    # --- network identity
    fz = jsn(FOND + 'candidate/frozen.json')
    full = fz['nnue_sha256']
    fact('net.sha_full', full, FOND + 'candidate/frozen.json', 'nnue_sha256', 'read')
    fact('net.sha', full[:8] + '...' + full[-5:], FOND + 'candidate/frozen.json', 'nnue_sha256 (shortened)', 'read')
    fact('net.scale', str(fz['output_scale']), FOND + 'candidate/frozen.json', 'output_scale', 'read')
    tx('net.bytes', '394,828', E1, '| Size | 394,828 bytes |')
    tx('net.shape', '(768 to 256) x 2 to 1', E1, '(768 to 256) x 2 to 1, clipped ReLU, QA 255, QB 64, output scale 444')
    tx('net.qa', '255', E1, 'QA 255, QB 64')
    tx('net.qb', '64', E1, 'QA 255, QB 64')
    tx('net.in', '768', E1, '(768 to 256) x 2 to 1')
    tx('net.hidden', '256', E1, '(768 to 256) x 2 to 1')
    tx('net.name', 'vex-own-1', E1, '| Name during the experiment | `vex-own-1`')
    # --- recipe and cost
    tx('fon.positions', '253,793,559', FON, '| Data | At least 100 million positions')
    tx('fon.sb', '40', FON, '40 superbatches of 6,104 batches of 16,384')
    tx('fon.batches', '6,104', FON, '40 superbatches of 6,104 batches of 16,384')
    tx('fon.bsize', '16,384', FON, '40 superbatches of 6,104 batches of 16,384')
    tx('fon.pres', '4,000,317,440', FON, '4,000,317,440 presentations')
    tx('fon.passes', '15.8', FON, '15.8 passes')
    tx('fon.lr', '0.001', FON, 'AdamW, learning rate 0.001, divided by 10 after superbatches 18 and 36')
    tx('fon.lr1', '18', FON, 'divided by 10 after superbatches 18 and 36')
    tx('fon.lr2', '36', FON, 'divided by 10 after superbatches 18 and 36')
    tx('fon.seed', '20261217', FON, '| Seed | 20261217 |')
    tx('fon.sec_trainer', '471', FON, '471 s by the trainer')
    tx('fon.pps', '8 million', FON, 'About 8 million positions a second')
    tx('fon.probe', '7.6 million', FON, '7.6 million positions a second')
    tx('fon.pps_need', '92,600', FON, '92,600 were needed')
    tx('fon.hours', '12', FON, 'under 12 hours')
    tx('fon.gpu', 'RTX 4060', FON, 'RTX 4060')
    tx('fon.cuda', '13.0', FON, 'CUDA 13.0 libraries')
    tx('fon.holdout_rows', '1,000,000', FON, 'the 1,000,000 holdout positions')
    tx('fon.labelled', '41,045', FON, '41,045 positions with Stockfish 19 labels')
    tx('fon.games_behind', '7,255', FON, 'resample the 7,255 games')
    tx('fon.parity', '2,000', FON, '2,000 of 2,000 positions')
    tx('fon.scale_fit', '5.8', FON, 'Integer weights cost 5.8 centipawns')
    tx('fon.k_net', '0.98', FON, 'the fitted K is 0.98 for the network and 1.30 for Classical')
    tx('fon.k_cls', '1.30', FON, 'the fitted K is 0.98 for the network and 1.30 for Classical')
    tx('fon.cc0', 'CC0 1.0', FON, 'CC0 1.0')
    tx('fon.stockfish', 'Stockfish 19', FON, 'Stockfish 19 labels')
    tx('e1.hf_positions', '416,442,401', E1, '416,442,401 positions')
    tx('e1.gb', '44 GB', E1, '(44 GB)')
    tx('e1.prep', '4 minutes', E1, '(4 minutes, 12 GB of memory is enough)')
    tx('e1.mem', '12 GB', E1, '(4 minutes, 12 GB of memory is enough)')
    tx('e1.files', '20', FON, 'the 20 data files')
    tx('e1.rev', '8c52852', E1, '8c5285259fdbf3218bf2582de9775dd1378f520b')
    acc = jsn(FOND + 'run/accepted.json')
    fact('run.sec_launcher', str(acc['seconds']), FOND + 'run/accepted.json', 'seconds', 'read')
    fact('run.batches', comma(acc['batches']), FOND + 'run/accepted.json', 'batches', 'read')
    # parity and accumulators
    ac = txt(FOND + 'candidate/accumulators.txt')
    m = re.search(r'searches (\d+) of (\d+)\s+nodes (\d+)\s+desync reports (\d+)', ac)
    fact('acc.ok', m.group(1), FOND + 'candidate/accumulators.txt', 'searches', 'read')
    fact('acc.n', m.group(2), FOND + 'candidate/accumulators.txt', 'searches (of)', 'read')
    fact('acc.desync', m.group(4), FOND + 'candidate/accumulators.txt', 'desync reports', 'read')
    # loss curve
    hold = []
    for line in txt(FOND + 'run/holdout-by-checkpoint.txt').splitlines():
        m = re.match(r'^vex1-(\d+)\s+loss ([\d.]+)', line)
        if m:
            hold.append((int(m.group(1)), Decimal(m.group(2))))
        m2 = re.match(r'^rows (\d+)\s+constant ([\d.]+)', line)
        if m2:
            fact('hold.const', m2.group(2), FOND + 'run/holdout-by-checkpoint.txt', 'first line, constant', 'read')
    assert len(hold) == 40
    V['hold.series'] = hold
    V['train.series'] = [Decimal(str(x)) for x in acc['mean_loss_by_superbatch']]
    assert len(V['train.series']) == 40
    hp = FOND + 'run/holdout-by-checkpoint.txt'
    fact('hold.first', str(hold[0][1]), hp, 'vex1-1 loss', 'read')
    fact('hold.last', str(hold[-1][1]), hp, 'vex1-40 loss', 'read')
    fact('train.first', str(V['train.series'][0]), FOND + 'run/accepted.json', 'mean_loss_by_superbatch[0]', 'read')
    fact('train.last', str(V['train.series'][-1]), FOND + 'run/accepted.json', 'mean_loss_by_superbatch[39]', 'read')
    # native speed diagnostics
    for tag, path in (('c', FOND + 'match/native-nps.txt'),):
        rows = {'classical': [], 'nnue': []}
        nodes = {}
        cur = None
        for line in txt(path).splitlines():
            m = re.match(r'^== (\d+) (classical|nnue)$', line)
            if m:
                cur = m.group(2)
            m = re.match(r'^Nodes searched: (\d+)', line)
            if m:
                nodes[cur] = int(m.group(1))
            m = re.match(r'^NPS\s+: (\d+)', line)
            if m:
                rows[cur].append(int(m.group(1)))
        med_c, med_n = int(statistics.median(rows['classical'])), int(statistics.median(rows['nnue']))
        fact('nps.cls', comma(med_c), path, 'median of 3 NPS lines, classical', 'read', med_c)
        fact('nps.net', comma(med_n), path, 'median of 3 NPS lines, nnue', 'read', med_n)
        fact('nps.ratio', rnd(Decimal(med_n) / Decimal(med_c), 2), path, 'median nnue / median classical', 'read')
        fact('nps.nodes_cls', comma(nodes['classical']), path, 'Nodes searched, classical', 'read')
        fact('nps.nodes_net', comma(nodes['nnue']), path, 'Nodes searched, nnue', 'read')
    # --- earlier line and direction report
    tx('psd.n17', '17', PSD, 'Best of the 17 distinct networks trained in this project')
    tx('psd.best_s', '46,876', PSD, 'Best of the 17 distinct networks trained in this project | 46,876')
    tx('psd.best_n', '28,093', PSD, 'Best of the 17 distinct networks trained in this project | 46,876 | 28,093')
    tx('psd.material', '45,524', PSD, 'Bare material count | 45,524')
    tx('psd.few', '1 million positions', PSD, 'at most 1 million positions')
    tx('psd.calvin', '250 million', PSD, '250 million (Calvin 4.0.0)')
    tx('psd.leorik_pos', '622 million', PSD, '622 million (Leorik 3.0)')
    tx('psd.corr', '0.555', PSD, 'a material count already scores 0.555')
    tx('psd.refit', '675', PSD, 'refitting every existing Classical term was worth 675 after a depth-8 search')
    tx('psd.knowledge', '501', PSD, 'at most another 501')
    tx('psd.depth8_nodes', '20,806', PSD, '20,806 nodes on average')
    tx('psd.leorik_gain_n', '7,501', PSD, 'and 7,501 (7,201 to 7,802) after the search')
    tx('psd.leorik_gain_n_lo', '7,201', PSD, 'and 7,501 (7,201 to 7,802) after the search')
    tx('psd.leorik_gain_n_hi', '7,802', PSD, 'and 7,501 (7,201 to 7,802) after the search')
    tx('psd.nodes_10k', '10,000', PSD, 'After a search of 10,000 nodes')
    tx('psd.leorik_scale', '166', PSD, 'it was set to 166 instead of 400')
    tx('psd.leorik_pos_bundle', '600', PSD, 'Vex\'s output equals an independent calculation of Leorik\'s formula on 600 of 600 positions')
    tx('sa.zero', '0 of 11', SA, 'Stage 1 complete, 0 / 11 survived')
    tx('sa.cutoff', '0.10', SA, 'drop a net scoring below 0.10')
    tx('sa.games', '60', SA, '`11` networks by `60` games')
    tx('sa.eleven', '11', SA, '`11` networks by `60` games')
    tx('fon.k400', '400', FON, 'sigmoid(score / 400)')
    tx('fon.under8', '8 minutes', FON, 'Passed in under 8 minutes')
    tx('psd.se', '1.96', PSD, 'plus or minus 1.96 standard errors')
    tx('psd.blocks', '400', PSD, 'intervals resample 400 blocks of consecutive rows')
    tx('psd.d8', 'depth-8', PSD, 'after a depth-8 search')
    tx('nps.depth', '13', QR, '`--bench 13`')
    tx('q.nodes1m', '1,000,000', QR, 'go nodes 1000000')
    tx('q.tb_pieces', '7', QR, 'positions with 7 or fewer pieces')
    tx('q.peak_thr', '+3.00', QR, 'scored itself at +3.00 or more')
    tx('q.scale_line', '+3.90', QR, 'a peak below +3.90 is below +3.00 at Classical')
    tx('q.sm_rule', 'one', QP, 'by more than one position')

    # --- qualification, computed from the committed result files
    z1 = QRD + 'step1-results.zip'
    tact = zjson(z1, 'tactics-develop.jsonl')
    known = {}
    for r in tact:
        if r['mate'] is not None:
            known.setdefault(r['id'], {})[r['eval']] = r
    found = lambda r: r['kind'] == 'mate' and r['value'] > 0
    c = sum(found(v['classical']) for v in known.values())
    n = sum(found(v['nnue']) for v in known.values())
    both = sum(found(v['classical']) and found(v['nnue']) for v in known.values())
    co = sum(found(v['classical']) and not found(v['nnue']) for v in known.values())
    no = sum(found(v['nnue']) and not found(v['classical']) for v in known.values())
    ids = {r['id'] for r in tact}
    n_wac = len([i for i in ids if i.startswith('wac')])
    n_m23 = len([i for i in ids if i.startswith('src') or i.startswith('mirror')])
    n_tot = len(ids)
    W = z1 + ' > tactics-develop.jsonl'
    fact('q.known', comma(len(known)), W, 'rows with a known mate, per evaluator', 'computed', len(known))
    fact('q.cls_found', comma(c), W, 'kind=mate, value>0, classical', 'computed', c)
    fact('q.net_found', comma(n), W, 'kind=mate, value>0, nnue', 'computed', n)
    fact('q.both', comma(both), W, 'found by both', 'computed', both)
    fact('q.cls_only', comma(co), W, 'found by classical only', 'computed', co)
    fact('q.net_only', comma(no), W, 'found by nnue only', 'computed', no)
    fact('q.neither', comma(len(known) - both - co - no), W, 'known minus both, classical only, nnue only', 'computed',
         len(known) - both - co - no)
    fact('q.gap', comma(c - n), W, 'classical found minus nnue found', 'computed', c - n)
    fact('q.gap_pct', rnd(Decimal(c - n) * 100 / len(known), 2), W, 'gap / known mates', 'computed')
    k = co + no
    p = sum(comb(k, i) for i in range(co, k + 1)) / 2 ** k
    fact('q.p', rnd(Decimal(p), 4), W, 'one-sided sign test, classical only against nnue only', 'computed')
    fact('q.pos_total', comma(n_tot), W, 'distinct position ids', 'computed', n_tot)
    fact('q.wac', str(n_wac), W, 'ids starting wac', 'computed', n_wac)
    fact('q.m23', str(n_m23), W, 'ids starting src or mirror (mate_2_3_50)', 'computed', n_m23)
    assert (n_wac, n_m23, n_tot, len(known)) == (20, 50, 1070, 1050)
    res = zjson(z1, 'research-develop.jsonl')
    R = z1 + ' > research-develop.jsonl'
    only_cls = [i for i, v in known.items() if found(v['classical']) and not found(v['nnue'])]
    rn = {r['id']: r for r in res if r['eval'] == 'nnue'}
    refound = sum(1 for i in only_cls if rn[i]['kind'] == 'mate')
    missed = [i for i in only_cls if rn[i]['kind'] != 'mate']
    short = [i for i in missed if known[i]['classical']['value'] <= 3]
    fact('q.re_found', str(refound), R, 'nnue kind=mate at 10,000,000 nodes, of the classical-only mates', 'computed', refound)
    fact('q.re_missed', str(len(missed)), R, 'nnue kind!=mate at 10,000,000 nodes', 'computed', len(missed))
    fact('q.re_short', str(len(short)), R, 'missed with a classical mate in 3 or less', 'computed', len(short))
    assert (refound, len(missed), len(short)) == (59, 9, 4)
    tx('q.quies1', '24.6', QR, '| `mates-438-row551320` | 8 | 212,503')
    tx('q.quies2', '25.2', QR, '| `mates-443-row56660` | 5 | 235,876')
    tx('q.quies_about', '25', QR, 'about 25 nodes for every main-search node')
    tx('q.mates_n', '1,000', QR, 'the first 1,000 of `mates.tsv`')
    tx('q.sm.nodes', '200,000', QR, 'at 200,000 nodes a move')
    tx('q.sm.moves', '50', QP, 'Queen and rook mate within 50 moves in every position')
    marks = [v['classical']['mate'] for v in known.values()]
    fact('q.mate_min', str(min(marks)), W, 'smallest known mate length', 'computed')
    fact('q.mate_max', str(max(marks)), W, 'largest known mate length', 'computed')
    tx('q.rule_pct', '2 percent', QP, 'more than 2 percent of the positions with a known mate')
    tx('q.rule_p', '0.05', QP, 'p below 0.05')
    tx('q.rule_nodes', '10,000,000', QP, 'searched again with 10,000,000 nodes')
    tx('q.rule_short', '3', QP, 'a mate in 3 or less that is still missed fails the gate on its own')
    # simple mates, the rules run
    sm = zjson(z1, 'simple-develop-rules.jsonl')
    for fam in ('KQK', 'KRK', 'KBBK', 'KBNK'):
        for ev in ('classical', 'nnue'):
            rows = [r for r in sm if r['family'] == fam and r['eval'] == ev]
            assert len(rows) == 25
            mate = sum(r['result'] == 'mate' for r in rows)
            f50 = sum(r['result'] == 'fifty-move rule' for r in rows)
            fact(f'q.sm.{fam}.{ev}.mate', str(mate), z1 + ' > simple-develop-rules.jsonl', f'{fam} {ev}: result=mate', 'computed', mate)
            fact(f'q.sm.{fam}.{ev}.f50', str(f50), z1 + ' > simple-develop-rules.jsonl', f'{fam} {ev}: result=fifty-move rule', 'computed', f50)
    fact('q.sm.n', '25', z1 + ' > simple-develop-rules.jsonl', 'rows per family and evaluator', 'computed', 25)
    # threads
    th = zjson(z1, 'threads-develop.jsonl')
    good = sum(1 for t in th if t['legal'] and t['desync'] == 0)
    fact('q.threads', str(good), z1 + ' > threads-develop.jsonl', 'legal and desync=0', 'computed', good)
    fact('q.threads_n', str(len(th)), z1 + ' > threads-develop.jsonl', 'rows', 'computed', len(th))
    # KPK over UCI
    for tag in ('develop', 'bonus', 'drawsonly'):
        rows = zjson(z1, f'kpk-{tag}.jsonl')
        ok = sum(1 for r in rows if r['score_ok'])
        fact(f'q.kpk.{tag}.score_ok', str(ok), z1 + f' > kpk-{tag}.jsonl', 'score_ok', 'computed', ok)
        fact(f'q.kpk.{tag}.n', str(len(rows)), z1 + f' > kpk-{tag}.jsonl', 'rows', 'computed', len(rows))
        cases = sum(1 for r in rows if r['pass'])
        fact(f'q.kpk.{tag}.pass', str(cases), z1 + f' > kpk-{tag}.jsonl', 'pass', 'computed', cases)
        mv = sum(1 for r in rows if 'move' in r['rule'] and r['move_ok'])
        fact(f'q.kpk.{tag}.move_ok', str(mv), z1 + f' > kpk-{tag}.jsonl', 'move_ok where the rule names a move', 'computed', mv)
    tx('q.kpk.won_dev', '1,742', QR, '| Won KPK positions (222,564) at or below 0')
    tx('q.kpk.won_total', '222,564', QR, '| Won KPK positions (222,564)')
    tx('q.kpk.won_bonus', '1', QR, '| 1 (-36,')
    fact('q.kpk.moves_n', str(sum(1 for r in zjson(z1, 'kpk-develop.jsonl') if 'move' in r['rule'])), z1 + ' > kpk-develop.jsonl',
         'rows whose rule names a move', 'computed')
    tx('q.kpk.inv_dev', '6,275', QR, '25,402; 98 such promotions left out')
    tx('q.kpk.inv_bonus', '20,318', QR, '25,402; 98 such promotions left out')
    tx('q.kpk.inv_n', '25,402', QR, '25,402; 98 such promotions left out')
    tx('q.kpk.neg', '-36', QR, '(-36,')
    tx('q.kpk.low_dev', '-436', QR, '(lowest -436)')
    # endgame assessment
    for ev in ('classical', 'nnue'):
        s = zjson1(QRD + 'endgame-results.zip', f'endgame/{ev}/summary.json')
        E = QRD + 'endgame-results.zip > ' + f'endgame/{ev}/summary.json'
        fact(f'q.eg.{ev}.win', str(s['win']['completed win']), E, 'win.completed win', 'read', s['win']['completed win'])
        fact(f'q.eg.{ev}.win_n', str(s['win']['positions']), E, 'win.positions', 'read')
        fact(f'q.eg.{ev}.draw', str(s['draw']['completed draw']), E, 'draw.completed draw', 'read', s['draw']['completed draw'])
        fact(f'q.eg.{ev}.first', str(s['first_move']['correct']), E, 'first_move.correct', 'read')
        fact(f'q.eg.{ev}.tb', str(s['tablebase_size']), E, 'tablebase_size', 'read')
    tx('q.eg.rule', 'one win', QP, 'more than one win and one draw')
    # drawn games
    dr = jsn(QRD + 'draws-classification.json')
    Dp = QRD + 'draws-classification.json'
    cls = [g['class'] for g in dr]
    fact('q.dr.peak', str(len(dr)), Dp, 'games listed (peak at +3.00 or more)', 'read', len(dr))
    fact('q.dr.fail', str(cls.count('failed conversion')), Dp, 'class = failed conversion', 'computed', cls.count('failed conversion'))
    fact('q.dr.theory', str(cls.count('theoretical draw scored as won')), Dp, 'class = theoretical draw scored as won', 'computed',
         cls.count('theoretical draw scored as won'))
    fact('q.dr.undec', str(cls.count('not decidable')), Dp, 'class = not decidable', 'computed', cls.count('not decidable'))
    low = sum(1 for g in dr if g['peak_cp'] < 390)
    fact('q.dr.low', str(low), Dp, 'peak_cp below 390 (+3.90, the scale line)', 'computed', low)
    mc = FACTS['m_c.games'][0]
    draws = V['m_c.games'] - V['m_c.wins'] - V['m_c.losses']
    fact('q.dr.draws', str(draws), FOND + 'match/result.json', 'games - wins - losses', 'computed', draws)
    assert draws == 34 and len(dr) == 16 and cls.count('not decidable') == 14 and low == 5
    tx('q.tb_req', '261', QR, '261 were used')
    V['q.dr.games'] = dr
    # production status statements
    tx('q.matches', 'three', QR, 'The three approved matches were not played')
    tx('q.speed_na', 'Not measured', QR, 'Not measured. The run was prepared')
    tx('q.endgame_rule', 'one win and one draw', QP, 'more than one win and one draw')
    tx('q.milestone', 'Empyrean: Ascension', QP, 'GitHub milestone `Empyrean: Ascension`')
    tx('q.bench_dev', '3,776,737', QR, 'NNUE `--bench 13` 3,776,737 nodes, the same as v0.8.1')
    tx('q.jar', 'v0.8.1', FON, 'the unchanged v0.8.1 jar')
    tx('q.tc', '5+0.05', FON, 'Conditions were those of the feasibility match: native Windows, 5+0.05, one thread')
    tx('q.opp_ext', 'chess22k 1.14', QP, 'one 100-game match against chess22k 1.14')
    build_followup_facts()


ENDINGS = ('KQK', 'KRK', 'KBBK', 'KBNK')


def parse_attribution():
    """{(position, evaluator, iteration): (n, median, min, max, at_least_300)} from attribution.txt."""
    out, cur, it = {}, None, None
    for line in txt(SMPD + 'attribution.txt').splitlines():
        m = re.match(r'=== (\S+) (network|Classical)', line)
        if m:
            cur = (m.group(1), m.group(2))
            continue
        m = re.match(r'it=(\d+) ', line)
        if m:
            it = int(m.group(1))
            continue
        m = re.match(r'\s+alpha minus static eval at depth 1-2: n=(\d+) median=(-?\d+) min=(-?\d+) max=(-?\d+) at least 300: (\d+)', line)
        if m and cur:
            out[(cur[0], cur[1], it)] = tuple(int(g) for g in m.groups())
    return out


def build_followup_facts():
    """Facts from the follow-up investigations (kpk conflict, mop-up reuse, short mates and pruning)."""
    tx('q.owner_kpk', 'Neither KPK variant goes to production', QP, 'Neither KPK variant goes to production')
    tx('q.rip_plan', 'bounded investigations', QR, 'The bounded investigations that followed this qualification')
    # --- scale correction (short mates report)
    tx('sm.n_scale', '2,861', SMP, 'On 2,861 fixed positions')
    tx('sm.old13', '1.3', QR, 'describe the network\'s scores as about 1.3 times larger than Classical\'s')
    tx('sm.ratio', '1.00', SMP, 'median ratio of 1.00 to Classical')
    tx('sm.slope', '0.86', SMP, '| Both | 2,861 | 0.87 | 0.86 |')
    tx('sm.razor1', '300', SMP, '`RAZOR_MARGIN_DEPTH_1` 300')
    tx('sm.razor2', '600', SMP, '`_2` 600 (`:131`)')
    tx('sm.quies_branch', 'frontier branching', QR, 'the ratio measures the branching at the frontier of the main search')
    # --- static evaluation below alpha on the mating line (attribution.txt, summary per iteration)
    att = parse_attribution()
    V['att'] = att
    for (pos, ev, it), v in att.items():
        fact(f'sm.att.{pos}.{ev}.{it}', f'n {v[0]}, median {v[1]}, smallest {v[2]}, largest {v[3]}, at least 300: {v[4]}',
             SMPD + 'attribution.txt', f'block "{pos} {ev}", iteration {it}, alpha minus static eval line', 'read')
    net = [v for k, v in att.items() if k[1] == 'network' and k[0] != 'mates-60']
    n_all, n_300 = sum(v[0] for v in net), sum(v[4] for v in net)
    top = max(v[3] for v in net)
    assert (n_all, n_300, top) == (49, 45, 945), (n_all, n_300, top)
    loc = 'network rows of mates-438, mates-443 and mates-704, iterations 3 to 8'
    fact('sm.n_nodes', str(n_all), SMPD + 'attribution.txt', loc + ', sum of n', 'computed', n_all)
    fact('sm.n_300', str(n_300), SMPD + 'attribution.txt', loc + ', sum of "at least 300"', 'computed', n_300)
    fact('sm.max', str(top), SMPD + 'attribution.txt', loc + ', largest max', 'computed', top)
    tx('sm.45of49', '45 of the 49', SMP, 'in 45 of the 49 such nodes')
    cmax = max(att[k][3] for k in (('mates-443', 'Classical', 4), ('mates-438', 'Classical', 4), ('mates-704', 'Classical', 5)))
    assert cmax == 235
    tx('sm.cls_max', '235', SMP, 'at most 235 centipawns below alpha')
    # --- KPK follow-up
    tx('kpk.m436', '-436', KC, 'at -436 plus 400')
    tx('kpk.b400', '400', KC, 'at -436 plus 400')
    tx('kpk.promo_dev', '816', KC, '| Network | 4 | e7e8q | 816 |')
    tx('kpk.promo_bonus', '826', KC, '| Network + 400 (bonus jar) | 4 | e7e8q | 826 |')
    tx('kpk.rise', '165', KC, 'rises by a median of only 165')
    tx('kpk.base', '301', KC, 'the fixed score 301 + 10 x (rank - 2)')
    tx('kpk.step', '10', KC, 'the fixed score 301 + 10 x (rank - 2)')
    tx('kpk.top', '351', KC, '| **301 + 10 x (rank - 2)** | 0 | 301 | 351 | 492 | 0 | 0 |')
    tx('kpk.prop_inv', '492', KC, '| **301 + 10 x (rank - 2)** | 0 | 301 | 351 | 492 | 0 | 0 |')
    tx('kpk.prop_won0', '0', KC, '| **301 + 10 x (rank - 2)** | 0 | 301 | 351 | 492 | 0 | 0 |')
    tx('kpk.prop_adv0', '0', KC, '| **301 + 10 x (rank - 2)** | 0 | 301 | 351 | 492 | 0 | 0 |')
    tx('kpk.adv_n', '79,280', KC, 'Advance to 6th or 7th not raising (of 79,280)')
    tx('kpk.thr', '300', KC, 'registered "score > 300" thresholds')
    # --- mop-up follow-up: gradient.json
    g = jsn(MUD + 'gradient.json')
    for e in ENDINGS:
        for ev, name in (('net', 'net'), ('classical', 'cls')):
            for d in range(7):
                b = g[e]['cmd']['bins'][str(d)]
                fact(f'mu.{e}.{name}.{d}', str(b[ev]), MUD + 'gradient.json', f'{e}.cmd.bins["{d}"].{ev}', 'read', int(b[ev]))
            sl = g[e]['cmd'][ev]['slope_cp']
            fact(f'mu.{e}.{name}.slope', str(sl), MUD + 'gradient.json', f'{e}.cmd.{ev}.slope_cp', 'read', sl)
        fact(f'mu.{e}.n', str(g[e]['n']), MUD + 'gradient.json', f'{e}.n', 'read', int(g[e]['n']))
    rc, wc = g['KBNK']['right_corner']['bins']['0'], g['KBNK']['wrong_corner']['bins']['0']
    fact('mu.right', str(rc['net']), MUD + 'gradient.json', 'KBNK.right_corner.bins["0"].net', 'read', int(rc['net']))
    fact('mu.wrong', str(wc['net']), MUD + 'gradient.json', 'KBNK.wrong_corner.bins["0"].net', 'read', int(wc['net']))
    fact('mu.right_n', str(rc['n']), MUD + 'gradient.json', 'KBNK.right_corner.bins["0"].n', 'read', int(rc['n']))
    fact('mu.wrong_n', str(wc['n']), MUD + 'gradient.json', 'KBNK.wrong_corner.bins["0"].n', 'read', int(wc['n']))
    tx('mu.gap', '105', MU, 'about 105 cp higher than the right one')
    assert int(wc['net']) - int(rc['net']) == 105
    tx('mu.seed', '20261219', MU, 'drawn with seed 20261219')
    tx('mu.pos', '2,000', MU, 'Each ending has 2,000 legal positions')
    tx('mu.edge_all', 'every failed game', MU, 'Every failed game, for either evaluator, ended by the fifty-move rule')
    # --- issue numbers: #405 is in the committed records, #533 to #537 were supplied with the revision request
    tx('rm.405', '#405', QR, 'Issue #405 now carries')
    for k, v in (('rm.533', '#533'), ('rm.534', '#534'), ('rm.535', '#535'), ('rm.536', '#536'), ('rm.537', '#537')):
        fact(k, v, '(no committed record: supplied with the revision request, GitHub not queried)', 'milestone Empyrean: Ascension', 'supplied')
    build_rev2_facts()


CAND = (('A', 'E2'), ('C', 'C'))   # candidate name, key of the same jar in summary.json (simple, kpk, endgame)


def build_rev2_facts():
    s = jsn(RFS)
    for c, sk in CAND:
        t = s['tactics'][c]
        fact(f'rf.tac.{c}.found', str(t['network_found']), RFS, f'tactics.{c}.network_found', 'read', int(t['network_found']))
        fact(f'rf.tac.{c}.missed', str(len(t['still_missed_mate_le3'])), RFS, f'tactics.{c}.still_missed_mate_le3 (length)', 'read', len(t['still_missed_mate_le3']))
        fact(f'rf.tac.{c}.gap', str(t['net_gap_percent']), RFS, f'tactics.{c}.net_gap_percent', 'read')
        fact(f'rf.tac.{c}.p', str(t['sign_test_p']), RFS, f'tactics.{c}.sign_test_p', 'read')
        for kk, label in (('registered', 'registered'), ('fresh', 'fresh')):
            blk = s['simple'][f'{sk}-{kk}']
            for e in ENDINGS:
                fact(f'rf.sm.{c}.{kk}.{e}', str(blk['nnue'][e]['mate']), RFS, f'simple.{sk}-{kk}.nnue.{e}.mate', 'read', int(blk['nnue'][e]['mate']))
                fact(f'rf.sm.cls.{kk}.{e}', str(blk['classical'][e]['mate']), RFS, f'simple.{sk}-{kk}.classical.{e}.mate', 'read', int(blk['classical'][e]['mate']))
            fact(f'rf.sm.{c}.{kk}.same', f'{blk["network_games_identical_to_classical"]} of {blk["network_games"]}', RFS,
                 f'simple.{sk}-{kk}.network_games_identical_to_classical', 'read')
        k = s['kpk'][sk]
        fact(f'rf.kpk.{c}', f'{k["pass"]} of {k["cases"]}', RFS, f'kpk.{sk}.pass', 'read', int(k['pass']))
        e = s['endgame'][sk]
        fact(f'rf.eg.{c}.win', str(e['win']['completed win']), RFS, f'endgame.{sk}.win["completed win"]', 'read', int(e['win']['completed win']))
        fact(f'rf.eg.{c}.draw', str(e['draw']['completed draw']), RFS, f'endgame.{sk}.draw["completed draw"]', 'read', int(e['draw']['completed draw']))
        fact(f'rf.eg.{c}.first', str(e['first_move']['correct']), RFS, f'endgame.{sk}.first_move.correct', 'read', int(e['first_move']['correct']))
    assert s['tactics']['A']['classical_found'] == 730 and s['tactics']['C']['classical_found'] == 730
    assert s['tactics']['A']['network_found'] == s['tactics']['C']['network_found'] - 63
    fact('rf.tac.cls', '730', RFS, 'tactics.C.classical_found', 'read', 730)
    fact('rf.tac.known', comma(s['tactics']['C']['known_mates']), RFS, 'tactics.C.known_mates', 'read', int(s['tactics']['C']['known_mates']))
    fact('rf.tac.C.names', 'mates-438, mates-60, src-3', RFS, 'tactics.C.still_missed_mate_le3', 'read')
    assert [x.split('-row')[0].split('-ChestUCI')[0] for x in s['tactics']['C']['still_missed_mate_le3']] == ['mates-438', 'mates-60', 'src-3']
    p = s['step4']
    fact('rf.s4.ratio', str(p['time_to_depth_gate']['median_time_ratio']), RFS, 'step4.time_to_depth_gate.median_time_ratio', 'read')
    fact('rf.s4.nodes', comma(p['time_to_depth_gate']['nodes']['candidate-6c6ade41']), RFS, 'step4.time_to_depth_gate.nodes', 'read')
    fact('rf.s4.nps', rnd(p['nnue_against_classical']['nps_ratio'], 3), RFS, 'step4.nnue_against_classical.nps_ratio (rounded to 3 places)', 'computed',
         p['nnue_against_classical']['nps_ratio'])
    fact('rf.s4.start', str(p['startup_ms_median']['difference']), RFS, 'step4.startup_ms_median.difference', 'read')
    fact('rf.s4.peak', str(p['peak_mib_median']['difference']), RFS, 'step4.peak_mib_median.difference', 'read', p['peak_mib_median']['difference'])
    fact('rf.s4.peak_dev', str(p['peak_mib_median_develop_network_path_4320584e']['difference']), RFS,
         'step4.peak_mib_median_develop_network_path_4320584e.difference', 'read', p['peak_mib_median_develop_network_path_4320584e']['difference'])
    tx('rf.s4.lim_ratio', '1.05', RF, 'median time ratio (fail above 1.05)')
    tx('rf.s4.lim_nps', '0.80', RF, 'against Classical\'s, same jar (at least 0.80)')
    tx('rf.s4.lim_start', '300', RF, 'at most 300 ms more')
    tx('rf.s4.lim_peak', '32', RF, 'at most 32 MB more')
    tx('rf.dev_jar', '4320584e', RF, 'The earlier production jar `4320584e`')
    tx('rf.cand_a', '40da8fd2', RF, 'Candidate A, `40da8fd2`')
    tx('rf.cand_c', 'ee0b7d7b', RF, 'Candidate C, `ee0b7d7b`')
    tx('rf.vec_mb', '43.9', RF, 'attributes an estimated 43.9 MB')
    tx('rf.bench_a', '3,770,100', RF, 'bench 3,770,100 nodes')
    tx('rf.bench_c', '4,511,289', RF, 'Bench 4,511,289 nodes')
    tx('rf.bench_cls', '4,393,349', RF, 'bench 4,393,349 nodes on every build')
    tx('rf.more', '20 percent', RF, 'searches about 20 percent more nodes')
    tx('rf.rfp', 'reverse futility pruning', RF, 'Reverse futility pruning is necessary for each of the three misses')
    ra = jsn(RAS)['registered']
    wr = ra['network_without_razoring']
    fact('ra.found', str(wr['network_found']), RAS, 'registered.network_without_razoring.network_found', 'read', int(wr['network_found']))
    fact('ra.missed', str(len(wr['still_missed_mate_le3'])), RAS, 'registered.network_without_razoring.still_missed_mate_le3 (length)', 'read', len(wr['still_missed_mate_le3']))
    fact('ra.dev_found', str(ra['network']['network_found']), RAS, 'registered.network.network_found', 'read', int(ra['network']['network_found']))
    fact('ra.dev_missed', str(len(ra['network']['still_missed_mate_le3'])), RAS, 'registered.network.still_missed_mate_le3 (length)', 'read', len(ra['network']['still_missed_mate_le3']))
    build_g_facts()


def sg(x, nd=0):
    s = rnd(x, nd)
    return s if s.startswith('-') else '+' + s


EXT = (('x1', 'chess22k-1.14', 'chess22k 1.14'), ('x2', 'carballo-1.8', 'Carballo 1.8'))


def build_g_facts():
    """Facts of kind (g): the internal match, the two external matches, step 4 of V8, and the status statements."""
    assert (F_raw('m_g.elo'), F_raw('m_g.elo_lo'), F_raw('m_g.elo_hi')) == ('308', '251', '383')
    assert (F_raw('m_g.wins'), F_raw('m_g.draws'), F_raw('m_g.losses'), F_raw('m_g.games')) == ('164', '14', '22', '200')
    tx('g.tc', '20+0.2', IM, '20+0.2, concurrency 6')
    tx('g.commit', 'e5db07c7', IM, 'V8, commit `e5db07c7`')
    tx('g.jar', 'aa49aa65...', IM, 'Jar SHA-256 `aa49aa65...`')
    tx('g.h16', '16', IM, 'sends `setoption name Hash value 16`')
    tx('g.h64', '64', IM, 'The match played at Hash 64 on both sides')
    tx('g.fz_new', '9', IM, '| Frozen, Hash 16, WSL OpenJDK 21.0.13 | 9 / 3 of 100 | 13 / 2 of 100 |')
    tx('g.fz_old', '13', IM, '| Frozen, Hash 16, WSL OpenJDK 21.0.13 | 9 / 3 of 100 | 13 / 2 of 100 |')
    tx('g.diag', '100', IM, '| Diagnostic, Hash 64, WSL OpenJDK 21.0.13 | 100 / 3 of 100 | 100 / 2 of 100 |')
    tx('g.corr', '100', IM, '| 100 / 3 of 100 | 100 / 2 of 100 | **pass** |')
    tx('g.n_search', '100', IM, 'counts how often the printed score equals the one in the PGN')
    tx('ex.tc', '10+0.1', EM, 'Both matches were 10+0.1 on one thread')
    tx('ex.base_date', '2026-12-15', EM, 'baselines of 2026-12-15')
    tx('ex.engine1', 'chess22k 1.14', EM, '| | chess22k 1.14 | Carballo 1.8 |')
    tx('ex.engine2', 'Carballo 1.8', EM, '| | chess22k 1.14 | Carballo 1.8 |')
    ex = jsn(EMJ)
    for tag, key, nm in EXT:
        o = ex[key]
        d = o['paired_difference_points_per_game']
        assert o['candidate']['valid'] and o['baseline']['valid'] and not o['fault_rule_void'] and o['faults'] == 0
        for side, blk, word in (('c', o['candidate'], 'candidate'), ('b', o['baseline'], 'baseline')):
            p = f'ex.{tag}.{side}.'
            loc = f'{key}.{word}'
            for k in ('wins', 'draws', 'losses'):
                fact(p + k, str(blk[k]), EMJ, f'{loc}.{k}', 'read', int(blk[k]))
            fact(p + 'score', rnd(blk['score'], 3), EMJ, f'{loc}.score', 'read', blk['score'])
            fact(p + 'score_lo', rnd(blk['score_95'][0], 3), EMJ, f'{loc}.score_95[0]', 'read', blk['score_95'][0])
            fact(p + 'score_hi', rnd(blk['score_95'][1], 3), EMJ, f'{loc}.score_95[1]', 'read', blk['score_95'][1])
            fact(p + 'elo', sg(blk['elo']), EMJ, f'{loc}.elo', 'read', blk['elo'])
            fact(p + 'elo_lo', sg(blk['elo_95'][0]), EMJ, f'{loc}.elo_95[0]', 'read', blk['elo_95'][0])
            fact(p + 'elo_hi', sg(blk['elo_95'][1]), EMJ, f'{loc}.elo_95[1]', 'read', blk['elo_95'][1])
        c = o['candidate']
        fact(f'ex.{tag}.white', rnd(c['score_by_colour']['white'], 2), EMJ, f'{key}.candidate.score_by_colour.white', 'read')
        fact(f'ex.{tag}.black', rnd(c['score_by_colour']['black'], 2), EMJ, f'{key}.candidate.score_by_colour.black', 'read')
        fact(f'ex.{tag}.games', str(o['games']), EMJ, f'{key}.games', 'read', int(o['games']))
        fact(f'ex.{tag}.pairs', str(d['n']), EMJ, f'{key}.paired_difference_points_per_game.n', 'read', int(d['n']))
        fact(f'ex.{tag}.matched', str(o['openings']['matched']), EMJ, f'{key}.openings.matched', 'read', int(o['openings']['matched']))
        fact(f'ex.{tag}.d', sg(d['mean'], 3), EMJ, f'{key}.paired_difference_points_per_game.mean', 'read', d['mean'])
        fact(f'ex.{tag}.d_lo', sg(d['low'], 3), EMJ, f'{key}.paired_difference_points_per_game.low', 'read', d['low'])
        fact(f'ex.{tag}.d_hi', sg(d['high'], 3), EMJ, f'{key}.paired_difference_points_per_game.high', 'read', d['high'])
    b = ex['both']['paired_difference_points_per_game']
    assert ex['both']['rule_above_zero'] is True and b['low'] > 0
    fact('ex.both.n', str(b['n']), EMJ, 'both.paired_difference_points_per_game.n', 'read', int(b['n']))
    fact('ex.both.d', sg(b['mean'], 4), EMJ, 'both.paired_difference_points_per_game.mean', 'read', b['mean'])
    fact('ex.both.d_lo', sg(b['low'], 3), EMJ, 'both.paired_difference_points_per_game.low', 'read', b['low'])
    fact('ex.both.d_hi', sg(b['high'], 3), EMJ, 'both.paired_difference_points_per_game.high', 'read', b['high'])
    # step 4 of V8, same session as C
    for tag, name in (('c', 'startup-memory-c.json'), ('v8', 'startup-memory-v8.json')):
        s = jsn(V8D + name)['summary']
        cl, nn = s['peak_mib_median_classical'], s['peak_mib_median_nnue']
        fact(f'mem.{tag}.cls', str(cl), V8D + name, 'summary.peak_mib_median_classical', 'read', cl)
        fact(f'mem.{tag}.nnue', str(nn), V8D + name, 'summary.peak_mib_median_nnue', 'read', nn)
        fact(f'mem.{tag}', str(nn - cl), V8D + name, 'summary.peak_mib_median_nnue minus summary.peak_mib_median_classical', 'computed', nn - cl)
    assert (F_raw('mem.c'), F_raw('mem.v8')) == ('104.4', '53.3')
    tx('mem.lim', '30.52', V8R, 'The limit is 32 MB (30.52 MiB)')
    tx('mem.c_commit', '0a1abb9d', V8R, '- C `0a1abb9d`: SHA-256')
    tx('mem.v8_commit', 'e5db07c7', V8R, '- V8 `e5db07c7`: SHA-256')
    tx('v8.gate', '0.9955', V8R, '0.9955 (same nodes)')
    tx('v8.nps', '0.863', V8R, '| 0.863 (369,808 against 428,410)')
    tx('v8.start', '91', V8R, '+91 ms (402 against 311)')
    tx('v8.vs_c', '0.984', V8R, 'the median of the seven paired ratios is 0.984')
    # status statements
    tx('adopt.opt', 'option B', AR, 'Introduce Empyrean I as an optional evaluator (option B)')
    tx('pr.prod', '#541', AR, 'Merge PR #541')
    tx('pr.prod_sha', 'ea4ea189', AR, 'merged into develop as `ea4ea189`')
    sup = '(no committed record: supplied with the update of 2026-12-20, GitHub state read once)'
    fact('rel.tag', 'v0.9.0', sup, 'GitHub release published 2026-12-20', 'supplied')
    fact('rel.commit', 'd6e7c94d', sup, 'master commit that carries the tag v0.9.0', 'supplied')
    fact('rel.jar', 'engine-uci-0.9.0.jar', sup, 'release asset that bundles Empyrean I at nnue/empyrean-1.nnue', 'supplied')
    fact('rel.jar_sha', 'edd825ba', sup, 'first 8 hex digits of the SHA-256 of engine-uci-0.9.0.jar', 'supplied')
    fact('pr.harness', '#543', sup, 'pull request: evaluator check in the match harness, merged as af49ef2b', 'supplied')
    fact('pr.harness_sha', 'af49ef2b', sup, 'merge commit of the match harness evaluator check', 'supplied')
    fact('pr.dist', '#544', sup, 'pull request: distribution of the network, merged as a2955e28', 'supplied')
    fact('pr.dist_sha', 'a2955e28', sup, 'merge commit of the distribution pull request', 'supplied')
    fact('rm.545', '#545', sup, 'throughput phase, closed', 'supplied')
    fact('rm.546', '#546', sup, 'successor data research, completed without a candidate', 'supplied')
    tx('rm.562', '#562', CQ)
    tx('rm.563', '#563', SB)
    sbm = jsn(SBM)
    fact('sb.wld', '-'.join(str(n) for n in sbm['recomputed']['wld_new']), SBM, 'recomputed.wld_new', 'read')
    fact('sb.games', str(sbm['recomputed']['games_finished']), SBM, 'recomputed.games_finished', 'read')
    fact('sb.llr', str(sbm['adjudication']['llr_recorded']), SBM, 'adjudication.llr_recorded', 'read')
    fact('sb.llr_c', str(sbm['adjudication']['llr_corrected']), SBM, 'adjudication.llr_corrected', 'read')
    tx('rm.575', '#575', H5)
    h5r, h5a = jsn(H5R), jsn(H5A)
    fact('h5.wld', '-'.join(str(n) for n in h5r['wld_new']), H5R, 'wld_new', 'read')
    fact('h5.games', str(h5r['games_finished']), H5R, 'games_finished', 'read')
    fact('h5.llr', str(h5a['llr_recorded']), H5A, 'llr_recorded', 'read')
    fact('h5.llr_c', str(h5a['llr_corrected']), H5A, 'llr_corrected', 'read')
    fmv = jsn(FMV)
    for k, arm in (('fm.c', 'classical'), ('fm.h', 'h512_s8_a'), ('fm.e', 'empyrean-1')):
        fact(k, str(fmv['won'][arm]), FMV, 'won.' + arm, 'read')
    tx('fl.time', '4.73', FL2, '-4.73%')
    tx('dv.base', '976', DSV, '| Empyrean I | 200,000 | 900 | 976 |')
    tx('dv.s0a', '975', DSV, '| `s0a` | 200,000 | 910 | 975 |')
    tx('dv.h512', '976', DSV, '| `s512_base` | 200,000 | 900 | 976 |')
    tx('dv.width', '1.111', DSV, '| 512 | 1.111 |')
    tx('ap.m60', 'mates-60', AP, 'The failure is `mates-60`')
    tx('ap.src3', 'src-3', AP, '`src-3` and `src-35` budget misses')


def F_raw(key):
    return FACTS[key][0]


# ---------------------------------------------------------------- svg helpers

def n(x):
    s = f'{float(x):.1f}'
    return s[:-2] if s.endswith('.0') else s


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def T(x, y, s, size=13, fill=TEXT, anchor='start', weight=None, mono=False):
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    w = f' font-weight="{weight}"' if weight else ''
    ff = f" font-family='{MONO}'" if mono else ''
    return f'<text x="{n(x)}" y="{n(y)}" font-size="{size}" fill="{fill}"{a}{w}{ff}>{esc(s)}</text>'


def L(x1, y1, x2, y2, stroke=GRID, w=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{stroke}" stroke-width="{w}"{d}/>'


def R(x, y, w, h, fill, rx=0, stroke=None, sw=1, dash=None, extra=''):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    d = f' stroke-dasharray="{dash}"' if dash else ''
    r = f' rx="{rx}"' if rx else ''
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" fill="{fill}"{r}{s}{d}{extra}/>'


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(a[i] * (1 - t) + b[i] * t):02x}' for i in range(3))


def ink(col):
    """Label colour for text set inside a fill: near-black on light fills, white on dark ones."""
    c = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    return '#111111' if lum > 0.2 else '#ffffff'


def hbar(x0, x1, y, h, fill, title=None):
    """Bar from a square baseline at x0 to a 4 px rounded end at x1."""
    w = x1 - x0
    r = min(4, w / 2, h / 2)
    d = (f'M{n(x0)},{n(y)} H{n(x1 - r)} a{n(r)},{n(r)} 0 0 1 {n(r)},{n(r)} V{n(y + h - r)} '
         f'a{n(r)},{n(r)} 0 0 1 {n(-r)},{n(r)} H{n(x0)} Z')
    t = f'<title>{esc(title)}</title>' if title else ''
    return f'<path d="{d}" fill="{fill}">{t}</path>'


def dot(x, y, fill, r=5):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{r}" fill="{fill}" stroke="{SURF}" stroke-width="2"/>'


def whisker(x1, x2, y, color, cap=6):
    return (L(x1, y, x2, y, color, 2) + L(x1, y - cap, x1, y + cap, color, 2) + L(x2, y - cap, x2, y + cap, color, 2))


def status_icon(x, y, ok, r=8):
    c = PASS if ok else FAIL
    if ok:
        g = f'<path d="M{n(x - 4)},{n(y)} l3,3.5 l5,-7" fill="none" stroke="{SURF}" stroke-width="2"/>'
    else:
        g = (f'<path d="M{n(x - 3.5)},{n(y - 3.5)} l7,7 M{n(x + 3.5)},{n(y - 3.5)} l-7,7" fill="none" '
             f'stroke="{SURF}" stroke-width="2"/>')
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{r}" fill="{c}"/>{g}'


def lin(d0, d1, r0, r1):
    return lambda v: r0 + (float(v) - d0) * (r1 - r0) / (d1 - d0)


def xaxis(sx, d0, d1, step, y, fmt, ytop=None, label_size=12):
    out = []
    v = d0
    while v <= d1 + 1e-9:
        x = sx(v)
        if ytop is not None:
            out.append(L(x, ytop, x, y, GRID, 1))
        out.append(L(x, y, x, y + 4, AXIS, 1))
        out.append(T(x, y + 18, fmt(v), label_size, SEC, 'middle'))
        v += step
    out.append(L(sx(d0), y, sx(d1), y, AXIS, 1))
    return ''.join(out)


SHORT = {
    'a': 'Leorik feasibility, self-play against Classical',
    'b': 'Empyrean I training and offline gates',
    'c': 'Empyrean I self-play against Classical',
    'd': 'Production qualification on develop',
    'x': 'Context',
    'e': 'Reliability investigations, record-only',
    'f': 'Fixes on unmerged branches, gates re-run',
    'g1': 'V8 self-play against Classical, same jar',
    'g2': 'V8 against external engines, paired with v0.8.1',
    'ac': 'Two separate experiments, not ranked',
}
HATCH = (f'<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<rect width="6" height="6" fill="{EARLY}"/><line x1="0" y1="0" x2="0" y2="6" stroke="{SURF}" stroke-width="2"/>'
         f'</pattern></defs>')
W = 960


def chip(x, y, kind, label=None, short=None):
    label = label or ('KIND (a) and (c)' if kind == 'ac' else f'KIND ({kind})')
    short = SHORT[kind] if short is None else short
    w = 12 * 0.602 * len(label) + 16
    return (R(x, y, w, 22, PANEL, 3, AXIS) + T(x + 8, y + 15, label, 12, TEXT, 'start', 'bold', True) +
            T(x + w + 10, y + 15, short, 12, SEC))


def frame(name, kind, title, sub, body, bh, caption, desc, header=True, cap=True, hatch=False, width=W):
    top = 112 if header else 12
    parts = []
    if header:
        parts.append(chip(32, 20, kind))
        parts.append(T(32, 72, title, 21, TEXT, 'start', 'bold'))
        parts.append(T(32, 94, sub, 13, SEC))
    parts.append(f'<g transform="translate(0,{top})">{body}</g>')
    y = top + bh + 8
    if cap:
        lines = textwrap.wrap(caption, 136)
        parts.append(L(32, y, width - 32, y, GRID, 1))
        for i, ln in enumerate(lines):
            parts.append(T(32, y + 20 + i * 17, ln, 12, SEC))
        y += 20 + 17 * len(lines) + 4
    H = int(y + 14)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {H}" width="{width}" height="{H}" '
           f"role=\"img\" font-family='{FONT}'>\n<title>{esc(title)}</title>\n<desc>{esc(desc)}</desc>\n"
           f'{HATCH if hatch else ""}{R(0, 0, width, H, SURF, 6)}\n' + '\n'.join(parts) + '\n</svg>\n')
    return svg


# ---------------------------------------------------------------- figures
# Each figure function returns a dict with title, sub, kind, body, bh, caption, desc.

P_SRC = {
    'c': FOND.replace(INV, '') + 'match/result.json',
    'a': PSDD.replace(INV, '') + 'match/result.json',
}


def elo_panel(tag, y0, color, name, lab=None):
    p = f'm_{tag}.'
    sx = lin(0, 600, 56, 760)
    elo, lo, hi = float(V[p + 'elo']), float(V[p + 'elo_lo']), float(V[p + 'elo_hi'])
    out = [T(32, y0 + 16, f'({lab or tag}) {name}', 14, TEXT, 'start', 'bold')]
    ya = y0 + 96
    for v in range(0, 601, 100):
        out.append(L(sx(v), y0 + 34, sx(v), ya, GRID if v else AXIS, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, str(v), 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(600), ya, AXIS, 1))
    out.append(T(sx(600) + 14, ya + 19, 'Elo', 12, SEC))
    ym = y0 + 64
    out.append(whisker(sx(lo), sx(hi), ym, color))
    out.append(dot(sx(elo), ym, color, 6))
    out.append(T(sx(hi) + 16, ym + 2, '+' + F(p + 'elo'), 20, TEXT, 'start', 'bold'))
    out.append(T(sx(hi) + 16, ym + 20, f'95% interval {F(p + "elo_lo")} to {F(p + "elo_hi")}', 12, SEC))
    out.append(T(32, y0 + 134,
                 f'{F(p + "games")} games ({F(p + "pairs")} colour-reversed pairs): {F(p + "wins")} wins, {F(p + "draws")} draws, '
                 f'{F(p + "losses")} losses. Score {F(p + "score")} percent ({F(p + "score_lo")} to {F(p + "score_hi")}).',
                 12, SEC))
    return ''.join(out)


def fig_f1(which):
    """which: 'ac' (both, separate panels), 'a' or 'c'."""
    panels = []
    y = 0
    if 'a' in which:
        panels.append(elo_panel('a', y, LEO, 'Leorik 3.0 network against Classical'))
        y += 156
    if 'c' in which:
        panels.append(elo_panel('c', y, EMP, 'Empyrean I against Classical'))
        y += 156
    note = ''
    if which == 'ac':
        note = T(32, y + 6, 'Two separate experiments with different openings and output scales. They do not rank the two networks.',
                 13, TEXT)
        y += 22
    kind = which if which in ('a', 'c') else 'ac'
    src = ' and '.join(P_SRC[t] for t in which)
    cap = (f'Elo against Classical in self-play, both sides the published {F("q.jar")} jar, {F("q.tc")}, one thread, '
           f'no adjudication, native Windows. Interval: mean pair score plus or minus {F("psd.se")} standard errors, converted to Elo. '
           f'Sources: {src}. Self-play against Vex\'s own evaluator only. No external engine was measured, so these numbers '
           f'say nothing about strength against other engines.')
    titles = {'ac': 'Elo against Classical: two separate matches', 'a': 'Leorik 3.0 network against Classical',
              'c': 'Empyrean I against Classical'}
    return dict(title=titles[which], sub='Elo gain over the Classical evaluator, with 95 percent intervals. Zero means equal strength.',
                kind=kind, body=''.join(panels) + note, bh=y, caption=cap,
                desc='Dot and whisker chart of the Elo gain against Classical with 95 percent intervals. '
                     + ' '.join(f'Match {t}: {V["m_" + t + ".elo"]:.0f} Elo.' for t in which),
                extra_kinds='ac' if which == 'ac' else None)


def pair_panel(tag, y0, color, name):
    p = f'm_{tag}.'
    x0, x1 = 32, 928
    total = int(V[p + 'pairs'])
    scale = (x1 - x0) / total
    segs = [('pp2', 'won both games', color), ('pp15', 'won one, drew one', mix(color, SURF, 0.5)),
            ('pp1', 'split or two draws', '#5a5a5a'), ('pp05', 'lost one, drew one', mix(CLS, SURF, 0.5)),
            ('pp0', 'lost both games', CLS)]
    out = [T(32, y0 + 16, f'({tag}) {name}', 14, TEXT, 'start', 'bold')]
    x = x0
    yb = y0 + 32
    for key, lab, col in segs:
        cnt = int(V[p + key])
        if cnt == 0:
            continue
        w = cnt * scale
        out.append(R(x, yb, max(w - 2, 1), 30, col, 3).replace('/>', f'><title>{lab}: {cnt} pairs</title></rect>'))
        if w >= 40:
            out.append(T(x + (w - 2) / 2, yb + 20, str(cnt), 14, ink(col), 'middle', 'bold'))
        x += w
    lx = 32
    ly = yb + 56
    for key, lab, col in segs:
        out.append(R(lx, ly - 10, 12, 12, col, 2))
        out.append(T(lx + 18, ly, f'{lab} ({F(p + key)})', 12, TEXT))
        lx += 180
    return ''.join(out)


def fig_f2(which):
    panels = []
    y = 0
    if 'a' in which:
        panels.append(pair_panel('a', y, LEO, 'Leorik 3.0 network, 200 colour-reversed pairs'))
        y += 118
    if 'c' in which:
        panels.append(pair_panel('c', y, EMP, 'Empyrean I, 200 colour-reversed pairs'))
        y += 118
    src = ' and '.join(P_SRC[t] for t in which)
    cap = (f'Each opening was played twice with colours reversed. A pair scores 2 when the network side wins both games and 0 when it '
           f'loses both. Counts of pairs, so no interval is drawn. Same matches, jar and conditions as the Elo figure. Sources: {src}. '
           f'Self-play against Classical only.')
    kind = which if which in ('a', 'c') else 'ac'
    return dict(title='Points per colour-reversed pair' if which != 'ac' else 'Points per colour-reversed pair, two separate matches',
                sub='How the 400 games split into the 200 pairs, from the network side.',
                kind=kind, body=''.join(panels), bh=y, caption=cap,
                desc='Segmented bars of pair outcomes for the network side in each match.')


def fig_f0():
    sx = lin(0, 8000, 300, 740)
    rows = [('Refit every Classical term', f'after a {F("psd.d8")} search', 'psd.refit', CLS, None, F('psd.refit')),
            ('Add the tested kinds of knowledge', f'after a {F("psd.d8")} search', 'psd.knowledge', CLS, None, 'at most ' + F('psd.knowledge')),
            ('Use a good network (Leorik 3.0)', f'after {F("psd.nodes_10k")} nodes', 'psd.leorik_gain_n', LEO,
             (F('psd.leorik_gain_n_lo'), F('psd.leorik_gain_n_hi')), F('psd.leorik_gain_n'))]
    out = []
    ya = 3 * 62 + 10
    for v in range(0, 8001, 2000):
        out.append(L(sx(v), 4, sx(v), ya, GRID, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, comma(v), 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(8000), ya, AXIS, 1))
    for i, (l1, l2, key, col, ci, lab) in enumerate(rows):
        y = 12 + i * 62
        out.append(T(32, y + 16, l1, 14, TEXT))
        out.append(T(32, y + 34, l2, 12, SEC))
        val = float(V[key].replace(',', '')) if isinstance(V[key], str) else V[key]
        out.append(hbar(sx(0), sx(val), y + 8, 24, col, f'{l1}: {lab}'))
        tip = sx(val)
        if ci:
            lo, hi = float(ci[0].replace(',', '')), float(ci[1].replace(',', ''))
            out.append(whisker(sx(lo), sx(hi), y + 20, TEXT, 5))
            tip = sx(hi)
            lab = f'{lab} ({ci[0]} to {ci[1]})'
        out.append(T(tip + 12, y + 25, lab, 14, TEXT, 'start', 'bold'))
    out.append(T(sx(8000), ya + 40, 'Reduction in error, millionths of mean squared error of the expected score', 12, SEC, 'end'))
    cap = (f'Error against Stockfish 19 labels on {F("fon.labelled")} positions, {F("psd.leorik_gain_n")} millionths removed after '
           f'{F("psd.nodes_10k")} nodes by the Leorik 3.0 network, against {F("psd.refit")} for refitting every Classical term '
           f'and at most {F("psd.knowledge")} for the tested kinds of missing knowledge, both after a {F("psd.d8")} search '
           f'({F("psd.depth8_nodes")} nodes on average), so the sizes compare and not exactly. Only the network has an interval, '
           f'transcribed from the report text (it resamples {F("psd.blocks")} blocks of consecutive rows). Source: '
           f'{PSD.replace(INV, "")}. A borrowed network, not Empyrean I. Offline error only.')
    return dict(title='Why a network: what each change removes from the error', sub='Refitting and added knowledge against swapping in a good network.',
                kind='a', body=''.join(out), bh=ya + 50, caption=cap,
                desc='Three bars: refitting Classical terms 675, added knowledge at most 501, a good network 7,501 millionths.')


def fig_f3a():
    out = []
    sx = lin(0, 50000, 300, 740)
    y = 0
    for pk, name, rows_key in (('s', 'Static score, no search', 's'), ('n', f'After a search of {F("psd.nodes_10k")} nodes', 'n')):
        out.append(T(32, y + 14, name, 14, TEXT, 'start', 'bold'))
        rows = [('Empyrean I', 'trained here', V[f'og.{pk}.net'], EMP, F(f'og.{pk}.net')),
                ('Classical', 'hand-written evaluator', V[f'og.{pk}.cls'], CLS, F(f'og.{pk}.cls')),
                ('Best earlier own network', f'one of {F("psd.n17")}, transcribed',
                 int(F('psd.best_s' if pk == 's' else 'psd.best_n').replace(',', '')), 'url(#hatch)',
                 F('psd.best_s' if pk == 's' else 'psd.best_n'))]
        ya = y + 30 + 3 * 38 + 4
        for v in range(0, 50001, 10000):
            out.append(L(sx(v), y + 26, sx(v), ya, GRID, 1))
            out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
            out.append(T(sx(v), ya + 19, comma(v), 12, SEC, 'middle'))
        out.append(L(sx(0), ya, sx(50000), ya, AXIS, 1))
        for i, (l1, l2, val, col, lab) in enumerate(rows):
            yy = y + 34 + i * 38
            out.append(T(32, yy + 12, l1, 14, TEXT))
            out.append(T(32, yy + 28, l2, 12, SEC))
            out.append(hbar(sx(0), sx(val), yy, 24, col, f'{l1}: {lab}'))
            out.append(T(sx(val) + 12, yy + 18, lab, 14, TEXT, 'start', 'bold'))
        y = ya + 52
    cap = (f'Error against Stockfish 19 labels on {F("og.s.rows")} positions from Vex self-play, millionths of mean squared error of the '
           f'expected score, scale fitted per evaluator, lower is better. All evaluators ran in the {F("q.jar")} jar. Gate: error below '
           f'Classical with the interval of the difference below zero (next figure). Sources: '
           f'{FOND.replace(INV, "")}candidate/offline-gate.txt for Empyrean I and Classical; the earlier network row is transcribed from '
           f'{PSD.replace(INV, "")}. No interval is recorded for an absolute level, so none is drawn. Offline error is not playing strength.')
    return dict(title='Offline evaluation error', sub='Mean squared error of the expected score against Stockfish 19 labels. Lower is better.',
                kind='b', body=''.join(out), bh=y, caption=cap, hatch=True,
                desc='Horizontal bars of offline error for Empyrean I, Classical and the best earlier own network, static and after 10,000 nodes.')


def fig_f3b():
    out = []
    sx = lin(-16000, 2000, 300, 800)
    ya = 2 * 74 + 20
    for v in range(-16000, 1, 4000):
        out.append(L(sx(v), 6, sx(v), ya, GRID, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, comma(v), 12, SEC, 'middle'))
    out.append(L(sx(0), 6, sx(0), ya, AXIS, 1.5))
    out.append(L(sx(-16000), ya, sx(2000), ya, AXIS, 1))
    for i, (pk, l1, l2) in enumerate((('s', 'Static score', 'no search'), ('n', 'After a search', f'{F("psd.nodes_10k")} nodes'))):
        y = 14 + i * 74
        lo, hi, d = V[f'og.{pk}.lo'], V[f'og.{pk}.hi'], V[f'og.{pk}.diff']
        out.append(T(32, y + 22, l1, 14, TEXT))
        out.append(T(32, y + 40, l2, 12, SEC))
        out.append(whisker(sx(lo), sx(hi), y + 30, EMP))
        out.append(dot(sx(d), y + 30, EMP, 6))
        out.append(T(sx(d), y + 6, F(f'og.{pk}.diff'), 16, TEXT, 'middle', 'bold'))
        out.append(T(sx(d), y + 62, f'95% interval {F(f"og.{pk}.lo")} to {F(f"og.{pk}.hi")}', 12, SEC, 'middle'))
    out.append(T(sx(0) - 8, ya + 40, 'lower error than Classical', 12, SEC, 'end'))
    out.append(T(sx(0) + 8, ya + 40, 'higher error', 12, SEC, 'start'))
    cap = (f'Empyrean I minus Classical offline error, millionths. Intervals resample the {F("fon.games_behind")} games behind the '
           f'{F("og.s.rows")} positions. Both gates passed (interval wholly below zero). Source: '
           f'{FOND.replace(INV, "")}candidate/offline-gate.txt. Same yardstick and jar as the previous figure. Offline error has approved '
           f'a change that gained nothing in games before, so it can reject and cannot promise Elo.')
    return dict(title='Offline gates: Empyrean I against Classical', sub='Difference in error with 95 percent intervals. Below zero means lower error.',
                kind='b', body=''.join(out), bh=ya + 50, caption=cap,
                desc='Forest plot of the two offline error differences against Classical, both wholly below zero.')


def fig_f4():
    hold, train = V['hold.series'], V['train.series']
    x0, x1, y0, y1 = 84, 840, 36, 336
    sx = lin(1, 40, x0, x1)
    sy = lin(0.0095, 0.0070, y0, y1)
    out = []
    for i in range(6):
        v = 0.0070 + i * 0.0005
        out.append(L(x0, sy(v), x1, sy(v), GRID if i else AXIS, 1))
        out.append(T(x0 - 10, sy(v) + 4, f'{v:.4f}', 12, SEC, 'end'))
    for v in (1, 5, 10, 15, 20, 25, 30, 35, 40):
        out.append(L(sx(v), y1, sx(v), y1 + 4, AXIS, 1))
        out.append(T(sx(v), y1 + 19, str(v), 12, SEC, 'middle'))
    out.append(L(x0, y1, x1, y1, AXIS, 1))
    out.append(T((x0 + x1) / 2, y1 + 40, 'Superbatch (training loss) or checkpoint (holdout loss)', 12, SEC, 'middle'))
    for key in ('fon.lr1', 'fon.lr2'):
        xv = sx(int(V[key]) + 0.5)
        out.append(L(xv, y0 - 4, xv, y1, SEC, 1.5, '6 4'))
        out.append(T(xv - 8, y0 + 8, 'learning rate divided by 10', 12, SEC, 'end'))
        out.append(T(xv - 8, y0 + 24, f'after superbatch {F(key)}', 12, SEC, 'end'))
    def path(series, col):
        pts = ' '.join(f'{n(sx(i + 1))},{n(sy(float(v)))}' for i, v in enumerate(series))
        return f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
    out.append(path(train, SEC))
    out.append(path([v for _, v in hold], EMP))
    out.append(dot(sx(1), sy(float(hold[0][1])), EMP))
    out.append(dot(sx(40), sy(float(hold[-1][1])), EMP))
    out.append(dot(sx(1), sy(float(train[0])), SEC))
    out.append(dot(sx(40), sy(float(train[-1])), SEC))
    out.append(T(sx(1) + 14, sy(float(train[0])) + 4, f'Mean training loss per superbatch: {F("train.first")} to {F("train.last")}', 13, TEXT))
    out.append(T(sx(4), sy(0.00815), f'Holdout loss per checkpoint: {F("hold.first")} to {F("hold.last")}', 13, TEXT))
    out.append(R(x0 + 4, y1 - 62, 14, 3, SEC))
    out.append(T(x0 + 24, y1 - 57, 'training loss', 12, SEC))
    out.append(R(x0 + 4, y1 - 42, 14, 3, EMP))
    out.append(T(x0 + 24, y1 - 37, 'holdout loss', 12, SEC))
    cap = (f'Empyrean I, one run, one seed ({F("fon.seed")}): {F("fon.sb")} superbatches of {F("fon.batches")} batches of {F("fon.bsize")} '
           f'positions, AdamW, learning rate {F("fon.lr")}. Holdout loss on {F("fon.holdout_rows")} positions, scored after the match, for this '
           f'figure only. Training loss is the mean per superbatch. Sources: {FOND.replace(INV, "")}run/holdout-by-checkpoint.txt and '
           f'run/accepted.json. No interval: the spread between runs is unknown and the run is not bit-repeatable. Loss is not playing strength.')
    return dict(title='Training and holdout loss',
                sub=f'Empyrean I, {F("fon.sb")} superbatches. A constant prediction scores {F("hold.const")} on the holdout (off this scale).',
                kind='b', body=''.join(out), bh=y1 + 50, caption=cap,
                desc='Line chart of holdout loss and mean training loss across 40 superbatches with two learning rate drops.')


def fig_f6():
    out = []
    sx = lin(0, 700, 300, 700)
    rows = [('Found by both', 'q.both', '#7a7a7a', False), ('Found by Classical only', 'q.cls_only', CLS, False),
            ('Found by Empyrean I only', 'q.net_only', EMP, False), ('Found by neither', 'q.neither', '#4a4a4a', False)]
    ya = len(rows) * 40 + 10
    for v in range(0, 701, 100):
        out.append(L(sx(v), 4, sx(v), ya, GRID, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, str(v), 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(700), ya, AXIS, 1))
    out.append(T(sx(700), ya + 38, f'Positions, of {F("q.known")} with a known mate', 12, SEC, 'end'))
    for i, (lab, key, col, _) in enumerate(rows):
        y = 10 + i * 40
        out.append(T(32, y + 17, lab, 14, TEXT))
        out.append(hbar(sx(0), sx(V[key]), y, 24, col, f'{lab}: {F(key)}'))
        out.append(T(sx(V[key]) + 12, y + 18, F(key), 14, TEXT, 'start', 'bold'))
    out.append(T(32, ya + 62, f'Classical found {F("q.cls_found")} mates and Empyrean I {F("q.net_found")} within {F("q.nodes1m")} nodes.', 13, TEXT))
    # re-search bar
    y = ya + 100
    out.append(T(32, y, f'The {F("q.cls_only")} mates only Classical found, searched again with {F("q.rule_nodes")} nodes', 14, TEXT, 'start', 'bold'))
    tot = int(V['q.cls_only'])
    found = int(V['q.re_found'])
    short = int(V['q.re_short'])
    longer = tot - found - short
    x = 32
    sc = (928 - 32) / tot
    segs = [(found, EMP, f'found ({F("q.re_found")})'), (longer, '#7a7a7a', f'still missed, longer mate ({longer})'),
            (short, FAIL, f'still missed, mate in {F("q.rule_short")} or less ({F("q.re_short")})')]
    lx = 32
    for cnt, col, lab in segs:
        w = cnt * sc
        out.append(R(x, y + 14, max(w - 2, 1), 28, col, 3))
        if w >= 60:
            out.append(T(x + w / 2 - 1, y + 33, str(cnt), 14, ink(col), 'middle', 'bold'))
        out.append(R(lx, y + 56, 12, 12, col, 2))
        out.append(T(lx + 18, y + 67, lab, 12, TEXT))
        lx += 20 + 7.4 * len(lab)
        x += w
    out.append(T(32, y + 90, f'A mate in {F("q.rule_short")} or less that is still missed fails the gate on its own.', 12, SEC))
    # gate rows
    y += 124
    out.append(T(32, y, 'Registered rules, fixed before any result', 14, TEXT, 'start', 'bold'))
    gate = [(False, f'Net gap {F("q.gap")} mates ({F("q.gap_pct")} percent of {F("q.known")}), rule: more than {F("q.rule_pct")}', 'condition met'),
            (False, f'Sign test, {F("q.cls_only")} against {F("q.net_only")}: p = {F("q.p")}, rule: p below {F("q.rule_p")}', 'condition met'),
            (False, 'Missed mates are a regression when both conditions hold', 'regression'),
            (False, f'{F("q.re_short")} mates in 3 or less still missed at {F("q.rule_nodes")} nodes', 'gate fails on its own')]
    for i, (ok, txt_, res_) in enumerate(gate):
        yy = y + 26 + i * 28
        if i >= 2:
            out.append(status_icon(42, yy - 4, ok))
            out.append(T(60, yy, 'FAIL', 12, TEXT, 'start', 'bold', True))
        else:
            out.append(T(60, yy, 'MET', 12, SEC, 'start', 'bold', True))
        out.append(T(112, yy, txt_, 13, TEXT))
    bh = y + 26 + 4 * 28 + 6
    cap = (f'Positions with a known mate (mate in {F("q.mate_min")} to {F("q.mate_max")}) from the first {F("q.mates_n")} of the mates file plus {F("q.m23")} positions of '
           f'mate_2_3_50.epd, with {F("q.wac")} of wac.epd, {F("q.pos_total")} positions in all. Develop at the step 1 jar, '
           f'Empyrean I loaded by EvalFile, one position per fresh search, limited to {F("q.nodes1m")} nodes. Source: '
           f'{QRD.replace(INV, "")}step1-results.zip (tactics-develop.jsonl, research-develop.jsonl), rules in {QP.replace("docs/superpowers/plans/", "")}. '
           f'The counts are counts of positions, so no interval is drawn. Result of the registered rule, not a strength measurement.')
    return dict(title='Missed mates on develop', sub='Known mates found by Classical and by Empyrean I in the same positions.',
                kind='d', body=''.join(out), bh=bh, caption=cap,
                desc='Bars of mates found by both, by Classical only, by Empyrean I only and by neither, plus the re-search result and the registered rule outcome.')


SM_NAME = {'KQK': ('KQK', 'king and queen'), 'KRK': ('KRK', 'king and rook'), 'KBBK': ('KBBK', 'two bishops'),
           'KBNK': ('KBNK', 'bishop and knight')}


def fig_f7():
    out = []
    sx = lin(0, 25, 190, 470)
    ya = 4 * 74 + 14
    out.append(T(610, 4, 'Games ended by the fifty-move rule', 12, SEC, 'middle'))
    out.append(T(560, 22, 'Classical', 12, SEC, 'middle'))
    out.append(T(660, 22, 'Empyrean I', 12, SEC, 'middle'))
    out.append(T(760, 14, 'Registered rule', 12, SEC, 'start'))
    out.append(R(190, 6, 12, 12, CLS, 2))
    out.append(T(208, 17, 'Classical', 12, TEXT))
    out.append(R(290, 6, 12, 12, EMP, 2))
    out.append(T(308, 17, 'Empyrean I', 12, TEXT))
    for v in range(0, 26, 5):
        out.append(L(sx(v), 30, sx(v), ya, GRID, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, str(v), 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(25), ya, AXIS, 1))
    out.append(T(sx(25), ya + 38, f'Positions mated within 50 moves, of {F("q.sm.n")}', 12, SEC, 'end'))
    for i, fam in enumerate(('KQK', 'KRK', 'KBBK', 'KBNK')):
        y = 36 + i * 74
        out.append(T(32, y + 20, SM_NAME[fam][0], 14, TEXT, 'start', 'bold'))
        out.append(T(32, y + 38, SM_NAME[fam][1], 12, SEC))
        for j, (ev, col, nm) in enumerate((('classical', CLS, 'Classical'), ('nnue', EMP, 'Empyrean I'))):
            yy = y + j * 28
            key = f'q.sm.{fam}.{ev}.mate'
            out.append(hbar(sx(0), sx(V[key]), yy + 4, 20, col, f'{fam} {nm}: {F(key)} of 25'))
            out.append(T(sx(V[key]) + 10, yy + 20, F(key), 14, TEXT, 'start', 'bold'))
        out.append(T(560, y + 20, F(f'q.sm.{fam}.classical.f50'), 14, TEXT, 'middle', None, True))
        out.append(T(660, y + 20, F(f'q.sm.{fam}.nnue.f50'), 14, TEXT, 'middle', None, True))
        cm, nmv = int(V[f'q.sm.{fam}.classical.mate']), int(V[f'q.sm.{fam}.nnue.mate'])
        ok = (nmv == 25) if fam in ('KQK', 'KRK') else (cm - nmv <= 1)
        rule = f'mate in all {F("q.sm.n")}' if fam in ('KQK', 'KRK') else f'within {F("q.sm_rule")} of Classical'
        out.append(status_icon(772, y + 17, ok))
        out.append(T(788, y + 21, 'PASS' if ok else 'FAIL', 13, TEXT, 'start', 'bold', True))
        out.append(T(760, y + 42, rule, 12, SEC))
    cap = (f'{F("q.sm.n")} random legal positions per ending, drawn with a fixed seed. The attacker is the evaluator under test at {F("q.sm.nodes")} nodes a move, '
           f'the defender is Classical at {F("q.sm.nodes")} nodes. Games end only by mate, stalemate, insufficient material, threefold repetition, the '
           f'fifty-move rule or no mate within {F("q.sm.moves")} moves (the rules run, which gives the verdict; the first run ended games at a claimable draw and '
           f'is kept in the record). Source: {QRD.replace(INV, "")}step1-results.zip (simple-develop-rules.jsonl). Counts of positions, no interval. '
           f'The network has no term that drives a bare king to the edge. KPK is not involved in these endings.')
    return dict(title='Simple mates against a bare king', sub='Positions mated by Classical and by Empyrean I as attacker, develop, step 1 jar.',
                kind='d', body=''.join(out), bh=ya + 50, caption=cap,
                desc='Grouped horizontal bars of positions mated out of 25 in four bare-king endings, with fifty-move counts and registered rule outcomes.')


def fig_f8():
    out = []
    x0, x1 = 32, 928
    tot = int(V['m_c.draws'] if 'm_c.draws' in V else 34)
    tot = int(V['q.dr.draws'])
    sc = (x1 - x0) / tot
    peak = int(V['q.dr.peak'])
    pk = F('q.peak_thr')
    parts = [(tot - peak, '#5a5a5a', f'no peak of {pk} or more'), (int(V['q.dr.undec']), EMP_L, f'peak of {pk} or more, not decidable by the tablebase'),
             (int(V['q.dr.theory']), '#8fbfee', f'peak of {pk} or more, theoretical draw scored as won'),
             (int(V['q.dr.fail']), FAIL, f'peak of {pk} or more, failed conversion')]
    out.append(T(32, 14, f'{tot} drawn games of the {F("m_c.games")}-game Empyrean I match', 14, TEXT, 'start', 'bold'))
    x = x0
    yb = 60
    for cnt, col, lab in parts:
        w = cnt * sc
        out.append(R(x, yb, max(w - 2, 1), 30, col, 3))
        if w >= 40:
            out.append(T(x + (w - 2) / 2, yb + 20, str(cnt), 14, ink(col), 'middle', 'bold'))
        x += w
    xs = x0 + (tot - peak) * sc
    out.append(L(xs, yb - 8, x1 - 2, yb - 8, TEXT, 1.5))
    out.append(L(xs, yb - 8, xs, yb - 2, TEXT, 1.5))
    out.append(L(x1 - 2, yb - 8, x1 - 2, yb - 2, TEXT, 1.5))
    out.append(T((xs + x1) / 2, yb - 14, f'{F("q.dr.peak")} games with a peak of {pk} or more', 13, TEXT, 'middle'))
    ly = yb + 62
    for i, (cnt, col, lab) in enumerate(parts):
        out.append(R(32, ly - 10 + i * 24, 12, 12, col, 2))
        out.append(T(52, ly + i * 24, f'{cnt}  {lab}', 13, TEXT))
    out.append(T(32, ly + 4 * 24 + 14,
                 f'{F("q.dr.low")} of the {F("q.dr.peak")} peaks are below {F("q.scale_line")}, the line the plan registered for a difference in scale.', 13, TEXT))
    out.append(T(32, ly + 4 * 24 + 32,
                 f'That is not evidence of one: static scores of the two evaluators have a median ratio of {F("sm.ratio")} (slope {F("sm.slope")}) on {F("sm.n_scale")} positions.',
                 13, TEXT))
    out.append(T(32, ly + 4 * 24 + 54, f'The Lichess tablebase was queried {F("q.tb_req")} times (positions of {F("q.tb_pieces")} pieces or fewer).', 12, SEC))
    cap = (f'The {tot} draws of the {F("m_c.games")}-game training match were classified by the first registered rule that applies: failed conversion, theoretical '
           f'draw scored as won, or not decidable by the tablebase. The data do not support calling the {F("q.dr.peak")} games endgame defects as a group. '
           f'Sources: {QRD.replace(INV, "")}draws-classification.json, {FOND.replace(INV, "")}match/result.json. Counts of games, no interval; '
           'the tablebase answers are a sample. This analyses games of kind (c) with tools run for the qualification (kind d).')
    return dict(title='What the drawn games show', sub='Empyrean I match, 34 draws, classified with the Lichess tablebase.',
                kind='d', body=''.join(out), bh=ly + 4 * 24 + 66, caption=cap,
                desc='Segmented bar of the 34 drawn games: 18 without a peak, 14 not decidable, 1 theoretical draw scored as won, 1 failed conversion.')


def sgn(s):
    return s if s.startswith('-') else '+' + s


MOP_TITLES = {'KQK': 'King and queen against king', 'KRK': 'King and rook against king',
              'KBBK': 'King and two bishops against king', 'KBNK': 'King, bishop and knight against king'}


def mop_panel(e, x0, y0, note=False):
    px0, px1 = x0 + 52, x0 + 316
    top, bot = y0 + 46, y0 + 142
    net = [int(V[f'mu.{e}.net.{d}']) for d in range(7)]
    cls = [int(V[f'mu.{e}.cls.{d}']) for d in range(7)]
    lo, hi = min(net + cls), max(net + cls)
    step = 100 if hi - lo <= 450 else 200
    ylo, yhi = lo // step * step, -(-hi // step) * step
    sx, sy = lin(0, 6, px0, px1), lin(ylo, yhi, bot, top)
    out = [T(x0, y0 + 14, MOP_TITLES[e], 14, TEXT, 'start', 'bold'),
           T(x0, y0 + 32, f'Slope per step: Empyrean I {sgn(F(f"mu.{e}.net.slope"))} cp, Classical {sgn(F(f"mu.{e}.cls.slope"))} cp', 12, SEC)]
    v = ylo
    while v <= yhi:
        out.append(L(px0, sy(v), px1, sy(v), GRID, 1))
        out.append(T(px0 - 6, sy(v) + 4, comma(v), 12, SEC, 'end'))
        v += step
    for d in range(7):
        out.append(L(sx(d), bot, sx(d), bot + 4, AXIS, 1))
        out.append(T(sx(d), bot + 18, str(d), 12, SEC, 'middle'))
    out.append(L(px0, bot, px1, bot, AXIS, 1))
    out.append(T(px0, bot + 36, 'Defending king: distance from the centre, 0 centre, 6 corner', 12, SEC))
    for ser, col, name, key in ((net, EMP, 'Empyrean I', 'net'), (cls, CLS, 'Classical', 'cls')):
        pts = ' '.join(f'{n(sx(d))},{n(sy(ser[d]))}' for d in range(7))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"/>')
        for d in range(7):
            out.append(f'<circle cx="{n(sx(d))}" cy="{n(sy(ser[d]))}" r="3.5" fill="{col}"/>')
        out.append(T(px1 + 10, sy(ser[6]) + 4, f'{name} {comma(ser[6])}', 12, TEXT))
        F(f'mu.{e}.{key}.6')
    if note:
        out.append(T(x0, y0 + 196, f'King in a corner: network {F("mu.wrong")} in the wrong one,', 12, TEXT))
        out.append(T(x0, y0 + 212, f'{F("mu.right")} in the right one ({F("mu.gap")} higher).', 12, TEXT))
    return ''.join(out)


def fig_f9():
    out = [L(32, 8, 56, 8, EMP, 2), f'<circle cx="44" cy="8" r="3.5" fill="{EMP}"/>', T(64, 12, 'Empyrean I', 12, TEXT),
           L(160, 8, 184, 8, CLS, 2), f'<circle cx="172" cy="8" r="3.5" fill="{CLS}"/>', T(192, 12, 'Classical', 12, TEXT),
           T(300, 12, 'Mean static score for the side ahead, centipawns', 12, SEC)]
    for i, e in enumerate(ENDINGS):
        out.append(mop_panel(e, 32 + (i % 2) * 456, 28 + (i // 2) * 200, note=(e == 'KBNK')))
    cap = (f'Mean static score for the side ahead over {F("mu.KQK.n")} legal positions per ending drawn with seed {F("mu.seed")}, White to move, grouped by the '
           f'defending king\'s distance from the centre. Static evaluation through the unchanged develop jar: no search and no game was played. Classical '
           f'includes its mop-up term. The two evaluators differ in level, so read the direction and not the gap. A figure from the follow-up measurement '
           f'of the failed simple mates (kind d), not a result of play. Sources: {MUD.replace(INV, "")}gradient.json, {MU.replace(INV, "")}.')
    return dict(title='Bare-king endings: only Classical\'s score rises toward the edge',
                sub='Mean score for the attacker by the defending king\'s distance from the centre, network against Classical.',
                kind='e', body=''.join(out), bh=446, caption=cap,
                desc='Four small line charts, one per bare-king ending. The network score falls as the defending king nears the edge in king and queen and in king and two bishops, and is flat in king and rook and in bishop and knight. Classical rises in all four.')


SHORT_ROWS = [('mates-443', 4, 'network'), ('mates-443', 4, 'Classical'), ('mates-443', 5, 'network'),
              ('mates-438', 4, 'network'), ('mates-438', 4, 'Classical'),
              ('mates-704', 4, 'network'), ('mates-704', 5, 'network'), ('mates-704', 5, 'Classical'), ('mates-704', 8, 'network')]


def fig_f10():
    att = V['att']
    sx = lin(-200, 1000, 356, 726)
    out = [R(32, 6, 12, 12, EMP, 2), T(50, 17, 'Empyrean I', 12, TEXT), R(138, 6, 12, 12, CLS, 2), T(156, 17, 'Classical', 12, TEXT),
           T(250, 17, 'Bar: smallest to largest of the nodes. Dot: median.', 12, SEC)]
    y0, pitch = 56, 30
    ya = y0 + pitch * len(SHORT_ROWS) - 6
    for v in range(-200, 1001, 200):
        out.append(L(sx(v), y0 - 14, sx(v), ya, GRID if v else AXIS, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, comma(v), 12, SEC, 'middle'))
    out.append(L(sx(-200), ya, sx(1000), ya, AXIS, 1))
    out.append(T(sx(-200), ya + 38, 'Static evaluation below alpha, centipawns (negative: above alpha)', 12, SEC))
    for v, lab, anc, dx in ((int(F('sm.razor1')), 'depth 1 nodes razor from', 'end', -6), (int(F('sm.razor2')), 'depth 2 nodes from', 'start', 6)):
        out.append(L(sx(v), y0 - 14, sx(v), ya, TEXT, 1.5, '5 4'))
        out.append(T(sx(v) + dx, y0 - 20, f'{lab} {v}', 12, TEXT, anc))
    prev = None
    for i, (pos, it, ev) in enumerate(SHORT_ROWS):
        nn, med, mn, mx, ge = att[(pos, ev, it)]
        F(f'sm.att.{pos}.{ev}.{it}')
        y = y0 + i * pitch
        col = EMP if ev == 'network' else CLS
        if prev is not None and prev != pos:
            out.append(L(32, y - 14, 928, y - 14, GRID, 1))
        prev = pos
        out.append(T(32, y + 5, f'{pos}, iteration {it}', 13, TEXT, 'start', 'bold'))
        out.append(T(232, y + 5, 'Empyrean I' if ev == 'network' else 'Classical', 12, SEC))
        if mx > mn:
            out.append(whisker(sx(mn), sx(mx), y, col, 5))
        out.append(dot(sx(med), y, col, 5))
        out.append(T(750, y + 5, f'{ge} of {nn} at {F("sm.razor1")} or more', 12, TEXT))
    yb = ya + 62
    out.append(T(32, yb, f'The three positions together, network, iterations 3 to 8: {F("sm.n_300")} of {F("sm.n_nodes")} nodes at {F("sm.razor1")} or more, largest {F("sm.max")}.', 13, TEXT))
    cap = (f'Alpha minus the static evaluation, on white\'s depth 1 and 2 nodes of the mating line (nodes from which a mate is still forced), from the '
           f'record-only trace of the develop jar. Rows are the iteration at which Classical found each mate and the network iterations the report lists. '
           f'Summary figures per row, because per-node values are not in the records. Razoring replaces a node by quiescence when its static evaluation plus the margin '
           f'is at most alpha: margin {F("sm.razor1")} at depth 1 and {F("sm.razor2")} at depth 2. Sources: {SMPD.replace(INV, "")}attribution.txt, {SMP.replace(INV, "")}. '
           f'Offline measurement of the four missed short mates (kind d); the search was not changed.')
    return dict(title='Short mates: the network scores the mating line far below alpha',
                sub='Network against Classical, in centipawns below alpha, with the razoring margins as reference lines.',
                kind='e', body=''.join(out), bh=yb + 10, caption=cap,
                desc='Range and median of alpha minus static evaluation on the mating line for nine position and iteration rows. The network rows lie beyond the razoring margins of 300 and 600 and the Classical rows do not.')


def mate_list(who, kk):
    """Mated counts of KQK, KRK, KBBK, KBNK as 'a, b, c, d' from the registry (who: A, C or cls)."""
    return ', '.join(F(f'rf.sm.{who}.{kk}.{e}') for e in ENDINGS)


def gate_rows():
    """Rows of the gate matrix: (label, detail, [(text, verdict)] for develop, A, C). verdict: True pass, False fail, None none, 'na' not run."""
    nr = 'not run'
    return [
        ('Mates found at 1,000,000 nodes', f'of {F("rf.tac.known")}; Classical {F("rf.tac.cls")}',
         [(F('q.net_found'), None), (F('rf.tac.A.found'), None), (F('rf.tac.C.found'), None)]),
        ('Mates in 3 or less still missed', 'after the 10,000,000-node re-search',
         [(F('q.re_short'), False), (F('rf.tac.A.missed'), False), (F('rf.tac.C.missed'), False)]),
        ('Simple mates, registered seed', f'mated of {F("q.sm.n")}: KQK, KRK, KBBK, KBNK; Classical {mate_list("cls", "registered")}',
         [(', '.join(F(f'q.sm.{e}.nnue.mate') for e in ENDINGS), False), (mate_list('A', 'registered'), True), (mate_list('C', 'registered'), True)]),
        ('Simple mates, fresh seed', f'Classical {mate_list("cls", "fresh")}; seed {F("mu.seed")}',
         [(nr, 'na'), (mate_list('A', 'fresh'), None), (mate_list('C', 'fresh'), None)]),
        ('KPK cases over UCI', 'cases that pass every move and score assertion',
         [(f'{F("q.kpk.develop.pass")} of {F("q.kpk.develop.n")}', False), (F('rf.kpk.A'), True), (F('rf.kpk.C'), True)]),
        ('Endgame assessment, wins kept', f'of {F("q.eg.nnue.win_n")}; Classical {F("q.eg.classical.win")}',
         [(F('q.eg.nnue.win'), False), (F('rf.eg.A.win'), True), (F('rf.eg.C.win'), True)]),
        ('Step 4: time to depth', f'ratio to develop; fail above {F("rf.s4.lim_ratio")}', [(nr, 'na'), (nr, 'na'), (F('rf.s4.ratio'), True)]),
        ('Step 4: network speed', f'nodes a second against Classical; at least {F("rf.s4.lim_nps")}', [(nr, 'na'), (nr, 'na'), (F('rf.s4.nps'), True)]),
        ('Step 4: start-up', f'ms more than Classical; at most {F("rf.s4.lim_start")}', [(nr, 'na'), (nr, 'na'), ('+' + F('rf.s4.start'), True)]),
        ('Step 4: peak working set', f'MiB more than Classical; at most {F("rf.s4.lim_peak")}',
         [('+' + F('rf.s4.peak_dev') + ' (' + F('rf.dev_jar') + ')', None), (nr, 'na'), ('+' + F('rf.s4.peak'), False)]),
    ]


def fig_f11():
    ca, cc = F('rf.cand_a'), F('rf.cand_c')
    cx = (452, 632, 812)
    heads = (('Develop', 'registered 2026-12-18'), ('Candidate A', ca), ('Candidate C', cc))
    out = [T(x, 18, h, 14, TEXT, 'start', 'bold') for x, (h, _) in zip(cx, heads)]
    out += [T(x, 34, s, 12, SEC, 'start', None, True) if i else T(x, 34, s, 12, SEC) for i, (x, (_, s)) in enumerate(zip(cx, heads))]
    rows = gate_rows()
    y0, pitch = 54, 40
    for i, (lab, sub, cells) in enumerate(rows):
        y = y0 + i * pitch
        if i in (1, 2, 4, 5, 6):
            out.append(L(32, y - 14, 928, y - 14, GRID if i != 6 else AXIS, 1))
        out.append(T(32, y + 4, lab, 13, TEXT, 'start', 'bold'))
        out.append(T(32, y + 21, sub, 11, SEC))
        for x, (txt_, ok) in zip(cx, cells):
            if ok is True or ok is False:
                out.append(status_icon(x + 8, y + 8, ok, 8))
                out.append(T(x + 24, y + 13, txt_, 13, TEXT))
            else:
                out.append(T(x, y + 13, txt_, 13, SEC if ok == 'na' else TEXT))
    yb = y0 + len(rows) * pitch + 4
    out.append(status_icon(40, yb + 4, True, 8) + T(54, yb + 8, 'passes the registered rule', 12, SEC))
    out.append(status_icon(250, yb + 4, False, 8) + T(264, yb + 8, 'fails it', 12, SEC))
    out.append(T(340, yb + 8, 'No marker: the record gives no verdict for that cell, or it was not run.', 12, SEC))
    out.append(T(32, yb + 32, 'Two gates fail on candidate C: the tactical gate (mates in 3 or less) and the step 4 memory rule. No match was played.', 13, TEXT, 'start', 'bold'))
    out.append(T(32, yb + 50, 'The playing strength of candidates A and C is not measured.', 13, TEXT))
    cap = (f'Registered rules unchanged. Develop is the registered result of 2026-12-18. Candidate A, {ca}, and candidate C, {cc}, were on the local branch fix/empyrean-reliability, not merged at the time. '
           f'Candidate A\'s simple mates, KPK and endgame cells come from the jar of the same engine code that the report names. Step 4 ran once, on C. '
           f'The memory cell for develop is a measurement of the earlier production jar made afterwards, not a registered gate result. '
           f'Sources: {RFS.replace(INV, "")}, {RF.replace(INV, "")}.')
    return dict(title='Reliability fixes: the gates on develop and on two candidate builds',
                sub='Gate results as registered, per build. PASS and FAIL follow the registered rules.',
                kind='f', body=''.join(out), bh=yb + 62, caption=cap,
                desc='Matrix of gate results for develop and two candidate builds. Simple mates, KPK and the endgame assessment pass on both candidates. The tactical gate and the step 4 memory rule fail.')


def bar_panel(x0, y0, title, sub, rows, vmax, limit=None, lim_label=None):
    """Horizontal bars from zero. rows: (label, value, colour, text)."""
    bx0, bx1 = x0 + 118, x0 + 360
    sx = lin(0, vmax, bx0, bx1)
    out = [T(x0, y0, title, 14, TEXT, 'start', 'bold'), T(x0, y0 + 17, sub, 12, SEC)]
    y = y0 + 38
    for lab, v, col, txt_ in rows:
        out.append(T(x0, y + 12, lab, 12, TEXT))
        out.append(hbar(bx0, max(sx(v), bx0 + 2), y, 18, col))
        out.append(T(max(sx(v), bx0 + 2) + 8, y + 13, txt_, 13, TEXT, 'start', 'bold'))
        y += 28
    out.append(L(bx0, y0 + 32, bx0, y - 4, AXIS, 1))
    if limit is not None:
        out.append(L(sx(limit), y0 + 30, sx(limit), y - 2, TEXT, 1.5, '5 4'))
        out.append(T(sx(limit) + 4, y + 10, lim_label, 12, TEXT))
    return ''.join(out)


DEV_C = '#8a8a8a'


def fig_f12():
    a = F('rf.tac.A.found'); c = F('rf.tac.C.found')
    out = [R(32, 6, 12, 12, CLS, 2), T(50, 17, 'Classical', 12, TEXT), R(130, 6, 12, 12, DEV_C, 2), T(148, 17, 'Develop', 12, TEXT),
           R(226, 6, 12, 12, EMP_L, 2), T(244, 17, 'Candidate A', 12, TEXT), R(352, 6, 12, 12, EMP, 2), T(370, 17, 'Candidate C', 12, TEXT)]
    # panel 1: dot plot of mates found (axis does not start at zero)
    x0, y0 = 32, 50
    sx = lin(650, 800, x0 + 118, x0 + 400)
    out += [T(x0, y0, 'Mates found at 1,000,000 nodes', 14, TEXT, 'start', 'bold'), T(x0, y0 + 17, f'of {F("rf.tac.known")} known; the axis starts at 650', 12, SEC)]
    y = y0 + 40
    for lab, v, col in (('Classical', F('rf.tac.cls'), CLS), ('Develop', F('q.net_found'), DEV_C), ('Candidate A', a, EMP_L), ('Candidate C', c, EMP)):
        out += [T(x0, y + 4, lab, 12, TEXT), L(x0 + 118, y, x0 + 400, y, GRID, 1), dot(sx(int(v)), y, col, 6), T(sx(int(v)) + 12, y + 4, v, 13, TEXT, 'start', 'bold')]
        y += 28
    out.append(xaxis(sx, 650, 800, 50, y - 8, lambda v: str(int(v))))
    # panel 2: still missed
    out.append(bar_panel(500, y0, 'Mates in 3 or less still missed', 'after the 10,000,000-node re-search; fewer is better',
                         [('Develop', int(F('q.re_short')), DEV_C, F('q.re_short')), ('Candidate A', int(F('rf.tac.A.missed')), EMP_L, F('rf.tac.A.missed')),
                          ('Candidate C', int(F('rf.tac.C.missed')), EMP, F('rf.tac.C.missed'))], 5))
    # panel 3: endgame wins
    y3 = 232
    out.append(bar_panel(32, y3, 'Endgame assessment: wins kept', f'of {F("q.eg.nnue.win_n")} won positions; the rule compares with Classical',
                         [('Classical', int(F('q.eg.classical.win')), CLS, F('q.eg.classical.win')), ('Develop', int(F('q.eg.nnue.win')), DEV_C, F('q.eg.nnue.win')),
                          ('Candidate A', int(F('rf.eg.A.win')), EMP_L, F('rf.eg.A.win')), ('Candidate C', int(F('rf.eg.C.win')), EMP, F('rf.eg.C.win'))], 9))
    # panel 4: memory
    out.append(bar_panel(500, y3, 'Step 4: peak working set', 'MiB more than Classical at depth 13; the rule allows 32',
                         [('Jar ' + F('rf.dev_jar'), float(V['rf.s4.peak_dev']), DEV_C, '+' + F('rf.s4.peak_dev')), ('Candidate C', float(V['rf.s4.peak']), EMP, '+' + F('rf.s4.peak'))],
                         130, limit=float(F('rf.s4.lim_peak')), lim_label=f'limit {F("rf.s4.lim_peak")}'))
    out.append(T(500, y3 + 120, 'Jar ' + F('rf.dev_jar') + ': develop\'s network path, measured afterwards.', 12, SEC))
    out.append(T(32, 410, 'Candidate A and C bench: ' + F('rf.bench_a') + ' and ' + F('rf.bench_c') + ' nodes to depth 13; Classical ' + F('rf.bench_cls') + ' on every build.', 12, SEC))
    cap = (f'Counts from the gate results of the reliability fixes: tactics at 1,000,000 nodes and the 10,000,000-node re-search of the mates Classical alone found, the endgame assessment, and step 4 on native Windows. '
           f'Gate rules are the registered ones and were not changed. No match was played, so these figures say nothing about playing strength. '
           f'Sources: {RFS.replace(INV, "")}, {RF.replace(INV, "")}.')
    return dict(title='Reliability fixes: counts behind the gates',
                sub='Mates found, mates still missed, endgame wins and peak memory, develop against the two candidate builds.',
                kind='f', body=''.join(out), bh=424, caption=cap,
                desc='Four panels. Candidate C finds more mates at one million nodes than Classical, still misses three short mates against four on develop, keeps eight of nine endgame wins, and exceeds the memory limit by about 110 MiB as develop does.')


def dashed_icon(x, y, r=8):
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{r}" fill="none" stroke="{SEC}" stroke-width="2" stroke-dasharray="3 3"/>'


def fig_g1():
    out = [elo_panel('g', 0, EMP, 'V8 candidate (Empyrean I bundled) against Classical, one jar', 'g1')]
    y = 170
    nsr = F('g.n_search')
    out.append(T(32, y, 'Evaluator check: searches in which each side reproduces its own evaluator\'s score', 14, TEXT, 'start', 'bold'))
    rows = [(False, 'FAIL', f'Frozen check, replayed at Hash {F("g.h16")}; the match was played at Hash {F("g.h64")}',
             f'{F("g.fz_new")} and {F("g.fz_old")} of {nsr}'),
            (None, 'DIAGNOSTIC', f'The same check at Hash {F("g.h64")}, a different Java runtime (WSL)', f'{F("g.diag")} of {nsr} each'),
            (True, 'PASS', 'Corrected check: the match\'s own command, options and Java runtime, native', f'{F("g.corr")} of {nsr} each')]
    for i, (ok, lab, txt_, res) in enumerate(rows):
        yy = y + 30 + i * 30
        out.append(status_icon(42, yy - 4, ok) if ok is not None else dashed_icon(42, yy - 4))
        out.append(T(62, yy, lab, 12, TEXT, 'start', 'bold', True))
        out.append(T(164, yy, txt_, 13, TEXT))
        out.append(T(928, yy, res, 13, TEXT, 'end', 'bold'))
    yb = y + 30 + 3 * 30 + 14
    out.append(T(32, yb, 'Void by its frozen check; accepted through a documented protocol deviation. Both facts stay on record.', 14, TEXT, 'start', 'bold'))
    out.append(T(32, yb + 20, 'Self-play: relative to Vex\'s own evaluator, not strength against other engines. It waives no failed gate.', 13, TEXT))
    cap = (f'One jar ({F("g.jar")}, commit {F("g.commit")}): the V8 candidate with Empyrean I bundled as the network side, Classical as the other side, {F("g.tc")}, '
           f'one thread, Hash {F("g.h64")}, {F("m_g.games")} games as {F("m_g.pairs")} colour-reversed pairs, no adjudication. Interval: mean pair score plus or minus '
           f'{F("psd.se")} standard errors, converted to Elo. The frozen decision record made the match void when its evaluator check failed. '
           f'That check replayed searches at Hash {F("g.h16")} while the match ran at Hash {F("g.h64")}; Hash was the only engine setting that differed. '
           f'The owner authorized acceptance through a documented protocol deviation if that was the sole cause and a corrected verification reproduced every '
           f'required identity: it did, with the match\'s own jar, network, Java runtime and options. The match was not repeated, and the original failed check stays recorded. '
           f'Sources: {IMR.replace(INV, "")}, {IM.replace(INV, "")}. Applies to this jar only.')
    return dict(title='V8 candidate against Classical on the same jar', sub=f'Self-play at {F("g.tc")}, with the evaluator check and the protocol deviation. Kind (g1).',
                kind='g1', body=''.join(out), bh=yb + 30, caption=cap,
                desc='Dot and whisker chart of the Elo gain of the V8 candidate against Classical on the same jar with its 95 percent interval, and the three evaluator checks: the frozen one failed, the corrected one passed.')


def fig_g2():
    sx = lin(0, 1, 236, 640)
    ya = 222
    out = [T(32, 14, f'Score per opponent, {F("ex.x1.games")} games each', 14, TEXT, 'start', 'bold'),
           T(668, 14, 'Score (95% interval)', 12, SEC), T(852, 14, 'W / D / L', 12, SEC)]
    for i in range(11):
        v = i / 10
        out.append(L(sx(v), 28, sx(v), ya, GRID if i != 5 else TEXT, 1 if i != 5 else 1.5, None if i != 5 else '5 4'))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, f'{v:.1f}', 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(1), ya, AXIS, 1))
    out.append(T(sx(0.5), ya + 37, 'dashed line: score 0.5, equal to the opponent', 12, TEXT, 'middle'))
    for k, (tag, key, nm) in enumerate(EXT):
        by = 34 + k * 94
        out.append(T(32, by + 14, f'{nm}: {F(f"ex.{tag}.games")} games, {F(f"ex.{tag}.pairs")} opening pairs', 13, TEXT, 'start', 'bold'))
        for j, (side, col, lab) in enumerate((('c', EMP, 'V8 candidate'), ('b', CLS, 'v0.8.1 Classical, baseline'))):
            y = by + 40 + j * 28
            p = f'ex.{tag}.{side}.'
            lo, hi, sc = float(V[p + 'score_lo']), float(V[p + 'score_hi']), float(V[p + 'score'])
            out.append(T(32, y + 4, lab, 12, TEXT))
            out.append(whisker(sx(lo), sx(hi), y, col))
            out.append(dot(sx(sc), y, col, 6))
            out.append(T(668, y + 4, f'{F(p + "score")} ({F(p + "score_lo")} to {F(p + "score_hi")})', 13, TEXT, 'start', 'bold'))
            out.append(T(852, y + 4, f'{F(p + "wins")} / {F(p + "draws")} / {F(p + "losses")}', 13, TEXT))
    y2 = ya + 64
    sd = lin(-0.1, 0.7, 236, 640)
    out.append(T(32, y2, 'Paired difference per opening pair: candidate minus v0.8.1 Classical, points per game', 14, TEXT, 'start', 'bold'))
    out.append(T(668, y2 + 22, 'Difference (95% interval)', 12, SEC))
    rows = [('x1', f'chess22k 1.14, {F("ex.x1.pairs")} pairs', 'ex.x1.d', EMP, False), ('x2', f'Carballo 1.8, {F("ex.x2.pairs")} pairs', 'ex.x2.d', EMP, False),
            ('both', f'Both opponents, {F("ex.both.n")} pairs', 'ex.both.d', TEXT, True)]
    ytop = y2 + 34
    yrows = [ytop + 14, ytop + 48, ytop + 90]
    yax = yrows[-1] + 26
    for i in range(9):
        v = -0.1 + i / 10
        out.append(L(sd(v), ytop, sd(v), yax, GRID if abs(v) > 1e-9 else TEXT, 1 if abs(v) > 1e-9 else 1.5))
        out.append(L(sd(v), yax, sd(v), yax + 4, AXIS, 1))
        out.append(T(sd(v), yax + 19, f'{v:.1f}' if abs(v) > 1e-9 else '0', 12, SEC, 'middle'))
    out.append(L(sd(-0.1), yax, sd(0.7), yax, AXIS, 1))
    out.append(T(sd(0.0) - 6, yax + 37, 'zero: no difference', 12, TEXT, 'end'))
    for (tag, lab, key, col, bold), y in zip(rows, yrows):
        lo, hi, m = float(V[key + '_lo']), float(V[key + '_hi']), float(V[key])
        out.append(T(32, y + 4, lab, 12 if not bold else 13, TEXT, 'start', 'bold' if bold else None))
        out.append(whisker(sd(lo), sd(hi), y, col))
        out.append(dot(sd(m), y, col, 6))
        out.append(T(668, y + 4, f'{F(key)} ({F(key + "_lo")} to {F(key + "_hi")})', 13, TEXT, 'start', 'bold'))
    out.append(T(668, yrows[-1] + 22, 'Rule: lower bound above zero. Met.', 12, SEC))
    cap = (f'The V8 candidate (commit {F("g.commit")}, jar {F("g.jar")}, Empyrean I bundled) against {F("ex.engine1")} and {F("ex.engine2")}, {F("ex.x1.games")} games each at {F("ex.tc")}, '
           f'one thread, {F("ex.x1.pairs")} colour-reversed opening pairs each. The baseline is the published {F("q.jar")} jar with Classical on the same openings, seeds and time control, '
           f'played on {F("ex.base_date")}. The candidate is a later build, so the comparison measures the build as a whole and not the network alone. Score intervals are pair-based. '
           f'The paired difference per opening is the registered measure. The Elo figures of the two matches are not subtracted: they come from different matches with their own uncertainty. '
           f'Two engines at one thread are not a rating. These matches waive neither the failed tactical gate nor the failed peak-memory rule. Sources: {EMJ.replace(INV, "")}, {EM.replace(INV, "")}.')
    return dict(title='External matches: score and paired difference per opponent',
                sub='The V8 candidate and the v0.8.1 Classical baseline on the same openings, with 95 percent intervals. Kind (g2).',
                kind='g2', body=''.join(out), bh=yax + 50, caption=cap,
                desc='Score of the V8 candidate and of the v0.8.1 Classical baseline against chess22k 1.14 and Carballo 1.8 with 95 percent intervals on a 0 to 1 scale with a marker at 0.5, and the paired difference per opening with its interval for each opponent and for both together.')


def fig_f13():
    sx = lin(0, 130, 330, 760)
    out = [T(32, 14, 'Peak working set, MiB more than Classical on the same jar', 14, TEXT, 'start', 'bold')]
    rows = [('Develop, network path', f'jar {F("rf.dev_jar")}, an earlier session', float(V['rf.s4.peak_dev']), 'url(#hatch)', '+' + F('rf.s4.peak_dev')),
            ('Candidate C', f'{F("mem.c_commit")}, same session as V8', float(V['mem.c']), EMP_L, '+' + F('mem.c')),
            ('V8 candidate', f'{F("mem.v8_commit")}, same session as C', float(V['mem.v8']), EMP, '+' + F('mem.v8'))]
    ya = 40 + 3 * 46 + 4
    for v in range(0, 121, 20):
        out.append(L(sx(v), 36, sx(v), ya, GRID, 1))
        out.append(L(sx(v), ya, sx(v), ya + 4, AXIS, 1))
        out.append(T(sx(v), ya + 19, str(v), 12, SEC, 'middle'))
    out.append(L(sx(0), ya, sx(130), ya, AXIS, 1))
    for i, (l1, l2, val, col, lab) in enumerate(rows):
        yy = 46 + i * 46
        out.append(T(32, yy + 12, l1, 14, TEXT))
        out.append(T(32, yy + 28, l2, 12, SEC))
        out.append(hbar(sx(0), sx(val), yy, 26, col, f'{l1}: {lab} MiB'))
        out.append(T(sx(val) + 12, yy + 19, lab + ' MiB', 14, TEXT, 'start', 'bold'))
    lim = float(V['mem.lim'])
    out.append(L(sx(lim), 34, sx(lim), ya, TEXT, 1.5, '5 4'))
    out.append(T(sx(lim) + 6, ya - 6, f'limit {F("mem.lim")} MiB ({F("rf.s4.lim_peak")} MB)', 12, TEXT))
    out.append(T(sx(0) - 298, ya + 40, 'Hatched bar: the develop figure comes from an earlier session and is not', 12, SEC))
    out.append(T(sx(0) - 298, ya + 56, 'a paired measurement with the candidate C and V8 figures of one session.', 12, SEC))
    y = ya + 84
    out.append(T(32, y, 'Step 4 rules for the V8 candidate, same session', 14, TEXT, 'start', 'bold'))
    rules = [(False, 'Peak working set, MiB more than Classical', f'+{F("mem.v8")}, at most {F("mem.lim")}'),
             (True, 'Network nodes a second, against Classical', f'{F("v8.nps")}, at least {F("rf.s4.lim_nps")}'),
             (True, 'Start-up to the first move, ms more than Classical', f'+{F("v8.start")}, at most +{F("rf.s4.lim_start")}'),
             (True, f'Time to depth {F("nps.depth")}, repository gate against develop', f'{F("v8.gate")}, at most {F("rf.s4.lim_ratio")}')]
    for i, (ok, lab, res) in enumerate(rules):
        yy = y + 28 + i * 28
        out.append(status_icon(42, yy - 4, ok))
        out.append(T(62, yy, 'PASS' if ok else 'FAIL', 12, TEXT, 'start', 'bold', True))
        out.append(T(124, yy, lab, 13, TEXT))
        out.append(T(928, yy, res, 13, TEXT, 'end', 'bold'))
    yb = y + 28 + 4 * 28 + 12
    out.append(T(32, yb, 'The rule failed as registered and no rule has been replaced.', 13, TEXT, 'start', 'bold'))
    out.append(T(32, yb + 18, 'The owner accepted the cost for optional use. The rule stays failed.', 13, TEXT, 'start', 'bold'))
    yb += 18
    cap = (f'Peak working set at depth 13, one thread, Hash {F("g.h64")}, median of three runs, in MiB more than Classical on the same jar. Candidate C ({F("mem.c_commit")}) and the V8 '
           f'candidate ({F("mem.v8_commit")}) were measured in one session on native Windows through step 4\'s own scripts: C {F("mem.c.nnue")} against {F("mem.c.cls")}, V8 {F("mem.v8.nnue")} '
           f'against {F("mem.v8.cls")}. The develop figure is a measurement of the earlier production jar {F("rf.dev_jar")} made in a different session, so only C and V8 are compared directly. '
           f'The limit is the registered one and is unchanged. Medians of three runs, so no interval. Sources: {V8D.replace(INV, "")}startup-memory-c.json, startup-memory-v8.json, '
           f'{V8R.replace(INV, "")}, {RFS.replace(INV, "")}.')
    return dict(title='Memory after V8: still above the limit',
                sub='Peak working set of the network path against Classical, develop, candidate C and the V8 candidate. Kind (f).',
                kind='f', body=''.join(out), bh=yb + 14, caption=cap, hatch=True,
                desc=(f'Horizontal bars of the extra peak working set: develop {F("rf.s4.peak_dev")} MiB in an earlier session, candidate C {F("mem.c")} and V8 {F("mem.v8")} MiB '
                      f'in the same session, with the {F("mem.lim")} MiB limit marked, and the four step 4 rule results for V8, of which only the memory rule fails.'))


FIGS = {
    'fig-g1-internal': lambda: fig_g1(),
    'fig-g2-external': lambda: fig_g2(),
    'fig-f13-memory-v8': lambda: fig_f13(),
    'fig-f11-fix-gates': lambda: fig_f11(),
    'fig-f12-fix-counts': lambda: fig_f12(),
    'fig-f9-mop-up': lambda: fig_f9(),
    'fig-f10-short-mates': lambda: fig_f10(),
    'fig-f0-why': lambda: fig_f0(),
    'fig-f1-elo': lambda: fig_f1('ac'),
    'fig-f1a-leorik': lambda: fig_f1('a'),
    'fig-f1c-empyrean': lambda: fig_f1('c'),
    'fig-f2-pairs': lambda: fig_f2('ac'),
    'fig-f2c-empyrean': lambda: fig_f2('c'),
    'fig-f3a-offline-error': lambda: fig_f3a(),
    'fig-f3b-offline-difference': lambda: fig_f3b(),
    'fig-f4-training-curve': lambda: fig_f4(),
    'fig-f6-missed-mates': lambda: fig_f6(),
    'fig-f7-simple-mates': lambda: fig_f7(),
    'fig-f8-drawn-games': lambda: fig_f8(),
}


def render_fig(name, header=True, cap=True):
    f = FIGS[name]()
    return frame(name, f['kind'], f['title'], f['sub'], f['body'], f['bh'], f['caption'], f['desc'], header, cap,
                 hatch=f.get('hatch', False))


# ---------------------------------------------------------------- placeholders

PH = re.compile(r'\{\{([^{}]+)\}\}')


def fill(text, deck=False):
    def sub(m):
        k = m.group(1).strip()
        if k.startswith('fig:'):
            return render_fig(k[4:], header=False, cap=False)
        if k == 'arch':
            # slide variant: crop the title block and the footnotes so the diagram can be drawn larger
            s = (HERE / 'architecture.svg').read_text(encoding='utf-8')
            return s.replace('viewBox="0 0 1340 820" width="1340" height="820"', 'viewBox="12 82 1324 672" width="1324" height="672"', 1)
        if k.startswith('file:'):
            return (HERE / k[5:]).read_text(encoding='utf-8')
        if k.startswith('roadmap'):
            return ROADMAP_SVG[0]
        return F(k)
    return PH.sub(sub, text)


ROADMAP_SVG = ['']

# ---------------------------------------------------------------- roadmap

STATUSES = ('done', 'failed', 'investigated', 'measured', 'branch', 'blocked', 'open', 'not committed')
# card header text and short legend label per status
STATUS_HEAD = {'done': 'DONE', 'failed': 'FAILED', 'investigated': 'INVESTIGATED, EXPERIMENTS PROPOSED', 'measured': 'MEASURED',
               'branch': 'IMPLEMENTED ON A BRANCH, STEP 4 NOT RUN', 'blocked': 'BLOCKED', 'open': 'OPEN', 'not committed': 'NOT COMMITTED'}
STATUS_LEG = {'done': 'done', 'failed': 'failed', 'investigated': 'investigated', 'measured': 'measured',
              'branch': 'on a branch', 'blocked': 'blocked', 'open': 'open', 'not committed': 'not committed'}


def status_marker(x, y, status):
    c = f'cx="{n(x)}" cy="{n(y)}"'
    if status == 'done':
        return status_icon(x, y, True, 7)
    if status == 'failed':
        return status_icon(x, y, False, 7)
    if status in ('investigated', 'measured'):
        return f'<circle {c} r="7" fill="none" stroke="{TEXT}" stroke-width="2"/><circle {c} r="3" fill="{TEXT}"/>'
    if status == 'branch':
        return f'<circle {c} r="7" fill="none" stroke="{TEXT}" stroke-width="2" stroke-dasharray="3 3"/><circle {c} r="3" fill="{TEXT}"/>'
    if status == 'blocked':
        return f'<circle {c} r="7" fill="none" stroke="{SEC}" stroke-width="2"/><path d="M{n(x - 4)},{n(y)} H{n(x + 4)}" stroke="{SEC}" stroke-width="2"/>'
    if status == 'open':
        return f'<circle {c} r="7" fill="none" stroke="{SEC}" stroke-width="2"/>'
    return f'<circle {c} r="7" fill="none" stroke="{SEC}" stroke-width="2" stroke-dasharray="3 3"/>'


def build_roadmap(compact=False):
    """compact=True is the slide variant: no title block, no card detail, no evidence lines, no footer note."""
    data = json.loads((HERE / 'roadmap.json').read_text(encoding='utf-8'))
    cols = data['columns']
    cw, gap, x0 = 380, 20, 32
    W2 = x0 * 2 + len(cols) * cw + (len(cols) - 1) * gap
    out = []
    ymax = 0
    for ci, col in enumerate(cols):
        x = x0 + ci * (cw + gap)
        y = 36 if compact else 128
        out.append(T(x, y, fill(col['title']), 16, TEXT, 'start', 'bold'))
        out.append(L(x, y + 10, x + cw, y + 10, AXIS, 1))
        sub = '' if compact else fill(col.get('sub', ''))
        if sub:
            for i, ln in enumerate(wrap_lines(sub, 52)):
                out.append(T(x, y + 30 + i * 16, ln, 12, SEC))
            y += 16 * len(wrap_lines(sub, 52)) + 6
        y += 30
        for it in col['items']:
            st = it['status']
            assert st in STATUSES, st
            title = wrap_lines(fill(it['text']), 34 if compact else 40)
            detail = wrap_lines(fill(it.get('detail', '')), 50) if it.get('detail') and not compact else []
            ev = []
            if it.get('evidence') and not compact:
                ev = wrap_lines('evidence: ' + ', '.join(e.rsplit('/', 1)[-1] for e in it['evidence']), 50)
            h = 14 + 20 + (21 if compact else 19) * len(title) + 6 + 16 * len(detail) + (6 + 16 * len(ev) if ev else 0) + 8
            dash = '6 4' if st in ('not committed', 'branch') else None
            out.append(R(x, y, cw, h, PANEL, 6, AXIS if not dash else SEC, 1, dash))
            out.append(status_marker(x + 22, y + 22, st))
            out.append(T(x + 38, y + 26, it.get('head', STATUS_HEAD[st]), 12, SEC, 'start', 'bold', True))
            yy = y + 52
            for ln in title:
                out.append(T(x + 16, yy, ln, 16 if compact else 14, TEXT, 'start', 'bold'))
                yy += 21 if compact else 19
            yy += 2
            for ln in detail:
                out.append(T(x + 16, yy, ln, 12, TEXT))
                yy += 16
            if ev:
                yy += 6
                for ln in ev:
                    out.append(T(x + 16, yy, ln, 12, SEC))
                    yy += 16
            y += h + 12
        ymax = max(ymax, y)
    note_y = ymax + 8
    out.append(L(32, note_y, W2 - 32, note_y, GRID, 1))
    lx = 32
    for st in [s for s in STATUSES if any(it['status'] == s for c in cols for it in c['items'])]:
        out.append(status_marker(lx + 8, note_y + 22, st))
        out.append(T(lx + 22, note_y + 26, STATUS_LEG[st], 12, SEC))
        lx += 22 + 8 * len(STATUS_LEG[st]) + 24
    ny = note_y + 52
    if not compact:
        for ln in wrap_lines(fill(data['footer']), 136):
            out.append(T(32, ny, ln, 12, SEC))
            ny += 16
    H = int(ny + 14) if not compact else int(note_y + 40)
    head = '' if compact else (chip(32, 20, 'x', 'ROADMAP', 'Status as of ' + data['as_of'])
                               + T(32, 72, 'Empyrean: Development Roadmap', 21, TEXT, 'start', 'bold')
                               + T(32, 94, fill(data['sub']), 13, SEC))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W2} {H}" width="{W2}" height="{H}" role="img" '
            f"font-family='{FONT}'>\n<title>Empyrean: Development Roadmap</title>\n"
            f'<desc>Four columns: completed research, the completed milestone Empyrean: Ascension with its issues and their statuses, the concluded work of Phase 25 under Synapse, and future network improvement research that is not committed and has no date.</desc>\n'
            f'{R(0, 0, W2, H, SURF, 6)}\n{head}\n' + '\n'.join(out) + '\n</svg>\n')


def wrap_lines(s, w):
    return textwrap.wrap(s, w) or ['']


def lint_roadmap():
    data = json.loads((HERE / 'roadmap.json').read_text(encoding='utf-8'))
    for col in data['columns']:
        for it in col['items']:
            if col['id'] == 'completed' and not it.get('evidence'):
                raise SystemExit(f'roadmap: completed item without evidence: {it["text"]}')
            if col['id'] == 'future':
                blob = json.dumps(it)
                if re.search(r'\d{4}-\d{2}-\d{2}|\b20\d\d\b|#\d+|\bQ[1-4]\b', blob):
                    raise SystemExit(f'roadmap: future item carries a date or an issue number: {it["text"]}')
                if it['status'] != 'not committed':
                    raise SystemExit('roadmap: future items must be "not committed"')


# ---------------------------------------------------------------- report

REPORT_CSS = '''
html{background:#191919;color:#efefef}
body{margin:0;font-family:"DejaVu Sans","Segoe UI",Verdana,sans-serif;font-size:15px;line-height:1.55;background:#191919;color:#efefef}
main{max-width:1040px;margin:0 auto;padding:40px 32px 80px}
h1{font-size:32px;margin:0 0 6px}
h2{font-size:22px;margin:56px 0 4px;padding-top:14px;border-top:1px solid #303030}
h3{font-size:17px;margin:32px 0 8px}
.lab{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#9c9c9c;margin:0}
.rule{width:56px;height:2px;background:#338ced;margin:8px 0 18px}
p{margin:10px 0;max-width:860px}
.sec{color:#9c9c9c}
.panel{background:#232323;border:1px solid #303030;border-radius:6px;padding:16px 20px;margin:18px 0}
.panel p{margin:6px 0}
table{border-collapse:collapse;margin:12px 0;font-size:14px;width:100%}
th,td{text-align:left;padding:6px 10px;border-bottom:1px solid #303030;vertical-align:top}
th{color:#9c9c9c;font-weight:normal;border-bottom:1px solid #474747}
td.n,th.n{text-align:right;font-family:"DejaVu Sans Mono",Consolas,monospace}
table.idx{table-layout:fixed;font-size:12px}
table.idx th:nth-child(1){width:13%}table.idx th:nth-child(2){width:15%}table.idx th:nth-child(3){width:20%}table.idx th:nth-child(4){width:30%}table.idx th:nth-child(5){width:14%}table.idx th:nth-child(6){width:8%}
table.idx td{word-break:break-word;overflow-wrap:anywhere}
code,.m{font-family:"DejaVu Sans Mono",Consolas,monospace;font-size:13px}
figure{margin:22px 0}
figure svg{max-width:100%;height:auto;display:block}
details{margin:8px 0}
summary{cursor:pointer;color:#9c9c9c;font-size:14px}
.k{display:inline-block;font-family:"DejaVu Sans Mono",Consolas,monospace;font-size:12px;font-weight:bold;border:1px solid #474747;background:#232323;border-radius:3px;padding:1px 7px;margin-right:6px}
.pass,.fail,.na{font-family:"DejaVu Sans Mono",Consolas,monospace;font-size:13px;font-weight:bold}
.pass:before{content:"";display:inline-block;width:10px;height:10px;border-radius:50%;background:#0aac23;margin-right:6px}
.fail:before{content:"";display:inline-block;width:10px;height:10px;border-radius:50%;background:#dc3c3d;margin-right:6px}
.na:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;border:1px dashed #9c9c9c;margin-right:6px}
nav a{color:#efefef;margin-right:18px}
a{color:#338ced}
'''


def table(head, rows, cls=''):
    th = ''.join(f'<th{" class=n" if i in NUMCOLS.get(cls, ()) else ""}>{c}</th>' for i, c in enumerate(head))
    body = ''.join('<tr>' + ''.join(f'<td{" class=n" if i in NUMCOLS.get(cls, ()) else ""}>{c}</td>' for i, c in enumerate(r)) + '</tr>'
                   for r in rows)
    return f'<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


NUMCOLS = {'num': (1, 2, 3, 4, 5), 'num1': (1,), 'num2': (1, 2), 'num3': (1, 2, 3), 'col2': (2,),
           'num8': tuple(range(1, 9)), 'cols3': (3, 4, 5, 6, 7), 'col234': (), 'num4': (1, 2, 3, 4)}


def verdict(word):
    cls = {'PASS': 'pass', 'FAIL': 'fail'}.get(word, 'na')
    return f'<span class="{cls}">{word}</span>'


def status_word(word, cls='na'):
    return f'<span class="{cls}">{word}</span>'


def fig_block(name, rows=None, head=None, cls='', open_=True, note=''):
    svg = render_fig(name)
    tb = ''
    if rows is not None:
        tb = (f'<details{" open" if open_ else ""}><summary>Table view of this figure</summary>{table(head, rows, cls)}'
              f'{note}</details>')
    return f'<figure>{svg}{tb}</figure>'


def end_name(s):
    for k, v in (('fifty', 'fifty-move rule'), ('3-fold', 'threefold repetition'), ('insufficient', 'insufficient material')):
        if k in s:
            return v
    return s


def build_report():
    CUR[0] = 'benchmark-report.html'
    fact('tbl.hold', '40 holdout losses and 40 training losses', FOND + 'run/holdout-by-checkpoint.txt', 'lines vex1-1 to vex1-40, and accepted.json mean_loss_by_superbatch', 'read')
    fact('tbl.draws', 'the 16 rows', QRD + 'draws-classification.json', 'one row per game, fields copied unchanged', 'read')
    p = []
    A = p.append
    A('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Empyrean: Benchmark Report</title>'
      f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{REPORT_CSS}</style></head><body><main>')
    A(f'<p class="lab">Vex chess engine, Empyrean family</p><div class="rule"></div><h1>Empyrean: Benchmark Report</h1>'
      f'<p class="sec">Every number here is drawn from a committed record named in the tables and in the number index at the end. '
      f'Records are as of {AS_OF}. Regenerate with <code>python build.py</code> and verify with <code>python build.py --check</code>.</p>')
    A(f'<div class="panel"><p><strong>Status.</strong> Classical remains the default evaluator. Empyrean I is released as an optional evaluator in Vex {F("rel.tag")}, selected with <code>EvalType=NNUE</code>. '
      'The production qualification on develop, as it stood on 2026-12-18, failed registered gates (missed mates, simple mates, the endgame assessment and, '
      f'on a branch that was not merged at the time, KPK compatibility). On develop the {F("q.matches")} approved matches were not played. '
      f'The owner accepted the qualification result on {DECISION_DATE} and decided that neither KPK variant goes to production. '
      'The three reliability investigations that followed explained several of the failures (kind e). '
      f'Two candidate builds on a branch that was not merged at the time ({F("rf.cand_a")}, {F("rf.cand_c")}) were then gated again (kind f): the simple mates, the KPK cases and the endgame assessment pass, '
      f'the tactical gate still fails ({F("rf.tac.C.missed")} mates in 3 or less still missed on candidate C, {F("q.re_short")} on develop), and step 4, run for the first time, '
      f'fails its peak memory rule ({F("rf.s4.peak")} MiB more than Classical against a limit of {F("rf.s4.lim_peak")}; develop\'s network path measures {F("rf.s4.peak_dev")}). '
      f'A later candidate, V8 (commit {F("g.commit")}, bundled jar {F("g.jar")}), reduces that excess to {F("mem.v8")} MiB (the C build {F("mem.c_commit")}: {F("mem.c")} in the same session) against {F("mem.lim")} MiB, which still fails, and was then measured in three matches (kind g). '
      f'In self-play against Classical on the same jar it scored +{F("m_g.elo")} Elo ({F("m_g.elo_lo")} to {F("m_g.elo_hi")}); that match was void by its frozen check and is accepted through a documented protocol deviation. '
      f'Against chess22k 1.14 and Carballo 1.8 it scored more than the v0.8.1 baseline did, by {F("ex.both.d")} points per game over {F("ex.both.n")} opening pairs (interval {F("ex.both.d_lo")} to {F("ex.both.d_hi")}). '
      'These are informational measurements and waive no failed gate. Self-play Elo is relative to Vex\'s own evaluator and is not strength against other engines. '
      f'The tactical gate and the peak-memory rule failed as registered and stay failed. On {AS_OF} the owner chose {F("adopt.opt")}: an optional evaluator with Classical as the default. '
      f'The owner accepted the {F("mem.v8")} MiB peak-memory cost for optional use as a product trade-off, which does not pass the rule, and accepted {F("ap.m60")} and {F("ap.src3")} as known practical tactical weaknesses for optional use only. '
      f'The proposed replacement tactical thresholds were not approved. The production pull request {F("pr.prod")} was merged into develop as {F("pr.prod_sha")}, the match harness evaluator check {F("pr.harness")} and the distribution pull request {F("pr.dist")} were merged after it, '
      f'and Vex {F("rel.tag")} was published on {AS_OF} with Empyrean I bundled in the jar. The tactical weakness ({F("rm.533")}), the memory rule ({F("rm.535")}) and the default decision ({F("rm.537")}, deferred) were its open points. On 2026-12-21 the milestone was closed as the completed first generation: Empyrean I stays optional ({F("rm.537")} decided), the memory rule stays failed ({F("rm.535")} closed on the release), and the tactical weakness stays open ({F("rm.533")}).</p></div>')
    A('<nav><a href="#board">Status board</a><a href="#a">Kind (a)</a><a href="#b">Kind (b)</a><a href="#c">Kind (c)</a><a href="#both">Both matches</a>'
      '<a href="#d">Kind (d)</a><a href="#e">Kind (e)</a><a href="#f">Kind (f)</a><a href="#g">Kind (g)</a><a href="#limits">Limits</a><a href="#records">Records</a><a href="#index">Number index</a></nav>')
    A(f'<h2 id="board">Status board as of {AS_OF}</h2><p>Each line states what the committed records support and nothing more, except the release, merge and next-work facts, which have no committed record and are marked as supplied in the number index. A neutral marker is not a pass.</p>')
    A(table(['Item', 'State', 'What the records say'], [
        ['External measurements (g2)', status_word('MEASURED'),
         f'Both registered matches were played and are valid: {F("ex.engine1")} and {F("ex.engine2")}, {F("ex.x1.games")} games each at {F("ex.tc")}. The registered paired rule over both opponents is met: '
         f'{F("ex.both.d")} points per game, interval {F("ex.both.d_lo")} to {F("ex.both.d_hi")}. Two engines, one thread: not a rating.'],
        ['Internal match (g1)', status_word('ACCEPTED THROUGH A DEVIATION'),
         f'{F("m_g.games")} games at {F("g.tc")} on one jar. Void by its frozen check; accepted through a documented protocol deviation, owner-authorized, after a native re-check with the match\'s own settings. The original failed check stays recorded.'],
        ['Tactical gate', status_word('FAILED AS REGISTERED', 'fail'),
         f'{F("rf.tac.C.names")} are the mates in 3 or less still missed on candidate C, whose search the V8 candidate shares on this point. The gate fails on its own rule and stays failed. '
         f'The owner accepted {F("ap.m60")} and {F("ap.src3")} as known practical tactical weaknesses for optional use only. The weakness is not resolved ({F("rm.533")} stays open).'],
        ['Peak-memory rule', status_word('FAILED AS REGISTERED', 'fail'),
         f'V8 peaks {F("mem.v8")} MiB above Classical against a limit of {F("mem.lim")} MiB; the C build {F("mem.c_commit")} measured {F("mem.c")} in the same session. The other three step 4 rules pass. '
         f'The owner accepted the {F("mem.v8")} MiB cost for optional use as a product trade-off. The rule was not retroactively passed. {F("rm.535")} was closed on 2026-12-21 for the release it delivered, with the failure recorded.'],
        ['Replacement thresholds', status_word('NOT APPROVED'),
         f'The proposed replacement tactical thresholds were not approved. Under the proposed tactical policy the V8 search would still fail its severity rule on {F("ap.m60")}. No recorded result was changed.'],
        ['Decision', status_word('OPTION B CHOSEN'),
         f'On {AS_OF} the owner chose {F("adopt.opt")}: Empyrean I is an optional evaluator and Classical stays the default evaluator.'],
        ['Default evaluator (2026-12-21)', status_word('DECIDED: CLASSICAL'),
         f'The decision for Empyrean I is final: it stays optional and Classical stays the default ({F("rm.537")}, closed). The gates for a default did not pass. A later network needs its own decision.'],
        ['Production pull request', status_word('MERGED'),
         f'{F("pr.prod")} was merged into develop as {F("pr.prod_sha")}, with the V8 candidate as an optional evaluator. The match harness evaluator check {F("pr.harness")} was merged as {F("pr.harness_sha")} and the distribution pull request {F("pr.dist")} as {F("pr.dist_sha")}. '
         f'The endgame conversion issue ({F("rm.534")}: simple mates, KPK, endgame assessment rules) was closed as completed.'],
        ['Release', status_word('PUBLISHED'),
         f'Vex {F("rel.tag")} was published on {AS_OF} (tag on master commit {F("rel.commit")}). The jar <code>{F("rel.jar")}</code> (SHA-256 begins {F("rel.jar_sha")}) bundles Empyrean I at <code>nnue/empyrean-1.nnue</code>; <code>EvalType=NNUE</code> selects it and Classical is the default. '
         f'A third-party sources archive is attached to the release.'],
        ['Licence and backup', status_word('DONE, OFF-MACHINE COPY STILL RECOMMENDED'),
         'The weights are GPL-3.0 like Vex ("Copyright (c) 2026 Yash Karecha (coeusyk)"). The network and <code>raw.bin</code> (its float weights) are in <code>networks/empyrean-1/</code> of the repository. '
         'A verified copy of the recovery folder is on a second physical NVMe drive of the same machine. That protects against the failure of one drive and not against the loss of the machine, so an off-machine copy remains recommended.'],
        ['Research after the release (2026-12-21)', status_word('COMPLETED, NO NEW NETWORK ACCEPTED'),
         f'The throughput phase ({F("rm.545")}) kept one change, {F("fl.time")} percent less time with Empyrean I on an identical tree. The successor data research ({F("rm.546")}) ended without a candidate. '
         f'The direction study lowered the offline error with a wider layer and with other output heads. That is not playing strength: no match was played.'],
        ['Matches between networks (2026-12-23)', status_word('RESEARCH RESULTS, NO NEW DEFAULT'),
         f'In {F("rm.562")} the wider network s512_base was accepted against Empyrean I. In {F("rm.563")} a smaller network with another output head was rejected against s512_base. In {F("rm.575")} h512_s8_a, as wide as s512_base and with that output head, was accepted against it and is the research incumbent. It is not released and not qualified for production. The matches are separate tests at 5+0.05 with one thread, and their Elo estimates are not added up.'],
    ]))
    A('<h2 id="read">Seven kinds of evidence</h2><p>The kinds are kept apart in every figure and table. They are not combined into one number.</p>')
    A(table(['Kind', 'What it is', 'What it can support'], [
        ['<span class="k">(a)</span>', KINDS['a'], 'The engine side can use a good network. Not a trained result, not a ranking of networks.'],
        ['<span class="k">(b)</span>', KINDS['b'], 'The recipe produced a network with lower offline error than Classical, on Lichess-trained scale and Vex-game positions.'],
        ['<span class="k">(c)</span>', KINDS['c'] + f' ({F("m_c.games")} games, {F("q.tc")}, {F("q.jar")} jar)', 'A gain over Vex\'s own evaluator in one jar at one time control. Not strength against other engines.'],
        ['<span class="k">(d)</span>', KINDS['d'], 'Whether the network could be used in production at the time. It could not: gates failed. It was later released as an optional evaluator by the owner\'s decision, and these gates stay failed.'],
        ['<span class="k">(e)</span>', KINDS['e'], 'Why some of the failed gates failed. Static scores and traces from the unchanged develop jar, no search or evaluation decision changed, no match.'],
        ['<span class="k">(f)</span>', KINDS['f'], 'Whether the changes close the failed gates. Registered rules re-run on candidate builds, and step 4 on candidate C and on V8. Not playing strength: no match was played on candidates A and C.'],
        ['<span class="k">(g)</span>', KINDS['g'], '(g1): a gain over Vex\'s own evaluator on one jar, not strength against other engines. (g2): progress against two named engines over the v0.8.1 baselines, by the registered paired difference. Not a rating, and no failed gate is waived.'],
    ]))
    # ---- kind a
    A('<h2 id="a">Kind (a): Leorik feasibility</h2><p class="lab">Borrowed network, self-play against Classical</p><div class="rule"></div>')
    A(f'<p>The Leorik 3.0 network (MIT) was re-encoded without touching a weight and loaded into the unchanged {F("q.jar")} jar. It shows that the engine side can use a good network. '
      'It was not trained here, it is not committed, and it is a measuring instrument, not a candidate.</p>')
    A(fig_block('fig-f0-why', [
        ['Refit every existing Classical term', 'after a depth-8 search', F('psd.refit'), 'none recorded'],
        ['Add the tested kinds of missing knowledge', 'after a depth-8 search', 'at most ' + F('psd.knowledge'), 'none recorded'],
        ['Leorik 3.0 network, gain over Classical', f'after {F("psd.nodes_10k")} nodes', F('psd.leorik_gain_n'),
         f'{F("psd.leorik_gain_n_lo")} to {F("psd.leorik_gain_n_hi")} (transcribed from the report)']],
        ['Change', 'Search', 'Error removed (millionths)', '95% interval'], 'col2'))
    A(fig_block('fig-f1a-leorik', [
        ['Leorik 3.0 network against Classical', '+' + F('m_a.elo'), f'{F("m_a.elo_lo")} to {F("m_a.elo_hi")}',
         f'{F("m_a.wins")} / {F("m_a.draws")} / {F("m_a.losses")}', f'{F("m_a.score")} ({F("m_a.score_lo")} to {F("m_a.score_hi")})']],
        ['Match', 'Elo', '95% interval', 'Wins / draws / losses', 'Score, percent'], 'num2'))
    # ---- kind b
    A('<h2 id="b">Kind (b): Empyrean I training and offline gates</h2><p class="lab">One run, one seed, scored without games</p><div class="rule"></div>')
    A(table(['Item', 'Value'], [
        ['Network', f'<code>{F("net.shape")}</code>, clipped ReLU, QA {F("net.qa")}, QB {F("net.qb")}, output scale {F("net.scale")}'],
        ['File', f'<code>empyrean-1.nnue</code>, {F("net.bytes")} bytes, SHA-256 <code>{F("net.sha_full")}</code>'],
        ['Data', f'Lichess evaluations, {F("fon.cc0")}, revision <code>{F("e1.rev")}</code>, {F("e1.hf_positions")} positions in {F("e1.files")} files ({F("e1.gb")}); {F("fon.positions")} positions after filtering, {F("fon.holdout_rows")} held out'],
        ['Target', f'sigmoid of score over {F("fon.k400")}, squared error, no game results'],
        ['Schedule', f'{F("fon.sb")} superbatches of {F("fon.batches")} batches of {F("fon.bsize")} ({F("fon.pres")} presentations, {F("fon.passes")} passes), AdamW, learning rate {F("fon.lr")} divided by 10 after superbatches {F("fon.lr1")} and {F("fon.lr2")}'],
        ['Seed and selection', f'Seed {F("fon.seed")}, one run, the last checkpoint, as fixed in advance'],
        ['Integrity', f'Integer calculation matched on {F("fon.parity")} of {F("fon.parity")} positions and their colour-flipped twins; incremental updates matched full rebuilds in {F("acc.ok")} of {F("acc.n")} searches ({F("acc.desync")} desync reports)'],
    ]))
    A(fig_block('fig-f3a-offline-error', [
        ['Empyrean I', F('og.s.net'), F('og.n.net')], ['Classical', F('og.s.cls'), F('og.n.cls')],
        ['Best earlier own network (transcribed)', F('psd.best_s'), F('psd.best_n')]],
        ['Evaluator', 'Static score', f'After {F("psd.nodes_10k")} nodes'], 'num2'))
    A(fig_block('fig-f3b-offline-difference', [
        ['Static score', F('og.s.diff'), f'{F("og.s.lo")} to {F("og.s.hi")}', verdict('PASS')],
        [f'After {F("psd.nodes_10k")} nodes', F('og.n.diff'), f'{F("og.n.lo")} to {F("og.n.hi")}', verdict('PASS')]],
        ['Setting', 'Difference (millionths)', '95% interval', 'Gate'], 'num2'))
    rows = [[str(i + 1), str(V['hold.series'][i][1]), str(V['train.series'][i])] for i in range(40)]
    A(fig_block('fig-f4-training-curve', rows, ['Checkpoint or superbatch', 'Holdout loss', 'Mean training loss'], 'num2', open_=False,
                note=f'<p class="sec">Values copied unchanged from the records: {F("tbl.hold")}.</p>'))
    A('<h3>Cost of training</h3>')
    A(table(['Item', 'Value'], [
        ['GPU', f'{F("fon.gpu")}, CUDA {F("fon.cuda")} libraries'],
        ['Full run', f'{F("fon.sec_trainer")} s by the trainer\'s timer, {F("run.sec_launcher")} s by the launcher, {F("run.batches")} batches'],
        ['Throughput', f'About {F("fon.pps")} positions a second (a short probe measured {F("fon.probe")}); {F("fon.pps_need")} a second were needed to meet the {F("fon.hours")}-hour limit'],
    ]) + '<p>This is training throughput on the training machine. Inference runs on the CPU in Java, and its speed is a separate number in the next section.</p>')
    # ---- kind c
    A('<h2 id="c">Kind (c): Empyrean I self-play against Classical</h2><p class="lab">400 games, 5+0.05, one thread, v0.8.1 jar</p><div class="rule"></div>')
    A('<p>Both sides ran the same published jar, one as Empyrean I and one as Classical. This measures a gain over Vex\'s own evaluator. '
      'No external engine was measured in this match, so these figures say nothing about strength against other engines. The V8 candidate was measured against two external engines later (kind g2).</p>')
    A(fig_block('fig-f1c-empyrean', [
        ['Empyrean I against Classical', '+' + F('m_c.elo'), f'{F("m_c.elo_lo")} to {F("m_c.elo_hi")}',
         f'{F("m_c.wins")} / {F("m_c.draws")} / {F("m_c.losses")}', f'{F("m_c.score")} ({F("m_c.score_lo")} to {F("m_c.score_hi")})']],
        ['Match', 'Elo', '95% interval', 'Wins / draws / losses', 'Score, percent'], 'num2'))
    A(fig_block('fig-f2c-empyrean', [[lab, F('m_c.' + k)] for lab, k in (('2 points', 'pp2'), ('1.5 points', 'pp15'), ('1 point', 'pp1'), ('0.5 points', 'pp05'), ('0 points', 'pp0'))],
                ['Points per pair', 'Pairs'], 'num1'))
    A('<h3>Speed, a diagnostic only</h3>')
    A(table(['Evaluator', f'Nodes at depth {F("nps.depth")}', 'Nodes per second, median of 3'], [
        ['Classical', F('nps.nodes_cls'), F('nps.cls')], ['Empyrean I', F('nps.nodes_net'), F('nps.net')]], 'num2') +
      f'<p>The ratio of the medians is {F("nps.ratio")}. The two searches visit different node counts, so this is a diagnostic and not a speed claim. '
      'The time-to-depth gate of the repository has not been run for Empyrean I. Native Windows, the v0.8.1 jar.</p>')
    # ---- both
    A('<h2 id="both">The two matches, shown separately</h2><p>The matches used different openings and output scales, and the first ran beside another program on the host. '
      'They do not rank the two networks, and no comparison between them is made.</p>')
    A(f'<figure>{render_fig("fig-f1-elo")}</figure><figure>{render_fig("fig-f2-pairs")}</figure>')
    # ---- kind d
    A('<h2 id="d">Kind (d): production qualification on develop</h2><p class="lab">Failed gates, no match played</p><div class="rule"></div>')
    A('<p>The qualification checked whether Empyrean I can be used in production, first on develop and then in a bundled build on a branch that was not merged at the time. '
      'Every rule was registered before any result existed. Classical remains the default evaluator.</p>')
    A(table(['Check', 'Result', 'Verdict'], [
        [f'Bench at depth {F("nps.depth")}', f'{F("q.bench_dev")} nodes, as on {F("q.jar")}', verdict('PASS')],
        ['Build and existing tests', 'all modules green, CI groups regression, nnue-mode and nnue-golden', verdict('PASS')],
        ['Parity with the integer reference', f'{F("fon.parity")} of {F("fon.parity")} exact', verdict('PASS')],
        ['Accumulators', f'{F("acc.ok")} of {F("acc.n")} searches, {F("acc.desync")} desync reports', verdict('PASS')],
        ['Tactics, failures at any count', 'no crash, no illegal move, no static score in the mate range', verdict('PASS')],
        ['Tactics, missed mates', f'{F("q.cls_found")} found by Classical and {F("q.net_found")} by Empyrean I; {F("q.re_short")} mates in {F("q.rule_short")} or less still missed', verdict('FAIL')],
        ['Simple mates', f'KQK {F("q.sm.KQK.nnue.mate")}, KRK {F("q.sm.KRK.nnue.mate")}, KBBK {F("q.sm.KBBK.nnue.mate")}, KBNK {F("q.sm.KBNK.nnue.mate")} of {F("q.sm.n")}', verdict('FAIL')],
        ['Endgame assessment', f'wins kept {F("q.eg.nnue.win")} of {F("q.eg.nnue.win_n")} against {F("q.eg.classical.win")} for Classical', verdict('FAIL')],
        ['Four threads', f'{F("q.threads")} of {F("q.threads_n")} searches without error, illegal move or desync', verdict('PASS')],
        ['KPK compatibility, step 3 on the unmerged branch', 'registered checks failed for the approved variant and by more for the draws-only variant', verdict('FAIL')],
        ['Speed and memory on native Windows', F('q.speed_na') + ': the host preflight refused to start', verdict('NOT MEASURED')],
        [f'The {F("q.matches")} approved matches, at the time of this qualification', 'conditional on the earlier gates, so none was frozen or played on develop. The V8 candidate was measured in three matches afterwards (kind g), and those waive no failed gate', verdict('NOT PLAYED ON DEVELOP')],
    ]))
    A(fig_block('fig-f6-missed-mates', [
        ['Found by both', F('q.both')], ['Found by Classical only', F('q.cls_only')], ['Found by Empyrean I only', F('q.net_only')],
        ['Found by neither', F('q.neither')], ['Classical found in all', F('q.cls_found')], ['Empyrean I found in all', F('q.net_found')],
        [f'Classical-only mates found by Empyrean I at {F("q.rule_nodes")} nodes', F('q.re_found')],
        ['Still missed', F('q.re_missed')], [f'Still missed, mate in {F("q.rule_short")} or less', F('q.re_short')]],
        ['Positions', 'Count'], 'num1'))
    A(f'<p>For two of the four mates in {F("q.rule_short")} or less that Empyrean I missed at {F("q.rule_nodes")} nodes, a measurement with the engine\'s own counters showed '
      f'about {F("q.quies_about")} quiescence nodes for every main-search node ({F("q.quies1")} and {F("q.quies2")} in the two positions). '
      f'The follow-up investigation (kind e, below) shows that this ratio measures the {F("sm.quies_branch")} and is not a quiescence stall.</p>')
    rows = []
    for fam in ('KQK', 'KRK', 'KBBK', 'KBNK'):
        rows.append([fam, F(f'q.sm.{fam}.classical.mate'), F(f'q.sm.{fam}.classical.f50'), F(f'q.sm.{fam}.nnue.mate'), F(f'q.sm.{fam}.nnue.f50')])
    A(fig_block('fig-f7-simple-mates', rows, ['Ending', 'Classical mated', 'Classical, fifty-move rule', 'Empyrean I mated', 'Empyrean I, fifty-move rule'], 'num',
                note=f'<p class="sec">Positions per ending: {F("q.sm.n")}.</p>'))
    A('<h3>Endgame assessment</h3>')
    A(table(['Measure', 'Classical', 'Empyrean I'], [
        [f'First move correct ({F("q.eg.classical.tb")} positions with a verified outcome)', F('q.eg.classical.first'), F('q.eg.nnue.first')],
        [f'Wins kept (of {F("q.eg.nnue.win_n")})', F('q.eg.classical.win'), F('q.eg.nnue.win')],
        [f'Draws kept (of {F("q.eg.nnue.win_n")})', F('q.eg.classical.draw'), F('q.eg.nnue.draw')]], 'num2') +
      f'<p>Registered rule: outcomes no worse than Classical\'s by more than {F("q.endgame_rule")}. Empyrean I kept {F("q.eg.nnue.win")} wins against {F("q.eg.classical.win")}. {verdict("FAIL")}</p>')
    dr = V['q.dr.games']
    rows = [[str(g['round']), g['new_colour'], '+' + f'{g["peak_cp"] / 100:.2f}', str(g['peak_ply']), str(g['peak_pieces']), str(g['plies']),
             end_name(g['ending']), g['material_at_end'], g['class']] for g in dr]
    A(fig_block('fig-f8-drawn-games', rows, ['Game', 'Network colour', 'Peak', 'Peak ply', 'Pieces at peak', 'Plies', 'Ending', 'Material at end', 'Class'],
                'num', open_=False, note=f'<p class="sec">Rows copied unchanged from the record: {F("tbl.draws")}.</p>'))
    A('<h3>KPK on the unmerged branch</h3>')
    A(table(['Check', 'Develop, no KPK for the network', 'Bonus (approved variant)', 'Draws only'], [
        [f'Won KPK positions ({F("q.kpk.won_total")}) at or below 0 for the strong side', F('q.kpk.won_dev'), F('q.kpk.won_bonus'), F('q.kpk.won_dev')],
        [f'Pawn on the seventh, static score before above the score after promotion ({F("q.kpk.inv_n")} positions)', F('q.kpk.inv_dev'), F('q.kpk.inv_bonus'), F('q.kpk.inv_dev')],
        [f'KpkSearchTest cases over UCI, move assertions (of {F("q.kpk.moves_n")})', F('q.kpk.develop.move_ok'), F('q.kpk.bonus.move_ok'), F('q.kpk.drawsonly.move_ok')],
        [f'Same cases, score assertions (of {F("q.kpk.bonus.n")})', F('q.kpk.develop.score_ok'), F('q.kpk.bonus.score_ok'), F('q.kpk.drawsonly.score_ok')]], 'num3') +
      f'<p>One won position scores {F("q.kpk.neg")} for the strong side with the bonus. The registered compatibility check fails for both variants. '
      f'The owner accepted the qualification result and decided the point; the qualification plan records it as "{F("q.owner_kpk")}". Both variants are kept as diffs with the evidence, and develop has no KPK sharing for the network.</p>')
    # ---- kind e
    A('<h2 id="e">Kind (e): reliability investigations</h2><p class="lab">Record-only measurements, no behaviour change, no experiment run</p><div class="rule"></div>')
    A(f'<p>Three bounded investigations followed the qualification: why exact KPK conflicts with the network, whether Classical\'s mop-up knowledge can be reused, and why four short mates are missed. '
      f'They measured static scores and traced searches through the unchanged develop jar. Nothing in any build was changed, no experiment was run, no tablebase request was made and no match was played. '
      f'They are finished. They explain several failures and propose experiments. What became of the proposals is listed at the end of this section, and the changes that followed are kind (f). '
      f'A kind (e) result is an explanation of a failure, not a measure of strength.</p>')
    A('<h3>Bare-king endings</h3>')
    rows = []
    for d in range(7):
        r = [str(d)]
        for e in ENDINGS:
            r += [F(f'mu.{e}.net.{d}'), F(f'mu.{e}.cls.{d}')]
        rows.append(r)
    A(fig_block('fig-f9-mop-up', rows, ['Distance', 'KQK Empyrean I', 'KQK Classical', 'KRK Empyrean I', 'KRK Classical', 'KBBK Empyrean I', 'KBBK Classical', 'KBNK Empyrean I', 'KBNK Classical'],
                'num8', note=f'<p class="sec">Mean static score over {F("mu.KQK.n")} positions per ending. Distance is the defending king\'s distance from the centre.</p>'))
    A(f'<p>The network\'s own score gives the attacker no reason to drive the defending king to the edge, and in king and queen and in king and two bishops it gives a reason not to. '
      f'With bishop and knight it prefers the wrong corner: with the king in a corner the network scores {F("mu.wrong")} in the wrong one and {F("mu.right")} in the right one, {F("mu.gap")} higher. '
      f'That matches the failed simple mates, where every failed game ended by the fifty-move rule. Classical\'s whole evaluation rises toward the edge in all four endings. '
      f'Adding Classical\'s mop-up term unchanged to the network score does not reverse the gradient in the queen and two-bishop endings.</p>')
    A('<h3>Short mates</h3>')
    rows = []
    for pos, it, ev in SHORT_ROWS:
        nn, med, mn, mx, ge = V['att'][(pos, ev, it)]
        rows.append([pos, str(it), 'Empyrean I' if ev == 'network' else 'Classical', str(nn), str(med), str(mn), str(mx), str(ge)])
        F(f'sm.att.{pos}.{ev}.{it}')
    A(fig_block('fig-f10-short-mates', rows, ['Position', 'Iteration', 'Evaluator', 'Nodes', 'Median', 'Smallest', 'Largest', f'At {F("sm.razor1")} or more'], 'cols3',
                note='<p class="sec">Alpha minus the static evaluation, in centipawns, on white\'s depth 1 and 2 nodes of the mating line. Summary figures per row; per-node values are not in the records.</p>'))
    A(f'<p>In three of the four positions (<code>mates-438</code>, <code>mates-443</code>, <code>mates-704</code>) the network\'s static evaluation of the nodes on the mating line sits far below alpha, '
      f'at {F("sm.razor1")} or more at {F("sm.n_300")} of {F("sm.n_nodes")} nodes, so razoring (margins {F("sm.razor1")} and {F("sm.razor2")}) and late move pruning remove the mating line at shallow depth. '
      f'Classical\'s evaluation at the same kind of node is at most {F("sm.cls_max")} below alpha at the iteration where it finds the mate. The iteration in which the network does find the mate cannot finish its budget, '
      f'and a mate found in an unfinished iteration is not adopted. The fourth position (<code>mates-60</code>) is lost to reverse futility and null-move pruning in a zugzwang. '
      f'The quiescence ratio of about {F("q.quies_about")} nodes per main-search node measures the branching at the frontier of the main search.</p>')
    A(f'<p>Correction to the earlier reading of scale: measured on {F("sm.n_scale")} fixed positions, the network\'s static scores have a median ratio of {F("sm.ratio")} to Classical\'s (slope {F("sm.slope")}). '
      f'The figure of about {F("sm.old13")} that earlier text quoted is the ratio of two fitted logistic constants, a different quantity, and is not a scale difference of the scores. The share of drawn-game peaks below +3.90 therefore is not evidence of a scale difference either.</p>')
    A('<h3>KPK with the network</h3>')
    A(table(['Finding', 'Value'], [
        ['The one won position the bonus leaves below 0', f'the network scores {F("kpk.m436")}, plus the bonus {F("kpk.b400")}, gives {F("q.kpk.neg")}'],
        ['Promotion case root score, depth 4', f'{F("kpk.promo_dev")} on develop and {F("kpk.promo_bonus")} with the bonus: the network\'s own score of a queen ending, not a KPK score'],
        ['Network score from the pawn on the seventh to the queen ending after promotion', f'median rise of {F("kpk.rise")}; a bonus of {F("kpk.b400")} exceeds it in {F("q.kpk.inv_bonus")} of {F("q.kpk.inv_n")} cases'],
        ['Fixed score proposed in the investigation (superseded, see below)', f'draws score 0, wins score {F("kpk.base")} + {F("kpk.step")} x (rank - 2), instead of the network\'s score'],
        ['Its offline figures', f'{F("kpk.prop_won0")} won positions at or below 0, highest score {F("kpk.top")}, {F("kpk.prop_inv")} of {F("q.kpk.inv_n")} promotions inverted, {F("kpk.prop_adv0")} of {F("kpk.adv_n")} pawn steps not raising the score'],
    ]) + f'<p>The base {F("kpk.base")} is the smallest value above the registered thresholds of {F("kpk.thr")} in <code>KpkSearchTest</code>, which are not relaxed. '
         f'The score part of the promotion case cannot be reached by any KPK treatment, because it is decided by the network\'s queen endings.</p>')
    A('<h3>What became of the proposals</h3>')
    A(table(['Proposal', 'Outcome'], [
        ['Razoring off (existing switch <code>-Dvex.off=razoring</code>)', f'Run, in the razoring ablation on develop: {F("ra.dev_found")} mates found with razoring and {F("ra.found")} without at 1,000,000 nodes, and {F("ra.missed")} mates in 3 or less still missed against {F("ra.dev_missed")}. The change that followed is in kind (f).'],
        ['Fixed KPK score (KPK E1)', 'Superseded by Classical\'s evaluation in king and pawn against king on the network path, which keeps Classical\'s tested bound and exact table (kind f).'],
        ['Mop-up reuse (mop-up E1 and E2)', 'Became Classical\'s evaluation in every pawnless position where one side has only its king, on the network path (kind f).'],
        ['Mate distance pruning', 'Not run: it changes the search that Classical shares, and its strength could only be checked with an unapproved match.'],
    ]))
    # ---- kind f
    A('<h2 id="f">Kind (f): reliability fixes on an unmerged branch</h2><p class="lab">Registered gates re-run on candidate builds, no match played</p><div class="rule"></div>')
    A(f'<p>Two candidate builds on the local branch <code>fix/empyrean-reliability</code>, not merged at the time (the V8 candidate was merged later with the production pull request), were gated again with the registered rules unchanged. '
      f'Candidate A ({F("rf.cand_a")}) holds the packaging fixes and the endings scored by Classical on the network path. '
      f'Candidate C ({F("rf.cand_c")}) adds razoring switched off on the network path wherever the network scores the node. Bench to depth 13: {F("rf.bench_a")} nodes on A, {F("rf.bench_c")} on C, {F("rf.bench_cls")} on Classical and on every build of Classical.</p>')
    A('<ul><li>Endings scored by Classical on the network path: king and pawn against king and every pawnless position where one side has only its king. The set is closed under every move, so a search that starts inside it is Classical\'s search.</li>'
      '<li>Razoring off where the network scores the node, and kept wherever Classical scores it.</li>'
      '<li>Packaging: an explicit <code>EvalType=NNUE</code> never plays Classical, a named <code>EvalFile</code> that cannot be loaded ends the engine with status 2, and the bundled build checks that the network file is Empyrean I\'s.</li></ul>')
    A('<h3>Gates</h3>')
    rows = []
    for lab, sub, cells in gate_rows():
        rows.append([lab + ' (' + sub + ')'] + [(t + (' PASS' if ok is True else ' FAIL' if ok is False else '')) for t, ok in cells])
    A(fig_block('fig-f11-fix-gates', rows, ['Gate', 'Develop', 'Candidate A', 'Candidate C'], 'col234', note='<p class="sec">PASS and FAIL follow the registered rules. A cell without either has no verdict in the record, or was not run.</p>'))
    A('<h3>Counts behind the gates</h3>')
    rows = [
        ['Mates found at 1,000,000 nodes', F('rf.tac.cls'), F('q.net_found'), F('rf.tac.A.found'), F('rf.tac.C.found')],
        ['Mates in 3 or less still missed', '-', F('q.re_short'), F('rf.tac.A.missed'), F('rf.tac.C.missed')],
        ['Endgame assessment, wins kept of 9', F('q.eg.classical.win'), F('q.eg.nnue.win'), F('rf.eg.A.win'), F('rf.eg.C.win')],
        ['Step 4 peak working set, MiB more than Classical', '-', '+' + F('rf.s4.peak_dev') + ' (' + F('rf.dev_jar') + ')', 'not run', '+' + F('rf.s4.peak')],
    ]
    A(fig_block('fig-f12-fix-counts', rows, ['Measure', 'Classical', 'Develop', 'Candidate A', 'Candidate C'], 'num4',
                note=f'<p class="sec">Step 4 limit: {F("rf.s4.lim_peak")} MiB more.</p>'))
    A(f'<p>Two gates fail. The tactical gate fails on its own rule because {F("rf.tac.C.missed")} mates in 3 or less ({F("rf.tac.C.names")}) stay missed on C ({F("q.re_short")} on develop). '
      f'Candidate C finds {F("rf.tac.C.found")} of {F("rf.tac.known")} known mates at 1,000,000 nodes against Classical\'s {F("rf.tac.cls")}. '
      f'On those three positions a switch diagnostic found each mate at Classical\'s depth or below with {F("rf.rfp")} switched off; it is a diagnostic on positions chosen because they fail, not a fix, and nothing was changed. '
      f'The memory rule fails: the peak working set is {F("rf.s4.peak")} MiB above Classical\'s against a limit of {F("rf.s4.lim_peak")}, and develop\'s network path measures {F("rf.s4.peak_dev")}, so the failure is older than the fixes. '
      f'Its cause is not established. WSL diagnostics support the hypothesis that the vector code allocates before the JIT compiles it (an estimated {F("rf.vec_mb")} MB of allocation by estimated JFR weights), but WSL reproduces only about half of the native difference. The other three step 4 rules pass: time to depth {F("rf.s4.ratio")} against develop on the same {F("rf.s4.nodes")} nodes, network speed {F("rf.s4.nps")} of Classical\'s, start-up {F("rf.s4.start")} ms more.</p>')
    A(f'<p>No match was played on candidates A and C, so their playing strength is not measured. The +{F("m_c.elo")} Elo of the self-play match (kind c) was measured on develop\'s search and does not carry over. '
      f'A later candidate, V8, was measured in matches: see kind (g).</p>')
    A('<h3>V8: the output layer in the full engine, and the memory rule</h3>')
    A(f'<p>The V8 candidate (commit <code>{F("mem.v8_commit")}</code>) is candidate C ({F("mem.c_commit")}) with an output layer that sums each perspective in its own small method. Scores are bit-identical to C\'s. '
      f'That C build is not the {F("rf.cand_c")} of the gate matrix above, so its memory figure ({F("mem.c")}) is a separate measurement from the {F("rf.s4.peak")} recorded there. '
      f'It was on the branch of the production pull request {F("pr.prod")}, which was merged into develop as {F("pr.prod_sha")}. Four step 4 rules were run on it and on C in one session on native Windows. Three pass: network speed {F("v8.nps")} of Classical\'s, '
      f'start-up {F("v8.start")} ms more than Classical, and the repository time-to-depth gate {F("v8.gate")}; V8 reaches depth {F("nps.depth")} in {F("v8.vs_c")} of C\'s time. '
      f'The peak working set fails: {F("mem.v8")} MiB above Classical against a limit of {F("mem.lim")} MiB (candidate C: {F("mem.c")}). The rule is unchanged and the result stays failed. '
      f'The cost is fixed. The owner accepted it for optional use as a product trade-off on {AS_OF}; the registered rule stays failed.</p>')
    A(fig_block('fig-f13-memory-v8', [
        [f'Develop network path, jar {F("rf.dev_jar")}, an earlier session', F('rf.s4.peak_dev')],
        [f'Candidate C ({F("mem.c_commit")}), same session as V8', F('mem.c')],
        [f'V8 candidate ({F("mem.v8_commit")}), same session as C', F('mem.v8')],
        ['Limit of the registered rule, MiB', F('mem.lim')]],
        ['Build', 'MiB more than Classical at depth 13'], 'num1',
        note=f'<p class="sec">Medians of three runs. Absolute peaks, MiB: C {F("mem.c.nnue")} against Classical {F("mem.c.cls")}; V8 {F("mem.v8.nnue")} against Classical {F("mem.v8.cls")}.</p>'))
    # ---- kind g
    A('<h2 id="g">Kind (g): competitive measurements of the integrated V8 candidate</h2><p class="lab">Two parts that are never combined</p><div class="rule"></div>')
    A(f'<p>The candidate is the V8 build, commit <code>{F("g.commit")}</code>, with Empyrean I bundled, jar <code>{F("g.jar")}</code>. All three matches used this one jar. They were played as informational measurements '
      f'and waive neither the failed tactical gate nor the failed peak-memory rule. (g1) is a match against Vex\'s own evaluator and (g2) is a pair of matches against other engines. '
      f'The two parts differ in opponent, time control and openings and are shown on separate figures with no common axis.</p>')
    A('<h3>(g1) Self-play against Classical on the same jar</h3>')
    A(f'<p>{F("m_g.games")} games at {F("g.tc")}, one thread, one jar, one side as Empyrean I and one as Classical. This is relative to Vex\'s own evaluator and is not strength against other engines. '
      f'<strong>The match was void by its frozen check and is accepted through a documented protocol deviation.</strong> The frozen evaluator check replayed searches at Hash {F("g.h16")} while the match ran at Hash {F("g.h64")}, '
      f'and it failed ({F("g.fz_new")} and {F("g.fz_old")} of {F("g.n_search")} searches reproduced). The owner authorized acceptance if that mismatch was the sole cause and a corrected verification reproduced every required identity. '
      f'It did: the corrected check, run natively with the match\'s own command, options and Java runtime, reproduced {F("g.corr")} of {F("g.n_search")} searches for each side. The match was not repeated and the original verdict stays recorded.</p>')
    A(fig_block('fig-g1-internal', [
        ['V8 candidate against Classical, same jar', '+' + F('m_g.elo'), f'{F("m_g.elo_lo")} to {F("m_g.elo_hi")}',
         f'{F("m_g.wins")} / {F("m_g.draws")} / {F("m_g.losses")}', f'{F("m_g.score")} ({F("m_g.score_lo")} to {F("m_g.score_hi")})']],
        ['Match', 'Elo', '95% interval', 'Wins / draws / losses', 'Score, percent'], 'num2'))
    A(table(['Check of the 200 first moves', 'Reproduced, side as network', 'Reproduced, side as Classical', 'Result'], [
        [f'Frozen, replay at Hash {F("g.h16")} (match at Hash {F("g.h64")})', f'{F("g.fz_new")} of {F("g.n_search")}', f'{F("g.fz_old")} of {F("g.n_search")}', verdict('FAIL')],
        [f'Diagnostic, Hash {F("g.h64")}, other Java runtime', f'{F("g.diag")} of {F("g.n_search")}', f'{F("g.diag")} of {F("g.n_search")}', verdict('DIAGNOSTIC')],
        ['Corrected procedure, the match\'s own command, options and runtime, native', f'{F("g.corr")} of {F("g.n_search")}', f'{F("g.corr")} of {F("g.n_search")}', verdict('PASS')]]))
    A('<h3>(g2) External engines, paired with the v0.8.1 baselines</h3>')
    A(f'<p>{F("ex.engine1")} and {F("ex.engine2")}, {F("ex.x1.games")} games each at {F("ex.tc")}, one thread, {F("ex.x1.pairs")} colour-reversed opening pairs each, on the same openings, colours and seeds as the published baselines of {F("ex.base_date")}, '
      f'which were played by the {F("q.jar")} jar with Classical. The registered measure is the paired difference per opening. Both matches are valid and all {F("ex.x1.matched")} openings matched for each. '
      f'The registered rule over both opponents asks for a lower bound above zero, and it is met: {F("ex.both.d")} points per game over {F("ex.both.n")} pairs (interval {F("ex.both.d_lo")} to {F("ex.both.d_hi")}). '
      f'The gain holds for each opponent on its own.</p>')
    rows = []
    for tag, key, nm in EXT:
        rows.append([nm, f'{F(f"ex.{tag}.c.wins")} / {F(f"ex.{tag}.c.draws")} / {F(f"ex.{tag}.c.losses")}',
                     f'{F(f"ex.{tag}.c.score")} ({F(f"ex.{tag}.c.score_lo")} to {F(f"ex.{tag}.c.score_hi")})',
                     f'{F(f"ex.{tag}.b.wins")} / {F(f"ex.{tag}.b.draws")} / {F(f"ex.{tag}.b.losses")}',
                     f'{F(f"ex.{tag}.b.score")} ({F(f"ex.{tag}.b.score_lo")} to {F(f"ex.{tag}.b.score_hi")})',
                     f'{F(f"ex.{tag}.d")} ({F(f"ex.{tag}.d_lo")} to {F(f"ex.{tag}.d_hi")}), {F(f"ex.{tag}.pairs")} pairs'])
    rows.append(['Both opponents', '', '', '', '', f'{F("ex.both.d")} ({F("ex.both.d_lo")} to {F("ex.both.d_hi")}), {F("ex.both.n")} pairs'])
    A(fig_block('fig-g2-external', rows, ['Opponent', 'Candidate W / D / L', 'Candidate score (95% interval)', 'Baseline W / D / L', 'Baseline score (95% interval)', 'Paired difference per game (95% interval)'], ''))
    rows = []
    for tag, key, nm in EXT:
        rows.append([nm, f'{F(f"ex.{tag}.c.elo")} ({F(f"ex.{tag}.c.elo_lo")} to {F(f"ex.{tag}.c.elo_hi")})', f'{F(f"ex.{tag}.b.elo")} ({F(f"ex.{tag}.b.elo_lo")} to {F(f"ex.{tag}.b.elo_hi")})',
                     f'{F(f"ex.{tag}.white")}, {F(f"ex.{tag}.black")}'])
    A('<p>Elo of each match against its opponent, with its own interval, for reference. The two figures of one opponent come from different matches, so their difference is not reported and is not an improvement estimate. The paired difference above is.</p>')
    A(table(['Opponent', 'Candidate Elo (95% interval)', 'Baseline Elo (95% interval)', 'Candidate score with White, with Black'], rows))
    A(f'<p>What these matches do not show: a rating (two engines, one thread, {F("ex.tc")}), the strength of the network alone (the candidate is a later build than the baseline jar and also changes KPK and bare-king endings and razoring on the network path), '
      f'or a passed qualification. The candidate searches about {F("v8.nps")} of Classical\'s nodes per second, and equal-time matches include that cost.</p>')
    # ---- limits
    A('<h2 id="limits">What this report does not show</h2><ul>'
      f'<li>A rating, or strength against any engine other than {F("ex.engine1")} and {F("ex.engine2")}. Only the V8 candidate was measured against them (kind g2), {F("ex.x1.games")} games each at {F("ex.tc")} on one thread. The earlier matches (kinds a and c) are self-play only.</li>'
      '<li>Any Elo figure for a production build on develop or for the released jar. No match was played on develop, and none of these records is a match of the release jar. The matches of the V8 candidate (kind g) apply to its jar only and do not transfer to a changed build.</li>'
      '<li>Whether Empyrean I is stronger or weaker than the Leorik 3.0 network. The two matches are separate experiments.</li>'
      f'<li>Longer time controls, several threads, current develop for the matches (kinds a and c used the v0.8.1 jar; kind g used the V8 jar at {F("g.tc")} and {F("ex.tc")}), or the spread between training runs (one run, one seed, not bit-repeatable).</li>'
      '<li>The network\'s own contribution to the matches of kind (g): the candidate also changes razoring, KPK and bare-king endings and the selection logic, and the baseline jar is an earlier build.</li>'
      '<li>That the registered tactical gate or the peak-memory rule passed. Both failed and stay failed. The proposed replacement tactical thresholds were not approved, and the memory cost and the tactical weaknesses were accepted for optional use only.</li>'
      f'<li>Confidence intervals for quantities whose records carry none: absolute offline errors, loss curves, counts of positions and games, and node rates. Intervals are drawn only where a record has one; the Leorik error interval is transcribed from the report text.</li>'
      f'<li>The playing strength of candidates A and C. No match was played on either.</li>'
      f'<li>Whether the {F("rf.tac.C.missed")} mates in 3 or less still missed on C matter in games, and what any change to reverse futility pruning would cost in play.</li>'
      f'<li>A passing memory rule, or its cause (it fails for candidate C and for V8 alike). The warm-up hypothesis rests on WSL diagnostics, not on the native host\'s Java, and JFR allocation weights are estimates; the native measurements are the step 4 records.</li>'
      f'<li>Pawnless endings that cannot be won (two knights, bishops on one colour) are scored by Classical\'s mop-up term as if won, on both paths.</li>'
      f'<li>The share of the bare material count ({F("psd.material")}, static error) appears in the text of the direction report only and is not drawn.</li></ul>')
    # ---- records and index
    A('<h2 id="records">Records and hashes</h2><p>The generator refuses to run if a record differs from <code>records.manifest.json</code>.</p>')
    A(table(['Record', 'SHA-256', 'Used for'], [[f'<code>{r}</code>', f'<code>{sha(r)}</code>', d] for r, d, _ in RECORDS]))
    A('<h2 id="index">Number index</h2><p>Every number in the artifacts of this folder, with its record and location. Numbers read or computed from a data file are marked read or computed; numbers found in the text of a report are marked transcribed and were checked by the generator to occur at the stated line.</p>')
    A('@@INDEX@@')
    A('</main></body></html>\n')
    return '\n'.join(p)


def number_index():
    rows = []
    for k in sorted(USED):
        d, rec, loc, how = FACTS[k]
        arts = ', '.join(sorted(a for a in USED[k] if a != 'benchmark-report.html'))
        rows.append([f'<code>{esc(k)}</code>', esc(d), esc(arts), f'<code>{esc(rec)}</code>', esc(loc), how])
    return table(['Key', 'Value', 'Also used in', 'Record', 'Location', 'How'], rows).replace('<table>', '<table class="idx">', 1)


# ---------------------------------------------------------------- deck

DECK_OUT = 'deck/empyrean-research-and-results.html'
PDF_OUT = 'empyrean-research-and-results.pdf'
INPUTS = ['architecture.svg', 'roadmap.json', 'deck/slides.html', 'deck/deck.css']


def build_deck():
    CUR[0] = DECK_OUT
    css = (HERE / 'deck/deck.css').read_text(encoding='utf-8')
    body = fill((HERE / 'deck/slides.html').read_text(encoding='utf-8'), deck=True)
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Empyrean I: Research and Results</title>'
            f'<style>{css}</style></head><body>\n{body}\n</body></html>\n')


ARCH_CHECK = [
    ('e1.hf_positions', '{}'), ('e1.gb', '{}'), ('e1.files', '{} files'), ('e1.rev', 'revision {}'), ('fon.cc0', '{}'),
    ('fon.positions', '{}'), ('fon.holdout_rows', '{}'), ('net.bytes', '{} bytes'), ('net.sha', '{}'), ('net.in', '{} inputs per side to'),
    ('net.hidden', 'to {},'), ('net.qa', 'QA {}'), ('net.qb', 'QB {}'), ('net.scale', 'output scale {}'), ('fon.sb', '{} superbatches'),
    ('fon.batches', '{} batches of'), ('fon.bsize', 'of {}'), ('e1.prep', '{}'), ('e1.mem', '{} of memory'), ('fon.gpu', '{} in the run'),
    ('fon.cuda', 'CUDA {}'), ('fon.labelled', '{} positions'), ('fon.stockfish', '{} labels'), ('fon.parity', '{} of {} exact'),
    ('acc.ok', '{} of {} searches'), ('acc.desync', '{} desync reports'),
]


def check_architecture():
    CUR[0] = 'architecture.svg'
    svg = (HERE / 'architecture.svg').read_text(encoding='utf-8')
    for key, pat in ARCH_CHECK:
        v = F(key)
        needle = pat.replace('{}', v, 1)
        if key == 'fon.parity':
            needle = f'{v} of {v} exact'
        if key == 'acc.ok':
            needle = f'{v} of {F("acc.n")} searches'
        if needle not in svg:
            raise SystemExit(f'architecture.svg: "{needle}" (fact {key}) not found')
    for need in ('ON DEVELOP, IN v0.9.0', 'in the release jar', 'BundledNetwork', 'no GPU at run time', 'the default',
                 'bare-king endings to Classical', 'follows the', 'are on develop and in v0.9.0'):
        if need not in svg:
            raise SystemExit(f'architecture.svg: required text "{need}" missing')
    if 'Kpk.adjust' in svg:
        raise SystemExit('architecture.svg: Kpk.adjust must not appear (exact KPK on the network score was not taken to production)')
    for m in re.finditer(r'<text[^>]* x="([\d.]+)" y="([\d.]+)"', svg):
        vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg)
        if float(m.group(1)) > int(vb.group(1)) or float(m.group(2)) > int(vb.group(2)):
            raise SystemExit('architecture.svg: a text anchor lies outside the viewBox')


# ---------------------------------------------------------------- lints

ABS_PATH = re.compile(r'(?<![\w.:/-])/(home|Users|tmp|mnt|usr|var|etc|opt|root|c)/|[A-Za-z]:\\|(?<![\w])~[/]')
ENTITY = re.compile(r'&(?!amp;|lt;|gt;|quot;|apos;)[#\w]+;')


def lint(path, content, source=False):
    """source=True is for build.py itself, which names the patterns it searches for."""
    errs = []
    for i, ch in enumerate(content):
        if ord(ch) > 127:
            errs.append(f'non-ASCII character U+{ord(ch):04X} near "{content[max(0, i - 20):i + 20]}"')
            break
    if not source:
        if re.search(r'<script|javascript:|\bon(load|click|error)=', content, re.I):
            errs.append('script content')
        for m in re.finditer(r'https?://[^\s"\'<>)]+', content):
            if m.group(0) != 'http://www.w3.org/2000/svg':
                errs.append(f'external URL {m.group(0)}')
        if re.search(r'\b(href|src)\s*=\s*"(?!#)', content):
            errs.append('href or src that is not a fragment')
        if ENTITY.search(content):
            errs.append(f'entity {ENTITY.search(content).group(0)}')
        if ('{{' in content or '}}' in content) and not path.endswith(('slides.html', 'roadmap.json', 'README.md')):
            errs.append('unresolved placeholder')
    m = ABS_PATH.search(content)
    if m and not (source and re.match(r'[A-Za-z]:', m.group(0))):
        errs.append(f'absolute path: {m.group(0)}')
    text = re.sub(r'<style.*?</style>', ' ', content, flags=re.S)
    if source:
        text = re.sub(r'(?m)^\s*#.*$', '', text)
    if path.endswith('.md'):
        text = re.sub(r'(?m)^\|[-| ]+\|$', '', text)
    if path.endswith(('.svg', '.html')):
        text = re.sub(r'<[^>]+>', ' ', text)
    for m in re.finditer(r'-{2}', text):
        before = text[m.start() - 1] if m.start() else ' '
        after = text[m.end()] if m.end() < len(text) else ' '
        if before.isalnum() or before in '-_' or not after.islower():
            errs.append(f'double hyphen near "{text[max(0, m.start() - 15):m.end() + 15]}"')
            break
    return errs


# ---------------------------------------------------------------- manifest and main

def manifest_text(outs, old):
    m = {
        'as_of': AS_OF,
        'note': 'Record hashes are verified before every build. Outputs are regenerated byte for byte. The PDF is printed from the resolved deck and is not byte-reproducible.',
        'records': [{'path': p, 'sha256': sha(p), 'provides': d, 'use': k} for p, d, k in RECORDS],
        'sources': [{'path': OUT + s, 'sha256': hashlib.sha256((HERE / s).read_bytes()).hexdigest()} for s in INPUTS],
        'outputs': [{'path': OUT + p, 'sha256': hashlib.sha256(c.encode('utf-8')).hexdigest()} for p, c in sorted(outs.items())],
        'pdf': old.get('pdf') if old else None,
    }
    return json.dumps(m, indent=2) + '\n'


def generate():
    build_facts()
    USED.clear()
    outs = {}
    for name in FIGS:
        CUR[0] = f'figures/{name}.svg'
        outs[f'figures/{name}.svg'] = render_fig(name)
    CUR[0] = 'roadmap.svg'
    lint_roadmap()
    outs['roadmap.svg'] = build_roadmap()
    ROADMAP_SVG[0] = build_roadmap(compact=True)
    check_architecture()
    outs[DECK_OUT] = build_deck()
    rep = build_report()
    outs['benchmark-report.html'] = rep.replace('@@INDEX@@', number_index())
    return outs


def load_manifest():
    p = HERE / 'records.manifest.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None


def verify_records(update):
    old = load_manifest()
    changed = []
    if old is None:
        if not update:
            raise SystemExit('records.manifest.json is missing: run python build.py --update-manifest once')
        return old
    have = {r['path']: r['sha256'] for r in old['records']}
    for p, _, _ in RECORDS:
        if have.get(p) != sha(p):
            changed.append(p)
    if changed and not update:
        raise SystemExit('record hash differs from the manifest (run with --update-manifest to accept):\n  ' + '\n  '.join(changed))
    for p in changed:
        print('record changed:', p)
    return old


def chrome_binary(arg):
    import os
    b = arg or os.environ.get('VEX_CHROMIUM')
    if not b:
        raise SystemExit('--pdf needs --chromium PATH or the VEX_CHROMIUM variable')
    return b


def print_pdf(chrome, outs):
    deck = HERE / DECK_OUT
    pdf = HERE / PDF_OUT
    ver = subprocess.run([chrome, '--version'], capture_output=True, text=True).stdout.strip()
    subprocess.run([chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer',
                    f'--print-to-pdf={pdf}', deck.as_uri()], capture_output=True, timeout=180, check=True)
    pages = len(re.findall(rb'/Type\s*/Page\b', pdf.read_bytes()))
    return {'source': OUT + DECK_OUT, 'source_sha256': hashlib.sha256(outs[DECK_OUT].encode('utf-8')).hexdigest(),
            'chromium': ver, 'pages': pages, 'file': OUT + PDF_OUT}


def evidence_markdown():
    lines = ['| Number | Artifact | Record | Location | How |', '|' + '-|' * 5]
    for k in sorted(USED):
        d, rec, loc, how = FACTS[k]
        arts = ', '.join(sorted(USED[k]))
        lines.append(f'| {d} | {arts} | {rec} | {loc} | {how} |')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--update-manifest', action='store_true')
    ap.add_argument('--pdf', action='store_true')
    ap.add_argument('--chromium')
    ap.add_argument('--evidence', action='store_true')
    a = ap.parse_args()
    old = verify_records(a.update_manifest)
    outs = generate()
    problems = []
    for p, c in sorted(outs.items()):
        problems += [f'{p}: {e}' for e in lint(p, c)]
    for s in INPUTS + ['README.md', 'build.py']:
        f = HERE / s
        if f.exists():
            problems += [f'{s}: {e}' for e in lint(s, f.read_text(encoding='utf-8'), source=(s == 'build.py'))]
    if problems:
        print('\n'.join(problems))
        raise SystemExit(1)
    outs['records.manifest.json'] = manifest_text({k: v for k, v in outs.items()}, old)
    if a.evidence:
        print(evidence_markdown())
        return
    if a.check:
        bad = []
        for p, c in sorted(outs.items()):
            f = HERE / p
            if not f.exists() or f.read_text(encoding='utf-8') != c:
                bad.append(p)
        pdf = load_manifest().get('pdf') if (HERE / 'records.manifest.json').exists() else None
        if not pdf or not (HERE / PDF_OUT).exists():
            bad.append(PDF_OUT + ' (missing or not recorded)')
        elif pdf['source_sha256'] != hashlib.sha256(outs[DECK_OUT].encode('utf-8')).hexdigest():
            bad.append(PDF_OUT + ' (printed from an older deck)')
        if bad:
            print('out of date:\n  ' + '\n  '.join(bad))
            raise SystemExit(1)
        print(f'ok: {len(outs)} generated files match, records match the manifest')
        return
    for p, c in outs.items():
        f = HERE / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(c, encoding='utf-8', newline='\n')
    if a.pdf:
        pdf = print_pdf(chrome_binary(a.chromium), outs)
        m = json.loads(outs['records.manifest.json'])
        m['pdf'] = pdf
        (HERE / 'records.manifest.json').write_text(json.dumps(m, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'wrote {len(outs)} files')


if __name__ == '__main__':
    main()

