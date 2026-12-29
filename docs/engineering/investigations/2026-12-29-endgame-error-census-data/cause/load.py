import json, glob
def results(*dirs):
    res = {}
    for d in dirs:
        for f in glob.glob(d + '/*.jsonl'):
            for l in open(f):
                r = json.loads(l); res[r['key']] = r
    return res
def verdict(d, move):
    """'progress' (keeps and, for a win, makes DTZ progress), 'keep' (won position: keeps without progress), 'lose'."""
    if move not in d['keep']:
        return 'lose'
    if d['before'] == 1 and move not in d['progress']:
        return 'keep'
    return 'progress'
