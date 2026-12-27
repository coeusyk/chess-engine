"""behaviour591.py BEHAVIOUR_CHECK.py JAR NETWORK CUTS_IN STOCKFISH POSITIONS OUT.jsonl THREADS
The record's behaviour check, run with a thread count and one more fault: a bound answer in a nodes or infinite search."""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("behaviour_check", sys.argv[1])
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
threads = sys.argv.pop()
sys.argv.pop(1)

one, say = check.one, check.Engine.say


def say_with_threads(engine, line):
    say(engine, line)
    if line == "uci":
        say(engine, "setoption name Threads value " + threads)


def one_without_bounds_off_the_clock(engine, oracle, fen, kind, amount):
    run = one(engine, oracle, fen, kind, amount)
    if run["bound"] and kind in ("nodes", "infinite"):
        run["faults"].append("bound answer without a clock")
    return run


check.Engine.say = say_with_threads
check.one = one_without_bounds_off_the_clock
print("threads", threads)
check.main()
