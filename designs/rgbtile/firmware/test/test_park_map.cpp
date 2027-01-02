// g++ -std=c++17 -O1 -Wall -Wextra -o /tmp/m test_park_map.cpp && /tmp/m
// Builds random sets of parks with random turns, lets them talk through simulated contacts with a busy, late processor, passes the Wi-Fi packets round with losses, and compares every park's map with the truth.
#include "../park_map/park_map.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <map>
#include <random>
#include <set>
#include <vector>
using namespace parkmap;
static int bad = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
static std::mt19937 rng(7);
static int rnd(int n) { return (int)(rng() % n); }
struct P { uint32_t id; int x, y, turn; Speaker sp; uint32_t dueMs = 0, nextFrame = 0; Listener in[4]; Table t; };
static const int DX[4] = {0, 1, 0, -1}, DY[4] = {-1, 0, 1, 0};
struct Set {
  std::vector<P> p; std::map<std::pair<int, int>, int> at; int power = -1, pside = 0; int late; uint32_t now = 0; long heard = 0, frames = 0, wrong = 0;
  Set(int n, int lateMs) : late(lateMs) {
    p.resize(n); std::vector<std::pair<int, int>> c{{0, 0}};
    for (int i = 0; i < n; i++) {
      std::pair<int, int> q{0, 0}; while (i && (at.count(q))) { auto b = c[rnd((int)c.size())]; int d = rnd(4); q = {b.first + DX[d], b.second + DY[d]}; }
      if (i) c.push_back(q);
      at[q] = i; p[i].id = 0x100000 + rng() % 0xEFFFFF; p[i].x = q.first; p[i].y = q.second; p[i].turn = rnd(4); p[i].nextFrame = rnd(3000);
    }
    for (int i = 0; i < n && power < 0; i++) if (nb(i, 0).first < 0) power = i;                 // the charger goes where a socket is free
    if (power < 0) { power = 0; for (int s = 0; s < 4; s++) if (nb(0, s).first < 0) { p[0].turn = (p[0].turn + s) & 3; break; } }
  }
  std::pair<int, int> nb(int i, int s) { int d = (s + p[i].turn) & 3; auto f = at.find({p[i].x + DX[d], p[i].y + DY[d]}); if (f == at.end()) return {-1, 0}; int j = f->second; return {j, (d + 2 - p[j].turn + 8) & 3}; }
  void run(uint32_t ms, double loss = .2) {
    for (uint32_t e = now + ms; now < e; now++) for (size_t i = 0; i < p.size(); i++) {
      P& a = p[i];
      if (!a.sp.talking() && now >= a.nextFrame) { a.sp.start(a.id, now); a.dueMs = now; a.nextFrame = now + 8000; frames++; }
      if (a.sp.talking() && now >= a.dueMs) {
        uint32_t w; if (a.sp.next(now, w)) for (int s = 0; s < 4; s++) { auto [j, m] = nb((int)i, s); if (j < 0 || !p[j].t.MAX) continue;
          uint32_t us = now * 1000 + rnd(900); if (p[j].in[m].dip(us, now)) { heard++; if (p[j].in[m].id != a.id) wrong++; } p[j].in[m].dip(us + 20, now); }
        a.dueMs = now + w + (rnd(10) ? rnd(3) : rnd(late + 1));          // most timers are on time, one in ten is late
      }
      if (now % 50 == 0) for (int s = 0; s < 4; s++) a.in[s].level(nb((int)i, s).first >= 0, now);
      if (now % 5000 == 37 * i) { Packet k = say((int)i); for (auto& b : p) if (&b == &a || rng() % 1000 >= loss * 1000) b.t.take(k, 1000 + (uint32_t)i, now); }
      if (now % 1000 == 0) a.t.drop(now);
    }
  }
  Packet say(int i) { Packet k{}; memcpy(k.magic, "PKM1", 4); k.id[0] = p[i].id >> 16; k.id[1] = p[i].id >> 8; k.id[2] = p[i].id; k.charger = i == power; snprintf(k.name, 24, "Park %d", i);
    for (int s = 0; s < 4; s++) { auto& l = p[i].in[s]; k.side[s].state = !l.here ? NOBODY : l.id ? PARK : l.silent(now) ? SILENT : WAITING; k.side[s].set(l.id); } return k; }
  bool right(int who) {                            // the map of one park against the truth, turned so that the charger is at the back
    Table& t = p[who].t; t.solve(); if (t.odd) return false; int r = (4 - ((pside + p[power].turn) & 3)) & 3; std::map<uint32_t, std::array<int, 3>> w; int mx = 999, my = 999;
    for (auto& a : p) if (at.count({a.x, a.y}) && at[{a.x, a.y}] == &a - &p[0]) { int x = a.x, y = a.y; for (int k = 0; k < r; k++) { int z = x; x = -y; y = z; } w[a.id] = {x, y, (a.turn + r) & 3}; mx = std::min(mx, x); my = std::min(my, y); }
    if ((int)w.size() != t.n) return false;
    for (int i = 0; i < t.n; i++) { auto f = w.find(t.e[i].id); if (f == w.end() || !t.e[i].placed || t.e[i].x != f->second[0] - mx || t.e[i].y != f->second[1] - my || t.e[i].turn != f->second[2]) return false; }
    return true;
  }
};
int main() {
  for (uint32_t id : {1u, 0xFFFFFFu, 0x123456u}) { Speaker s; Listener l; s.start(id, 0); uint32_t t = 0, w, n = 0; bool got = false; while (s.talking()) { if (s.next(t, w)) { n++; got |= l.dip(t * 1000, t); } t += w; } CHECK(got && l.id == id && n == 66); }
  { int wrong = 0, near = 0; for (int k = 0; k < 20000; k++) {                 // one dip missing, or one false dip added: never a wrong number
      Speaker s; Listener l; uint32_t id = 1 + rng() % 0xFFFFFE; s.start(id, 1000); uint32_t t = 1000, w; int miss = rnd(33), n = 0; bool add = k & 1; s.left = 1; l.last = 0; std::vector<uint32_t> d;
      while (s.talking()) { if (s.next(t, w)) { if (add || n != miss) d.push_back(t * 1000); if (add && n == miss) d.push_back(t * 1000 + 6000 + rnd(30000)); n++; } t += w; }
      for (auto u : d) if (l.dip(u, u / 1000)) wrong++;
      if (l.last && l.last != id) near++; }
    printf("20000 damaged frames: %d believed, %d would have been without the second hearing\n", wrong, near); CHECK(wrong == 0); }
  long f = 0, h = 0, wr = 0; int maps = 0, good = 0;
  for (int k = 0; k < 24; k++) {
    int n = k < 3 ? 1 + k : 2 + rnd(18); Set s(n, k % 2 ? 60 : 8); s.run(75000); for (int i = 0; i < n; i++) { maps++; good += s.right(i); } f += s.frames; h += s.heard; wr += s.wrong;
    if (k % 3 == 2) {                              // pull a park at the rim and plug it in elsewhere, turned
      int i = n - 1; if (i == s.power) continue; s.at.erase({s.p[i].x, s.p[i].y}); std::pair<int, int> q; do { int b = rnd(n - 1), d = rnd(4); q = {s.p[b].x + DX[d], s.p[b].y + DY[d]}; } while (s.at.count(q) || [&] { int d = (s.pside + s.p[s.power].turn) & 3; return q == std::pair<int, int>{s.p[s.power].x + DX[d], s.p[s.power].y + DY[d]}; }());
      s.p[i].x = q.first; s.p[i].y = q.second; s.p[i].turn = rnd(4); s.at[q] = i; for (auto& a : s.p) a.nextFrame = s.now + 1000; s.run(s.late > 20 ? 60000 : 25000); int g = 0; for (int j = 0; j < n; j++) g += s.right(j); maps += n; good += g; }
  }
  printf("%d of %d maps right; %ld frames, %ld heard, %ld wrong\n", good, maps, f, h, wr); CHECK(good == maps && wr == 0);
  puts(bad ? "FAILED" : "park_map: all checks pass"); return bad;
}
