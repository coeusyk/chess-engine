import sys, json, time, chess, chess.syzygy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
tb = chess.syzygy.Tablebase()
for d in sys.argv[2:]:
    tb.add_directory(d)
ORDER = ["loss","unknown","syzygy-loss","maybe-loss","blessed-loss","draw","cursed-win","maybe-win","syzygy-win","win"]
NEG = {"loss":"win","unknown":"unknown","syzygy-loss":"syzygy-win","maybe-loss":"maybe-win","blessed-loss":"cursed-win",
       "draw":"draw","cursed-win":"blessed-loss","maybe-win":"maybe-loss","syzygy-win":"syzygy-loss","win":"loss"}
LOG = []
def dtz_of(b):
    if b.castling_rights: return None
    if b.is_checkmate(): return -1
    if b.is_stalemate() or b.is_insufficient_material(): return 0
    try: return tb.probe_dtz(b)
    except Exception: return None
def cat(b, before):
    d = dtz_of(b)
    if b.is_stalemate() or b.is_insufficient_material() or d == 0: return "draw", d
    if b.is_checkmate(): return ("loss" if before < 100 else "blessed-loss"), d
    if d is None: return "unknown", d
    if before >= 100: return ("blessed-loss" if d < 0 else "cursed-win"), d
    n = abs(d) + b.halfmove_clock
    s = "win" if d > 0 else "loss"
    if n <= 99: return s, d
    if n == 100: return "syzygy-" + s, d
    return ("cursed-win" if d > 0 else "blessed-loss"), d
def answer(fen):
    b = chess.Board(fen)
    moves = []
    for m in b.legal_moves:
        cap = b.piece_type_at(m.to_square) if b.is_capture(m) else None
        zero = b.is_zeroing(m)
        c = b.copy(stack=False); c.push(m)
        k, d = cat(c, b.halfmove_clock)
        key = (ORDER.index(k), not c.is_checkmate(), not c.is_stalemate(), not c.is_insufficient_material(),
               zero ^ (k not in ("win","syzygy-win","cursed-win","maybe-win")), -(d or 0), -(cap or 0), -(m.promotion or 0))
        moves.append((key, {"uci": m.uci(), "category": k, "dtz": d}))
    moves.sort(key=lambda x: x[0])
    root = NEG[moves[0][1]["category"]] if moves else "draw"
    return {"checkmate": b.is_checkmate(), "dtz": dtz_of(b), "category": root, "moves": [m for _, m in moves]}
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(0.4)
        fen = urlparse(self.path).query[4:].replace("_", " ")
        body = json.dumps(answer(fen), separators=(",", ":")).encode()
        self.send_response(200); self.send_header("Content-Type","application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
