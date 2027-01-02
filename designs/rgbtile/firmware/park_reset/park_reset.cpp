// park_reset: hard reset for the park board. Hold the button on the underside: after 7 s the LEDs blink red, after 10 s they stay red, and the park goes back to how it was when new:
// no Wi-Fi, name, presets, schedules, passwords or heat limit, the setup network open again. Letting go before 10 s changes nothing except what WLED itself does (6 s: setup Wi-Fi).
// It looks at the pin itself, so no setting, password or settings lock can turn it off. The firmware version stays.
#include "wled.h"

class ParkResetUsermod : public Usermod {
  static constexpr uint8_t PIN = 0; static constexpr uint32_t WARN_MS = 7000, RESET_MS = 10000;
  uint32_t since = 0, lastLow = 0; bool down = false, warn = false, sure = false, wasOff = false, armed = false;
public:
  void setup() override {}
  void loop() override {
    uint32_t now = millis();
    if (digitalRead(PIN) == LOW) { lastLow = now; if (!down && armed) { down = true; since = now; } }
    else { if (!armed && now > 1000) armed = true; if (now - lastLow > 50) { if (warn && wasOff) { bri = 0; stateUpdated(CALL_MODE_DIRECT_CHANGE); } down = warn = false; } }          // armed: must have been up once, so a shorted button cannot reset in a loop
    if (!down) return;
    if (!warn && now - since > WARN_MS) { warn = true; wasOff = !bri; if (!bri) { bri = 128; stateUpdated(CALL_MODE_DIRECT_CHANGE); } }
    if (warn) strip.trigger();
    if (now - since > RESET_MS && !sure) {
      sure = true; strip.trigger(); strip.service(); strip.show(); delay(600);
      WLED_FS.format(); ESP.eraseConfig(); delay(100); ESP.reset();      // the settings, then what the chip itself remembers of the Wi-Fi
    }
  }
  void handleOverlayDraw() override { if (!warn) return; uint32_t c = sure || (millis() / 200) % 2 ? RGBW32(255, 0, 0, 0) : 0; for (unsigned i = 0; i < strip.getLengthTotal(); i++) strip.setPixelColor(i, c); }
};

static ParkResetUsermod park_reset;
REGISTER_USERMOD(park_reset);
