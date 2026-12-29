import coeusyk.game.chess.core.models.*; import coeusyk.game.chess.core.movegen.MovesGenerator; import java.util.*;
/** Random UCI sessions for the comparison of a continued and a replayed board. Args: seed, steps, network file, table folder. Lines "#kind" name what follows. */
public class Streams {
  static Random r; static StringBuilder out = new StringBuilder(); static Map<String,Integer> n = new TreeMap<>();
  static String[] FENS = {"startpos", "fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "fen 8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "fen r3k2r/6P1/8/8/5p2/8/4P1p1/R3K2R w KQkq - 3 40",
    "fen 8/8/8/8/8/3k4/3p4/3K1R2 w - - 92 120", "fen 4k3/8/8/8/8/8/4P3/4K2R w K - 0 1", "fen 8/8/4k3/8/2R5/4K3/8/7r b - - 88 90", "fen rnbqkb1r/pp1p1ppp/4pn2/2pP4/2P5/2N5/PP2PPPP/R1BQKBNR w KQkq c6 0 4"};
  static void s(String kind, String line) { n.merge(kind, 1, Integer::sum); out.append(line).append('\n'); }
  static Board board(String f) { return f.equals("startpos") ? new Board() : new Board(f.substring(4)); }
  static String name(Move m) throws Exception { var x = Class.forName("coeusyk.game.chess.uci.UciApplication").getDeclaredMethod("moveToUci", Move.class); x.setAccessible(true); return (String) x.invoke(null, m); }
  static Board play(String f, List<String> ms) throws Exception { Board b = board(f); for (String u : ms) for (Move m : legal(b)) if (name(m).equals(u)) { b.makeMove(m); break; } return b; }
  static List<Move> legal(Board b) { return new MovesGenerator(b).getActiveMoves(b.getActiveColor()); }
  static void grow(String f, List<String> ms, int k) throws Exception { Board b = play(f, ms);
    for (int i = 0; i < k; i++) { List<Move> l = legal(b); if (l.isEmpty()) return; Move m = null;
      if (ms.size() >= 2 && r.nextInt(100) < 45) { String p = ms.get(ms.size() - 2), back = p.substring(2, 4) + p.substring(0, 2); for (Move x : l) if (name(x).equals(back)) m = x; } // back and forth, for repetitions
      if (m == null) m = l.get(r.nextInt(l.size())); ms.add(name(m)); b.makeMove(m); } }
  public static void main(String[] a) throws Exception { r = new Random(Long.parseLong(a[0])); String f = FENS[0]; List<String> ms = new ArrayList<>(); int rep = 0, fifty = 0, longest = 0;
    s("option", "setoption name EvalFile value " + a[2]);
    for (int i = 0; i < Integer.parseInt(a[1]); i++) { int d = r.nextInt(100); String kind = "continue";
      if (d < 58) grow(f, ms, 1 + r.nextInt(3)); else if (d < 63) kind = "same again";
      else if (d < 71 && ms.size() > 3) { kind = "take back"; ms = new ArrayList<>(ms.subList(0, ms.size() - 1 - r.nextInt(3))); }
      else if (d < 81 && ms.size() > 3) { kind = "diverge"; ms = new ArrayList<>(ms.subList(0, ms.size() - 1 - r.nextInt(3))); grow(f, ms, 1 + r.nextInt(5)); }
      else if (d < 86) { kind = "new game"; s(kind, "ucinewgame"); if (r.nextBoolean()) { f = FENS[r.nextInt(FENS.length)]; ms = new ArrayList<>(); grow(f, ms, r.nextInt(6)); } }
      else if (d < 92) { kind = "other start, no ucinewgame"; f = FENS[r.nextInt(FENS.length)]; ms = new ArrayList<>(); grow(f, ms, r.nextInt(8)); } else grow(f, ms, 2);
      if (legal(play(f, ms)).isEmpty()) { ms = new ArrayList<>(ms.subList(0, Math.max(0, ms.size() - 2))); }
      String sep = r.nextInt(12) == 0 ? "  " : " ", p = "position " + f + (ms.isEmpty() ? "" : " moves" + sep + String.join(" ", ms)); s(kind, p); longest = Math.max(longest, ms.size());
      int e = r.nextInt(100); if (e < 4) s("illegal move at the end", p + (ms.isEmpty() ? " moves" : "") + " a1a1 e2e4"); else if (e < 6) s("refused position", "position fen 8/8/8/8/8/8/8/8 w - - 0 1"); else if (e < 8) s("refused position", "position fen nonsense");
      Board b = play(f, ms); if (b.isRepetitionDraw() || b.isThreefoldRepetition()) rep++; if (b.getHalfmoveClock() >= 80) fifty++;
      if (r.nextInt(100) < 22) { String[] o = {"EvalType value NNUE", "EvalType value Classical", "Hash value 8", "Hash value 16", "PawnHashSize value 2", "MultiPV value 3", "MultiPV value 1", "Contempt value 40", "Contempt value 0", "SyzygyPath value " + a[3], "SyzygyPath value <empty>", "Threads value 2\nsetoption name Threads value 1", "MoveOverhead value 30", "Syzygy50MoveRule value false", "Syzygy50MoveRule value true"}; s("option", "setoption name " + o[r.nextInt(o.length)]); }
      int g = r.nextInt(100); if (g < 40) s("go depth", "go depth " + (3 + r.nextInt(4))); else if (g < 65) s("go nodes", "go nodes " + (500 + r.nextInt(4000))); else if (g < 73) s("go mate", "go mate 2 nodes 3000");
      else if (g < 80) { List<Move> l = legal(b); s("go searchmoves", "go depth 4 searchmoves " + name(l.get(r.nextInt(l.size())))); } else if (g < 86) s("eval", "eval");
      else if (g < 91) { boolean po = r.nextBoolean(); s(po ? "ponder and ponderhit" : "infinite and stop", (po ? "?go ponder wtime 200 btime 200 winc 0 binc 0" : "?go infinite")); s("cleared by a change of evaluator", "setoption name EvalType value NNUE\nsetoption name MultiPV value 1\n!go depth 1\nsetoption name EvalType value Classical\n!go depth 1"); } }
    System.out.print(out); System.err.println("seed " + a[0] + " " + n + " | repeated positions " + rep + ", halfmove clock 80 or more " + fifty + ", longest " + longest + " plies"); } }
