// park_map: WLED add-on for the park board, rgbtile rev T or newer. The set finds its own map (rules in park_map.h):
// GPIO16 speaks this park's number to all four neighbors; GPIO14, 12, 4, 5 listen on sides 1 to 4; GPIO13 is high while a charger gives this park 20 V; UDP port 21326 shares what each park hears.
// http://<any park>/map shows the map and runs the set, /map.json gives it to other programs (../homeassistant reads it). With MQTT, Home Assistant also gets each park's place and a trouble sensor.
// The park with the charger can switch off all others: a fast train of dips holds its four side switches off (board rev T: R15 10k; sim/hold_off.py). It is fed for 1.5 s at a time, so a hung module lets go by itself.
// A park without Wi-Fi gets it, with the settings PIN, through the contacts from a neighbor that has both; a park that has been off the Wi-Fi for 10 minutes while its neighbor is on it, too.
// It does this when asked on the map page, and by itself when another park of the set heats with its LEDs off.
#include "wled.h"
#include "park_map.h"
#include "map_page.h"
#include "setup_page.h"
#include <core_esp8266_waveform.h>
extern "C" {
#include "osapi.h"
#include "os_type.h"
}
using namespace parkmap;
extern volatile uint8_t parkCapMa;      // both in park_heat.cpp
extern volatile bool parkUnplug, parkSetHot;
extern volatile uint8_t parkDim, parkBadSides;
extern volatile uint32_t parkFindUntil;
extern volatile uint8_t parkHeard; extern volatile bool parkCharger;
void parkMakerName(char* out);            // in park_reset.cpp
extern const char PARK_NEWEST[];           // in park_reset.cpp: this file says that the setup of this park is the one that counts
extern const uint8_t parkRev;
volatile uint8_t parkSide[4] = {0, 0, 0, 0};      // for park_test
static constexpr uint8_t CAP_MA = 160, CAP_BAD_JOINT_MA = 40, CAP_HOT_MA = 20;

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

// First in line for every web request: turns away what a web page from the internet sends through a browser at home
class HomeOnly : public AsyncWebHandler {
public:
  bool canHandle(AsyncWebServerRequest* request) override {
    if (apActive && ON_AP_FILTER(request)) return false;      // the setup network answers to every name, so that phones open its page
    const bool link = request->url().indexOf(F("win")) >= 0 || request->url().startsWith(F("/reset"));      // commands that a link or a picture in a foreign page can send: browsers add no Origin to those. WLED obeys "win" anywhere in the address
    if (link && request->hasHeader(F("User-Agent")) && request->getHeader(F("User-Agent"))->value().startsWith(F("Mozilla")) && !(request->hasHeader(F("Referer")) && homeName(request->getHeader(F("Referer"))->value().c_str()))) return true;      // only browsers: the WLED app and scripts name neither
    return !homeName(request->host().c_str()) || (request->hasHeader(F("Origin")) && !homeName(request->getHeader(F("Origin"))->value().c_str()));
  }
  void handleRequest(AsyncWebServerRequest* request) override { request->send(403, F("text/plain"), F("Open this park by its number (IP address) or its .local name, and use the buttons on its own pages.")); }
};

class ParkMapUsermod : public Usermod {
  static constexpr uint32_t LOST_MS = 600000;
  Gift out, in; uint8_t outParts = 0, outAt = 0, inSide = 255, dull = 255; uint32_t inMs = 0, dullMs = 0, onlineMs = 0, askMs = 0; Spread spread; bool newest = false, withSet = false; bool share = true; char newPin[5] = "", knownPin[5] = "", newSsid[33] = "", newPass[65] = ""; volatile bool pinAsked = false, wifiAsked = false; uint32_t wrongMs = 0, wifiMs = 0, apMs = 0;
  static const char _name[], _share[];
  Alarm hot, bad; Ears ears; uint32_t earsMs = 0;      // need no Wi-Fi

