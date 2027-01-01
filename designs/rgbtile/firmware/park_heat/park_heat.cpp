// park_heat: WLED add-on (usermod) for the park board, rgbtile rev K or newer.
// - reads the thermistor on the analog input, dims the LEDs as the board nears the limit, turns them off at the limit;
// - restarts the module when the main loop has stood still for 10 s. The chip's own two watchdogs only see code that never gives way; a loop that waits
//   forever while still letting Wi-Fi run looks healthy to them. A restart sends black to the LEDs first;
// - keeps WLED's maximum current between 1 and 240 mA, which is what the park's fuse is chosen for;
// - shows the temperature on WLED's Info page, in /json/info, and through MQTT as a Home Assistant sensor.
#include "wled.h"
#include "park_heat.h"
extern "C" {
#include "osapi.h"
#include "os_type.h"
}

static volatile uint32_t loopsSeen = 0;
static os_timer_t stallTimer;
static void IRAM_ATTR stallCheck(void*) {      // every 2 s, from the system's timer, so it runs while the main loop waits
  static uint32_t last = 0; static uint8_t still = 0;
  if (loopsSeen != last) { last = loopsSeen; still = 0; }
  else if (++still >= 5) ESP.reset();
}

class ParkHeatUsermod : public Usermod {
  ParkHeat heat;
  bool known = false;
  // WLED's maximum current. WLED 16 keeps 80 mA of it for the module. 160: 80 mA of LEDs, where every park starts. 240: what the park's fuse is chosen for
  static constexpr uint16_t MA_START = 160, MA_MAX = 240;
  uint32_t lastRead = 0, lastSent = 0;
  uint8_t shown = 0;
  static const char _name[], _limit[], _span[], _offset[];

  const __FlashStringHelper* stateText() const {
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
    if (!known) BusManager::setMilliampsMax(MA_START);      // first start, nothing saved yet
    os_timer_setfn(&stallTimer, stallCheck, nullptr);
  }

  void loop() override {
    uint32_t now = millis();
    if (!loopsSeen++) os_timer_arm(&stallTimer, 2000, true);      // from the first loop on: the very first start formats the storage, which takes long
    uint16_t ma = BusManager::ablMilliampsMax();
    if (ma == 0 || ma > MA_MAX) BusManager::setMilliampsMax(MA_MAX);      // 0 would mean no limit at all
    if (now - lastRead >= 250) { lastRead = now; heat.reading(analogRead(A0), now); }
    // Live data from another program stops WLED's own frames, so a changed level is sent from here
    uint8_t d = heat.dim(now);
    if (abs(d - shown) > 8 || (d == 0) != (shown == 0)) { shown = d; if (!strip.isServicing()) strip.show(); }
#ifndef WLED_DISABLE_MQTT
    if (WLED_MQTT_CONNECTED && now - lastSent >= 30000 && !isnan(heat.tempC)) {
      lastSent = now;
      char topic[64], val[12];
      snprintf_P(topic, sizeof(topic), PSTR("%s/temperature"), mqttDeviceTopic);
      dtostrf(heat.tempC, 1, 1, val);
      mqtt->publish(topic, 0, false, val);
    }
#endif
  }

  // called just before each frame goes out, also for live data from other programs
  void handleOverlayDraw() override {
    BusManager::setBrightness(((unsigned)scaledBri(strip.getBrightness()) * heat.dim(millis()) + 127) / 255);
  }

  void addToJsonInfo(JsonObject& root) override {
    JsonObject user = root["u"]; if (user.isNull()) user = root.createNestedObject("u");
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
    top[FPSTR(_limit)] = heat.limitC; top[FPSTR(_span)] = heat.dimSpanC; top[FPSTR(_offset)] = heat.offsetC;
  }

  bool readFromConfig(JsonObject& root) override {
    JsonObject top = root[FPSTR(_name)];
    float l = heat.limitC, s = heat.dimSpanC, o = heat.offsetC;
    bool all = known = !top.isNull();
    all &= getJsonValue(top[FPSTR(_limit)], l); all &= getJsonValue(top[FPSTR(_span)], s); all &= getJsonValue(top[FPSTR(_offset)], o);
    heat.load(l, s, o);          // also turns an unsafe number into the nearest safe one
    return all;
  }

  void appendConfigData(Print& out) override {
    out.print(F("addInfo('Park heat guard:limit',1,'°C, 35 to 60. LEDs off at this board temperature');"
                "addInfo('Park heat guard:dim below',1,'°C before the limit where dimming starts');"
                "addInfo('Park heat guard:offset',1,'°C added to the reading, -5 to 5');"));
  }

#ifndef WLED_DISABLE_MQTT
  void onMqttConnect(bool) override {          // tells Home Assistant about the sensor
    char topic[80], msg[384];
    snprintf_P(topic, sizeof(topic), PSTR("homeassistant/sensor/%s_heat/config"), escapedMac.c_str());
    snprintf_P(msg, sizeof(msg), PSTR("{\"name\":\"Board temperature\",\"uniq_id\":\"%s_heat\",\"stat_t\":\"%s/temperature\",\"unit_of_meas\":\"°C\",\"dev_cla\":\"temperature\",\"stat_cla\":\"measurement\",\"dev\":{\"cns\":[[\"mac\",\"%s\"]]}}"),
               escapedMac.c_str(), mqttDeviceTopic, WiFi.macAddress().c_str());
    mqtt->publish(topic, 0, true, msg);
    lastSent = millis() - 30000;
  }
#endif
};

const char ParkHeatUsermod::_name[] PROGMEM = "Park heat guard";
const char ParkHeatUsermod::_limit[] PROGMEM = "limit";
const char ParkHeatUsermod::_span[] PROGMEM = "dim below";
const char ParkHeatUsermod::_offset[] PROGMEM = "offset";

static ParkHeatUsermod park_heat;
REGISTER_USERMOD(park_heat);
