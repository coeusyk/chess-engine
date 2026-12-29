/* Own differential driver over Fathom (tbprobe.c is included so that its static functions can be called).
 *
 *   cdriver dump                 the computed index tables
 *   cdriver gen <tbpath> <set>   positions of one edge set, each with Fathom's answers
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "tbprobe.c"

static void dump(void)
{
    init_indices();
    for (int k = 0; k < 7; k++)
        for (int n = 0; n < 64; n++) printf("B %d %d %zu\n", k, n, Binomial[k][n]);
    for (int i = 0; i < 6; i++)
        for (int j = 0; j < 24; j++) printf("P %d %d %zu\n", i, j, PawnIdx[0][i][j]);
    for (int i = 0; i < 6; i++)
        for (int f = 0; f < 4; f++) printf("F %d %d %zu\n", i, f, PawnFactorFile[i][f]);
}

static void to_fen(const Pos *p, char *s)
{
    for (int r = 7; r >= 0; r--) {
        int empty = 0;
        for (int f = 0; f < 8; f++) {
            uint64_t b = 1ull << (r * 8 + f);
            char c = 0;
            if (p->kings & b) c = 'k';
            else if (p->queens & b) c = 'q';
            else if (p->rooks & b) c = 'r';
            else if (p->bishops & b) c = 'b';
            else if (p->knights & b) c = 'n';
            else if (p->pawns & b) c = 'p';
            if (!c) { empty++; continue; }
            if (empty) { *s++ = '0' + empty; empty = 0; }
            *s++ = (p->white & b) ? c - 32 : c;
        }
        if (empty) *s++ = '0' + empty;
        if (r) *s++ = '/';
    }
    if (p->ep)
        sprintf(s, " %c - %c%c", p->turn ? 'w' : 'b', 'a' + (p->ep & 7), '1' + (p->ep >> 3));
    else
        sprintf(s, " %c - -", p->turn ? 'w' : 'b');
}

static int by_text(const void *a, const void *b) { return strcmp((const char *)a, (const char *)b); }

static void print_ranks(const struct TbRootMoves *rm)
{
    static char text[TB_MAX_MOVES][24];
    for (unsigned i = 0; i < rm->size; i++) {
        TbMove m = rm->moves[i].move;
        int from = move_from(m), to = move_to(m), promo = move_promotes(m);
        char suffix[2] = { promo ? "?qrbn"[promo] : 0, 0 };
        sprintf(text[i], "%c%c%c%c%s:%d", 'a' + (from & 7), '1' + (from >> 3), 'a' + (to & 7), '1' + (to >> 3), suffix,
                rm->moves[i].tbRank);
    }
    qsort(text, rm->size, sizeof text[0], by_text);
    for (unsigned i = 0; i < rm->size; i++) printf("%s,", text[i]);
}

static struct TbRootMoves rm;
static unsigned long long lines;

static void emit(Pos *pos, int ranked)
{
    if (!is_valid(pos)) return;
    char fen[128];
    to_fen(pos, fen);
    int success;
    pos->rule50 = 0;
    int w = probe_wdl(pos, &success);
    printf("%s\t%d\t", fen, ranked);
    if (success) printf("%d", w); else printf("F");
    int d = probe_dtz(pos, &success);
    if (success) printf("\t%d", d); else printf("\tF");
    if (ranked) {
        static const int clocks[] = { 0, 1, 4, 50, 98, 99, 100 };
        for (int c = 0; c < 7; c++)
            for (int repeated = 0; repeated <= (clocks[c] >= 4); repeated++) {
                pos->rule50 = (uint8_t)clocks[c];
                printf("\td%d.%d=", clocks[c], repeated);
                if (root_probe_dtz(pos, repeated, true, &rm)) print_ranks(&rm); else printf("F");
            }
        pos->rule50 = 0;
        for (int rule = 1; rule >= 0; rule--) {
            printf("\tw%d=", rule);
            if (root_probe_wdl(pos, rule, &rm)) print_ranks(&rm); else printf("F");
        }
    }
    putchar('\n');
    lines++;
}

static int on_edge(int sq) { return (sq & 7) == 0 || (sq & 7) == 7 || (sq >> 3) == 0 || (sq >> 3) == 7; }
static int pawn_edge(int sq) { return (sq & 7) == 0 || (sq & 7) == 7 || (sq >> 3) == 1 || (sq >> 3) == 6; }

static void put(Pos *p, int white, int type, int sq)
{
    uint64_t b = 1ull << sq;
    if (white) p->white |= b; else p->black |= b;
    if (type == KING) p->kings |= b;
    else if (type == QUEEN) p->queens |= b;
    else if (type == ROOK) p->rooks |= b;
    else if (type == BISHOP) p->bishops |= b;
    else if (type == KNIGHT) p->knights |= b;
    else p->pawns |= b;
}

/* Every legal position with one man besides the kings, both colors, both sides to move. */
static void three_men(void)
{
    for (int type = PAWN; type <= QUEEN; type++)
        for (int strong = 0; strong < 2; strong++)
            for (int turn = 0; turn < 2; turn++)
                for (int wk = 0; wk < 64; wk++)
                    for (int bk = 0; bk < 64; bk++)
                        for (int x = 0; x < 64; x++) {
                            if (x == wk || x == bk || wk == bk) continue;
                            if (type == PAWN && (x < 8 || x >= 56)) continue;
                            Pos p;
                            memset(&p, 0, sizeof p);
                            put(&p, 1, KING, wk);
                            put(&p, 0, KING, bk);
                            put(&p, strong, type, x);
                            p.turn = turn;
                            int ranked = on_edge(wk) && on_edge(bk) && (type == PAWN ? pawn_edge(x) : on_edge(x))
                                && (wk + bk + x) % 4 == 0;
                            emit(&p, ranked);
                        }
}

