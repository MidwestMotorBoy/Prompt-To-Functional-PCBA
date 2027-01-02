// park_test: WLED add-on for the park board. A park without Wi-Fi says once a second over the setup hole TX how it is (park_test.h); load_parks.py listens and decides. Once the park has a Wi-Fi it is silent.
// It only sends. The data pin of the LEDs is GPIO3, the chip's RXD, so a computer cannot tell the park anything while the firmware runs, and nobody can get in this way.
#include "wled.h"
#include "park_test.h"
extern volatile int16_t parkRaw; extern volatile float parkTempC; extern volatile uint8_t parkHeatState;      // three new lines in park_heat.cpp, after heat.reading()
extern volatile uint8_t parkPresses;                 // park_reset.cpp: counted up where down becomes true
extern volatile uint8_t parkSide[4];                 // park_map.cpp, beside told[k] = s: the state, 4 when l.id == me
extern volatile bool parkCharger; extern const uint8_t parkRev; void parkMakerName(char* out);

class ParkTestUsermod : public Usermod {
  uint32_t first = 0, last = 0; uint16_t flashKb = 0; int8_t nets = -1, best = 0; bool listening = false; char name[24] = "";
public:
  void setup() override { flashKb = ESP.getFlashChipRealSize() / 1024; parkMakerName(name); }
  void loop() override {
    if (WLED_WIFI_CONFIGURED || !serialCanTX) return;
    const uint32_t now = millis(); if (!first) first = now | 1;
    if (!listening && now > 3000 && now - first > 2000) { listening = true; if (WiFi.scanComplete() != WIFI_SCAN_RUNNING) WiFi.scanNetworks(true); }      // after WLED's own start of the radio at 2 s. The list stays, so the setup page has it at once
    if (listening && nets < 0) { const int n = WiFi.scanComplete(); if (n >= 0) { best = -99; for (int i = 0; i < n; i++) if (WiFi.RSSI(i) > best) best = WiFi.RSSI(i); nets = n > 99 ? 99 : n; } }
    if (now - last < 1000) return;
    last = now; ParkTest p; p.id = ESP.getChipId(); p.rev = parkRev; p.flashKb = flashKb; p.raw = parkRaw; p.tempC = parkTempC; p.heat = parkHeatState; p.button = digitalRead(0); p.presses = parkPresses; p.charger = parkCharger;
    p.nets = nets; p.best = best; p.upS = (now - first) / 1000; p.reason = ESP.getResetInfoPtr()->reason; for (int k = 0; k < 4; k++) p.side[k] = parkSide[k]; p.name = name;
    char b[ParkTest::MAX_LINE]; const int n = p.line(b, sizeof(b)); if (Serial.availableForWrite() >= n) Serial.write((const uint8_t*)b, n);
  }
};
static ParkTestUsermod park_test;
REGISTER_USERMOD(park_test);