  // The switched-off others must stay off when this module restarts: three words of the memory that survives a restart but not a power cut. Words 0 to 31 belong to updates, 32 to 34 to WLED
  static constexpr uint32_t HOLD_AT = 40, HOLD = 0x504B0000;
  uint8_t kept = NO; uint32_t hotId = 0;
  void keepHeld() { if (held == kept) return; kept = held; uint32_t w[3] = {HOLD | held, ~(HOLD | held), hotId}; ESP.rtcUserMemoryWrite(HOLD_AT, w, sizeof(w)); }
  void heldBefore() {
    const uint32_t why = ESP.getResetInfoPtr()->reason; uint32_t w[3] = {0}; if (why < REASON_WDT_RST || why > REASON_SOFT_RESTART || digitalRead(CHARGER_PIN) != HIGH || !ESP.rtcUserMemoryRead(HOLD_AT, w, sizeof(w)) || w[0] != ~w[1]) return;
    if (w[0] == (HOLD | OFF) || w[0] == (HOLD | HEAT)) { charger = 1; held = kept = w[0] & 7; hotId = w[2]; nameHot(); holdOthers(millis()); startWaveform(SAY_PIN, 40, 160, 10000000); }      // long enough until the first loop
  }
  void nameHot() { int i = table.find(hotId); if (i >= 0) strlcpy(hotName, table.e[i].name, sizeof(hotName)); else snprintf_P(hotName, sizeof(hotName), PSTR("WLED-%06x"), hotId); }
  // Alarms first, and every 30 s whom this park hears, every 2 minutes while Wi-Fi is being passed on. true: a message is on its way
  bool shortMessage(uint32_t now) {
    if (parkUnplug) hot.mine(me, now); if (ears.deaf || (quietAt >= 0 && quietAt < table.n && table.e[quietAt].id == me)) bad.mine(me, now);
    if (hot.due(now, 8000)) speaker.part(HOT, hot.q, now); else if (bad.due(now, 20000)) speaker.part(BAD, bad.q, now);
    else if (now - earsMs > (now - inMs < 40000 || (giving() && (spread.on || asked())) ? 120000U : 30000U)) { earsMs = now; uint8_t e[4]; for (int k = 0; k < 4; k++) e[k] = !ear[k].here ? 0 : ear[k].id ? Ears::mark(ear[k].id) : 1; speaker.part(EARS, e, now); }
    else return false;
    return true;
  }

