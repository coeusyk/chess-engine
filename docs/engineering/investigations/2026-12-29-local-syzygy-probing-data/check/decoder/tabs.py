import re, sys
c = open(sys.argv[1]).read()
j = open(sys.argv[2]).read()
def nums(text, start):
    i = text.index("{", text.index("=", start))
    depth = 0
    for k in range(i, len(text)):
        depth += (text[k] == "{") - (text[k] == "}")
        if depth == 0:
            body = re.sub(r"//.*", "", text[i:k + 1])
            return [int(x, 0) for x in re.findall(r"-?(?:0x[0-9a-fA-F]+|\d+)", body)]
def cget(name):
    return nums(c, re.search(r"static const \w+ %s\[" % name, c).start())
def jget(name):
    return nums(j, re.search(r"static final int\[\](\[\])? %s =" % name, j).start())
for cn, jn, take in (("OffDiag", "OFF_DIAG", None), ("Triangle", "TRIANGLE", None), ("FlipDiag", "FLIP_DIAG", None),
                     ("Lower", "LOWER", None), ("Diag", "DIAG", None), ("Flap", "FLAP", 64), ("PawnTwist", "PAWN_TWIST", 64),
                     ("KKIdx", "KK_INDEX", None), ("FileToFile", "FILE_TO_FILE", None), ("WdlToMap", "WDL_TO_MAP", None),
                     ("PAFlags", "PA_FLAGS", None)):
    a, b = cget(cn), jget(jn)
    if take:
        a = a[:take]
    print(jn, len(b), "same" if a == b else "DIFFERENT")
