/* astar.c: shortest path on a two-layer grid with a price on turns and on vias. Used by maproute.py. gcc -O2 -shared -fPIC */
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define N 500
typedef struct { float f; int i; } H;
static H *h; static int n, cap; static float *g; static int *par; static unsigned char *done;
static void push(float f, int i) { if (n == cap) h = realloc(h, (cap = cap ? cap * 2 : 1 << 16) * sizeof(H)); int k = n++; while (k && h[(k - 1) / 2].f > f) { h[k] = h[(k - 1) / 2]; k = (k - 1) / 2; } h[k] = (H){f, i}; }
static H pop(void) { H t = h[0], e = h[--n]; int k = 0; for (;;) { int c = 2 * k + 1; if (c >= n) break; if (c + 1 < n && h[c + 1].f < h[c].f) c++; if (h[c].f >= e.f) break; h[k] = h[c]; k = c; } h[k] = e; return t; }
/* blk: 2*N*N, vb: N*N. state = ((l*N+x)*N+y)*9+dir. sl, tl: layer or -1 for both. cost: extra price per cell, 2*N*N. returns the number of points in out (x,y,l triples) */
int route(const unsigned char *blk, const unsigned char *vb, const float *cost, int sx, int sy, int sl, int tx, int ty, int tl, float flip, int *out, int max) {
    static const int dx[8] = {1, 1, 0, -1, -1, -1, 0, 1}, dy[8] = {0, 1, 1, 1, 0, -1, -1, -1}; int S = 2 * N * N * 9;
    if (!g) { g = malloc(S * 4); par = malloc(S * 4); done = malloc(S); } for (int i = 0; i < S; i++) g[i] = 1e9; memset(done, 0, S); n = 0;
    for (int l = 0; l < 2; l++) if (sl < 0 || sl == l) { int i = ((l * N + sx) * N + sy) * 9 + 8; g[i] = 0; par[i] = -1; push(0, i); }
    while (n) {
        int i = pop().i; if (done[i]) continue; done[i] = 1; int d = i % 9, c = i / 9, y = c % N, x = c / N % N, l = c / N / N;
        if (x == tx && y == ty && (tl < 0 || tl == l)) { int k = 0; for (; i >= 0; i = par[i]) { if (k == max) return -1; c = i / 9; out[3 * k] = c / N % N; out[3 * k + 1] = c % N; out[3 * k + 2] = c / N / N; k++; } return k; }
        for (int e = 0; e < 8; e++) { int a = x + dx[e], b = y + dy[e]; if (a < 0 || b < 0 || a >= N || b >= N) continue; int cc = (l * N + a) * N + b; if (blk[cc]) continue;
            int t = d == 8 ? 0 : abs(e - d); if (t > 4) t = 8 - t; float w = (e & 1 ? 1.414f : 1) * (1 + cost[cc]) + (t == 0 ? 0 : t == 1 ? 1 : 20); int j = cc * 9 + e;
            if (g[i] + w < g[j]) { g[j] = g[i] + w; par[j] = i; push(g[j] + hypotf(a - tx, b - ty), j); } }
        int j = (((1 - l) * N + x) * N + y) * 9 + 8; if (!vb[x * N + y] && g[i] + flip < g[j]) { g[j] = g[i] + flip; par[j] = i; push(g[j] + hypotf(x - tx, y - ty), j); }
    }
    return 0;
}
