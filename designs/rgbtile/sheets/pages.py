COMPANY = "rgbtile: Wi-Fi park board, 15 RGB LEDs, four 20 V sides"
PAGES = ["sides", "power", "control", "leds"]
OVERVIEW = dict(title="Park board (one in every tile)", purpose="15 red-green-blue LEDs with their own Wi-Fi module, so every park is its own light with its own name. Each of the four sides can take in 20 V or pass it on, and stays dead until a neighbor is there.",
    boxes={"sides": (50, 26, 54, 14, "Four equal switches, each with three spring pins and three metal blocks for the next park"),
           "power": (50, 48, 54, 14, "Fuse, 20 V to 5 V, the switch that cuts the LEDs off if they draw too much or get too hot, and the 3.3 V supply"),
           "control": (50, 70, 54, 14, "Wi-Fi module running WLED, button, holes for the first firmware, LED data"),
           "leds": (50, 92, 54, 10, "15 LEDs in one data chain, four rows")},
    arrows=[([(22, 33), (50, 33)], "20 V from a neighbor\nor the USB-C board", (24, 28.6)), ([(104, 33), (134, 33)], "20 V on to\nthe neighbors", (108, 28.6)),
            ([(77, 40), (77, 48)], "20V", (79, 44)), ([(134, 77), (104, 77)], "Wi-Fi: phone app,\nHome Assistant, updates", (108, 72.6)),
            ([(64, 62), (64, 70)], "3V3", (57, 66)), ([(77, 70), (77, 62)], "MCU_LED_EN: LED\nsupply on / off", (79, 66)),
            ([(50, 55), (40, 55), (40, 97), (50, 97)], "5V_LED:\nLED supply,\n0.35 A limit", (26, 76)), ([(77, 84), (77, 92)], "LED_DATA: one wire carries every color", (79, 88))])
