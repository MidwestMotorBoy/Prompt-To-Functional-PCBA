COMPANY = "rgbtile: Wi-Fi park board, 36 RGBW LEDs, linked by 15 V sockets"
PAGES = ["power", "control", "leds"]
OVERVIEW = dict(title="Park board (one under every tile)", purpose="36 red-green-blue-white LEDs with their own Wi-Fi chip, so every park is its own light with its own name. Six sockets underneath pass 15 V and one data wire on to the neighbors.",
    boxes={"power": (50, 30, 54, 14, "Six link sockets, fuse, 15 V to 5 V, the switch that cuts the LEDs off if they draw too much, and the 3.3 V supply"),
           "control": (50, 58, 54, 14, "Wi-Fi module running WLED, button, holes for the first firmware, LED data"),
           "leds": (50, 86, 54, 14, "36 LEDs in one data chain: outer ring 18, middle ring 12, inner ring 6")},
    arrows=[([(22, 37), (50, 37)], "15 V and data wire\nfrom the neighbors", (24, 32.6)), ([(104, 37), (134, 37)], "15 V and data wire\nto the neighbors", (108, 32.6)),
            ([(134, 65), (104, 65)], "Wi-Fi: phone app,\nHome Assistant, updates", (108, 60.6)),
            ([(64, 44), (64, 58)], "3V3, DATA", (50, 51)), ([(74, 58), (74, 44)], "LED_EN: LED\nsupply on / off", (76, 51)),
            ([(50, 41), (40, 41), (40, 93), (50, 93)], "5V_LED:\nLED supply,\n0.79 A limit", (26, 68)), ([(74, 72), (74, 86)], "LED_DATA: one wire carries every color", (76, 79))])
