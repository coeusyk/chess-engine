"""fixed_count_match.py without score adjudication. The launcher file itself is unchanged; only its argument list loses `-resign` and `-draw`.

The two evaluators print centipawns on scales that were fitted to each other and not proven equal, so no game may end on a printed score.
"""
import importlib.util
import pathlib
import sys

path = pathlib.Path(__file__).resolve().parent / "fixed_count_match.py"
spec = importlib.util.spec_from_file_location("fixed_count_match", path)
fcm = importlib.util.module_from_spec(spec)
sys.modules["fixed_count_match"] = fcm
spec.loader.exec_module(fcm)
original = fcm.build_arguments


def build_arguments(*args, **kwargs):
    a = original(*args, **kwargs)
    for group in (["-resign", "movecount=5", "score=400"], ["-draw", "movenumber=40", "movecount=8", "score=10"]):
        i = a.index(group[0])
        assert a[i:i + len(group)] == group, a[i:i + len(group)]
        del a[i:i + len(group)]
    assert not {"-resign", "-draw", "-maxmoves", "-sprt", "-tb"} & set(a)
    return a


fcm.build_arguments = build_arguments
if __name__ == "__main__":
    sys.exit(fcm.main())
