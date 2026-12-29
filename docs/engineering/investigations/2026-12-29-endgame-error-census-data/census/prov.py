#!/usr/bin/env python3
"""For every committed PGN, find the nearest provenance/arguments file and print engine
identity fields, engine options and adjudication arguments."""
import json, os, subprocess, re
WT='@WORK@/wt/d'
files=[f for f in subprocess.check_output(['git','-C',WT,'ls-files','*.pgn','*.pgn.gz']).decode().split('\n') if f]
seen=set()
for f in files:
    d=os.path.dirname(f)
    key=re.sub(r'iter-\d+-attempt-\d+','iter-*',re.sub(r'segments/\d+-attempt-\d+','segments/*',d))
    if key in seen: continue
    seen.add(key)
    out={'dir':key}
    for cand in ('provenance.json','arguments.json','arguments.scrubbed.json','run.json','manifest.json','config.json'):
        for base in (d, os.path.dirname(d)):
            p=f'{WT}/{base}/{cand}'
            if os.path.exists(p) and cand not in out:
                try: j=json.load(open(p,encoding='utf-8-sig'))
                except Exception as e: out[cand]=f'ERR {e}'; continue
                if isinstance(j,dict):
                    keep={k:j[k] for k in ('engines','parameters','files','new_options','old_options','tc','new','old','candidate','baseline','reference','adjudication','options','candidate_jar','baseline_jar','arms') if k in j}
                    for k in ('argument_array','arguments','Arguments'):
                        if k in j:
                            a=j[k]; a=a if isinstance(a,list) else [a]
                            keep[k]=' '.join(str(x) for x in a if re.search(r'option\.|^-resign|^-draw|movecount|score=|movenumber|twosided|^tc=|name=|^arg=.*\.jar|-tb|maxmoves|^cmd=',str(x)))
                    out[cand]=keep or list(j.keys())
                else: out[cand]=str(type(j))
    print(json.dumps(out))
