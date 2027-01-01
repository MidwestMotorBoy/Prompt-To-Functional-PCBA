// g++ -std=c++17 -Wall -Wextra -o /tmp/t test_park_heat.cpp && /tmp/t
#include "../park_heat/park_heat.h"
#include <cstdio>
#include <initializer_list>
static int bad = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
static int rawAt(float c) { float r = 100000 * expf(4250 * (1 / (c + 273.15f) - 1 / 298.15f)), v = 3.3f * 4700 / (r + 4700); int x = lroundf(v * 1023); return x > 1023 ? 1023 : x; }
struct Rig { ParkHeat h; uint32_t t = 0; void hold(float c, int k = 5) { while (k--) raw(rawAt(c)); } void raw(int r) { t += 250; h.reading(r, t); } };
int main() {
  for (float c : {0.f, 25.f, 45.f, 50.f, 60.f, 75.f}) CHECK(fabsf(ParkHeat::adcToC(rawAt(c)) - c) < (c < 20 ? .7f : .25f));
  { Rig r; CHECK(!r.h.lit(r.t)); r.hold(25, 4); CHECK(!r.h.lit(r.t)); r.hold(25, 1); CHECK(r.h.lit(r.t)); CHECK(r.h.dim(r.t) == 255); }      // dark until five readings are in
  { Rig r; r.hold(44); CHECK(r.h.dim(r.t) == 255); r.hold(47.5); CHECK(r.h.state == ParkHeat::DIMMED && r.h.dim(r.t) > 120 && r.h.dim(r.t) < 160 && r.h.lit(r.t));
    r.hold(50.3); CHECK(r.h.state == ParkHeat::TOO_HOT && !r.h.lit(r.t) && r.h.dim(r.t) == 0);
    r.hold(46); CHECK(!r.h.lit(r.t)); r.hold(44.5); CHECK(r.h.lit(r.t)); }                                   // off at the limit, back only 5 C below
  { Rig r; r.hold(30); r.raw(1023); r.raw(0); CHECK(r.h.lit(r.t)); }                                              // two wild readings do nothing
  { Rig r; r.hold(30); for (int i = 0; i < 3; i++) r.raw(0); CHECK(r.h.state == ParkHeat::SENSOR_FAULT && !r.h.lit(r.t)); }       // RT1 open
  { Rig r; r.hold(30); for (int i = 0; i < 3; i++) r.raw(1023); CHECK(r.h.state == ParkHeat::TOO_HOT && !r.h.lit(r.t)); }         // RT1 shorted
  { Rig r; r.hold(30); CHECK(r.h.lit(r.t + 999)); CHECK(!r.h.lit(r.t + 1000)); }                             // readings stopped
  { Rig r; r.h.load(200, -3, 99); CHECK(r.h.limitC == 60 && r.h.dimSpanC == 1 && r.h.offsetC == 5); r.h.load(NAN, NAN, NAN); CHECK(r.h.limitC == 50 && r.h.dimSpanC == 5 && r.h.offsetC == 0);
    r.h.load(200, 5, 0); r.hold(60.5); CHECK(!r.h.lit(r.t)); }                                                     // no setting passes 60 C
  { Rig r; r.t = 0xFFFFFF00u; r.hold(30); CHECK(r.h.lit(r.t)); }                                                  // millis() wraps after 49 days
  { Rig r; r.hold(30, 100000); CHECK(r.h.lit(r.t)); for (int i = 0; i < 3; i++) r.raw(rawAt(55)); CHECK(!r.h.lit(r.t)); }    // long runs
  puts(bad ? "FAILED" : "park_heat: all checks pass"); return bad;
}