  // This park needs the Wi-Fi: it has none, or has been off it for 10 minutes. Not while a phone is setting it up
  // Nor in a park with the charger that was just reset or set up: its neighbors would hand back what it is to replace
  bool needy(uint32_t now) const { return !(newest && charger) && !WiFi.softAPgetStationNum() && (!WLED_WIFI_CONFIGURED || (newest && !withSet && now > 10000) || (!WLED_CONNECTED && now - onlineMs > LOST_MS)); }      // was set up alone and now sits in a set as a guest: takes what the set has
  bool asked() const { for (const Listener& l : ear) if (l.here && l.id && l.need) return true; return false; }
  bool giving() const { return (share || spread.on) && WLED_CONNECTED && strlen(settingsPIN) == 4; }
  void mark(bool on) {                             // the file is empty if no other park was joined at that time
    newest = on; withSet = false; for (const Listener& l : ear) withSet |= on && l.here;
    if (!on) WLED_FS.remove(FPSTR(PARK_NEWEST)); else { File f = WLED_FS.open(FPSTR(PARK_NEWEST), "w"); if (f) { if (withSet) f.write('s'); f.close(); } }
  }
  // Only the park with the charger opens a setup network, and by itself only as long as it was never on a Wi-Fi
  // A park that has power and no neighbor must have the charger itself, even if its sensing is broken
  void setupNetwork(uint32_t now) {
    bool door = charger; if (!door) { door = now > 3000; for (const Listener& l : ear) door = door && !l.here; }
    if (!apActive || !WLED_CONNECTED || WiFi.softAPgetStationNum()) apMs = now;
    if (door && !WLED_WIFI_CONFIGURED) apBehavior = AP_BEHAVIOR_BOOT_NO_CONN;
    if (door && now - apMs < 600000) return;    // opened by the button while the Wi-Fi works: closes after ten minutes without a phone
    if (!door) apBehavior = AP_BEHAVIOR_BUTTON_ONLY;
    if (apActive) { dnsServer.stop(); WiFi.softAPdisconnect(true); apActive = false; }
  }
  void useWifi(const char* ssid, const char* pass, const char* pin) {
    strlcpy(settingsPIN, pin, 5); strlcpy(knownPin, pin, 5); correctPIN = false; configNeedsWrite = true;
    const bool same = !strcmp(multiWiFi[0].clientSSID, ssid) && !strcmp(multiWiFi[0].clientPass, pass);
    forceReconnect = !same || !WLED_CONNECTED; if (same) return;      // a new PIN alone does not interrupt anything, and a fixed address stays
    if (multiWiFi.size() > 1) multiWiFi.resize(1);
    strlcpy(multiWiFi[0].clientSSID, ssid, 33); strlcpy(multiWiFi[0].clientPass, pass, 65); multiWiFi[0].staticIP = multiWiFi[0].staticGW = (uint32_t)0; memset(multiWiFi[0].bssid, 0, sizeof(multiWiFi[0].bssid));
    selectedWiFi = 0;
  }
  static bool goodPin(const String& v) { bool ok = v.length() == 4 && v != F("0000"); for (unsigned i = 0; ok && i < 4; i++) ok = isdigit(v[i]); return ok; }
  void takeGift(uint32_t now) {
    for (int k = 0; k < 4; k++) {
      if (!ear[k].gotPart) continue;
      ear[k].gotPart = false; const uint8_t kind = ear[k].part[0], *four = ear[k].part + 1;
      if (kind == HOT) hot.hear(four, now); else if (kind == BAD) bad.hear(four, now); else if (kind == EARS && ear[k].here && ear[k].id) ears.heard(k, four, me, now);
      if ((kind & ~TAKE) >= Gift::PARTS) continue;                       // not Wi-Fi, or from a later version: must not disturb the giver of the Wi-Fi
      const bool must = kind & TAKE, boss = newest && charger; if (!must && !needy(now)) continue;
      if (k == dull && now - dullMs < 20000) continue;                    // it just said something old: the other sides get a turn
      if (k != inSide && inSide < 4 && now - inMs < 30000) continue;      // one giver at a time
      if (k != inSide || now - inMs >= 30000) { inSide = k; in.have = 0; }
      inMs = now; if (!in.take(ear[k].part)) continue;
      inSide = 255; dull = k; dullMs = now; const uint16_t no = in.no();
      const bool same = !strcmp(multiWiFi[0].clientSSID, in.ssid()) && !strcmp(multiWiFi[0].clientPass, in.pass()) && !strcmp(settingsPIN, in.pin());
      if (boss) { if (!same && (int16_t)(no - spread.no) >= 0) spread.no = no + 1; continue; }      // others still pass on an older setup: outbid it
      if (must && !same && !spread.newer(no)) continue;
      onlineMs = now;                              // ten minutes to get in before it asks again
      if (spread.newer(no)) spread.no = no;
      if (newest) mark(false);
      if (same) { if (must) spread.heard(false); continue; }
      if (must) spread.heard(true);
      useWifi(in.ssid(), in.pass(), in.pin()); memset(in.d, 0, sizeof(in.d));
    }
  }
  void speak(uint32_t now) {                       // own number every 8 or 20 s, parts of the Wi-Fi message in between while a neighbor asks
    if (now - lastSay > (now - changed < 60000 ? 8000U : 20000U)) { lastSay = now; speaker.start(me, now, needy(now)); os_timer_arm(&sayTimer, 1, false); return; }
    if (now - askMs > QUIET_MS && shortMessage(now)) { os_timer_arm(&sayTimer, 1, false); return; }
    const bool must = spread.talk(WLED_CONNECTED, now); if (!giving() || !(must || asked())) { outParts = 0; return; }
    if (!outParts) { outAt = 0; outParts = out.pack(multiWiFi[selectedWiFi].clientSSID, multiWiFi[selectedWiFi].clientPass, settingsPIN, spread.no); if (!outParts) return; askMs = now; }
    if (now - askMs < QUIET_MS) return;            // a pause between two parts
    speaker.part(outAt | (must ? TAKE : 0), out.d + 4 * outAt, now); outAt = (outAt + 1) % outParts; if (!outAt) outParts = 0;      // packed anew each round, in case it was changed
    os_timer_arm(&sayTimer, 1, false);
  }

