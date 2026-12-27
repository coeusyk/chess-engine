"""Bytecode of the make and unmake path in both jars: python3 bytecode.py BASE.jar CAND.jar
Constant pool numbers and offsets are removed, so only changed instructions show in the diff."""
import difflib
import re
import subprocess
import sys

CLASS = "coeusyk.game.chess.core.models.Board"
METHODS = ("public void makeMove(int);", "public void unmakeMove();", "public boolean isRepetitionDraw();",
           "public coeusyk.game.chess.core.models.Board$NullMoveState makeNullMove();")


def methods(jar):
    text = subprocess.run(["javap", "-c", "-p", "-cp", jar, CLASS], capture_output=True, text=True, check=True).stdout
    out = {}
    for block in text.split("\n\n"):
        head = block.strip().split("\n")[0]
        if head in METHODS:
            code = [m for line in block.split("\n") if (m := re.match(r"\s+(\d+): (.*)", line))]
            body = [re.sub(r"#\d+(, +\d+)?", "#", re.sub(r"^(\S*(if|goto)\S*)\s+\d+$", r"\1 L", m[2])) for m in code]
            out[head] = (int(code[-1][1]) + 1, [re.sub(r"\s+", " ", x) for x in body])
    return out


base, cand = methods(sys.argv[1]), methods(sys.argv[2])
for name in METHODS:
    (bs, b), (cs, c) = base[name], cand[name]
    print(f"{name} bytes {bs} -> {cs}, instructions {len(b)} -> {len(c)}, identical {b == c}")
    for line in difflib.unified_diff(b, c, lineterm="", n=4):
        print("   ", line)