/* KPvKP right after a double push that allows en passant: every file pair, both colors, every king placement. */
static void en_passant(int ranked_stride)
{
    unsigned long long n = 0;
    for (int pushed_white = 0; pushed_white < 2; pushed_white++)
        for (int pf = 0; pf < 8; pf++)
            for (int cf = pf - 1; cf <= pf + 1; cf += 2) {
                if (cf < 0 || cf > 7) continue;
                int rank = pushed_white ? 3 : 4;
                int pushed = rank * 8 + pf, capturer = rank * 8 + cf;
                int ep = pushed_white ? pushed - 8 : pushed + 8;
                int start = pushed_white ? pushed - 16 : pushed + 16;
                for (int wk = 0; wk < 64; wk++)
                    for (int bk = 0; bk < 64; bk++) {
                        if (wk == bk || wk == pushed || wk == capturer || wk == ep || wk == start) continue;
                        if (bk == pushed || bk == capturer || bk == ep || bk == start) continue;
                        Pos p;
                        memset(&p, 0, sizeof p);
                        put(&p, 1, KING, wk);
                        put(&p, 0, KING, bk);
                        put(&p, pushed_white, PAWN, pushed);
                        put(&p, !pushed_white, PAWN, capturer);
                        p.turn = !pushed_white;
                        p.ep = (uint8_t)ep;
                        emit(&p, n++ % ranked_stride == 0);
                    }
            }
}

/* KPvKP one move before en passant exists: a pawn on its start rank, the other pawn beside its double push square. */
static void before_en_passant(int ranked_stride)
{
    unsigned long long n = 0;
    for (int mover_white = 0; mover_white < 2; mover_white++)
        for (int pf = 0; pf < 8; pf++)
            for (int cf = pf - 1; cf <= pf + 1; cf += 2) {
                if (cf < 0 || cf > 7) continue;
                int pawn = (mover_white ? 1 : 6) * 8 + pf;
                int other = (mover_white ? 3 : 4) * 8 + cf;
                for (int wk = 0; wk < 64; wk++)
                    for (int bk = 0; bk < 64; bk++) {
                        if (wk == bk || wk == pawn || wk == other || bk == pawn || bk == other) continue;
                        Pos p;
                        memset(&p, 0, sizeof p);
                        put(&p, 1, KING, wk);
                        put(&p, 0, KING, bk);
                        put(&p, mover_white, PAWN, pawn);
                        put(&p, !mover_white, PAWN, other);
                        p.turn = mover_white;
                        if (n++ % ranked_stride == 0) emit(&p, 1);
                    }
            }
}

