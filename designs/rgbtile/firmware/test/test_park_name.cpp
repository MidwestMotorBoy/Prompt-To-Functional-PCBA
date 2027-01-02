// g++ -std=c++17 -Wall -o /tmp/n test_park_name.cpp && /tmp/n [file written by load_parks.py] [name]
#include "../park_reset/park_name.h"
#include <cstdio>
#include <cassert>
int main(int a, char** v) {
  ParkName p; assert(!*p.name()); memset(p.d, 255, 32); assert(!*p.name()); p.set("Glacier"); assert(!strcmp(p.name(), "Glacier"));
  for (int i = 0; i < 240; i++) { ParkName q = p; q.d[i / 8] ^= 1 << (i & 7); assert(!*q.name()); }
  p.set("Hawai\xCA\xBBi Volcanoes, long\xC3\xA9\xC3\xA9"); assert(strlen(p.name()) <= 23 && *p.name());
  if (a > 2) { FILE* f = fopen(v[1], "rb"); assert(f && fread(p.d, 1, 32, f) == 32); assert(!strcmp(p.name(), v[2])); puts("the loader's file reads back right"); }
  puts("park_name: all checks pass");
}
