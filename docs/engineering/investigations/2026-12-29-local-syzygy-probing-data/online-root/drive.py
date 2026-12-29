import subprocess, sys, time, threading, queue
JAVA = ["java","--add-modules","jdk.incubator.vector","-cp"]
W = "@WORK@/work/rootfix"
class E:
    def __init__(s, which, mode="on", port=18771):
        s.p = subprocess.Popen(JAVA+[f"{W}/java/{which}:{W}/jars/{which}.jar","Launch",f"http://127.0.0.1:{port}/standard",mode],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        s.q = queue.Queue()
        threading.Thread(target=lambda:[s.q.put(l.strip()) for l in s.p.stdout], daemon=True).start()
        s.send("uci"); s.until("uciok"); s.send("isready"); s.until("readyok")
    def send(s, c): s.p.stdin.write(c+"\n"); s.p.stdin.flush()
    def until(s, pre, timeout=20):
        got=[]; end=time.time()+timeout
        while time.time()<end:
            try: l=s.q.get(timeout=max(0.01,end-time.time()))
            except queue.Empty: break
            got.append(l)
            if l.startswith(pre): return got, True
        return got, False
    def go(s, pos, go, timeout=10):
        s.send(pos); s.send(go); t=time.time()
        got, ok = s.until("bestmove", timeout)
        el=time.time()-t
        if not ok:
            s.send("stop"); g2,_=s.until("bestmove"); got+=g2
        infos=[l for l in got if l.startswith("info depth")]
        last = infos[-1] if infos else ""
        import re
        sc = re.search(r"score (\w+ -?\d+)", last); d=re.search(r"depth (\d+)", last); pv=re.search(r" pv (.*)$", last)
        return f"{'ended' if ok else 'ONLY-AFTER-STOP'} {el:.2f}s infos={len(infos)} depth={d and d[1]} {sc and sc[1]} pv={pv and pv[1][:30]} :: {got[-1] if got else None}"
    def quit(s):
        s.send("quit")
        try: s.p.wait(5)
        except Exception: s.p.kill()
