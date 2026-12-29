import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.lang.reflect.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.*;
import java.util.*;

/** Rewrites DTZ files with 16 bit value maps holding the same entries. args: srcPath outDir */
public class Widen {
    static Object get(Object o, String n) throws Exception {
        Field f = o.getClass().getDeclaredField(n);
        f.setAccessible(true);
        return f.get(o);
    }

    static int num(Object o, String n) throws Exception {
        return (int) get(o, n);
    }

    public static void main(String[] args) throws Exception {
        SyzygyTables t = SyzygyTables.open(args[0]);
        Path out = Paths.get(args[1]);
        Files.createDirectories(out);
        for (String dir : args[0].split(":")) {
            for (File f : new File(dir).listFiles()) {
                if (f.getName().endsWith(".rtbw") && !Files.exists(out.resolve(f.getName()))) {
                    Files.createSymbolicLink(out.resolve(f.getName()), f.toPath().toAbsolutePath());
                }
            }
        }
        Method table = null;
        for (Method m : SyzygyTables.class.getDeclaredMethods()) if (m.getName().equals("table")) table = m;
        table.setAccessible(true);
        int wideFiles = 0, mixed = 0, oddStart = 0;
        Set<Object> seen = new HashSet<>();
        for (Object mat : (Object[]) get(t, "materials")) {
            if (!seen.add(mat)) continue;
            File src = (File) get(mat, "dtzFile");
            if (src == null) continue;
            Object tb = table.invoke(t, mat, true);
            byte[] in = Files.readAllBytes(src.toPath());
            ByteBuffer b = ByteBuffer.wrap(in).order(ByteOrder.LITTLE_ENDIAN);
            Object[] subs = (Object[]) get(tb, "subs");
            int files = (boolean) get(mat, "pawns") ? 4 : 1;
            int map = num(tb, "map");
            int[][] mapIndex = (int[][]) get(tb, "mapIndex");
            byte[] head = Arrays.copyOf(in, map);
            ByteArrayOutputStream values = new ByteArrayOutputStream();
            int kept = 0, widened = 0;
            for (int f = 0; f < files; f++) {
                int flags = num(subs[f], "flags");
                if ((flags & 2) == 0) continue;
                boolean widen = Math.floorMod(src.getName().hashCode() + f, 4) != 0;
                if (widen) {
                    widened++;
                    head[num(subs[f], "offsets") - 10] |= 16;
                    if (((map + values.size()) & 1) != 0) { values.write(0); oddStart++; }
                } else {
                    kept++;
                }
                for (int i = 0; i < 4; i++) {
                    int at = map + mapIndex[f][i] - 1;
                    int n = in[at] & 0xFF;
                    if (widen) {
                        values.write(n); values.write(0);
                        for (int k = 1; k <= n; k++) { values.write(in[at + k]); values.write(0); }
                    } else {
                        values.write(in, at, n + 1);
                    }
                }
            }
            if (widened == 0) {
                Files.createSymbolicLink(out.resolve(src.getName()), src.toPath().toAbsolutePath());
                continue;
            }
            wideFiles++;
            if (kept > 0) mixed++;
            if (((map + values.size()) & 1) != 0) values.write(0);
            ByteArrayOutputStream all = new ByteArrayOutputStream();
            all.write(head);
            all.write(values.toByteArray());
            // index tables and size tables lie end to end from the first index table
            int indexStart = num(subs[0], "indexTable");
            int sizeEnd = 0;
            for (int f = 0; f < files; f++) {
                if ((num(subs[f], "flags") & 0x80) != 0) continue;
                int header = num(subs[f], "offsets") - 10;
                long blocks = (b.getInt(header + 4) & 0xFFFFFFFFL) + (in[header + 3] & 0xFF);
                sizeEnd = Math.max(sizeEnd, (int) (num(subs[f], "sizeTable") + 2 * blocks));
            }
            all.write(in, indexStart, sizeEnd - indexStart);
            for (int f = 0; f < files; f++) {
                while ((all.size() & 63) != 0) all.write(0);
                if ((num(subs[f], "flags") & 0x80) != 0) continue;
                int header = num(subs[f], "offsets") - 10;
                int size = (int) ((b.getInt(header + 4) & 0xFFFFFFFFL) << num(subs[f], "blockBits"));
                all.write(in, num(subs[f], "blocks"), size);
            }
            while ((all.size() & 63) != 0) all.write(0);
            all.write(new byte[16]);
            Files.write(out.resolve(src.getName()), all.toByteArray());
        }
        System.out.println("rewritten=" + wideFiles + " mixedWidths=" + mixed + " oddStartsAligned=" + oddStart);
    }
}
