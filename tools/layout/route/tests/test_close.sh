#!/bin/bash
# tests/test_close.sh     the parsers and the classifier of route/close.py (layout.sh close) on saved log snippets,
# seconds, no KiCad. The route-log lines are copied from real usbdev routes (2026-12-26); the escapes / knot / guard /
# sites / joins lines are in the formats eroute.py and place/sites.py print.
set -e -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
python3 - "$HERE/.." <<'P'
import sys; sys.path.insert(0, sys.argv[1]); import close as C
LOG = """power pass: 5 joins, 0 failed
kept 79 of 85 earlier routes from keep.routes.json
  dropped, routed afresh: USB_DM (3 routes thrown away)
  not kept, routed again: SCL (no longer legal here (parts or copper moved))
  FAIL GP0 (2 pieces left)
  knot at GP0 closed: order GP0, GP3, GP1, 3V3, GP2
  knot at QSPI_SD0: 1 of 3 connections still open (QSPI_SD0, QSPI_SCLK, QSPI_SD3)
  rrr: start, 1 nets open (1 connections)
  rrr iter 0: present 8.0, 0 routes pulled, 1 nets open (1 connections) GND, 2 s
  rrr iter 1: present 10.4, 3 routes pulled, 2 nets open (2 connections) QSPI_SD0, USB_DM, 3 s
  rrr: no loose route to pull in two rounds, stopping
RRR GUARD FAIL /pwr/VSW: U1.3 no longer joined by copper to C5.1; negotiation undone
escapes: 12 fine-pitch pins: 9 escapes reserved, 3 without a site (U201.8(507) U201.19(0) U505.12(0)), 0 planner vias taken out, 1 s
routed 1 connections, 0 rips, 1 nets failed (1 connections open) in 73 s
  open: GND (2 pieces)
  open: USB_DM (2 pieces)
DRC errors 0 {}, unconnected 1
"""
L = C.parse_route_log(LOG)
assert L["knots"] == {"QSPI_SD0": ["QSPI_SD0", "QSPI_SCLK", "QSPI_SD3"]}, L["knots"]      # a closed knot is not listed
assert L["nosite"] == {"U201.8": 507, "U201.19": 0, "U505.12": 0}, L["nosite"]
assert L["walled"] == {"GND"}, L["walled"]                    # only rounds that pulled nothing
assert L["guard"] == ["/pwr/VSW"] and L["open"] == ["GND", "USB_DM"], (L["guard"], L["open"])
assert L["kept_not"] == [("SCL", "no longer legal here (parts or copper moved)")], L["kept_not"]

DRC = {"unconnected_items": [
  {"description": "Missing connection between items", "items": [
     {"description": "Pad 4 [GND] of U301 on F.Cu", "pos": {"x": 146.9, "y": 121.7}},
     {"description": "Via [GND] on F.Cu - B.Cu", "pos": {"x": 146.05, "y": 122.75}}]},
  {"description": "Missing connection between items", "items": [
     {"description": "Pad B7 [USB_DM] of J101 on F.Cu", "pos": {"x": 108.245, "y": 114.25}},
     {"description": "Pad A7 [USB_DM] of J101 on F.Cu", "pos": {"x": 108.245, "y": 115.25}}]},
  {"description": "Missing connection between items", "items": [
     {"description": "Via [/mcu/QSPI_SD0] on F.Cu - B.Cu", "pos": {"x": 120.0, "y": 118.0}},
     {"description": "Pad 19 [/mcu/QSPI_SD0] of U201 on F.Cu", "pos": {"x": 126.6, "y": 116.2}}]},
  {"description": "Missing connection between items", "items": [
     {"description": "Zone [GND] on In1.Cu", "pos": {"x": 130.0, "y": 100.0}},
     {"description": "Zone [GND] on In1.Cu", "pos": {"x": 140.0, "y": 100.0}}]}]}
O = C.drc_opens(DRC)
assert [(o["net"], o["pad"]) for o in O] == [("GND", "U301.4"), ("USB_DM", "J101.B7"), ("/mcu/QSPI_SD0", "U201.19"), ("GND", "Zone")], O
assert O[2]["x"] == 126.6 and O[2]["other"] == [(120.0, 118.0)]

