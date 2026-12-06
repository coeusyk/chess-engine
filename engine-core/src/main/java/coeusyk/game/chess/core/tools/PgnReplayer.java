package coeusyk.game.chess.core.tools;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.notation.SanConverter;

import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Standalone CLI utility for issue #181 (SPRT and manual PGN post-processing).
 * Replays every game in a PGN file move-by-move using Vex's tested
 * {@link SanConverter}/{@link Board}/movegen stack, buffering each game in memory
 * and emitting stdout TSV only after the whole game validates cleanly so
 * malformed games never leak partial prefixes.
 *
 * <p>Usage: {@code java -cp engine-uci-<version>.jar coeusyk.game.chess.core.tools.PgnReplayer <pgn-file>}
 *
 * <p>Output (stdout, tab-separated):
 * <pre>
 *   SCHEMA\tpgn-replayer/2
 *   GAME\tindex\twhite\tblack\tresult\ttermination\tstartFen\tmetaJson
 *   PLY\tindex\tply\tsan\tuci\tfenBefore\tfenAfter\tisCapture\tisCheck\tpieceCount\thalfmoveClock\trepCount\tflagsCsv\tscoreKind\tscoreVal\tdepth\ttimeS\tcommentNote
 * </pre>
 * Skipped malformed games emit one line to stderr: {@code SKIP\tindex\treason}.
 */
public final class PgnReplayer {

    public static final String SCHEMA = "pgn-replayer/2";

    private static final Pattern TAG_LINE = Pattern.compile("^\\[(\\w+)\\s+\"((?:\\\\.|[^\"\\\\])*)\"\\]\\s*$");
    private static final Pattern GLUED_MOVE_NUMBER = Pattern.compile("^(\\d+)\\.+(.+)$");
    private static final Pattern PURE_MOVE_NUMBER = Pattern.compile("^\\d+\\.*$");
    private static final Pattern MATE_ANNOTATION =
            Pattern.compile("^\\s*([+-]?)M(\\d+)/(\\d+)\\s+([\\d.]+)s(?:,\\s*(.+?))?\\s*$");
    private static final Pattern CP_ANNOTATION =
            Pattern.compile("^\\s*([+-]?\\d+(?:\\.\\d+)?)/(\\d+)\\s+([\\d.]+)s(?:,\\s*(.+?))?\\s*$");
    private static final Pattern TIME_ONLY_ANNOTATION =
            Pattern.compile("^\\s*([\\d.]+)s(?:,\\s*(.+?))?\\s*$");

    private static final String STANDARD_START_FEN =
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

