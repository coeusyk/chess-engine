import coeusyk.game.chess.core.syzygy.SyzygyTables;
import java.lang.reflect.*;

/** Counts the sub-tables with a mapped, a wide and a constant DTZ encoding. args: path */
public class W {
    static Object get(Object o, String n) throws Exception {
        Field f = o.getClass().getDeclaredField(n);
        f.setAccessible(true);
        return f.get(o);
    }

    public static void main(String[] args) throws Exception {
        SyzygyTables t = SyzygyTables.open(args[0]);
        Object[] mats = (Object[]) get(t, "materials");
        Method table = null;
        for (Method m : SyzygyTables.class.getDeclaredMethods()) if (m.getName().equals("table")) table = m;
        table.setAccessible(true);
        int mapped = 0, wide = 0, constant = 0, subs = 0, unavailable = 0;
        java.util.Set<Object> seen = new java.util.HashSet<>();
        for (Object mat : mats) {
            if (!seen.add(mat)) continue;
            for (boolean dtz : new boolean[] { false, true }) {
                Object tb = table.invoke(t, mat, dtz);
                if (get(tb, "data") == null) { unavailable++; continue; }
                if (!dtz) continue;
                for (Object sub : (Object[]) get(tb, "subs")) {
                    if (sub == null) continue;
                    subs++;
                    int flags = (int) get(sub, "flags");
                    if ((flags & 2) != 0) mapped++;
                    if ((flags & 16) != 0) wide++;
                    if ((flags & 0x80) != 0) constant++;
                }
            }
        }
        System.out.println("materials=" + seen.size() + " unavailable=" + unavailable + " dtzSubs=" + subs + " mapped=" + mapped + " wide=" + wide + " constant=" + constant);
    }
}
