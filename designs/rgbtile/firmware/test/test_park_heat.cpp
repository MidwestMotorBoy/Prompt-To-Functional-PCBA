// g++ -std=c++17 -Wall -Wextra -o /tmp/t test_park_heat.cpp && /tmp/t
#include "../park_heat/park_heat.h"
#include <cstdio>
#include <initializer_list>
#include <random>
static int bad = 0;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
static int rawAt(float c) { float r = 100000 * expf(4250 * (1 / (c + 273.15f) - 1 / 298.15f)), v = 3.3f * 4700 / (r + 14700); int x = lroundf(v * 1023); return x > 1023 ? 1023 : x; }
struct Rig { ParkHeat h; uint32_t t = 0; void hold(float c, int k = 5) { while (k--) raw(rawAt(c)); } void raw(int r) { t += 250; h.reading(r, t); } };
int main() {
  for (float c : {0.f, 25.f, 45.f, 50.f, 60.f, 75.f}) CHECK(fabsf(ParkHeat::adcToC(rawAt(c)) - c) < (c < 20 ? .7f : .25f));
  { Rig r; CHECK(!r.h.lit(r.t)); r.hold(25, 4); CHECK(!r.h.lit(r.t)); r.hold(25, 1); CHECK(r.h.lit(r.t)); CHECK(r.h.dim(r.t) == 255); }      // dark until five readings are in
  { Rig r; r.h.load(50, 5, 0); r.hold(44); CHECK(r.h.dim(r.t) == 255); r.hold(47.5, 200); CHECK(r.h.state == ParkHeat::DIMMED && r.h.dim(r.t) > 120 && r.h.dim(r.t) < 160 && r.h.lit(r.t));
    r.hold(50.3); CHECK(r.h.state == ParkHeat::TOO_HOT && !r.h.lit(r.t) && r.h.dim(r.t) == 0);
    r.hold(46); CHECK(!r.h.lit(r.t)); r.hold(44.5); CHECK(r.h.lit(r.t)); }                                   // off at the limit, back only 5 C below
  { Rig r; r.hold(30); r.raw(1023); r.raw(0); CHECK(r.h.lit(r.t)); }                                              // two wild readings do nothing
  { Rig r; r.hold(30); for (int i = 0; i < 3; i++) r.raw(0); CHECK(r.h.state == ParkHeat::SENSOR_FAULT && !r.h.lit(r.t)); }       // RT1 open
  { Rig r; r.hold(30); for (int i = 0; i < 3; i++) r.raw(1023); CHECK(r.h.state == ParkHeat::TOO_HOT && !r.h.lit(r.t)); }         // RT1 shorted: 1.06 V
  { Rig r; r.hold(30); for (int i = 0; i < 3; i++) r.raw(30); CHECK(r.h.state == ParkHeat::SENSOR_FAULT && !r.h.lit(r.t)); r.hold(1); CHECK(r.h.lit(r.t)); }      // a leaky or cracked RT1 reads far below zero
  { Rig r; r.hold(30); CHECK(r.h.lit(r.t + 999)); CHECK(!r.h.lit(r.t + 1000)); }                             // readings stopped
  { Rig r; r.h.load(200, -3, 99); CHECK(r.h.limitC == 60 && r.h.dimSpanC == 1 && r.h.offsetC == 5); r.h.load(NAN, NAN, NAN); CHECK(r.h.limitC == 50 && r.h.dimSpanC == 3 && r.h.offsetC == 0 && r.h.ledMa == 80);
    r.h.load(200, 5, 0); r.hold(60.5); CHECK(!r.h.lit(r.t)); }                                                     // no setting passes 60 C
  { Rig r; r.t = 0xFFFFFF00u; r.hold(30); CHECK(r.h.lit(r.t)); }                                                  // millis() wraps after 49 days
  { Rig r; r.hold(30, 100000); CHECK(r.h.lit(r.t)); for (int i = 0; i < 3; i++) r.raw(rawAt(55)); CHECK(!r.h.lit(r.t)); }    // long runs
  // the mA that reach the LEDs, with WLED's own rounding (color_fade with video scaling), for many frames and settings
  auto mA = [](ParkHeat& h, uint32_t t, int bri, const int* rgb, float cap = 160) { uint32_t s = 0; for (int i = 0; i < 48; i++) s += rgb[i]; int b = h.brightness(bri, s, 16, t, cap); float m = 16;
    for (int i = 0; i < 48; i++) m += 12.f * (rgb[i] && b ? ((rgb[i] * (b + 1)) >> 8) + (((rgb[i] * (b + 1)) >> 8) ? 0 : 1) : 0) / 255;
    return m; };
  { float worst = 0, white[8]; int w[48], k = 0; for (int& v : w) v = 255;
    for (float ma : {20.f, 40.f, 80.f, 160.f}) for (int bri : {1, 30, 128, 255}) for (int kind = 0; kind < 40; kind++) { Rig r; r.h.load(50, 3, 0, ma); r.hold(30); int f[48]; for (int i = 0; i < 48; i++) f[i] = kind == 0 ? 255 : (i * 7919 + kind * 104729) % 256 * (kind % 3 == 0 && i % 3 ? 0 : 1); worst = fmaxf(worst, mA(r.h, r.t, bri, f) - ma); }
    printf("LED current over the setting, worst of 640 cases: %.1f mA\n", worst); CHECK(worst < 1.6f);                       // the 20 mA setting leaves 2 mA of color at least
    for (float c : {44.f, 47.5f, 48.f, 49.f, 49.8f, 50.3f}) { Rig r; r.hold(30); r.hold(c, 200); white[k] = mA(r.h, r.t, 255, w); printf("white at %.1f C: %.0f mA\n", c, white[k]); if (k) CHECK(white[k] < white[k - 1]); k++; }
    CHECK(white[0] > 74 && white[3] < 45 && white[5] == 16);                                                            // really dims, then off
    Rig r; r.hold(30); CHECK(mA(r.h, r.t, 255, w, 40) <= 40); 
    { Rig q; q.hold(30); CHECK(q.h.brightness(20, 48 * 20, 16, q.t) == 20); CHECK(q.h.brightness(77, 0, 16, q.t) == 77); }
    { Rig q; q.hold(30); int last = 0, same = 0; for (int b = 1; b < 256; b += 5) { int o = q.h.brightness(b, 48 * 255, 16, q.t); CHECK(o >= last && o >= 1); same += o == last; last = o; }      // the slider works all the way up on white
      printf("white: slider 1 to 255 sends 1 to %d\n", last); CHECK(last >= 24 && same < 30); }
    { Rig q; q.hold(30); uint32_t t = q.t; auto s = [&](uint32_t sum, int ms) { int o = 0; for (int i = 0; i < ms; i += 50) { t += 50; if (t - q.t > 300) q.hold(30, 2), t = q.t; o = q.h.brightness(255, sum, 16, t); } return o; };
      int white = s(48 * 255, 2000), dark = s(48 * 8, 500), later = s(48 * 8, 60000); printf("after white: %d, half a second into dark %d, a minute later %d\n", white, dark, later); CHECK(dark < white + 25 && later > 245); }      // no pumping
    { Rig q; q.hold(48.5, 400); int ch = 0, was = q.h.dim(q.t); std::mt19937 g(3); std::normal_distribution<float> no(0, 2); for (int i = 0; i < 1200; i++) { q.raw(rawAt(48.5f) + lroundf(no(g))); int d = q.h.dim(q.t); ch += abs(d - was) > 8; if (abs(d - was) > 8) was = d; } printf("five minutes at 48.5 C with noise: %d steps of light\n", ch); CHECK(ch < 15); } }
  { Rig r; r.h.load(60, 3, -5); r.hold(60.4); CHECK(!r.h.lit(r.t)); r.hold(56); CHECK(!r.h.lit(r.t)); r.hold(54); CHECK(r.h.lit(r.t)); }      // the offset cannot move the 60 C end stop
  { Rig r; r.hold(30); r.hold(51, 470); CHECK(!r.h.unplug); r.hold(51, 100); CHECK(!r.h.unplug); r.hold(54, 10); CHECK(r.h.unplug); r.hold(47); CHECK(r.h.unplug); r.hold(44); CHECK(!r.h.unplug && r.h.lit(r.t)); }
  { Rig r; r.hold(30); r.hold(61, 500); CHECK(r.h.unplug); } { Rig r; r.hold(30); r.hold(51); r.hold(54, 100); r.hold(50, 500); CHECK(!r.h.unplug); }      // over 60 C for two minutes; and a harmless overshoot
  { Rig r; r.hold(30); r.hold(50.5); r.hold(61, 50); CHECK(!r.h.unplug); r.hold(61, 20); CHECK(r.h.unplug); }                       // over 60 C and still rising: 15 s, not 2 minutes
  puts(bad ? "FAILED" : "park_heat: all checks pass"); return bad;
}
