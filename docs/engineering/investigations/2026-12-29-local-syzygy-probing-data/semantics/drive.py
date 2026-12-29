"""Drive a UCI process: drive.py LAUNCH_ARGS_FILE ... commands from stdin, 'sleep N' pauses, echoes output with times."""
import subprocess, sys, threading, time

cmd = sys.argv[1:]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
start = time.time()

def pump():
    for line in p.stdout:
        line = line.rstrip()
        if line.startswith(("info", "bestmove", "readyok", ">")):
            print(f"  [{time.time()-start:6.2f}s] {line}", flush=True)

t = threading.Thread(target=pump, daemon=True)
t.start()
for line in sys.stdin:
    line = line.strip()
    if line.startswith("sleep "):
        time.sleep(float(line.split()[1]))
        continue
    if line == "waitbest":
        time.sleep(0.2)
        continue
    print(f"  [{time.time()-start:6.2f}s] > {line}", flush=True)
    p.stdin.write(line + "\n")
    p.stdin.flush()
p.stdin.close()
p.wait(timeout=60)
t.join(timeout=5)