SITES = """FAIL SHUTIN   ADC_AVDD: no path on its own, whatever the routing order (2 pieces; pads C213.1 C214.1 R201.2 U201.43). Every pad has a via site
WARN NOSITE   J101.B7 (USB_DM) at 108.25,114.25: no via site left within 1.4 mm (12 legal cells before its neighbours take theirs); connector / hole (drilled pads) 40 %; shares the gap with USB_DP, CC1
SITES fail 1 warn 1 | nets 48 tested | pins needing a via 15, sited 14 | 9 s"""
S = C.parse_sites(SITES)
assert list(S["shutin"]) == ["ADC_AVDD"] and S["nosite"]["J101.B7"]["rivals"] == ["USB_DP", "CC1"], S
J = C.parse_joins("  SHUT IN SDA (2 pieces; pads R302.1 U301.6): opens when lifted: join SCL 146.0,118.0 -> 146.0,121.0\n"
                  "  SHUT IN XIN (2 pieces; pads C215.1 Y201.1): no path even with every tap and join lifted: parts in the way\nalone: 30 signal nets tested one at a time, 2 shut in, 9 s")
assert set(J) == {"SDA", "XIN"} and J["SDA"]["pads"] == ["R302.1", "U301.6"]

cls = lambda o: C.classify(o, L, S, J, "L view x", ("GND",))[0].split()[0]
assert cls(O[0]) == "PLANE"                                       # GND pad to via: the plane net's pad needs its via
assert cls(O[1]) == "NOSITE"                                      # sites names J101.B7
assert cls(O[2]) == "BOXED"                                       # escapes: U201.19(0)
assert cls(O[3]) == "POUR"                                        # zone to zone
assert cls(dict(net="SDA", pad="U301.6", kinds=["Pad", "Pad"])) == "SHUT-BY-JOIN"
assert cls(dict(net="ADC_AVDD", pad="U201.43", kinds=["Pad", "Pad"])) == "SHUTIN"
assert cls(dict(net="QSPI_SCLK", pad="U202.6", kinds=["Pad", "Track"])) == "CONGESTED"
assert cls(dict(net="QSPI_SD0", pad="U202.5", kinds=["Pad", "Track"])) == "KNOT"
assert cls(dict(net="/pwr/VSW", pad="U1.3", kinds=["Pad", "Pad"])) == "GUARD"
L2 = C.parse_route_log("  rrr iter 0: present 8.0, 0 routes pulled, 1 nets open (1 connections) SPI_CS, 2 s\n")
assert C.classify(dict(net="SPI_CS", pad="U9.2", kinds=["Pad", "Pad"]), L2, S, J, "v")[0].startswith("WALLED")

R = [dict(net="A", items=[["T", 0, 0, 0, 10, 0, 0.15]], meta={}), dict(net="B", items=[["V", -1, 5, 2.0, 0.45, 0.3]], meta={}),
     dict(net="P", items=[["T", 0, 0, 0.5, 10, 0.5, 0.4]], meta={"power": 1}), dict(net="GND", items=[["V", -1, 5, 0.3, 0.45, 0.3]], meta={})]
assert C.nets_near(R, [(5, 1.0)], 1.0, skip={"GND"}) == {"A", "B"}       # pinned power and skipped nets never named
assert C.nets_near(R, [(5, 1.0)], 0.5) == {"GND"}
assert C.resolve(["/mcu/QSPI_SD0", "/a/X", "/b/X", "GND"], ["QSPI_SD0", "X", "GND", "NONE"]) == {"/mcu/QSPI_SD0", "GND"}
assert C.ROUTE_PRODUCTS.search("rt.kicad_pcb") and C.ROUTE_PRODUCTS.search("route3.log") and C.ROUTE_PRODUCTS.search("keep_u1.routes.json")
assert not any(C.ROUTE_PRODUCTS.search(f) for f in ("cu.kicad_pcb", "cu.e.json", "terms.json", "cu.jmap.npz", "placement.json", "routes.txt"))
print("test_close ok")
P
