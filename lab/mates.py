"""One shard of the registered known-mate set at a chosen node limit.
python3 mates.py STEP1.py JAR NETWORK MATES.tsv EVAL I N NODES OUT.jsonl (node-limited, so shards equal the whole run)."""
import importlib.util
import sys

step1, jar, net, mates, ev, i, n, nodes, out = sys.argv[1:10]
spec = importlib.util.spec_from_file_location("step1", step1)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.EVALS = (ev,)
everything = m.tactical_positions
m.tactical_positions = lambda x: everything(x)[int(i)::int(n)]
m.tactics(jar, net, mates, out, int(nodes))
