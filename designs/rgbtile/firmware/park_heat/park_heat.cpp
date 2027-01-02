// park_heat: WLED add-on (usermod) for the park board, rgbtile rev T or newer.
// - reads the thermistor on the analog input, dims the LEDs as the board nears the limit, turns them off at the limit;
// - restarts the module when the main loop has stood still for 10 s. The chip's own two watchdogs only see code that never gives way; a loop that waits
//   forever while still letting Wi-Fi run looks healthy to them. A restart sends black to the LEDs first;
// - holds the LEDs under its own current limit, worked out from each frame. WLED's limiter on the LED page can be switched off or set wrong, so nothing here relies on it;
// - shows the temperature on WLED's Info page and in /json/info, where Home Assistant's own WLED integration finds it, and tells it when the value changes;
// - draws the trouble lights, before the current is worked out, so that they are held under the limit too.
#include "wled.h"
#include "park_heat.h"
#include "park_test.h"
volatile int16_t parkRaw = 0; volatile float parkTempC = NAN; volatile uint8_t parkHeatState = 0;      // for park_test
extern "C" {
#include "osapi.h"
#include "os_type.h"
}

volatile uint8_t parkCapMa = ParkHeat::MA_MAX;      // park_map lowers this while a joint is bad
volatile bool parkUnplug = false;                   // park_map tells the other parks
volatile uint8_t parkDim = 0;                       // park_map tells the other parks: 255 full light, 0 off
volatile uint8_t parkBadSides = 0;                  // from park_map: bit k, this park's side k has a bad contact
volatile bool parkSetHot = false;                   // from park_map: a park of this set heats with its LEDs off
volatile uint32_t parkFindUntil = 0;                // from park_map: blink white until then, 0 = no
volatile bool parkCharger = false;                  // from park_map: the charger is here
volatile uint8_t parkHeard = 0;                     // from park_map: bit k, a neighbor's number is heard on side k
volatile uint8_t parkResetLight = 0;                // from park_reset: 1 blink, 2 steady red
#ifndef PARK_REV
#define PARK_REV 0
#endif
extern const uint8_t parkRev; const uint8_t parkRev = PARK_REV;

// The two LEDs at each side, counted from 0
static constexpr uint8_t SIDE_LED[4][2] = {{13, 14}, {7, 8}, {1, 2}, {4, 11}};

extern volatile uint32_t loopsSeen; volatile uint32_t loopsSeen = 0;      // park_reset counts on while it erases
static os_timer_t stallTimer;
static void IRAM_ATTR stallCheck(void*) {      // every 2 s, from the system's timer, so it runs while the main loop waits
  static uint32_t last = 0; static uint8_t still = 0;
  if (loopsSeen != last) { last = loopsSeen; still = 0; }
  else if (++still >= 5) ESP.reset();
}

class ParkHeatUsermod : public Usermod {
  ParkHeat heat;
  bool known = false;
  static constexpr uint16_t WLED_MA = 250;            // WLED's own maximum current, module included: the least its page accepts. A second limit only, ours is lower
  uint32_t firstLoop = 0, lastRead = 0, lastPush = 0, lastBlink = 0;
  uint8_t shown = 0, pushedState = 255; float pushedC = NAN;
  bool woke = false; uint8_t wasLast = 0;             // the light was off and trouble lights turned it on; the brightness it is to come back with

