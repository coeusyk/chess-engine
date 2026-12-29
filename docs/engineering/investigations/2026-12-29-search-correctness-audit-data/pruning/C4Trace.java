package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

import java.util.ArrayList;

/** c4: find the first node where a position and its mirror diverge. args: fen mirrorFen depth */
public final class C4Trace {
    static String mirrorFen(String fen) {
        String[] f = fen.split(" ");
        String[] ranks = f[0].split("/");
        StringBuilder b = new StringBuilder();
        for (int i = 7; i >= 0; i--) {
            for (char c : ranks[i].toCharArray()) {
                b.append(Character.isUpperCase(c) ? Character.toLowerCase(c) : Character.toUpperCase(c));
            }
            if (i > 0) b.append('/');
        }
        String side = f[1].equals("w") ? "b" : "w";
        String cr = f[2];
        String out = "";
        if (!cr.equals("-")) {
            String sw = "";
            for (char c : cr.toCharArray()) sw += Character.isUpperCase(c) ? Character.toLowerCase(c) : Character.toUpperCase(c);
            for (char c : "KQkq".toCharArray()) if (sw.indexOf(c) >= 0) out += c;
        } else out = "-";
        String ep = f[3].equals("-") ? "-" : "" + f[3].charAt(0) + (char) ('1' + ('8' - f[3].charAt(1)));
        return b + " " + side + " " + out + " " + ep + " " + f[4] + " " + f[5];
    }

    static ArrayList<String> run(String fen, int depth) throws Exception {
        Searcher s = C4Mirror.searcher(SearchSwitches.current());
        Searcher.TRACE = new ArrayList<>();
        SearchResult r = s.searchDepth(new Board(fen), depth);
        ArrayList<String> t = Searcher.TRACE;
        Searcher.TRACE = null;
        return t;
    }

    static String norm(String line, boolean mirrored) {
        String[] p = line.split("\\|");
        String fen = p[6];
        if (mirrored) fen = mirrorFen(fen);
        String[] f = fen.split(" ");
        return p[0] + "|" + p[1] + "|" + p[2] + "|" + p[3] + "|" + p[4] + "|" + p[5] + "|" + f[0] + " " + f[1] + " " + f[2] + " " + f[3] + " " + f[4];
    }

    public static void main(String[] args) throws Exception {
        int depth = Integer.parseInt(args[2]);
        ArrayList<String> a = run(args[0], depth), b = run(args[1], depth);
        System.out.println("sizes " + a.size() + " " + b.size());
        for (int i = 0; i < Math.min(a.size(), b.size()); i++) {
            String x = norm(a.get(i), false), y = norm(b.get(i), true);
            if (!x.equals(y)) {
                System.out.println("first divergence at " + i);
                for (int j = Math.max(0, i - 6); j <= Math.min(i + 3, Math.min(a.size(), b.size()) - 1); j++) {
                    System.out.println(j + " A " + norm(a.get(j), false));
                    System.out.println(j + " B " + norm(b.get(j), true));
                }
                return;
            }
        }
        System.out.println("no divergence in common prefix");
    }
}