  Listener ear[4]; uint8_t readTo[4] = {0, 0, 0, 0};
  Table table; WiFiUDP udp;
  uint32_t me = 0, lastLook = 0, lastSay = 0, lastSend = 0, changed = 0, lastDrop = 0;
  uint8_t charger = 0, chargerFor = 0; bool pinsOk = false, udpOn = false, sendSoon = false, hotSent = false; Side told[4] = {}; int8_t sentX = -2, sentY = -2, sentFault = -1;
  enum : uint8_t { NO = 0, RESTART = 1, OFF = 2, HEAT = 3, LET_GO = 4 };                                      // why the others are held off
  volatile uint8_t want = NO; uint8_t held = NO; bool train = false; uint32_t heldMs = 0, fedMs = 0; char hotName[24] = ""; int quietAt = -1;

  Side sideNow(int k, uint32_t now) const { Side s{}; const Listener& l = ear[k]; s.state = !l.here ? NOBODY : l.id ? PARK : l.silent(now) ? SILENT : WAITING; s.set(l.id); return s; }
  const Entry* mine() const { int i = table.find(me); return i < 0 ? nullptr : &table.e[i]; }

  void holdOthers(uint32_t now) {
    uint8_t w = want; want = NO;
    if (w == LET_GO) held = NO, hot.ms = 0; else if (w) { held = w; heldMs = now; }
    if (held == RESTART && now - heldMs > 2000) held = NO;
    if (!charger) held = NO;                       // any other park would only cut itself off
    else if (!held) { int h = table.ourHot(me); if (h >= 0 || (hot.on(now) && hot.q[3])) { held = HEAT; hotId = h >= 0 ? table.e[h].id : hot.id(); nameHot(); } }
    keepHeld();
    if (held) {
      if (!train) { os_timer_disarm(&sayTimer); speaker.at = -1; }
      if (!train || now - fedMs > 500) { startWaveform(SAY_PIN, 40, 160, 1500000); fedMs = now; train = true; }
    } else if (train) {
      stopWaveform(SAY_PIN); digitalWrite(SAY_PIN, LOW); train = false; changed = lastSay = now;
      table.only(me); table.solve(me);             // the others start anew, what they said before is over
    }
  }

  void send(uint32_t now) {
    Packet p{}; memcpy(p.magic, "PKM1", 4); p.id[0] = me >> 16; p.id[1] = me >> 8; p.id[2] = me;
    p.charger = charger | (parkUnplug ? Table::HOT : 0); for (int k = 0; k < 4; k++) p.side[k] = told[k];
    strlcpy(p.name, serverDescription, sizeof(p.name));
    if (strlen(serverDescription) > 23) { int k = 23; while (k && (serverDescription[k] & 0xC0) == 0x80) k--; p.name[k] = 0; }      // never half a letter
    p.version = parkRev; p.dim = parkDim; p.rssi = WiFi.RSSI(); p.ms = now;
    if (udpOn && WLED_CONNECTED) { IPAddress all = WiFi.localIP(); for (int i = 0; i < 4; i++) all[i] |= ~WiFi.subnetMask()[i]; udp.beginPacket(all, MAP_PORT); udp.write((const uint8_t*)&p, sizeof(p)); udp.endPacket(); }
    if (table.take(p, WiFi.localIP(), now)) table.solve(me);
    lastSend = now; sendSoon = false;
  }

