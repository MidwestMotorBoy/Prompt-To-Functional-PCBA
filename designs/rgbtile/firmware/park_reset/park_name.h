// park_name.h: the maker's name of a park. It has its own 4 kB of flash, outside the settings and the firmware, so a reset and an update over Wi-Fi leave it alone.
// load_parks.py writes the same 32 bytes: "PKN1", the name in UTF-8 filled up with zeros (24), a check over those 28, high byte first, two zeros. No hardware in here, test: test/test_park_name.cpp
#pragma once
#include <stdint.h>
#include <string.h>
struct ParkName {
  static constexpr uint32_t ADDRESS = 0x3FB000;       // the sector that Arduino keeps for its EEPROM, which WLED 16 does not use
  uint8_t d[32] = {0};
  static uint16_t check(const uint8_t* p, int n) { uint16_t c = 0xFFFF; while (n--) { c ^= (uint16_t)(*p++ << 8); for (int k = 0; k < 8; k++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1); } return c; }
  const char* name() const { return !memcmp(d, "PKN1", 4) && !d[27] && check(d, 28) == ((d[28] << 8) | d[29]) ? (const char*)d + 4 : ""; }      // "" when there is none
  void set(const char* n) { memset(d, 0, sizeof(d)); memcpy(d, "PKN1", 4); size_t k = strlen(n); if (k > 23) { k = 23; while (k && ((uint8_t)n[k] & 0xC0) == 0x80) k--; } memcpy(d + 4, n, k); uint16_t c = check(d, 28); d[28] = c >> 8; d[29] = c; }
};
