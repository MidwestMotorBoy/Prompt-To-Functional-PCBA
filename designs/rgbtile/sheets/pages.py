COMPANY = "rgbtile: Wi-Fi park board, 36 RGBW LEDs, six 15 V sides"
PAGES = ["sides", "power", "control", "leds"]
OVERVIEW = dict(title="Park board (one under every tile)", purpose="36 red-green-blue-white LEDs with their own Wi-Fi module, so every park is its own light with its own name. Each of the six sides can take in 15 V or pass it on, and stays dead until a neighbor is there.",
    boxes={"sides": (50, 26, 54, 14, "Six equal switches, each with three wires to a contact board: 15 V, ground, DETECT"),
           "power": (50, 48, 54, 14, "Fuse, 15 V to 5 V, the switch that cuts the LEDs off if they draw too much or get too hot, and the 3.3 V supply"),
           "control": (50, 70, 54, 14, "Wi-Fi module running WLED, button, holes for the first firmware, LED data"),
           "leds": (50, 92, 54, 10, "36 LEDs in one data chain: outer ring 18, middle ring 12, inner ring 6")},
    arrows=[([(22, 33), (50, 33)], "15 V from a neighbor\nor the USB-C board", (24, 28.6)), ([(104, 33), (134, 33)], "15 V on to\nthe neighbors", (108, 28.6)),
            ([(77, 40), (77, 48)], "15V", (79, 44)), ([(134, 77), (104, 77)], "Wi-Fi: phone app,\nHome Assistant, updates", (108, 72.6)),
            ([(64, 62), (64, 70)], "3V3", (57, 66)), ([(77, 70), (77, 62)], "MCU_LED_EN: LED\nsupply on / off", (79, 66)),
            ([(50, 55), (40, 55), (40, 97), (50, 97)], "5V_LED:\nLED supply,\n0.79 A limit", (26, 76)), ([(77, 84), (77, 92)], "LED_DATA: one wire carries every color", (79, 88))])