  // The worst thing first. Home Assistant (../homeassistant/parks.yaml) looks for the words 'kept heating' and 'heats up' to switch the charger off: keep them. 239 letters at most, with a name of 23
  void warning(char* out, size_t n) const {
    int h; out[0] = 0;
    if (held == HEAT) snprintf_P(out, n, PSTR("Park %s kept heating with its LEDs off, so this park switched all others off. Sun, a heater or something on top? Move the set, let it cool, press Others on. If it heats in the shade too, take that park out."), hotName);
    else if ((h = table.hot()) >= 0) snprintf_P(out, n, PSTR("Park %s heats up with its LEDs off. Unplug the charger now."), table.e[h].name);
    else if (table.anyBad()) snprintf_P(out, n, PSTR("Bad contact at the park that is marked red, or listed below the map. Unplug the charger, lift that park out and seat it again. The lights are dimmed until then."));
    else if (quietAt >= 0 && quietAt < table.n) snprintf_P(out, n, PSTR("A park beside %s, marked ?, no longer answers and has no heat guard. Press Restart the others. If that does not help, unplug the charger and take it out."), table.e[quietAt].name);
    else if (table.chargers() > 1) snprintf_P(out, n, PSTR("Two parks say they have a charger. Use one charger. If there is only one, the other park's USB socket is live: plug nothing into it, and replace that park."));
  }

  static void quoted(Print* r, const char* c) { r->print('"'); for (; *c; c++) { if (*c == '"' || *c == '\\') r->print('\\'); r->print((uint8_t)*c >= 32 ? *c : ' '); } r->print('"'); }
  static const char* yes(bool b) { return b ? "true" : "false"; }

