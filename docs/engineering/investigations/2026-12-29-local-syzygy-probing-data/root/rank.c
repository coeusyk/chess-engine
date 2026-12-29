/*
 * Reference for the root ranking: for each FEN on stdin prints the moves of Fathom's best rank
 * (MIT, src/tbprobe.c) as FEN|dtz norep|dtz rep|wdl rule50 on|wdl rule50 off, "x" where Fathom fails.
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "tbprobe.h"

static int cmp(const void *a, const void *b) { return strcmp((const char *)a, (const char *)b); }

static void print_best(int ok, const struct TbRootMoves *rm) {
    if (!ok) { printf("x"); return; }
    int best = -1000000;
    for (unsigned i = 0; i < rm->size; i++) if (rm->moves[i].tbRank > best) best = rm->moves[i].tbRank;
    static char names[TB_MAX_MOVES][8];
    int n = 0;
    for (unsigned i = 0; i < rm->size; i++) {
        if (rm->moves[i].tbRank != best) continue;
        TbMove m = rm->moves[i].move;
        int from = TB_MOVE_FROM(m), to = TB_MOVE_TO(m), pr = TB_MOVE_PROMOTES(m);
        static const char *promo[] = {"", "q", "r", "b", "n"};
        sprintf(names[n++], "%c%d%c%d%s", 'a' + from % 8, 1 + from / 8, 'a' + to % 8, 1 + to / 8, promo[pr]);
    }
    qsort(names, n, sizeof names[0], cmp);
    for (int i = 0; i < n; i++) printf("%s%s", i ? " " : "", names[i]);
}

int main(int argc, char **argv) {
    if (!tb_init(argv[1])) return 1;
    fprintf(stderr, "TB_LARGEST=%u\n", TB_LARGEST);
    char line[512];
    static struct TbRootMoves rm;
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        char copy[512];
        strcpy(copy, line);
        char *b = strtok(copy, " "), *t = strtok(NULL, " "), *c = strtok(NULL, " "), *e = strtok(NULL, " "),
             *h = strtok(NULL, " ");
        uint64_t white = 0, black = 0, p[7] = {0};
        int r = 7, x = 0;
        const char *names = " pnbrqk";
        for (char *q = b; *q; q++) {
            if (*q == '/') { r--; x = 0; }
            else if (isdigit(*q)) x += *q - '0';
            else {
                uint64_t s = 1ULL << (r * 8 + x);
                int k = strchr(names, tolower(*q)) - names;
                p[k] |= s;
                if (isupper(*q)) white |= s; else black |= s;
                x++;
            }
        }
        unsigned ep = 0;
        if (e[0] != '-') ep = (e[1] - '1') * 8 + (e[0] - 'a');
        int turn = t[0] == 'w';
        unsigned castling = c[0] != '-';
        unsigned clock = h ? atoi(h) : 0;
        printf("%s|", line);
        for (int repeated = 0; repeated < 2; repeated++) {
            int ok = tb_probe_root_dtz(white, black, p[6], p[5], p[4], p[3], p[2], p[1], clock, castling, ep, turn,
                                       repeated, true, &rm);
            print_best(ok, &rm);
            printf("|");
        }
        for (int rule = 1; rule >= 0; rule--) {
            /* "fallback": the DTZ ranking where the probe manages it without DTZ files, as a caller of Fathom does. */
            int ok = argc > 2 && tb_probe_root_dtz(white, black, p[6], p[5], p[4], p[3], p[2], p[1], clock, castling,
                                                   ep, turn, false, rule, &rm);
            if (!ok) ok = tb_probe_root_wdl(white, black, p[6], p[5], p[4], p[3], p[2], p[1], clock, castling, ep,
                                            turn, rule, &rm);
            print_best(ok, &rm);
            printf(rule ? "|" : "\n");
        }
    }
    return 0;
}
