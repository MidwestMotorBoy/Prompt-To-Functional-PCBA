// g++ -std=c++17 -O1 -Wall -Wextra -o /tmp/m test_park_map.cpp && /tmp/m
// Builds random sets of parks with random turns, lets them talk through simulated contacts with a busy, late processor, passes the Wi-Fi packets round with losses, and compares every park's map with the truth.
#include "../park_map/park_map.h"
#include <algorithm>
#include <array>
#include <cstdio>
#include <map>
#include <random>
#include <set>
#include <string>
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
    Table& t = p[who].t; t.solve(p[who].id); if (t.odd) return false; int r = (4 - ((pside + p[power].turn) & 3)) & 3; std::map<uint32_t, std::array<int, 3>> w; int mx = 999, my = 999;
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
  { // the Wi-Fi goes from one park to all others, also over late timers, and never arrives wrong
    for (auto [ss, pw] : {std::pair<std::string, std::string>{"Home", "correct horse battery"}, {std::string(32, 'x'), std::string(64, 'f')}, {"caf\xc3\xa9", ""}}) for (int late : {8, 60}) for (int n : {2, 20}) {
      Set s(n, late); std::vector<int> has(n), at(n), sd(n, -1); std::vector<Gift> g(n); std::vector<uint32_t> say(n), rest(n); Gift o; int np = o.pack(ss.c_str(), pw.c_str(), "4821"); CHECK(np > 0); has[s.power] = 1; int wrong = 0, left = n - 1, dist = 0;
      for (int i = 0; i < n; i++) say[i] = rnd(8000);
      for (; left && s.now < 3600000; s.now++) for (int i = 0; i < n; i++) { P& a = s.p[i]; uint32_t now = s.now;
        if (a.sp.talking()) rest[i] = now; else if (now >= say[i]) { a.sp.start(a.id, now, !has[i]); a.dueMs = now; say[i] = now + 8000; }
        else if (has[i] && now - rest[i] > QUIET_MS && std::any_of(a.in, a.in + 4, [](Listener& l) { return l.here && l.id && l.need; })) { a.sp.part(at[i], o.d + 4 * at[i], now); at[i] = (at[i] + 1) % np; a.dueMs = now; }
        if (a.sp.talking() && now >= a.dueMs) { uint32_t w; if (a.sp.next(now, w)) for (int k = 0; k < 4; k++) { auto [j, m] = s.nb(i, k); if (j < 0) continue; s.p[j].in[m].dip(now * 1000 + rnd(900), now);
              if (s.p[j].in[m].gotPart) { s.p[j].in[m].gotPart = false; if (has[j] || (sd[j] >= 0 && sd[j] != m)) continue; sd[j] = m; if (g[j].take(s.p[j].in[m].part)) { if (ss != g[j].ssid() || pw != g[j].pass() || strcmp(g[j].pin(), "4821")) wrong++; has[j] = has[i] + 1; dist = std::max(dist, has[i]); left--; } } }
          a.dueMs = now + w + (rnd(late > 30 ? 100 : 10) ? rnd(3) : rnd(late + 1)); }          // the 60 ms ones one in a hundred: nothing in the firmware should block that long
        if (now % 50 == 0) for (int k = 0; k < 4; k++) a.in[k].level(s.nb(i, k).first >= 0, now); }
      printf("Wi-Fi to %d parks, %d parts, timers up to %d ms late: %u s, %d steps\n", n - 1, np, late, s.now / 1000, dist); CHECK(!left && !wrong);
    }
    for (int k = 0; k < 6; k++) { // everyone has an old PIN; the park with the charger is set up anew: all take it, then all fall silent
      int n = k < 2 ? 2 : 20; Set s(n, 8); std::vector<Gift> in(n), out(n); std::vector<Spread> sp(n); std::vector<std::string> pin(n, "1111"); std::vector<uint32_t> say(n), rest(n); std::vector<int> at(n); pin[s.power] = "4821"; sp[s.power].begin(); uint32_t all = 0, quiet = 0;
      for (int i = 0; i < n; i++) { say[i] = rnd(8000); if (k & 1) sp[i].done = true; }
      for (; !quiet && s.now < 3 * Spread::LAST_MS; s.now++) { bool any = false; for (int i = 0; i < n; i++) { P& a = s.p[i]; uint32_t now = s.now; sp[i].over(now); bool t = sp[i].talk(true, now); any |= t;
          if (a.sp.talking()) rest[i] = now; else if (now >= say[i]) { a.sp.start(a.id, now); a.dueMs = now; say[i] = now + 20000; }
          else if (t && now - rest[i] > QUIET_MS) { int np = out[i].pack("Home", "correct horse battery", pin[i].c_str()); at[i] %= np; a.sp.part(at[i] | TAKE, out[i].d + 4 * at[i], now); at[i]++; a.dueMs = now; }
          if (a.sp.talking() && now >= a.dueMs) { uint32_t w; if (a.sp.next(now, w)) for (int q = 0; q < 4; q++) { auto [j, m] = s.nb(i, q); if (j < 0) continue; auto& l = s.p[j].in[m]; l.dip(now * 1000 + rnd(900), now); if (!l.gotPart) continue; l.gotPart = false; if (j == s.power || !in[j].take(l.part)) continue;
                bool fresh = pin[j] != in[j].pin(); pin[j] = in[j].pin(); sp[j].heard(fresh); }
            a.dueMs = now + w + rnd(3); } }
        if (!all && std::all_of(pin.begin(), pin.end(), [](auto& x) { return x == "4821"; })) all = s.now;
        if (!any) quiet = s.now; }
      printf("New PIN in %d parks: all have it after %u s, silent after %u s\n", n, all / 1000, quiet / 1000); CHECK(all && quiet); }
    Gift o; CHECK(!o.pack("", "x", "1234") && !o.pack("a", "x", "") && !o.pack(std::string(33, 'a').c_str(), "", "1234")); int ok = 0;      // random and damaged parts
    for (int k = 0; k < 200000; k++) { Gift g; int np = o.pack("Home", "password1", "4821"), b = rnd(np); for (int i = 0; i < np; i++) { uint8_t q[5] = {(uint8_t)i}; memcpy(q + 1, o.d + 4 * i, 4); if (i == b) q[1 + rnd(4)] ^= 1 << rnd(8); if (g.take(q) && (strcmp(g.ssid(), "Home") || strcmp(g.pass(), "password1") || strcmp(g.pin(), "4821"))) ok++; } uint8_t q[5]; for (int i = 0; i < 20; i++) { for (auto& x : q) x = rng(); g.take(q); } }
    CHECK(ok == 0);
    for (const char* y : {"192.168.1.20", "http://192.168.1.20", "http://10.0.0.4:8123", "wled-a1b2c3.local", "WLED-A1B2C3", "172.20.1.1", "park.lan", "4.3.2.1", "wled.home.arpa"}) CHECK(homeName(y));
    for (const char* y : {"https://evil.com", "evil.com", "null", "", "http://8.8.8.8", "192.168.1.20.evil.com", "http://local.evil.com", "172.32.0.1", "https://evillocal.com:80"}) CHECK(!homeName(y));
  }
  { // for later versions: texts behind the PIN are taken and ignored, also behind the longest name and password
    for (auto [ss, pw] : {std::pair<std::string, std::string>{"Home", "correct horse battery"}, {std::string(32, 'x'), std::string(64, 'f')}}) for (int more : {0, 1, 15}) {
      Gift o, g; CHECK(o.pack(ss.c_str(), pw.c_str(), "4821", 7)); int n = o.d[0]; if (more) { memset(o.d + 3 + n, 'k', more - 1); o.d[2 + n + more] = 0; n += more; o.d[0] = n; } uint16_t k = crc16(o.d, n + 3); o.d[n + 3] = k >> 8; o.d[n + 4] = k; int np = Gift::parts(n); bool ok = false; CHECK(np <= Gift::PARTS);
      for (int i = 0; i < np; i++) { uint8_t q[5] = {(uint8_t)i}; memcpy(q + 1, o.d + 4 * i, 4); ok = g.take(q); } CHECK(ok && ss == g.ssid() && pw == g.pass() && !strcmp(g.pin(), "4821") && g.no() == 7); } }
  { // an alarm reaches the far end of a row of 20 and ends everywhere within three minutes of its cause. Each park may speak every 8 s, a message takes 4 s
    Alarm a[20]; struct Air { uint32_t at; int from; uint8_t q[4]; }; std::vector<Air> air; uint32_t all = 0, end = 0;
    for (uint32_t now = 1000; now < 1200000 && !end; now += 250) { if (now < 300000) a[0].mine(0x123456, now);
      for (int i = 0; i < 20; i++) if (a[i].due(now, 8000)) { Air x{now + 4000, i, {0}}; memcpy(x.q, a[i].q, 4); air.push_back(x); }
      for (size_t k = 0; k < air.size();) if (air[k].at <= now) { for (int j : {air[k].from - 1, air[k].from + 1}) if (j >= 0 && j < 20) a[j].hear(air[k].q, now); air.erase(air.begin() + k); } else k++;
      int on = 0; for (auto& x : a) { on += x.on(now); CHECK(!x.on(now) || x.id() == 0x123456); } if (on == 20 && !all) all = now; if (now > 300000 && !on) end = now; }
    printf("An alarm is in all 20 parks after %u s and over %u s after its cause\n", all / 1000, (end - 300000) / 1000); CHECK(all && all < 150000 && end && end < 480000); }
  { // whom the neighbor hears: 0 nobody, 1 no number yet. Alarm only if it hears nobody somewhere and me nowhere, for 45 s
    const uint32_t me = 0xA1B2C3; const uint8_t i = Ears::mark(me), x = Ears::mark(0x111111); auto go = [&](std::initializer_list<uint8_t> q, int times) { Ears e; uint8_t b[4]; int k = 0; for (uint8_t y : q) b[k++] = y; for (int n = 0; n < times; n++) e.heard(2, b, me, 1000 + 30000 * n); return e.deaf; };
    CHECK(!go({0, i, 0, 0}, 9) && !go({0, 1, 0, 0}, 9) && !go({x, x, x, x}, 9) && !go({0, x, 0, 0}, 2) && go({0, x, 0, 0}, 3) == 4 && i > 1 && x != i); }
  long f = 0, h = 0, wr = 0; int maps = 0, good = 0;
  for (int k = 0; k < 24; k++) {
    int n = k < 3 ? 1 + k : 2 + rnd(18); Set s(n, k % 2 ? 60 : 8); s.run(75000); for (int i = 0; i < n; i++) { maps++; good += s.right(i); } f += s.frames; h += s.heard; wr += s.wrong;
    if (k % 3 == 2) {                              // pull a park at the rim and plug it in elsewhere, turned
      int i = n - 1; if (i == s.power) continue; s.at.erase({s.p[i].x, s.p[i].y}); std::pair<int, int> q; do { int b = rnd(n - 1), d = rnd(4); q = {s.p[b].x + DX[d], s.p[b].y + DY[d]}; } while (s.at.count(q) || [&] { int d = (s.pside + s.p[s.power].turn) & 3; return q == std::pair<int, int>{s.p[s.power].x + DX[d], s.p[s.power].y + DY[d]}; }());
      s.p[i].x = q.first; s.p[i].y = q.second; s.p[i].turn = rnd(4); s.at[q] = i; for (auto& a : s.p) a.nextFrame = s.now + 1000; s.run(s.late > 20 ? 60000 : 25000); int g = 0; for (int j = 0; j < n; j++) g += s.right(j); maps += n; good += g; }
  }
  { // contacts that fail on one line only: park 1 hears park 0, park 0 does not hear park 1
    auto pk = [](uint32_t id, std::array<std::pair<int, uint32_t>, 4> sd, int ch = 0) { Packet k{}; memcpy(k.magic, "PKM1", 4); k.id[0] = id >> 16; k.id[1] = id >> 8; k.id[2] = id; k.charger = ch; for (int i = 0; i < 4; i++) { k.side[i].state = sd[i].first; k.side[i].set(sd[i].second); } return k; };
    std::pair<int, uint32_t> no{NOBODY, 0}, wait{WAITING, 0}; auto pa = [](uint32_t i) { return std::pair<int, uint32_t>{PARK, i}; };
    Table t; uint32_t now = 5000; auto go = [&](Packet a, Packet b, int sec) { for (int i = 0; i < sec; i++, now += 1000) { if (i % 11 == 0) { t.take(a, 1, now); t.take(b, 2, now); t.solve(1); } t.joints(now); } };
    go(pk(1, {no, pa(2), no, no}, 1), pk(2, {no, no, no, pa(1)}), 90); CHECK(!t.anyBad());                       // a good joint
    go(pk(1, {no, no, no, no}, 1), pk(2, {no, no, no, pa(1)}), 50); CHECK(!t.anyBad());
    go(pk(1, {no, no, no, no}, 1), pk(2, {no, no, no, pa(1)}), 20); CHECK(t.anyBad() && t.e[t.find(2)].bad == 8 && !t.e[t.find(1)].bad);
    go(pk(1, {no, pa(2), no, no}, 1), pk(2, {no, no, no, pa(1)}), 12); CHECK(!t.anyBad());                       // seated again
    go(pk(1, {no, wait, no, no}, 1), pk(2, {no, no, no, pa(1)}), 90); CHECK(!t.anyBad());                       // it feels someone, number not heard yet
    go(pk(1, {pa(7), pa(8), pa(9), pa(5)}), pk(2, {no, no, no, pa(1)}), 90); CHECK(!t.anyBad());                // no free side: old news, not a contact
    t.take(pk(1, {no, no, no, no}), 1, now); for (int i = 0; i < 90; i++, now += 1000) { if (i % 11 == 0) t.take(pk(2, {no, no, no, pa(1)}), 2, now); t.joints(now); } CHECK(!t.anyBad());   // its Wi-Fi is gone: cannot tell
    Table u; for (uint32_t i : {10u, 11u}) u.take(pk(i, {no, pa(21 - i), no, no}, 1), i, now); u.solve(10); CHECK(u.chargers() == 2); CHECK(u.hot() < 0); u.take(pk(10, {no, pa(11), no, no}, 3), 1, now); CHECK(u.hot() == u.find(10) && u.ourHot() >= 0 && u.ourHot(10) < 0);
    u.take(pk(3, {no, no, pa(4), no}, 1), 3, now); u.take(pk(4, {pa(3), no, no, no}), 4, now); u.solve(4); CHECK(u.chargers() == 1 && u.e[u.find(3)].placed && !u.e[u.find(10)].placed);      // another set on the same Wi-Fi
    for (uint32_t i = 100; i < 160; i++) u.take(pk(i, {no, no, no, no}), i, now + i);
    CHECK(u.n == Table::MAX && u.find(3) >= 0 && u.find(4) >= 0 && u.find(159) >= 0);
    { Table a, b; uint32_t m = 400000; auto bad1 = [&](Table& q) { q.take(pk(1, {no, no, no, no}, 1), 1, m); q.take(pk(2, {no, no, no, pa(1)}), 2, m); q.take(pk(50, {no, no, no, no}), 50, m); };      // another set's bad contact is not ours, unless we are part of it
      for (int i = 0; i < 90; i++, m += 1000) { if (i % 11 == 0) { bad1(a); a.solve(50); bad1(b); b.solve(2); } a.joints(m); b.joints(m); } CHECK(!a.anyBad() && b.anyBad());
      for (int i = 0; i < 45; i++, m += 1000) b.joints(m); CHECK(b.anyBad());                                          // three lost packets do not end the alarm
      a.take(pk(7, {no, no, no, no}, 2), 7, m); a.solve(50); CHECK(a.hot() >= 0 && a.ourHot() < 0); a.drop(m + 200000); CHECK(a.hot() >= 0); a.drop(m + 700000); CHECK(a.hot() < 0); }
    { Table q; uint32_t m = 400000; q.take(pk(1, {no, pa(2), no, no}, 1), 1, m); q.take(pk(2, {no, no, no, pa(1)}), 2, m); q.take(pk(1, {no, pa(2), no, no}, 1), 1, m + 60000); q.drop(m + 60000); CHECK(q.n == 2); q.take(pk(1, {no, no, no, no}, 1), 1, m + 61000); q.drop(m + 61000); CHECK(q.n == 1); }   // felt by a neighbor: stays; lifted out: gone
    { Table q; uint32_t m = 400000; std::pair<int, uint32_t> dead{SILENT, 0}; int r = -1; for (int i = 0; i < 130; i++, m += 1000) { if (i % 11 == 0) { q.take(pk(1, {no, dead, no, no}, 1), 1, m); q.solve(1); } r = q.quiet(m); if (i == 100) CHECK(r < 0); } CHECK(r == q.find(1)); CHECK(q.quiet(200000) < 0); }
    { Table q; Packet k = pk(9, {no, no, no, no}, 1 | 4 | 128); k.version = 7; k.rssi = -61; uint8_t raw[72] = {0}; memcpy(raw, &k, sizeof(k)); CHECK(!q.take(raw, 47, 9, 1) && !q.n); CHECK(q.take(raw, 48, 9, 1) && q.e[0].charger == 1 && q.e[0].version == 0);      // old, present and future lengths
      CHECK(!q.take(raw, 56, 9, 2) && q.e[0].version == 7 && q.e[0].rssi == -61); CHECK(!q.take(raw, 64, 9, 3) && q.e[0].version == 7); } }
  printf("%d of %d maps right; %ld frames, %ld heard, %ld wrong\n", good, maps, f, h, wr); CHECK(good == maps && wr == 0);
  puts(bad ? "FAILED" : "park_map: all checks pass"); return bad;
}
