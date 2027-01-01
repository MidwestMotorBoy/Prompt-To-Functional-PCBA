// park_heat.h: the heat rules of a park board, without any hardware, so that test/test_park_heat.cpp can run them on a computer.
// RT1 (100k, B 4250) goes from 3.3 V to the module's analog input, R13 (4.7k) from there to ground. The input reads 0 to 1 V as 0 to 1023.
#pragma once
#include <math.h>
#include <stdint.h>

struct ParkHeat {
  // Settings. load() keeps them inside limits that no setting can pass.
  float limitC = 50, dimSpanC = 5, offsetC = 0;
  static constexpr float LIMIT_MIN = 35, LIMIT_MAX = 60;   // 60 C: PLA starts to soften there. Only a new firmware raises this
  static constexpr float BACK_ON_C = 5;                    // after a cut-off the board must cool this far below the limit
  static constexpr uint32_t STALE_MS = 1000;               // no new reading for this long: LEDs off
  static constexpr float COLDEST_C = -20;                  // colder than this means RT1 is missing or its track is broken
  enum State : uint8_t { STARTING, OK, DIMMED, TOO_HOT, SENSOR_FAULT };

  float tempC = NAN;
  State state = STARTING;

  static float clampf(float v, float lo, float hi, float bad) { return v != v ? bad : v < lo ? lo : v > hi ? hi : v; }
  void load(float limit, float span, float offset) {
    limitC = clampf(limit, LIMIT_MIN, LIMIT_MAX, 50);
    dimSpanC = clampf(span, 1, 15, 5);
    offsetC = clampf(offset, -5, 5, 0);
  }

  static float adcToC(int raw) {
    if (raw < 1) raw = 1;
    float v = raw / 1023.0f, r = 4700.0f * (3.3f / v - 1.0f);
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
    if (t < COLDEST_C) { tempC = NAN; state = SENSOR_FAULT; return; }
    tempC = t + offsetC;
    if (s[2] >= 1000 || tempC >= limitC) state = TOO_HOT;                      // 1000: the top of the range, hotter than it can measure
    else if ((state == TOO_HOT || state == SENSOR_FAULT) && tempC > limitC - BACK_ON_C) state = TOO_HOT;
    else state = tempC > limitC - dimSpanC ? DIMMED : OK;
  }

  bool lit(uint32_t now) const { return (state == OK || state == DIMMED) && now - lastMs < STALE_MS; }

  // 255 = as set, falling to 26 (a tenth) just under the limit, 0 = LEDs off
  uint8_t dim(uint32_t now) const {
    if (!lit(now)) return 0;
    if (state == OK) return 255;
    return 26 + (uint8_t)(229 * clampf((limitC - tempC) / dimSpanC, 0, 1, 0));
  }

private:
  int ring[5] = {0, 0, 0, 0, 0};
  uint8_t n = 0;
  uint32_t lastMs = 0;
};
