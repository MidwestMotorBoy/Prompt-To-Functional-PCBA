// park_heat.h: the heat rules of a park board, without any hardware, so that test/test_park_heat.cpp can run them on a computer.
// Board rev T: RT1 (100k, B 4250) and R24 (10k) go from 3.3 V to the module's analog input, R13 (4.7k) from there to ground. The input reads 0 to 1 V as 0 to 1023.
// Revs K to S had R24 after the divider and need the older file: on them this one reads 5 to 16 C too warm and switches off early. The older file on a rev T board switches off too late.
#pragma once
#include <math.h>
#include <stdint.h>

struct ParkHeat {
  // Settings. load() keeps them inside limits that no setting can pass.
  float limitC = 50, dimSpanC = 3, offsetC = 0, ledMa = 80;
  static constexpr float LIMIT_MIN = 35, LIMIT_MAX = 60;   // 60 C: PLA starts to soften there. Only a new firmware raises this
  static constexpr float BACK_ON_C = 5;                    // after a cut-off the board must cool this far below the limit
  static constexpr uint32_t STALE_MS = 1000;               // no new reading for this long: LEDs off
  static constexpr float MA_MIN = 20, MA_MAX = 160;        // what all LEDs of the park may take together
  static constexpr uint32_t STILL_MS = 120000;             // LEDs off this long and the board still warms: something else makes the heat
  static constexpr uint32_t RISING_MS = 15000;             // the same, at 60 C and still rising: do not wait two minutes
  static constexpr float RECOVER_MS = 10000;               // the LED limit falls at once and comes back this slowly, so effects do not pump
  static constexpr float COLDEST_C = 0;                    // colder than this means RT1 is missing or its track is broken
  enum State : uint8_t { STARTING, OK, DIMMED, TOO_HOT, SENSOR_FAULT };

  float tempC = NAN;
  State state = STARTING;
  bool unplug = false;                                     // still heating with the LEDs off

  static float clampf(float v, float lo, float hi, float bad) { return v != v ? bad : v < lo ? lo : v > hi ? hi : v; }
  void load(float limit, float span, float offset, float ma = 80) {
    limitC = clampf(limit, LIMIT_MIN, LIMIT_MAX, 50);
    dimSpanC = clampf(span, 1, 15, 3);
    offsetC = clampf(offset, -5, 5, 0);
    ledMa = clampf(ma, MA_MIN, MA_MAX, 80);
  }

  static float adcToC(int raw) {
    if (raw < 1) raw = 1;
    float v = raw / 1023.0f, r = 4700.0f * (3.3f / v - 1.0f) - 10000.0f;
    return 1.0f / (1.0f / 298.15f + logf(r / 100000.0f) / 4250.0f) - 273.15f;
  }

  // Call about 4 times a second with the raw reading. The middle one of the last five counts, so one bad reading does nothing.
  void reading(int raw, uint32_t now) {
    ring[n++ % 5] = raw; lastMs = now;
    if (n < 5) return;
    if (n >= 250) n = 5 + n % 5;
    int s[5];
    for (int i = 0; i < 5; i++) { int j = i; for (; j && s[j - 1] > ring[i]; j--) s[j] = s[j - 1]; s[j] = ring[i]; }
    float t = adcToC(s[2]);
    if (t < COLDEST_C) { tempC = slowC = NAN; state = SENSOR_FAULT; return; }
    tempC = t + offsetC;
    if (slowC != slowC) slowC = tempC; else slowC += (tempC - slowC) / 32;      // dimming follows this calm copy, so one count of noise does not flicker
    if (slowC < tempC - 1) slowC = tempC - 1;                                  // never more than 1 C behind a warming board
    const State was = state; const float hottest = t > tempC ? t : tempC;     // no offset moves the 60 C end stop
    if (s[2] >= 1000 || tempC >= limitC || t >= LIMIT_MAX) state = TOO_HOT;                      // 1000: the top of the range, hotter than it can measure
    else if ((state == TOO_HOT || state == SENSOR_FAULT) && (tempC > limitC - BACK_ON_C || hottest > LIMIT_MAX - BACK_ON_C)) state = TOO_HOT;
    else state = slowC > limitC - dimSpanC ? DIMMED : OK;
    if (state != TOO_HOT) { unplug = false; return; }
    if (was != TOO_HOT) { offMs = now; offC = t; }
    if (now - offMs >= STILL_MS && (t >= LIMIT_MAX || t > offC + 2)) unplug = true;      // stays until the board has cooled
    if (now - offMs >= RISING_MS && t >= LIMIT_MAX && t > offC + 2) unplug = true;
  }

  bool lit(uint32_t now) const { return (state == OK || state == DIMMED) && now - lastMs < STALE_MS; }

  // 255 = the full LED current, falling to 26 (a tenth) just under the limit, 0 = LEDs off
  uint8_t dim(uint32_t now) const {
    if (!lit(now)) return 0;
    if (state == OK) return 255;
    return 26 + (uint8_t)(229 * clampf((limitC - slowC) / dimSpanC, 0, 1, 0));
  }

  // The brightness to send, so that the LEDs stay under ledMa whatever WLED's own LED page says, and under less when warm.
  // sum: all red, green and blue values of the frame after gamma, before brightness. An LED takes 1 mA dark and 12 mA more per color at 255.
  // cap: a lower limit from park_map while a joint is bad, in mA
  // The limit is the top of the slider and wanted is a share of it, so that the slider works all the way up. The top falls at once and comes back slowly.
  uint8_t brightness(uint8_t wanted, uint32_t sum, unsigned leds, uint32_t now, float cap = MA_MAX) {
    uint32_t dt = now - topMs; topMs = now; if (dt > 1000) dt = 1000;
    uint8_t d = dim(now); if (!d || !wanted) return 0;
    float room = (ledMa < cap ? ledMa : cap) - 1.0f * leds - 2;                            // 2: WLED rounds each color up
    if (room < 2) room = 2;
    float most = sum ? room * d * 255 / (12.0f * sum) : 255; if (most > 255) most = 255;
    if (most < top) top = most; else top += (most - top) * dt / RECOVER_MS;
    float b = wanted * top / 255; return b < 1 ? 1 : (uint8_t)b;
  }

private:
  int ring[5] = {0, 0, 0, 0, 0};
  uint8_t n = 0;
  uint32_t lastMs = 0, offMs = 0;
  float offC = 0, slowC = NAN, top = 255;
  uint32_t topMs = 0;
};
