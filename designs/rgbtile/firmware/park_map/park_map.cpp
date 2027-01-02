// park_map: WLED add-on for the park board, rgbtile rev Q or newer. The set finds its own map (rules in park_map.h):
// GPIO16 speaks this park's number to all four neighbors; GPIO14, 12, 4, 5 listen on sides 1 to 4; GPIO13 is high while a charger gives this park 20 V; UDP port 21326 shares what each park hears.
// http://<any park>/map shows the map, /map.json gives it to other programs, and Home Assistant gets each park's place through MQTT.
#include "wled.h"
#include "park_map.h"
#include "map_page.h"
extern "C" {
#include "osapi.h"
#include "os_type.h"
}
using namespace parkmap;
extern volatile uint8_t parkCapMa;      // both in park_heat.cpp
extern volatile bool parkUnplug;
static constexpr uint8_t CAP_MA = 160, CAP_BAD_JOINT_MA = 40;

static constexpr uint8_t SAY_PIN = 16, HEAR_PIN[4] = {14, 12, 4, 5}, CHARGER_PIN = 13;
static constexpr uint16_t MAP_PORT = 21326;

// Each edge leaves its time here; the main loop may come by up to 16 edges later. A dip makes one or two edges.
struct Edges { volatile uint32_t us[16]; volatile uint8_t n; };
static Edges edges[4];
static void IRAM_ATTR edgeSeen(void* p) { Edges* e = (Edges*)p; uint32_t t = micros(); uint8_t n = e->n; if (!n || t - e->us[(n - 1) & 15] > 2000) { e->us[n & 15] = t; e->n = n + 1; } }

static Speaker speaker;
static os_timer_t sayTimer;
static void sayNext(void*) {
  uint32_t wait;
  if (speaker.next(millis(), wait)) { digitalWrite(SAY_PIN, HIGH); delayMicroseconds(20); digitalWrite(SAY_PIN, LOW); }
  if (speaker.talking()) os_timer_arm(&sayTimer, wait, false);
}

class ParkMapUsermod : public Usermod {
  Listener ear[4]; uint8_t readTo[4] = {0, 0, 0, 0};
  Table table; WiFiUDP udp;
  uint32_t me = 0, lastLook = 0, lastSay = 0, lastSend = 0, changed = 0, lastDrop = 0;
  uint8_t charger = 0, chargerFor = 0; bool pinsOk = false, udpOn = false, sendSoon = false, hotSent = false; Side told[4] = {}; int8_t sentX = -2, sentY = -2;

  Side sideNow(int k, uint32_t now) const { Side s{}; const Listener& l = ear[k]; s.state = !l.here ? NOBODY : l.id ? PARK : l.silent(now) ? SILENT : WAITING; s.set(l.id); return s; }
  const Entry* mine() const { int i = table.find(me); return i < 0 ? nullptr : &table.e[i]; }

  void send(uint32_t now) {
    Packet p{}; memcpy(p.magic, "PKM1", 4); p.id[0] = me >> 16; p.id[1] = me >> 8; p.id[2] = me;
    p.charger = charger | (parkUnplug ? Table::HOT : 0); for (int k = 0; k < 4; k++) p.side[k] = told[k];
    strlcpy(p.name, serverDescription, sizeof(p.name));
    IPAddress all = WiFi.localIP(); for (int i = 0; i < 4; i++) all[i] |= ~WiFi.subnetMask()[i];
    udp.beginPacket(all, MAP_PORT); udp.write((const uint8_t*)&p, sizeof(p)); udp.endPacket();
    if (table.take(p, WiFi.localIP(), now)) table.solve(me);
    lastSend = now; sendSoon = false;
  }

  const char* warning() const {                    // the worst thing first
    if (table.anyHot()) return "A park heats up with its LEDs off. Unplug the charger now.";
    if (table.anyBad()) return "Bad contact at the park that is marked red, or listed below the map. Unplug the charger, lift that park out and seat it again. The lights are dimmed until then.";
    if (table.chargers() > 1) return "Two parks say they have a charger. Use one charger. If there is only one, the other park's USB socket is live: plug nothing into it, and replace that park.";
    return "";
  }