  void sendJson(AsyncWebServerRequest* request) {
    char w[240]; warning(w, sizeof(w));
    AsyncResponseStream* r = request->beginResponseStream(F("application/json"));
    r->printf_P(PSTR("{\"me\":\"%06x\",\"pin\":%s,\"asks\":%s,\"up\":%u,\"held\":%d,\"odd\":%s,\"warning\":"), me, yes(strlen(settingsPIN)), yes(asked()), millis() / 1000, held, yes(table.odd)); quoted(r, w); r->print(F(",\"parks\":["));
    for (int i = 0; i < table.n; i++) {
      const Entry& e = table.e[i];
      r->printf_P(PSTR("%s{\"id\":\"%06x\",\"name\":"), i ? "," : "", e.id); quoted(r, e.name);
      r->printf_P(PSTR(",\"ip\":\"%s\",\"version\":%d,\"rssi\":%d,\"dim\":%d,"), IPAddress(e.ip).toString().c_str(), e.version, e.rssi, e.dim);
      if (e.placed) r->printf_P(PSTR("\"x\":%d,\"y\":%d,\"turn\":%d,"), e.x, e.y, e.turn);
      r->printf_P(PSTR("\"charger\":%s,\"hot\":%s,\"bad\":%d,"), yes(e.charger & Table::CHARGER), yes(e.charger & Table::HOT), e.bad); r->print(F("\"sides\":[")); for (int k = 0; k < 4; k++) r->printf_P(PSTR("%s%d"), k ? "," : "", e.side[k].state);
      r->print(F("],\"next\":[")); for (int k = 0; k < 4; k++) { if (e.side[k].state == PARK) r->printf_P(PSTR("%s\"%06x\""), k ? "," : "", e.side[k].num()); else r->printf_P(PSTR("%snull"), k ? "," : ""); }
      r->print(F("]}"));
    }
    r->print(F("]}")); request->send(r);
  }

public:
  ParkMapUsermod() { syncGroups = receiveGroups = 0x80; }      // group 8: other WLED lamps use 1. Before the settings are read, so a saved choice wins
  void setup() override {
    if (WLED_FS.exists(FPSTR(PARK_NEWEST))) { File f = WLED_FS.open(FPSTR(PARK_NEWEST), "r"); newest = true; withSet = f && f.size(); if (f) f.close(); if (withSet && WLED_WIFI_CONFIGURED) spread.begin(); }
    if (!WLED_WIFI_CONFIGURED) apBehavior = AP_BEHAVIOR_BUTTON_ONLY;        // until the charger is felt, a second after the start
    strlcpy(knownPin, settingsPIN, 5);
    me = ESP.getChipId() & 0xFFFFFF;               // the last three bytes of the Wi-Fi address
    pinsOk = PinManager::allocatePin(SAY_PIN, true, PinOwner::UM_Unspecified);
    for (uint8_t p : HEAR_PIN) pinsOk = PinManager::allocatePin(p, false, PinOwner::UM_Unspecified) && pinsOk;
    pinsOk = PinManager::allocatePin(CHARGER_PIN, false, PinOwner::UM_Unspecified) && pinsOk;
    if (pinsOk) {
      pinMode(CHARGER_PIN, INPUT); digitalWrite(SAY_PIN, LOW); pinMode(SAY_PIN, OUTPUT); os_timer_setfn(&sayTimer, sayNext, nullptr);
      for (int k = 0; k < 4; k++) { pinMode(HEAR_PIN[k], INPUT_PULLUP); attachInterruptArg(digitalPinToInterrupt(HEAR_PIN[k]), edgeSeen, &edges[k], CHANGE); }
      heldBefore();
    }
    server.addHandler(new HomeOnly());
    // The setup page opens by itself: a phone that joins the setup network asks for some address, WLED sends it to 4.3.2.1, and there this page takes the place of WLED's own. Also after a wrong password or for a new router
    auto setup = [](AsyncWebServerRequest* request) { return apActive && ON_AP_FILTER(request); };
    server.on("/", HTTP_GET, [](AsyncWebServerRequest* request) { request->send_P(200, PSTR("text/html"), SETUP_PAGE); }).setFilter([](AsyncWebServerRequest* request) { return apActive && ON_AP_FILTER(request) && request->host() == F("4.3.2.1") && !request->hasArg(F("sliders")); });
    server.on(F("/setup.json"), HTTP_GET, [this](AsyncWebServerRequest* request) {
      char b[72]; snprintf_P(b, sizeof(b), PSTR("{\"id\":\"%06x\",\"pin\":%s,\"failed\":%s}"), me, yes(strlen(settingsPIN)), yes(WLED_WIFI_CONFIGURED && !WLED_CONNECTED)); request->send(200, F("application/json"), b);
    }).setFilter(setup);
    server.on(F("/setup"), HTTP_POST, [this](AsyncWebServerRequest* request) {
      const String &n = request->arg("n"), &p = request->arg("p"), &c = request->arg("c");
      if (wifiAsked || !n.length() || n.length() > 32 || p.length() > 64 || (p.length() && p.length() < 8) || !goodPin(c)) { request->send(400); return; }
      if (strlen(settingsPIN) && ((wrongMs && millis() - wrongMs < 3000) || c != settingsPIN)) { wrongMs = millis() | 1; request->send(401); return; }      // a park that has a PIN takes a new Wi-Fi only with it
      strlcpy(newSsid, n.c_str(), 33); strlcpy(newPass, p.c_str(), 65); strlcpy(newPin, c.c_str(), 5); wifiMs = millis(); wifiAsked = true; request->send(200);
    }).setFilter(setup);
    server.on(F("/map/pin"), HTTP_POST, [this](AsyncWebServerRequest* request) {      // the first PIN only. Changing it is done on WLED's Security page, which asks for the old one
      const String& v = request->arg("n");
      if (strlen(settingsPIN) || pinAsked) { request->send(409); return; }
      if (!goodPin(v)) { request->send(400); return; }
      strlcpy(newPin, v.c_str(), 5); pinAsked = true; request->send(200);
    });
    server.on(F("/map.json"), HTTP_GET, [this](AsyncWebServerRequest* request) { sendJson(request); });
    // Answers run beside the main loop: they only leave a note for it
    server.on(F("/map/find"), HTTP_POST, [](AsyncWebServerRequest* request) { parkFindUntil = (millis() + 5000) | 1; request->send(200); });
    server.on(F("/map/others"), HTTP_POST, [this](AsyncWebServerRequest* request) {
      const String& d = request->arg(F("do")); uint8_t w = d == F("restart") ? RESTART : d == F("off") ? OFF : d == F("on") ? LET_GO : NO;
      if (!w || !charger) { request->send(409); return; }
      want = w; request->send(200);
    });
    server.on(F("/map/name"), HTTP_POST, [this](AsyncWebServerRequest* request) {      // not through /json/cfg: a part of a config sent there erases other settings
      if (strlen(settingsPIN) && !correctPIN && ((wrongMs && millis() - wrongMs < 3000) || request->arg("c") != settingsPIN)) { if (request->hasArg("c")) wrongMs = millis() | 1; request->send(401); return; }      // the page sends the PIN along
      String v = request->arg("n"); v.trim(); v.replace("\"", ""); v.replace("\\", ""); v.replace("<", "");
      if (!v.length()) { char n[24]; parkMakerName(n); v = n; }      // empty: back to the maker's name
      if (!v.length() || v.length() > 23) { request->send(400); return; }
      strlcpy(serverDescription, v.c_str(), sizeof(serverDescription)); configNeedsWrite = true; sendSoon = true; request->send(200);
    });
    server.on(F("/map"), HTTP_GET, [](AsyncWebServerRequest* request) { request->send_P(200, PSTR("text/html"), MAP_PAGE); });
  }

