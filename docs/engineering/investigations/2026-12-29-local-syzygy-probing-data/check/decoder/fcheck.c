#include "tbprobe.c"
#include <ctype.h>

static int parse(const char *s, Pos *p) {
  memset(p, 0, sizeof(*p));
  int r = 7, f = 0;
  for (; *s && *s != ' ' && *s != '|'; s++) {
    if (*s == '/') { r--; f = 0; continue; }
    if (isdigit((unsigned char)*s)) { f += *s - '0'; continue; }
    uint64_t b = 1ULL << (r * 8 + f);
    if (isupper((unsigned char)*s)) p->white |= b; else p->black |= b;
    switch (tolower((unsigned char)*s)) {
      case 'k': p->kings |= b; break;
      case 'q': p->queens |= b; break;
      case 'r': p->rooks |= b; break;
      case 'b': p->bishops |= b; break;
      case 'n': p->knights |= b; break;
      case 'p': p->pawns |= b; break;
    }
    f++;
  }
  s++;
  p->turn = (*s == 'w');
  s += 2;
  int castle = *s != '-';
  while (*s && *s != ' ') s++;
  s++;
  if (*s != '-') p->ep = (s[1] - '1') * 8 + (s[0] - 'a');
  return !castle;
}

static void probe(Pos *p, int *w, int *wok, int *d, int *dok) {
  Pos a = *p; int s;
  *w = probe_wdl(&a, &s); *wok = s != 0;
  a = *p;
  *d = probe_dtz(&a, &s); *dok = s != 0;
}

/* record: sq0..sq3 (255 = none), stm (1 white), ep (0 none), wdl, pad, dtz int16 LE */
int main(int argc, char **argv) {
  if (!tb_init(argv[1])) return 2;
  if (argc > 2 && !strcmp(argv[2], "multi")) {
    unsigned char r[19];
    long n = 0, bad = 0, cursed = 0, big = 0, epn = 0;
    while (fread(r, 1, 19, stdin) == 19) {
      Pos p; memset(&p, 0, sizeof p);
      for (int i = 0; i < 7 && r[i]; i++) {
        uint64_t b = 1ULL << r[7 + i];
        char c = r[i];
        if (isupper((unsigned char)c)) p.white |= b; else p.black |= b;
        switch (tolower((unsigned char)c)) {
          case 'k': p.kings |= b; break; case 'q': p.queens |= b; break; case 'r': p.rooks |= b; break;
          case 'b': p.bishops |= b; break; case 'n': p.knights |= b; break; case 'p': p.pawns |= b; break;
        }
      }
      p.turn = r[14]; p.ep = r[15];
      int jw = (signed char)r[16];
      int jd = (short)(r[17] | r[18] << 8);
      int w, wok, d, dok;
      probe(&p, &w, &wok, &d, &dok);
      n++;
      if (w == 1 || w == -1) cursed++;
      if (d > 100 || d < -100) big++;
      if (p.ep) epn++;
      if (!wok || !dok || w != jw || d != jd) {
        if (bad++ < 10) printf("MISMATCH %.7s %d %d %d %d %d %d %d stm=%d ep=%d java %d %d fathom %d(%d) %d(%d)\n",
            (char *)r, r[7], r[8], r[9], r[10], r[11], r[12], r[13], r[14], r[15], jw, jd, w, wok, d, dok);
      }
    }
    printf("multi: compared=%ld mismatches=%ld cursedOrBlessed=%ld dtzBeyond100=%ld ep=%ld\n", n, bad, cursed, big, epn);
    return bad != 0;
  }
  if (argc > 2) {
    /* stream mode: argv[2] = piece letters of squares 0..3, e.g. KkPp */
    const char *types = argv[2];
    unsigned char rec[10];
    long n = 0, bad = 0, epn = 0, mates = 0, cursed = 0;
    while (fread(rec, 1, 10, stdin) == 10) {
      Pos p; memset(&p, 0, sizeof p);
      for (int i = 0; types[i]; i++) {
        uint64_t b = 1ULL << rec[i];
        char c = types[i];
        if (isupper((unsigned char)c)) p.white |= b; else p.black |= b;
        switch (tolower((unsigned char)c)) {
          case 'k': p.kings |= b; break; case 'q': p.queens |= b; break; case 'r': p.rooks |= b; break;
          case 'b': p.bishops |= b; break; case 'n': p.knights |= b; break; case 'p': p.pawns |= b; break;
        }
      }
      p.turn = rec[4]; p.ep = rec[5];
      int jw = (signed char)rec[6];
      int jd = (short)(rec[8] | rec[9] << 8);
      int w, wok, d, dok;
      probe(&p, &w, &wok, &d, &dok);
      n++;
      if (p.ep) epn++;
      if (d == -1) mates++;
      if (w == 1 || w == -1) cursed++;
      if (!wok || !dok || w != jw || d != jd) {
        if (bad++ < 10) {
          printf("MISMATCH sq=%d,%d,%d,%d stm=%d ep=%d java %d %d fathom %d(%d) %d(%d)\n",
                 rec[0], rec[1], rec[2], rec[3], rec[4], rec[5], jw, jd, w, wok, d, dok);
        }
      }
    }
    printf("stream %s: compared=%ld mismatches=%ld epPositions=%ld dtzMinus1=%ld cursed=%ld\n", types, n, bad, epn, mates, cursed);
    return bad != 0;
  }
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    Pos p;
    int ok = parse(line, &p);
    if (!ok || (unsigned)__builtin_popcountll(p.white | p.black) > TB_LARGEST) { puts("F|F"); continue; }
    int w, wok, d, dok;
    probe(&p, &w, &wok, &d, &dok);
    if (wok) printf("%d|", w); else printf("F|");
    if (dok) printf("%d\n", d); else printf("F\n");
  }
  return 0;
}