  void sendJson(AsyncWebServerRequest* request) {
    AsyncResponseStream* r = request->beginResponseStream(F("application/json")); r->addHeader(F("Access-Control-Allow-Origin"), "*");
    r->printf_P(PSTR("{\"me\":\"%06x\",\"odd\":%s,\"warning\":\"%s\",\"parks\":["), me, table.odd ? "true" : "false", warning());
    for (int i = 0; i < table.n; i++) {
      const Entry& e = table.e[i]; char name[50]; int m = 0;
      for (const char* c = e.name; *c; c++) { if (*c == '"' || *c == '\\') name[m++] = '\\'; if ((uint8_t)*c >= 32) name[m++] = *c; else name[m++] = ' '; }
      name[m] = 0;
      r->printf_P(PSTR("%s{\"id\":\"%06x\",\"name\":\"%s\",\"ip\":\"%s\","), i ? "," : "", e.id, name, IPAddress(e.ip).toString().c_str());
      if (e.placed) r->printf_P(PSTR("\"x\":%d,\"y\":%d,\"turn\":%d,"), e.x, e.y, e.turn);
      r->printf_P(PSTR("\"charger\":%s,\"hot\":%s,\"bad\":%d,"), e.charger & Table::CHARGER ? "true" : "false", e.charger & Table::HOT ? "true" : "false", e.bad); r->print(F("\"sides\":[")); for (int k = 0; k < 4; k++) r->printf_P(PSTR("%s%d"), k ? "," : "", e.side[k].state);
      r->print(F("],\"next\":[")); for (int k = 0; k < 4; k++) { if (e.side[k].state == PARK) r->printf_P(PSTR("%s\"%06x\""), k ? "," : "", e.side[k].num()); else r->printf_P(PSTR("%snull"), k ? "," : ""); }
      r->print(F("]}"));
    }
    r->print(F("]}")); request->send(r);
  }

public:
  void setup() override {
    me = ESP.getChipId() & 0xFFFFFF;               // the last three bytes of the Wi-Fi address
    pinsOk = PinManager::allocatePin(SAY_PIN, true, PinOwner::UM_Unspecified);
    for (uint8_t p : HEAR_PIN) pinsOk = PinManager::allocatePin(p, false, PinOwner::UM_Unspecified) && pinsOk;
    pinsOk = PinManager::allocatePin(CHARGER_PIN, false, PinOwner::UM_Unspecified) && pinsOk;
    if (pinsOk) {
      pinMode(CHARGER_PIN, INPUT); digitalWrite(SAY_PIN, LOW); pinMode(SAY_PIN, OUTPUT); os_timer_setfn(&sayTimer, sayNext, nullptr);
      for (int k = 0; k < 4; k++) { pinMode(HEAR_PIN[k], INPUT_PULLUP); attachInterruptArg(digitalPinToInterrupt(HEAR_PIN[k]), edgeSeen, &edges[k], CHANGE); }
    }
    server.on(F("/map.json"), HTTP_GET, [this](AsyncWebServerRequest* request) { sendJson(request); });
    server.on(F("/map"), HTTP_GET, [](AsyncWebServerRequest* request) { request->send_P(200, PSTR("text/html"), MAP_PAGE); });
  }

  void connected() override { udp.stop(); udpOn = udp.begin(MAP_PORT); sendSoon = true; }

