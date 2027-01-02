// park_test.h: what a new park tells the computer about itself, without any hardware, so that test_park_test.cpp can run it on a computer.
// Once a second, as long as the park has no Wi-Fi, one line goes out of the setup hole TX (GPIO1, 115200): load_parks.py reads it and decides good or bad.
// At most 104 characters: the chip's own send buffer holds 128, so printing never makes the main loop wait.
//   PKT1 a1b2c3 r7 f4096 a138 t234 h1 b1 p0 c1 n7 w-52 u12 x0 s0004 =Glacier*1A2B
// number, firmware rev, flash in kB (what the chip says), analog input 0..1023, board temperature x 10 (-999: none), heat guard state, button pin now (1 = not pressed), presses since the start (up to 9),
// charger seen, Wi-Fi networks heard (-1: not listened yet), the strongest in dBm, seconds since the main loop began, reason of the last start, sides 1 to 4, name.
// Sides: 0 nobody, 1 somebody, number not heard yet, 2 another park, 3 somebody without a number, 4 this park's own number, which means that a tester plug sits there.
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

struct ParkTest {
  uint32_t id = 0; uint8_t rev = 0; uint16_t flashKb = 0; int raw = 0; float tempC = NAN; uint8_t heat = 0; bool button = true; uint8_t presses = 0; bool charger = false;
  int nets = -1, best = 0; uint32_t upS = 0; uint8_t reason = 0, side[4] = {0, 0, 0, 0}; const char* name = "";
  static constexpr int MAX_LINE = 120;

  static uint16_t check(const char* p, int n) { uint16_t c = 0xFFFF; while (n--) { c ^= (uint16_t)((uint8_t)*p++ << 8); for (int k = 0; k < 8; k++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1); } return c; }      // as in park_name.h
  static int between(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

  int line(char* out, size_t size) const {      // returns the length, 0 if it does not fit
    int t = tempC != tempC ? -999 : between((int)(tempC * 10 + (tempC < 0 ? -.5f : .5f)), -998, 1999);
    int n = snprintf(out, size, "PKT1 %06x r%u f%u a%d t%d h%u b%d p%u c%d n%d w%d u%u x%u s%u%u%u%u =%.23s", (unsigned)(id & 0xFFFFFF), rev, flashKb, between(raw, 0, 1023), t, heat % 10u, button, presses > 9 ? 9 : presses, charger,
                     between(nets, -1, 99), between(best, -99, 0), (unsigned)(upS > 99999 ? 99999 : upS), reason % 10u, side[0] % 10u, side[1] % 10u, side[2] % 10u, side[3] % 10u, name);
    if (n <= 0 || n + 8 > (int)size) return 0;
    return n + snprintf(out + n, size - n, "*%04X\r\n", check(out, n));
  }
};

// The lights of the test: all red, all green, all blue, two seconds each, from 1.5 s after the main loop began (the heat guard needs 1.25 s). 0: no test light
// Counted from the first pass of the main loop and not from the start: the very first start formats the storage first, which can take longer than the whole show.
inline uint32_t parkTestColor(uint32_t sinceFirstLoopMs) {
  if (sinceFirstLoopMs < 1500 || sinceFirstLoopMs >= 7500) return 0;
  return 160u << (16 - 8 * ((sinceFirstLoopMs - 1500) / 2000));
}