  enum Show : uint8_t { NOTHING, TEST, NEW_PARK, BAD_SIDE, FIND, HOT, RESET };
  Show show(uint32_t now) const {
    if (parkResetLight) return RESET;
    if (parkSetHot) return HOT;
    if (parkFindUntil) return FIND;
    if (parkBadSides) return BAD_SIDE;
    if (loopsSeen && !WLED_WIFI_CONFIGURED && now - firstLoop < 7500) return parkTestColor(now - firstLoop) ? TEST : NOTHING;      // red, green, blue once, so that whoever builds it sees every LED
    if (now > 5000 && !WLED_CONNECTED && (!WLED_WIFI_CONFIGURED || apActive) && !WiFi.softAPgetStationNum()) return NEW_PARK;      // until a phone joins its setup network, and again after a wrong password
    return NOTHING;
  }
  // Trouble lights. Only colors change here; brightness and the current limit follow in handleOverlayDraw
  void drawShow(Show s, uint32_t now, unsigned n) {
    auto all = [&](uint32_t c) { for (unsigned i = 0; i < n; i++) strip.setPixelColor(i, c); };
    switch (s) {
      case RESET: all(parkResetLight > 1 || (now / 200) % 2 ? RGBW32(160, 0, 0, 0) : 0); break;
      case HOT: all((now / 1000) % 2 ? RGBW32(255, 0, 0, 0) : 0); break;
      case FIND: all((now / 300) % 2 ? RGBW32(255, 255, 255, 0) : 0); break;
      case BAD_SIDE: for (int k = 0; k < 4; k++) if (parkBadSides >> k & 1) for (uint8_t i : SIDE_LED[k]) if (i < n) strip.setPixelColor(i, (now / 500) % 2 ? RGBW32(255, 0, 0, 0) : 0); break;
      case TEST: all(parkTestColor(now - firstLoop)); break;
      case NEW_PARK: { uint8_t v = parkCharger ? (now / 8) & 255 : 0;      // breathes in the park to set up, steady in those that wait for it
        all(RGBW32(0, 0, 40 + (v < 128 ? v : 255 - v), 0)); for (int k = 0; k < 4; k++) if (parkHeard >> k & 1) for (uint8_t i : SIDE_LED[k]) if (i < n) strip.setPixelColor(i, RGBW32(0, 160, 0, 0)); break; }
      default: break;
    }
  }
  static const char _name[], _limit[], _span[], _offset[], _ma[];

  const __FlashStringHelper* stateText() const {
    if (heat.unplug) return F("STILL HEATING WITH THE LEDS OFF: unplug the charger");
    switch (heat.state) {
      case ParkHeat::OK: return F("ok");
      case ParkHeat::DIMMED: return F("dimmed, warm");
      case ParkHeat::TOO_HOT: return F("LEDs off, too hot");
      case ParkHeat::SENSOR_FAULT: return F("LEDs off, sensor fault");
      default: return F("starting");
    }
  }

public:
  void setup() override {
    if (!known) BusManager::setMilliampsMax(WLED_MA);      // first start, nothing saved yet
    os_timer_setfn(&stallTimer, stallCheck, nullptr);
  }

  void loop() override {
    uint32_t now = millis();
    if (!loopsSeen++) { firstLoop = now; os_timer_arm(&stallTimer, 2000, true); }      // from the first loop on: the very first start formats the storage, which takes long
    if (now - lastRead >= 250) { lastRead = now; parkRaw = analogRead(A0); heat.reading(parkRaw, now); parkUnplug = heat.unplug; parkTempC = heat.tempC; parkHeatState = heat.state; }
    // When memory runs out WLED builds its light engine anew and forgets this hook, and with it the heat guard. Hang it in again, and restart if the engine came back empty.
    strip.setShowCallback(::handleOverlayDraw);
    if (loopsSeen > 1 && !strip.getSegmentsNum() && !Update.isRunning() && !doInitBusses) ESP.reset();
    if (doInitBusses) { for (unsigned i = 0; i < strip.getLengthTotal(); i++) BusManager::setPixelColor(i, 0); BusManager::show(); }       // the LED settings change and the old data pin may go quiet: usually leaves its LEDs dark
    if (parkFindUntil && (int32_t)(now - parkFindUntil) >= 0) parkFindUntil = 0;
    Show what = show(now);
    if (what == HOT || what == FIND) { if (!bri) { woke = true; wasLast = briLast; bri = 128; stateUpdated(CALL_MODE_NO_NOTIFY); } }        // these show also when the light is off
    else if (woke) { woke = false; bri = 0; stateUpdated(CALL_MODE_NO_NOTIFY); briLast = wasLast; }
    if (what != NOTHING && now - lastBlink >= 50) { lastBlink = now; strip.trigger(); }
    // Home Assistant hears of a new temperature at once instead of showing an old one as if it were live. WS_SEND goes to open connections only, not to MQTT or other parks
    if (!isnan(heat.tempC) ? heat.state != pushedState || (fabsf(heat.tempC - pushedC) >= 1 && now - lastPush >= 30000) : heat.state != pushedState) {
      if (!interfaceUpdateCallMode) { interfaceUpdateCallMode = CALL_MODE_WS_SEND; pushedState = heat.state; pushedC = heat.tempC; lastPush = now; }
    }
    // Live data from another program stops WLED's own frames, so a changed level is sent from here
    uint8_t d = parkDim = heat.dim(now);
    if (abs(d - shown) > 8 || (d == 0) != (shown == 0)) { shown = d; if (!strip.isServicing()) strip.show(); }
    // A pause of 1 ms lets the radio nap between its router's beacons. WLED does this itself only while the LEDs are off. What it saves is not measured yet
    if (!offMode && !noWifiSleep && !realtimeMode && !apActive && WLED_CONNECTED && !strip.isServicing()) delay(1);
  }