  void loop() override {
    uint32_t now = millis();
    if (pinsOk) {
      for (int k = 0; k < 4; k++) {
        uint8_t n = edges[k].n; if ((uint8_t)(n - readTo[k]) > 16) readTo[k] = n - 16;
        while (readTo[k] != n) ear[k].dip(edges[k].us[readTo[k]++ & 15], now);
      }
      if (now - lastLook >= 50) {
        lastLook = now; bool presence = false, any = false; uint8_t c = digitalRead(CHARGER_PIN) == HIGH;
        if (c == charger) chargerFor = 0; else if (++chargerFor >= 20) { charger = c; chargerFor = 0; any = true; }        // believed after a second
        for (int k = 0; k < 4; k++) {
          ear[k].level(digitalRead(HEAR_PIN[k]) == LOW, now); Side s = sideNow(k, now);
          if (memcmp(&s, &told[k], sizeof(s))) { any = true; if ((s.state == NOBODY) != (told[k].state == NOBODY)) presence = true; told[k] = s; }
        }
        if (presence) { changed = now; lastSay = now - 19000; }        // someone came or went: speak in a second
        if (any) sendSoon = true;
      }
      if (!speaker.talking() && now - lastSay > (now - changed < 60000 ? 8000U : 20000U)) { lastSay = now; speaker.start(me, now); os_timer_arm(&sayTimer, 1, false); }
    }
    if (!udpOn || !WLED_CONNECTED) return;
    for (int i = 0, len; i < 8 && (len = udp.parsePacket()) > 0; i++) { Packet p; if (len == sizeof(p) && udp.read((uint8_t*)&p, sizeof(p)) == sizeof(p)) { if (table.take(p, udp.remoteIP(), now)) table.solve(me); } else udp.flush(); }
    if (now - lastSend > 10000 + (me & 1023) || (sendSoon && now - lastSend > 300)) send(now);
    if (now - lastDrop > 1000) {
      lastDrop = now; if (table.drop(now)) table.solve(me);
      table.joints(now); parkCapMa = table.anyBad() ? CAP_BAD_JOINT_MA : CAP_MA; if (parkUnplug != hotSent) { hotSent = parkUnplug; sendSoon = true; }
#ifndef WLED_DISABLE_MQTT
      const Entry* e = mine(); int8_t x = e && e->placed ? e->x : -1, y = e && e->placed ? e->y : -1;
      if (WLED_MQTT_CONNECTED && (x != sentX || y != sentY)) {
        char topic[64], val[24]; snprintf_P(topic, sizeof(topic), PSTR("%s/place"), mqttDeviceTopic);
        if (x < 0) strcpy_P(val, PSTR("unknown")); else snprintf_P(val, sizeof(val), PSTR("row %d, column %d"), y + 1, x + 1);
        mqtt->publish(topic, 0, true, val); sentX = x; sentY = y;
      }
#endif
    }
  }

  void addToJsonInfo(JsonObject& root) override {
    JsonObject user = root["u"]; if (user.isNull()) user = root.createNestedObject("u");
    JsonArray a = user.createNestedArray(F("<a href=\"/map\" target=\"_blank\">Park map</a>"));
    if (!pinsOk) { a.add(F("off: another setting uses its pins")); return; }
    const Entry* e = mine(); char s[40];
    if (e && e->placed) snprintf_P(s, sizeof(s), PSTR("row %d, column %d of %d parks"), e->y + 1, e->x + 1, table.n); else strcpy_P(s, PSTR("looking"));
    a.add(s);
    if (*warning()) user.createNestedArray(F("Warning")).add(warning());
  }

#ifndef WLED_DISABLE_MQTT
  void onMqttConnect(bool) override {
    char topic[80], msg[352];
    snprintf_P(topic, sizeof(topic), PSTR("homeassistant/sensor/%s_place/config"), escapedMac.c_str());
    snprintf_P(msg, sizeof(msg), PSTR("{\"name\":\"Place in the set\",\"uniq_id\":\"%s_place\",\"stat_t\":\"%s/place\",\"ic\":\"mdi:map-marker\",\"dev\":{\"cns\":[[\"mac\",\"%s\"]]}}"), escapedMac.c_str(), mqttDeviceTopic, WiFi.macAddress().c_str());
    mqtt->publish(topic, 0, true, msg); sentX = -2;
  }
#endif
};

static ParkMapUsermod park_map;
REGISTER_USERMOD(park_map);
