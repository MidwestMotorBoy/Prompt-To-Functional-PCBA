// park_reset: hard reset for the park board. Hold the button on the underside: after 7 s the LEDs blink red, after 10 s they stay red, and the park goes back to how it was when new:
// no Wi-Fi, presets, schedules, passwords or heat limit, the setup network open again. The name given while loading stays; a park that never got one keeps the name it has. Letting go before 10 s changes nothing except what WLED itself does (6 s: setup Wi-Fi).
// It looks at the pin itself, so no setting, password or settings lock can turn it off. The firmware version stays.
#include "wled.h"
#include "park_name.h"
extern const char PARK_NEWEST[]; const char PARK_NEWEST[] PROGMEM = "/newest";      // tells park_map after the restart: do not take the old Wi-Fi and PIN back from the neighbors, but pass on the new ones. Only counts while this park has the charger
extern volatile uint8_t parkResetLight;      // in park_heat.cpp, which draws the red before it works out the LED current

// The maker's name, "" if there is none
void parkMakerName(char* out) { ParkName p; alignas(4) uint8_t b[32]; if (ESP.flashRead(ParkName::ADDRESS, b, sizeof(b))) memcpy(p.d, b, sizeof(b)); strlcpy(out, p.name(), 24); }
static void keepName() {
  char n[24]; parkMakerName(n); if (*n || !*serverDescription || !strcmp_P(serverDescription, PSTR("WLED"))) return;
  ParkName p; p.set(serverDescription); alignas(4) uint8_t b[32]; memcpy(b, p.d, sizeof(b)); if (ESP.flashEraseSector(ParkName::ADDRESS / SPI_FLASH_SEC_SIZE)) ESP.flashWrite(ParkName::ADDRESS, b, sizeof(b));
}

class ParkResetUsermod : public Usermod {
  static constexpr uint8_t PIN = 0; static constexpr uint32_t WARN_MS = 7000, RESET_MS = 10000;
  uint32_t since = 0, lastLow = 0; bool down = false, warn = false, sure = false, wasOff = false, armed = false;
public:
  void setup() override { char n[24]; parkMakerName(n); if (*n && !strcmp_P(serverDescription, PSTR("WLED"))) strlcpy(serverDescription, n, sizeof(serverDescription)); }      // until someone chooses another name
  void loop() override {
    uint32_t now = millis();
    if (digitalRead(PIN) == LOW) { lastLow = now; if (!down && armed) { down = true; since = now; } }
    else { if (!armed && now > 1000) armed = true; if (now - lastLow > 50) { if (warn && wasOff) { bri = 0; stateUpdated(CALL_MODE_DIRECT_CHANGE); } down = warn = false; parkResetLight = 0; } }          // armed: must have been up once, so a shorted button cannot reset in a loop
    if (!down) return;
    if (!warn && now - since > WARN_MS) { warn = true; parkResetLight = 1; wasOff = !bri; if (!bri) { bri = 128; stateUpdated(CALL_MODE_DIRECT_CHANGE); } }
    if (warn) strip.trigger();
    if (now - since > RESET_MS && !sure) {
      sure = true; parkResetLight = 2; strip.trigger(); strip.service(); strip.show(); delay(600);
      keepName();
      WLED_FS.format(); WLED_FS.begin(); { File f = WLED_FS.open(FPSTR(PARK_NEWEST), "w"); if (f) f.close(); } ESP.eraseConfig(); delay(100); ESP.reset();      // the settings, then what the chip itself remembers of the Wi-Fi
    }
  }
};

static ParkResetUsermod park_reset;
REGISTER_USERMOD(park_reset);
