"""Input of Cases.java: every position pinned in FailHighAnswerTest at many node budgets."""
import pathlib
import re

text = pathlib.Path("engine-core/src/test/java/coeusyk/game/chess/core/search/FailHighAnswerTest.java").read_text()
cuts = re.findall(r'new Cut\((true|false),\s*"([^"]+)",\s*([\d_]+)', text)
seen = set()
for nnue, fen, budget in cuts:
    if (nnue, fen) in seen:
        continue
    seen.add((nnue, fen))
    small = int(budget.replace("_", "")) <= 2000
    budgets = range(150, 6000, 9) if small else [int(3000 * 1.025 ** i) for i in range(180)]
    for b in budgets:
        print("nnue" if nnue == "true" else "classical", f"pin-{len(seen)}", b, fen, sep="\t")
