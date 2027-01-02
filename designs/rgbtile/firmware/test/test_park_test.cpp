// g++ -std=c++17 -Wall -Wextra -o /tmp/t test_park_test.cpp && /tmp/t
#include <cmath>
#include "../park_test/park_test.h"
#include <cassert>
#include <cstdlib>
int main() {
  char b[ParkTest::MAX_LINE + 10]; ParkTest p; int n = p.line(b, ParkTest::MAX_LINE); assert(n > 0 && (int)strlen(b) == n); printf("%3d  %s", n, b);
  // the longest line there can be
  p.id = 0xFFFFFF; p.rev = 255; p.flashKb = 16384; p.raw = 99999; p.tempC = 199.9; p.heat = 4; p.presses = 200; p.charger = true; p.nets = 999; p.best = -120; p.upS = 4000000000u; p.reason = 6; for (auto& s : p.side) s = 4; p.name = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  n = p.line(b, ParkTest::MAX_LINE); assert(n > 0 && n < 128); printf("%3d  %s", n, b); p.tempC = -99.8; n = p.line(b, ParkTest::MAX_LINE); assert(n > 0 && n < 128); printf("%3d  %s", n, b); int longest = n;
  for (size_t s = 0; s <= (size_t)longest + 1; s++) { char c[200]; memset(c, 7, sizeof(c)); int k = p.line(c, s); assert(k == 0 || (k == longest && (size_t)k < s + 1)); for (size_t i = s; i < sizeof(c); i++) assert(c[i] == 7); }      // never writes past the end
  // random values: always fits
  for (int i = 0; i < 200000; i++) { p.id = rand(); p.rev = rand(); p.flashKb = rand(); p.raw = rand() - rand(); p.tempC = (rand() % 400000 - 200000) / 7.f; p.heat = rand(); p.presses = rand(); p.nets = rand() - rand(); p.best = rand() - rand(); p.upS = rand(); p.reason = rand(); for (auto& s : p.side) s = rand(); n = p.line(b, ParkTest::MAX_LINE); assert(n > 0 && n < 128 && (int)strlen(b) == n); }
  assert(parkTestColor(0) == 0 && parkTestColor(1499) == 0 && parkTestColor(1500) == 160u << 16 && parkTestColor(3500) == 160u << 8 && parkTestColor(5500) == 160u && parkTestColor(7499) == 160u && parkTestColor(7500) == 0 && parkTestColor(4000000000u) == 0);
  puts("park_test: all checks pass");
}
