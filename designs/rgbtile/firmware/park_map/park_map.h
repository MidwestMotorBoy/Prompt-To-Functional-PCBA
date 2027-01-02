// park_map.h: how the parks find out who sits next to whom, without any hardware, so that test/test_park_map.cpp can run it on a computer.
// 1. Through the contacts: each park spells its number (the last three bytes of its Wi-Fi address) in short dips of its DETECT lines. Every side hears only the park that touches it, so parks may talk at the same time.
// 2. Over Wi-Fi: each park tells all others which number it hears on which side. 3. Every park puts the same map together from that.
#pragma once
#include <stdint.h>
#include <string.h>

namespace parkmap {

// One frame: a first dip, then 32 more; the time to the next dip is the bit, 40 ms for 0 and 100 ms for 1. 24 bits of number, 8 bits of check.
// Each park sends its frame twice in a row, and a listener believes only what it hears twice in a row.
static constexpr uint32_t BIT0_MS = 40, BIT1_MS = 100, SLACK_MS = 30, QUIET_MS = 300;

inline uint8_t check8(uint32_t id) {
  uint8_t c = 0xA5;
  for (int i = 2; i >= 0; i--) { c ^= (uint8_t)(id >> (8 * i)); for (int k = 0; k < 8; k++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x2F) : (uint8_t)(c << 1); }
  return c;
}

// The speaking side. Call next() when a dip is due: it says whether to dip now, and sets how long to wait until the next call.
struct Speaker {
  uint32_t word = 0; int8_t at = -1; uint8_t left = 0;               // at: -1 idle, 0 the first dip, 1 to 32 the others
  uint32_t due = 0;
  void start(uint32_t id, uint32_t now) { word = (id << 8) | check8(id); at = 0; left = 2; due = now; }
  bool talking() const { return at >= 0; }
  bool next(uint32_t now, uint32_t& waitMs) {
    waitMs = 0;
    if (at < 0) return false;
    if (at > 0 && now - due > SLACK_MS) { at = 0; waitMs = QUIET_MS; due = now + QUIET_MS; return false; }      // came too late, the listener would misread it: start over
    if (at == 32) { if (--left) { at = 0; waitMs = QUIET_MS; due = now + QUIET_MS; } else at = -1; return true; }                                                            // the last dip ends the last bit
    waitMs = (word >> (31 - at)) & 1 ? BIT1_MS : BIT0_MS; at++; due = now + waitMs; return true;
  }
};

// One listening side. dip(): a dip was seen at this time in microseconds. level(): the pin, looked at every 50 ms or so.
struct Listener {
  static constexpr uint32_t GONE_MS = 300, FORGET_MS = 60000, SILENT_MS = 45000;
  uint32_t word = 0, lastUs = 0, id = 0, last = 0, idMs = 0, hereMs = 0, highMs = 0; uint8_t bits = 0; bool started = false, here = false, high = true;
  bool dip(uint32_t us, uint32_t nowMs) {          // true: a whole number was heard
    uint32_t d = us - lastUs;
    if (started && d < 5000) return false;         // the same dip, seen twice
    lastUs = us;
    bool b0 = d > 1000 * (BIT0_MS - 12) && d < 1000 * (BIT0_MS + 36), b1 = d > 1000 * (BIT1_MS - 12) && d < 1000 * (BIT1_MS + 40);
    if (!started || !(b0 || b1)) { started = true; bits = 0; word = 0; return false; }
    word = (word << 1) | (b1 ? 1u : 0u);
    if (++bits < 32) return false;
    uint32_t n = word >> 8; uint8_t c = (uint8_t)word; bits = 0; word = 0;
    if (!n || check8(n) != c) return false;
    if (n != last) { last = n; return false; }
    id = n; idMs = nowMs; return true;
  }
  void level(bool pinLow, uint32_t now) {          // low: a live neighbor
    if (pinLow) { if (!here) { here = true; hereMs = now; } high = false; }
    else { if (!high) { high = true; highMs = now; } if (here && now - highMs > GONE_MS) { here = false; id = last = 0; } }
    if (id && now - idMs > FORGET_MS) { id = 0; hereMs = now; }
  }
  bool silent(uint32_t now) const { return here && !id && now - hereMs > SILENT_MS; }       // power but no number: a park whose module is dead
};

enum : uint8_t { NOBODY = 0, WAITING = 1, PARK = 2, SILENT = 3 };
struct Side { uint8_t state; uint8_t id[3]; uint32_t num() const { return ((uint32_t)id[0] << 16) | ((uint32_t)id[1] << 8) | id[2]; } void set(uint32_t n) { id[0] = n >> 16; id[1] = n >> 8; id[2] = n; } };
// What every park broadcasts. charger: bit 0 while a charger gives this park 20 V, bit 1 while it heats with its LEDs off; the other bits are free and must be ignored.
// The first 48 bytes never change. New fields go to the end, and a receiver takes any length from 48 up, so old and new firmware keep seeing each other.
struct Packet { char magic[4]; uint8_t id[3]; uint8_t charger; Side side[4]; char name[24]; uint8_t version, dim; int8_t rssi; uint8_t spare; uint32_t ms; };      // dim: 255 full light, 0 off for heat. ms: since start
static constexpr int PACKET_MIN = 48;
static_assert(sizeof(Packet) == 56, "packet size");

struct Entry { uint32_t id, ip, seen; Side side[4]; char name[24]; int8_t x, y; uint8_t turn, charger, bad, version, dim; int8_t rssi; bool placed, mine; uint32_t badMs[4], quietMs; };      // mine: joined to this park, not another set on the same Wi-Fi. bad: bit k for a bad contact on side k
struct Table {
  static constexpr int MAX = 24; static constexpr uint32_t GONE_MS = 45000, EXPIRE_MS = 90000, HOT_KEEP_MS = 600000, FRESH_MS = 30000, BAD_MS = 60000, QUIET_MS = 120000;
  enum : uint8_t { CHARGER = 1, HOT = 2, KNOWN = 3 };
  Entry e[MAX]; int n = 0; bool odd = false;       // odd: the sides contradict each other
  int find(uint32_t id) const { for (int i = 0; i < n; i++) if (e[i].id == id) return i; return -1; }
  bool take(const uint8_t* data, int len, uint32_t ip, uint32_t now) {      // as it came over Wi-Fi: short ones from older firmware are filled with zeros, longer ones from newer firmware cut
    if (len < PACKET_MIN) return false;
    Packet p; memset(&p, 0, sizeof(p)); memcpy(&p, data, len < (int)sizeof(p) ? len : (int)sizeof(p)); return take(p, ip, now);
  }
  bool take(const Packet& p, uint32_t ip, uint32_t now) {       // true: something changed
    if (memcmp(p.magic, "PKM1", 4)) return false;
    uint32_t id = ((uint32_t)p.id[0] << 16) | ((uint32_t)p.id[1] << 8) | p.id[2]; int i = find(id); bool fresh = i < 0;
    if (!id) return false;
    if (fresh && n == MAX) { int k = -1; for (int j = 0; j < n; j++) if (!e[j].mine && (k < 0 || e[j].seen - now > e[k].seen - now)) k = j; if (k < 0) return false; e[k] = e[--n]; }      // full: a park of another set makes room
    if (fresh) { i = n++; memset(&e[i], 0, sizeof(Entry)); e[i].id = id; }
    bool ch = fresh || memcmp(e[i].side, p.side, sizeof(p.side)) || strncmp(e[i].name, p.name, 23) || e[i].ip != ip || ((e[i].charger ^ p.charger) & KNOWN);
    e[i].charger = p.charger & KNOWN; e[i].version = p.version; e[i].dim = p.dim; e[i].rssi = p.rssi; e[i].ip = ip; e[i].seen = now; memcpy(e[i].side, p.side, sizeof(p.side)); memcpy(e[i].name, p.name, 24); e[i].name[23] = 0;
    return ch;
  }
  void only(uint32_t id) { int i = find(id); if (i >= 0) { e[0] = e[i]; n = 1; } else n = 0; }
  // A park that went quiet leaves the map after 45 s when no neighbor feels it any more, and after 90 s otherwise: lost packets alone must not take it away. A park that was heating stays listed for 10 minutes.
  bool drop(uint32_t now) {
    bool ch = false;
    for (int i = 0; i < n;) {
      uint32_t age = now - e[i].seen; bool felt = false;
      if (age > GONE_MS) for (int j = 0; j < n; j++) if (j != i && now - e[j].seen < FRESH_MS) for (const Side& s : e[j].side) felt |= s.state == PARK && s.num() == e[i].id;
      if (age > (e[i].charger & HOT ? HOT_KEEP_MS : felt ? EXPIRE_MS : GONE_MS)) { e[i] = e[--n]; ch = true; } else i++;
    }
    return ch;
  }
  // Sides 0 to 3 run clockwise from the top, seen from above. turn: quarter turns clockwise. x to the right, y to the front.
  // The park with the charger comes first, turned so that its USB-C side, side 0, is at the back. Without one, or with two, the lowest number comes first.
  // Only parks joined to park me count, so two sets on one Wi-Fi do not mix.
  int toward(int a, int s, int& m) const {          // the park on side s of a, when both hear each other; m: its side
    if (e[a].side[s].state != PARK) return -1;
    int b = find(e[a].side[s].num()); m = -1; if (b < 0) return -1;
    for (int k = 0; k < 4; k++) if (e[b].side[k].state == PARK && e[b].side[k].num() == e[a].id) m = k;
    return m < 0 ? -1 : b;                           // -1 also when it has not heard us yet
  }
  void solve(uint32_t me) {
    odd = false; for (int i = 0; i < n; i++) e[i].placed = e[i].mine = false;
    int root = -1, q[MAX], h = 0, t = 0, m, me1 = find(me); if (me1 < 0) return;
    e[me1].mine = true; q[t++] = me1; while (h < t) { int a = q[h++]; for (int s = 0; s < 4; s++) { int b = toward(a, s, m); if (b >= 0 && !e[b].mine) { e[b].mine = true; q[t++] = b; } } }
    for (int i = 0; i < n; i++) {
      if (!e[i].mine) continue;
      uint8_t c = e[i].charger & CHARGER, r = root < 0 ? 0 : e[root].charger & CHARGER; if (root < 0 || c > r || (c == r && e[i].id < e[root].id)) root = i;
    }
    h = t = 0; e[root].placed = true; e[root].x = e[root].y = 0; e[root].turn = 0; q[t++] = root;
    static const int8_t DX[4] = {0, 1, 0, -1}, DY[4] = {-1, 0, 1, 0};
    while (h < t) {
      const int a = q[h++];
      for (int s = 0; s < 4; s++) {
        int b = toward(a, s, m); if (b < 0) continue;
        int d = (s + e[a].turn) & 3; int8_t x = e[a].x + DX[d], y = e[a].y + DY[d]; uint8_t w = (d + 2 - m + 8) & 3;
        if (!e[b].placed) { e[b].placed = true; e[b].x = x; e[b].y = y; e[b].turn = w; q[t++] = b; }
        else if (e[b].x != x || e[b].y != y || e[b].turn != w) odd = true;
      }
    }
    int8_t mx = 127, my = 127; for (int i = 0; i < n; i++) if (e[i].placed) { if (e[i].x < mx) mx = e[i].x; if (e[i].y < my) my = e[i].y; }
    for (int i = 0; i < n; i++) if (e[i].placed) { e[i].x -= mx; e[i].y -= my; }
  }
  // A park hears a neighbor, but for a minute that neighbor's own word is that nobody is there on any side that could be this one: the contact that wakes this park's
  // side switch is open. The lights look normal, yet the whole current goes through the transistor the wrong way and heats it. Call once a second; true: a change.
  bool joints(uint32_t now) {
    bool ch = false;
    for (int i = 0; i < n; i++) {
      uint8_t was = e[i].bad; e[i].bad = 0;
      for (int s = 0; s < 4; s++) {
        int b = e[i].side[s].state == PARK ? find(e[i].side[s].num()) : -1; bool open = b >= 0, nobody = false;
        if (open && (now - e[i].seen >= FRESH_MS || now - e[b].seen >= FRESH_MS)) { e[i].bad |= was & (1 << s); continue; }      // old news: neither starts an alarm nor ends one
        if (open && !e[i].mine && !e[b].mine) open = false;                     // another set on the same Wi-Fi looks after itself
        for (int k = 0; open && k < 4; k++) { const Side& o = e[b].side[k]; if (o.state == NOBODY) nobody = true; else if (o.state != PARK || o.num() == e[i].id) open = false; }      // WAITING or SILENT could be us
        if (!open || !nobody) { e[i].badMs[s] = 0; continue; }
        if (!e[i].badMs[s]) e[i].badMs[s] = now | 1;
        if (now - e[i].badMs[s] + 1 > BAD_MS) e[i].bad |= 1 << s;
      }
      ch |= was != e[i].bad;
    }
    return ch;
  }
  bool anyBad() const { for (int i = 0; i < n; i++) if (e[i].bad) return true; return false; }
  int chargers() const { int c = 0; for (int i = 0; i < n; i++) c += e[i].mine && (e[i].charger & CHARGER); return c; }
  int hot() const { for (int i = 0; i < n; i++) if (e[i].charger & HOT) return i; return -1; }              // any set: a safety message
  bool ours(int i) const { if (e[i].mine) return true; for (const Side& s : e[i].side) { int b = s.state == PARK ? find(s.num()) : -1; if (b >= 0 && e[b].mine) return true; } return false; }      // also over a joint that works one way only
  int ourHot(uint32_t not_id = 0) const { for (int i = 0; i < n; i++) if ((e[i].charger & HOT) && e[i].id != not_id && ours(i)) return i; return -1; }
  // A side with power behind it but no number for two minutes more: a park whose module is dead, and with it its heat guard. Not in the first five minutes, when parks are still being set up. Returns the park that feels it
  int quiet(uint32_t now) {
    int r = -1;
    for (int i = 0; i < n; i++) {
      bool q = false; for (const Side& s : e[i].side) q |= s.state == SILENT;
      if (!q || !e[i].mine) { e[i].quietMs = 0; continue; }
      if (!e[i].quietMs) e[i].quietMs = now | 1;
      if (now - e[i].quietMs + 1 > QUIET_MS && now > 300000) r = i;
    }
    return r;
  }
};

}  // namespace parkmap