  // Once the Wi-Fi works, the setup network with its well-known password opens only for the button (6 s), no longer by itself when the router is off
  void connected() override { onlineMs = millis(); if (apBehavior != AP_BEHAVIOR_BUTTON_ONLY) { apBehavior = AP_BEHAVIOR_BUTTON_ONLY; configNeedsWrite = true; } udp.stop(); udpOn = udp.begin(MAP_PORT); sendSoon = true; }

  void loop() override {
    uint32_t now = millis();
    if (WLED_CONNECTED) onlineMs = now;
    if (wifiAsked && now - wifiMs > 1500) { useWifi(newSsid, newPass, newPin); mark(true); spread.no++; spread.begin(); memset(newPass, 0, sizeof(newPass)); onlineMs = now; wifiAsked = false; }        // first let the answer reach the phone
    if (spread.over(now) && newest) mark(false);
    if (newest && charger && WLED_WIFI_CONFIGURED && !spread.done) spread.begin();      // after a restart
    if (pinAsked) { strlcpy(settingsPIN, newPin, 5); correctPIN = false; configNeedsWrite = true; pinAsked = false; }
    if (strcmp(knownPin, settingsPIN)) {           // changed on WLED's Security page, which asked for the old one: goes to the whole set like a new setup
      if (*knownPin && strlen(settingsPIN) == 4) { mark(true); spread.no++; spread.begin(); }
      strlcpy(knownPin, settingsPIN, 5);
    }
    if (pinsOk) {
      for (int k = 0; k < 4; k++) {
        uint8_t n = edges[k].n; if ((uint8_t)(n - readTo[k]) > 16) readTo[k] = n - 16;
        while (readTo[k] != n) ear[k].dip(edges[k].us[readTo[k]++ & 15], now);
      }
      if (now - lastLook >= 50) {
        lastLook = now; bool presence = false, any = false; uint8_t c = digitalRead(CHARGER_PIN) == HIGH;
        if (c == charger) chargerFor = 0; else if (++chargerFor >= 20) { charger = c; chargerFor = 0; any = true; }        // believed after a second
        for (int k = 0; k < 4; k++) {
          ear[k].level(digitalRead(HEAR_PIN[k]) == LOW, now); Side s = sideNow(k, now); parkSide[k] = s.state == PARK && s.num() == me ? 4 : s.state;
          if (memcmp(&s, &told[k], sizeof(s))) { any = true; if ((s.state == NOBODY) != (told[k].state == NOBODY)) presence = true; told[k] = s; }
        }
        if (presence) { changed = now; lastSay = now - 19000; }        // someone came or went: speak in a second
        if (any) sendSoon = true;
      }
      for (int k = 0; k < 4; k++) if (!ear[k].here) ears.end(k);
      takeGift(now); uint8_t h = 0; for (int k = 0; k < 4; k++) if (ear[k].here && ear[k].id) h |= 1 << k; parkHeard = h;
      parkCharger = charger; setupNetwork(now);
      holdOthers(now);
      if (speaker.talking()) askMs = now; else if (!held) speak(now);
    }
    if (udpOn && WLED_CONNECTED) for (int i = 0, len; i < 8 && (len = udp.parsePacket()) > 0; i++) { uint8_t b[sizeof(Packet)]; int got = len >= PACKET_MIN ? udp.read(b, sizeof(b)) : 0; if (table.take(b, got, udp.remoteIP(), now)) table.solve(me); udp.flush(); }
    if (now - lastSend > 10000 + (me & 1023) || (sendSoon && now - lastSend > 300)) send(now);      // without Wi-Fi only into the own table
    if (now - lastDrop > 1000) {
      lastDrop = now; if (table.drop(now)) table.solve(me);
      table.joints(now); quietAt = table.quiet(now); const Entry* m = mine(); parkBadSides = (m ? m->bad : 0) | ears.deaf;
      parkSetHot = parkUnplug || held == HEAT || hot.on(now) || table.ourHot() >= 0;
      parkCapMa = parkSetHot ? CAP_HOT_MA : table.anyBad() || bad.on(now) || quietAt >= 0 ? CAP_BAD_JOINT_MA : CAP_MA; if (parkUnplug != hotSent) { hotSent = parkUnplug; sendSoon = true; }
#ifndef WLED_DISABLE_MQTT
      const Entry* e = mine(); int8_t x = e && e->placed ? e->x : -1, y = e && e->placed ? e->y : -1;
      if (WLED_MQTT_CONNECTED && (x != sentX || y != sentY)) {
        char topic[64], val[24]; snprintf_P(topic, sizeof(topic), PSTR("%s/place"), mqttDeviceTopic);
        if (x < 0) strcpy_P(val, PSTR("unknown")); else snprintf_P(val, sizeof(val), PSTR("row %d, column %d"), y + 1, x + 1);
        mqtt->publish(topic, 0, true, val); sentX = x; sentY = y;
      }
      int8_t f = parkUnplug || held == HEAT || parkBadSides || (quietAt >= 0 && table.e[quietAt].id == me);      // only the park it is about, not all of them
      if (WLED_MQTT_CONNECTED && f != sentFault) { char topic[64]; snprintf_P(topic, sizeof(topic), PSTR("%s/trouble"), mqttDeviceTopic); mqtt->publish(topic, 0, true, f ? "ON" : "OFF"); sentFault = f; }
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
    char w[240]; warning(w, sizeof(w)); if (*w) user.createNestedArray(F("Warning")).add(w);
  }

  void addToConfig(JsonObject& root) override { root.createNestedObject(FPSTR(_name))[FPSTR(_share)] = share; }
  bool readFromConfig(JsonObject& root) override { JsonObject top = root[FPSTR(_name)]; return !top.isNull() && getJsonValue(top[FPSTR(_share)], share); }
  void appendConfigData(Print& out) override { out.print(F("addInfo('Park map:pass on Wi-Fi',1,'to new parks that touch this one, together with the PIN');")); }

#ifndef WLED_DISABLE_MQTT
  void onMqttConnect(bool) override {
    char topic[80], msg[448];
    snprintf_P(topic, sizeof(topic), PSTR("homeassistant/sensor/%s_place/config"), escapedMac.c_str());
    snprintf_P(msg, sizeof(msg), PSTR("{\"name\":\"Place in the set\",\"uniq_id\":\"%s_place\",\"stat_t\":\"%s/place\",\"avty_t\":\"%s/status\",\"ic\":\"mdi:map-marker\",\"dev\":{\"cns\":[[\"mac\",\"%s\"]]}}"), escapedMac.c_str(), mqttDeviceTopic, mqttDeviceTopic, WiFi.macAddress().c_str());
    mqtt->publish(topic, 0, true, msg); sentX = -2;
    snprintf_P(topic, sizeof(topic), PSTR("homeassistant/binary_sensor/%s_trouble/config"), escapedMac.c_str());
    snprintf_P(msg, sizeof(msg), PSTR("{\"name\":\"Trouble\",\"uniq_id\":\"%s_trouble\",\"stat_t\":\"%s/trouble\",\"avty_t\":\"%s/status\",\"dev_cla\":\"problem\",\"dev\":{\"cns\":[[\"mac\",\"%s\"]]}}"), escapedMac.c_str(), mqttDeviceTopic, mqttDeviceTopic, WiFi.macAddress().c_str());
    mqtt->publish(topic, 0, true, msg); sentFault = -1;
  }
#endif
};

const char ParkMapUsermod::_name[] PROGMEM = "Park map"; const char ParkMapUsermod::_share[] PROGMEM = "pass on Wi-Fi";
static ParkMapUsermod park_map;
REGISTER_USERMOD(park_map);