  // called just before each frame goes out, also for live data from other programs
  void handleOverlayDraw() override {
    bool gamma = gammaCorrectCol && !(realtimeMode && arlsDisableGammaCorrection && !realtimeOverride);      // as WLED does right after this
    uint32_t sum = 0, now = millis(); unsigned n = strip.getLengthTotal();
    drawShow(show(now), now, n);
    for (unsigned i = 0; i < n; i++) { uint32_t c = strip.getPixelColorNoMap(i); if (c && gamma) c = gamma32(c); sum += R(c) + G(c) + B(c) + W(c); }
    BusManager::setBrightness(heat.brightness(scaledBri(strip.getBrightness()), sum, n < 16 ? 16 : n, now, parkCapMa));
  }

  void addToJsonInfo(JsonObject& root) override {
    JsonObject user = root["u"]; if (user.isNull()) user = root.createNestedObject("u");
    user.createNestedArray(F("Park firmware")).add(PARK_REV);
    JsonArray a = user.createNestedArray(F("Board temperature"));
    if (isnan(heat.tempC)) { a.add(stateText()); return; }
    float t = roundf(heat.tempC * 10) / 10;
    a.add(t); a.add(F(" °C"));
    user.createNestedArray(F("Heat guard")).add(stateText());
    JsonObject s = root[F("sensor")]; if (s.isNull()) s = root.createNestedObject(F("sensor"));
    JsonArray b = s.createNestedArray(F("temperature")); b.add(t); b.add(F("°C"));
  }

  void addToConfig(JsonObject& root) override {
    JsonObject top = root.createNestedObject(FPSTR(_name));
    top[FPSTR(_limit)] = heat.limitC; top[FPSTR(_span)] = heat.dimSpanC; top[FPSTR(_offset)] = heat.offsetC; top[FPSTR(_ma)] = heat.ledMa;
  }

  bool readFromConfig(JsonObject& root) override {
    JsonObject top = root[FPSTR(_name)];
    float l = heat.limitC, s = heat.dimSpanC, o = heat.offsetC, m = heat.ledMa;
    bool all = known = !top.isNull();
    all &= getJsonValue(top[FPSTR(_limit)], l); all &= getJsonValue(top[FPSTR(_span)], s); all &= getJsonValue(top[FPSTR(_offset)], o); all &= getJsonValue(top[FPSTR(_ma)], m);
    heat.load(l, s, o, m);          // also turns an unsafe number into the nearest safe one
    return all;
  }

  void appendConfigData(Print& out) override {
    out.print(F("addInfo('Park heat guard:limit',1,'°C, 35 to 60. LEDs off at this board temperature');"
                "addInfo('Park heat guard:dim below',1,'°C before the limit where dimming starts');"
                "addInfo('Park heat guard:offset',1,'°C added to the reading, -5 to 5');"
                "addInfo('Park heat guard:LED current',1,'mA for all LEDs of this park, 20 to 160. Start: 80. Raise only after measuring a closed tile');"));
  }
};

const char ParkHeatUsermod::_name[] PROGMEM = "Park heat guard";
const char ParkHeatUsermod::_limit[] PROGMEM = "limit";
const char ParkHeatUsermod::_span[] PROGMEM = "dim below";
const char ParkHeatUsermod::_offset[] PROGMEM = "offset";
const char ParkHeatUsermod::_ma[] PROGMEM = "LED current";

static ParkHeatUsermod park_heat;
REGISTER_USERMOD(park_heat);
