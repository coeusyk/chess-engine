import coeusyk.game.chess.core.models.*; import coeusyk.game.chess.core.movegen.MovesGenerator; import java.util.*; import java.io.*;
/** Reads "fen|moves", prints the number of legal moves and the first one in Vex's order, the fallback of an engine without a searched depth. */
public class First { static String sq(int s) { return "" + (char) ('a' + s % 8) + (8 - s / 8); }
  public static void main(String[] a) throws Exception { var in = new BufferedReader(new InputStreamReader(System.in)); String l;
    while ((l = in.readLine()) != null) { String[] p = l.split("\\|"); Board b = new Board(p[0]);
      for (String u : p[1].split(" ")) { Move f = null; for (Move m : new MovesGenerator(b).getActiveMoves(b.getActiveColor())) if (name(m).equals(u)) f = m; b.makeMove(f); }
      List<Move> r = new MovesGenerator(b).getActiveMoves(b.getActiveColor()); System.out.println(r.size() + " " + name(r.get(0))); } }
  static String name(Move m) throws Exception { var x = Class.forName("coeusyk.game.chess.uci.UciApplication").getDeclaredMethod("moveToUci", Move.class); x.setAccessible(true); return (String) x.invoke(null, m); } }