    private PgnReplayer() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: PgnReplayer <pgn-file>");
            System.exit(1);
        }
        run(Path.of(args[0]), System.out, System.err);
    }

    public static void run(Path pgnFile, PrintStream out, PrintStream err) throws IOException {
        String text = Files.readString(pgnFile, StandardCharsets.UTF_8);
        if (text.startsWith("\uFEFF")) {
            text = text.substring(1);
        }
        out.println("SCHEMA\t" + SCHEMA);
        List<ParsedChunk> chunks = splitGames(text);
        int gameIndex = 0;
        for (ParsedChunk chunk : chunks) {
            gameIndex++;
            try {
                List<String> lines = replayGame(chunk, gameIndex);
                for (String line : lines) {
                    out.println(line);
                }
            } catch (Exception e) {
                err.println("SKIP\t" + gameIndex + "\t" + e.getClass().getSimpleName() + ": " + sanitize(e.getMessage()));
            }
        }
    }

    record ParsedChunk(Map<String, String> tags, String movetext) {
    }

    record Annotation(String scoreKind, String scoreVal, String depth, String timeS, String commentNote) {
        static final Annotation EMPTY = new Annotation("", "", "", "", "");
    }

    static List<ParsedChunk> splitGames(String text) {
        List<ParsedChunk> games = new ArrayList<>();
        String[] rawLines = text.split("\\r?\\n", -1);
        Map<String, String> tags = new LinkedHashMap<>();
        StringBuilder movetext = new StringBuilder();
        boolean inMovetext = false;
        boolean sawHeader = false;
        boolean inComment = false;

        for (String line : rawLines) {
            String trimmed = line.trim();
            if (!inComment) {
                Matcher m = TAG_LINE.matcher(trimmed);
                if (m.matches()) {
                    if (inMovetext) {
                        games.add(new ParsedChunk(tags, movetext.toString()));
                        tags = new LinkedHashMap<>();
                        movetext.setLength(0);
                        inMovetext = false;
                        sawHeader = false;
                    }
                    tags.put(m.group(1), unescapeTag(m.group(2)));
                    sawHeader = true;
                    continue;
                }
            }
            if (trimmed.isEmpty()) {
                if (inMovetext) {
                    movetext.append('\n');
                }
            } else {
                inMovetext = true;
                movetext.append(line).append('\n');
                for (int i = 0; i < line.length(); i++) {
                    char ch = line.charAt(i);
                    if (!inComment && ch == ';') {
                        break;
                    }
                    if (ch == '{') {
                        inComment = true;
                    } else if (ch == '}') {
                        inComment = false;
                    }
                }
            }
        }
        if (sawHeader || movetext.toString().trim().length() > 0) {
            games.add(new ParsedChunk(tags, movetext.toString()));
        }
        return games;
    }

    private static List<String> replayGame(ParsedChunk chunk, int gameIndex) {
        Map<String, String> tags = chunk.tags();
        String white = sanitize(tags.getOrDefault("White", "?"));
        String black = sanitize(tags.getOrDefault("Black", "?"));
        String result = sanitize(tags.getOrDefault("Result", "*"));
        String termination = sanitize(tags.getOrDefault("Termination", ""));
        String startFen = normalizeFen6(tags.getOrDefault("FEN", STANDARD_START_FEN));

        Board board = new Board(startFen);
        List<String> buffered = new ArrayList<>();
        buffered.add("GAME\t" + gameIndex + "\t" + white + "\t" + black + "\t" + result + "\t"
                + termination + "\t" + startFen + "\t" + buildMetaJson(tags));

        List<TokenItem> tokens = tokenizeMovetext(chunk.movetext());
        int ply = 0;
        for (TokenItem item : tokens) {
            String tok = item.token();
            if (tok.isEmpty() || PURE_MOVE_NUMBER.matcher(tok).matches()) {
                continue;
            }
            if (isResultToken(tok)) {
                break;
            }
            Matcher glued = GLUED_MOVE_NUMBER.matcher(tok);
            if (glued.matches()) {
                tok = glued.group(2);
                if (isResultToken(tok)) {
                    break;
                }
            }
            if (ply + 2 >= Board.UNMAKE_POOL_SIZE) {
                throw new IllegalStateException("game exceeds Board.UNMAKE_POOL_SIZE limit at ply " + (ply + 1));
            }

            String fenBefore = board.toFen();
            Move move = SanConverter.fromSan(tok, board);
            if (move == null) {
                throw new IllegalStateException("unrecognised SAN '" + tok + "' at ply " + (ply + 1));
            }
            boolean isCapture = "en-passant".equals(move.reaction) || board.getPiece(move.targetSquare) != Piece.None;
            String uci = SanConverter.toUci(move);

            board.makeMove(move);
            ply++;

            String fenAfter = board.toFen();
            boolean isCheck = board.isActiveColorInCheck();
            int pieceCount = Long.bitCount(board.getAllOccupancy());
            int halfmove = board.getHalfmoveClock();
            int repCount = board.reversibleOccurrenceCount();
            String flagsCsv = buildFlagsCsv(board);
            Annotation ann = parseAnnotation(item.comment());

            buffered.add("PLY\t" + gameIndex + "\t" + ply + "\t" + sanitize(tok) + "\t" + uci + "\t"
                    + fenBefore + "\t" + fenAfter + "\t" + isCapture + "\t" + isCheck + "\t"
                    + pieceCount + "\t" + halfmove + "\t" + repCount + "\t" + flagsCsv + "\t"
                    + ann.scoreKind() + "\t" + ann.scoreVal() + "\t" + ann.depth() + "\t"
                    + ann.timeS() + "\t" + sanitize(ann.commentNote()));
        }
        return buffered;
    }

    record TokenItem(String token, String comment) {
    }

    static List<TokenItem> tokenizeMovetext(String text) {
        List<TokenItem> items = new ArrayList<>();
        int n = text.length();
        int i = 0;
        while (i < n) {
            char c = text.charAt(i);
            if (Character.isWhitespace(c)) {
                i++;
                continue;
            }
            if (c == ';') {
                while (i < n && text.charAt(i) != '\n') {
                    i++;
                }
                continue;
            }
            if (c == '(') {
                i = skipVariation(text, i);
                continue;
            }
            if (c == '{') {
                int end = text.indexOf('}', i + 1);
                String orphan = (end < 0) ? text.substring(i + 1) : text.substring(i + 1, end);
                if (!items.isEmpty() && !PURE_MOVE_NUMBER.matcher(items.get(items.size() - 1).token()).matches()) {
                    TokenItem prev = items.get(items.size() - 1);
                    String merged = prev.comment().isEmpty() ? orphan.trim() : prev.comment() + "; " + orphan.trim();
                    items.set(items.size() - 1, new TokenItem(prev.token(), merged));
                }
                i = (end < 0) ? n : end + 1;
                continue;
            }
            if (c == '$') {
                i++;
                while (i < n && Character.isDigit(text.charAt(i))) {
                    i++;
                }
                continue;
            }
            int start = i;
            while (i < n) {
                char tc = text.charAt(i);
                if (Character.isWhitespace(tc) || tc == '{' || tc == '(' || tc == ';' || tc == '$') {
                    break;
                }
                i++;
            }
            String token = text.substring(start, i);
            while (i < n && Character.isWhitespace(text.charAt(i))) {
                i++;
            }
            String comment = "";
            if (i < n && text.charAt(i) == '{') {
                int end = text.indexOf('}', i + 1);
                comment = (end < 0) ? text.substring(i + 1).trim() : text.substring(i + 1, end).trim();
                i = (end < 0) ? n : end + 1;
            }
            items.add(new TokenItem(token, comment));
        }
        return items;
    }

    private static int skipVariation(String text, int start) {
        int n = text.length();
        int depth = 0;
        int i = start;
        while (i < n) {
            char c = text.charAt(i);
            if (c == '{') {
                int end = text.indexOf('}', i + 1);
                i = (end < 0) ? n : end + 1;
                continue;
            }
            if (c == '(') {
                depth++;
            } else if (c == ')') {
                depth--;
                if (depth <= 0) {
                    return i + 1;
                }
            }
            i++;
        }
        return n;
    }

    static Annotation parseAnnotation(String comment) {
        if (comment == null || comment.isBlank()) {
            return Annotation.EMPTY;
        }
        Matcher mate = MATE_ANNOTATION.matcher(comment);
        if (mate.matches()) {
            String sign = "-".equals(mate.group(1)) ? "-" : "+";
            String val = sign + mate.group(2);
            String note = mate.group(5) == null ? "" : mate.group(5).trim();
            return new Annotation("mate", val, mate.group(3), mate.group(4), note);
        }
        Matcher cp = CP_ANNOTATION.matcher(comment);
        if (cp.matches()) {
            long cpInt = Math.round(Double.parseDouble(cp.group(1)) * 100.0d);
            String note = cp.group(4) == null ? "" : cp.group(4).trim();
            return new Annotation("cp", Long.toString(cpInt), cp.group(2), cp.group(3), note);
        }
        Matcher t = TIME_ONLY_ANNOTATION.matcher(comment);
        if (t.matches()) {
            String note = t.group(2) == null ? "" : t.group(2).trim();
            return new Annotation("time_only", "", "", t.group(1), note);
        }
        return new Annotation("note", "", "", "", comment.trim());
    }

    private static String buildFlagsCsv(Board board) {
        List<String> flags = new ArrayList<>(6);
        if (board.isThreefoldRepetition()) flags.add("threefold");
        if (board.isRepetitionDraw()) flags.add("rep_draw");
        if (board.isFiftyMoveRuleDraw()) flags.add("fifty_move");
        if (board.isInsufficientMaterial()) flags.add("insufficient_material");
        if (board.isCheckmate()) flags.add("checkmate");
        if (board.isStalemate()) flags.add("stalemate");
        return String.join(",", flags);
    }

    private static String buildMetaJson(Map<String, String> tags) {
        StringBuilder sb = new StringBuilder("{");
        boolean first = true;
        for (String key : List.of("Event", "Site", "Date", "Round", "ECO", "Opening", "Variation",
                "TimeControl", "WhiteTimeControl", "BlackTimeControl", "PlyCount")) {
            String val = tags.get(key);
            if (val != null) {
                if (!first) sb.append(',');
                first = false;
                sb.append('"').append(escapeJson(key)).append("\":\"").append(escapeJson(val)).append('"');
            }
        }
        sb.append('}');
        return sb.toString();
    }

    private static String normalizeFen6(String fen) {
        String trimmed = fen.trim();
        String[] parts = trimmed.split("\\s+");
        if (parts.length == 4) {
            return trimmed + " 0 1";
        }
        return trimmed;
    }

    private static String unescapeTag(String s) {
        return s.replace("\\\"", "\"").replace("\\\\", "\\");
    }

    private static String sanitize(String value) {
        if (value == null) return "";
        return value.replace('\t', ' ').replace('\r', ' ').replace('\n', ' ').trim();
    }

    private static String escapeJson(String s) {
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\t", " ")
                .replace("\r", " ").replace("\n", " ");
    }

    private static boolean isResultToken(String token) {
        return "1-0".equals(token) || "0-1".equals(token) || "1/2-1/2".equals(token) || "*".equals(token);
    }
}
