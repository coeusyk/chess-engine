#!/usr/bin/env python3
"""Run sets and engine identities, taken from the provenance.json / MANIFEST.md of each record folder."""
import re
INV = 'docs/engineering/investigations/'
def b(src, sha, ev): return f'{src} (jar {sha}), {ev}'
CL = 'Classical (set explicitly)'
CLD = 'Classical (default, EvalType not set)'
# prefix -> (set label, NEW identity, OLD identity, adjudication note)
RUNS = [
 (INV+'2026-12-08-pv-node-tt-sprt-data', 'pv-node-tt-sprt', b('54584ea (PR 453)','286e1d0e',CLD), b('develop 6bce67d','a729c68a',CLD)),
 (INV+'2026-12-08-spsa-defect-confirmation-data', 'spsa-defect-confirm', b('develop 9007e11 v0.7.0, SPSA start vector','02b2c2d8',CLD), b('develop 9007e11, production params','02b2c2d8',CLD)),
 (INV+'2026-12-08-spsa-null-match-data', 'spsa-null', b('develop 88bbe92, production params','7e01e952',CLD), b('develop 88bbe92, production params','7e01e952',CLD)),
 (INV+'2026-12-09-cumulative-release-sprt-v070-data', 'cumulative-sprt-v070', b('develop c2ea26d','fd708479',CL), b('release v0.7.0','6897300d',CL)),
 (INV+'2026-12-09-spsa-end-match-data', 'spsa-end', b('develop 9007e11, SPSA final vector','02b2c2d8',CLD), b('develop 9007e11, production params','02b2c2d8',CLD)),
 (INV+'2026-12-09-spsa-recovery-loop-data', 'spsa-recovery-loop', b('develop 9007e11, SPSA plus vector','02b2c2d8',CLD), b('develop 9007e11, SPSA minus vector','02b2c2d8',CLD)),
 (INV+'2026-12-10-spsa-480-production-data', 'spsa-480', b('79edf3b, SPSA plus vector','eb693075',CLD), b('79edf3b, SPSA minus vector','eb693075',CLD)),
 (INV+'2026-12-11-eval-candidates-screen-data/470', 'screen-470', b('fd7cd04 (PR 470)','d3119ca0',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-11-eval-candidates-screen-data/472', 'screen-472', b('a5cbf85 (PR 472)','5dafef29',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-11-eval-candidates-screen-data/475', 'screen-475', b('7c1570d (PR 475)','5f2cd96f',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-15-release-081-qualification-data/ltc-475', 'ltc-475', b('7c1570d (PR 475)','5f2cd96f',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-15-release-081-qualification-data/release-081', 'release-081-sprt', b('v0.8.1 candidate bfc4afe','fd9e0884',CL), b('release v0.8.0','d14ddf35',CL)),
 (INV+'2026-12-15-release-081-qualification-data/sprt-475-20261212', 'sprt-475-20261212', b('7c1570d (PR 475)','5f2cd96f',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-15-release-081-qualification-data/sprt-475-20261213', 'sprt-475-20261213', b('7c1570d (PR 475)','5f2cd96f',CL), b('develop 51a56af','316641ab',CL)),
 (INV+'2026-12-15-segmented-sprt-drill-data', 'segmented-drill', b('release v0.8.1','360c6b38',CLD), b('release v0.8.1','360c6b38',CLD)),
 (INV+'2026-12-15-stage0-preclop-data', 'stage0-preclop', b('v0.8.1 with parameter file','360c6b38',CL), b('release v0.8.1','360c6b38',CL)),
 (INV+'2026-12-15-vex-time-odds-data', 'time-odds', b('release v0.8.1','360c6b38',CL), b('release v0.8.1','360c6b38',CL)),
 (INV+'2026-12-25-mate-verification-data/desktop/run-classical', 'mate-verify-classical', b('mate-verify (71519539/90e9bc54)','850a4d87',CL), b('develop 722c336a','e0ebee3c',CL)),
 (INV+'2026-12-25-mate-verification-data/desktop/run-empyrean', 'mate-verify-empyrean', b('mate-verify (71519539/90e9bc54)','850a4d87','NNUE Empyrean I'), b('develop 722c336a','e0ebee3c','NNUE Empyrean I')),
 ('tools/results/p17-4', 'p17-4-sprt', b('f9b152ca (PVS experiment)','0399b3d8','evaluator of the time (no NNUE option)'), b('ebe513ea','ef9c7911','evaluator of the time (no NNUE option)')),
 ('tools/results/phase21-stage6', 'phase21-stage6', b('e90d3d4f','4018a032',CL), b('d3a56ffa','b54ed03d',CL)),
 ('tools/tests/fixtures/pgn_pipeline', 'fixture-pgn-pipeline', None, None),
 ('tools/tests/fixtures', 'test-fixtures', 'test fixture', 'test fixture'),
 (INV+'2026-11-27-manual-games', 'manual-2026-11-27', None, None),
 (INV+'2026-12-05-manual-games', 'manual-2026-12-05', None, None),
]
def run_of(path):
    for pre, label, new, old in RUNS:
        if path.startswith(pre):
            return label, new, old
    raise KeyError(path)
def identity(path, name):
    label, new, old = run_of(path)
    if name == 'NEW' and new: return new
    if name == 'OLD' and old: return old
    if name == 'Vex':
        if label == 'manual-2026-11-27': return 'Vex demo jar 3496281 (bcb6e395), Classical'
        if label == 'manual-2026-12-05': return 'vex-2ac3edc (b7ab3022), Classical'
        if label == 'fixture-pgn-pipeline': return 'Vex (version not recorded in the fixture)'
    if name.startswith('Operator for'): return 'external Chess.com bot, moves relayed by hand'
    if name.startswith('Stockfish'): return name
    return name