/* KPvKP with both kings on the rim and both pawns on a rook file, any ranks, both sides to move. */
static void rim(void)
{
    for (int turn = 0; turn < 2; turn++)
        for (int wp = 8; wp < 56; wp++)
            for (int bp = 8; bp < 56; bp++) {
                if (wp == bp || ((wp & 7) != 0 && (wp & 7) != 7) || ((bp & 7) != 0 && (bp & 7) != 7)) continue;
                for (int wk = 0; wk < 64; wk++)
                    for (int bk = 0; bk < 64; bk++) {
                        if (!on_edge(wk) || !on_edge(bk) || wk == bk || wk == wp || wk == bp || bk == wp || bk == bp)
                            continue;
                        Pos p;
                        memset(&p, 0, sizeof p);
                        put(&p, 1, KING, wk);
                        put(&p, 0, KING, bk);
                        put(&p, 1, PAWN, wp);
                        put(&p, 0, PAWN, bp);
                        p.turn = turn;
                        emit(&p, (wk + bk) % 16 == 0);
                    }
            }
}

/* Random positions of real tables: COUNT for each material, both colours and sides to move, every tenth ranked. xorshift, fixed seed. */
static uint64_t state = 20261229;
static uint64_t rnd(void) { state ^= state << 13; state ^= state >> 7; state ^= state << 17; return state >> 11; }
static void random_tables(void)
{
    static const char *names[] = { "KBvK","KNvK","KPvK","KRvK","KQvK","KQRvK","KQRvKR","KQvKR","KRBvK","KRBvKR","KRNvK","KRNvKR","KRPvK","KRPvKR","KRRvK","KRRvKR","KRvKB","KRvKN","KRvKP","KRvKR" };
    for (int n = 0; n < 20; n++)
        for (int i = 0; i < 60000; i++) {
            Pos p; memset(&p, 0, sizeof p);
            uint64_t used = 0; int flip = rnd() & 1, white = 1, ok = 1;
            for (const char *c = names[n]; *c; c++) {
                if (*c == 'v') { white = 0; continue; }
                int type = *c == 'K' ? KING : *c == 'Q' ? QUEEN : *c == 'R' ? ROOK : *c == 'B' ? BISHOP : *c == 'N' ? KNIGHT : PAWN, sq;
                do sq = rnd() % 64; while ((used >> sq & 1) || (type == PAWN && (sq < 8 || sq >= 56)));
                used |= 1ull << sq; put(&p, white ^ flip, type, sq);
            }
            p.turn = rnd() & 1; (void)ok;
            emit(&p, i % 10 == 0);
        }
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "dump")) { dump(); return 0; }
    if (argc < 4 || strcmp(argv[1], "gen")) return 2;
    static char buffer[1 << 20];
    setvbuf(stdout, buffer, _IOFBF, sizeof buffer);
    if (!tb_init(argv[2]) || TB_LARGEST == 0) { fprintf(stderr, "no tables\n"); return 1; }
    if (!strcmp(argv[3], "three")) three_men();
    else if (!strcmp(argv[3], "ep")) en_passant(1);
    else if (!strcmp(argv[3], "preep")) before_en_passant(1);
    else if (!strcmp(argv[3], "rim")) rim();
    else if (!strcmp(argv[3], "random")) random_tables();
    else return 2;
    fflush(stdout);
    fprintf(stderr, "%s: %llu positions\n", argv[3], lines);
    return 0;
}
