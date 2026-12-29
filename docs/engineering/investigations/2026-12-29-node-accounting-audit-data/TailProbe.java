import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.*;
public class TailProbe {
  public static void main(String[] a) {
    String[] fens={"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"};
    for (String f:fens) for (long lim: new long[]{1000,3000,10000,30000,100000,300000}) {
      Searcher s=new Searcher(); s.setTranspositionTableSizeMb(16); Board b=new Board(f); b.setSearchMode(true);
      SearchNodeBudget bud=SearchNodeBudget.unshared(lim); s.setNodeBudget(bud);
      long[] last={-1};
      java.util.function.BooleanSupplier stop=bud::isExhausted;
      SearchResult r=s.iterativeDeepening(b,100,stop,stop,i->last[0]=i.nodes());
      System.out.println("lim="+lim+" lastInfoNodes="+last[0]+" resultNodes="+r.nodesVisited());
    }
  }
}
