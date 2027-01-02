COMPANY = "rgbtile: Wi-Fi park board, 16 RGB LEDs, four 20 V sides"
PAGES = ["sides", "usb", "power", "control", "leds"]
OVERVIEW = dict(title="Park board (one in every tile)", purpose="16 red-green-blue LEDs with their own Wi-Fi module, so every park is its own light with its own name. One park of the set takes the USB-C charger. Each of the four sides can take in 20 V or pass it on, and stays dead until a neighbor is there.",
    boxes={"usb": (114, 48, 40, 14, "USB-C socket, asks the charger for 20 V, a switch lets it in and never out"),
           "sides": (50, 26, 54, 14, "Four equal switches, each with a plug that fits any side of any park, and an ear for the next one"),
           "power": (50, 48, 54, 14, "20 V to 4 V, 3.3 V, and the temperature sensor"),
           "control": (50, 70, 54, 14, "Wi-Fi module running WLED with our heat guard, button, two ways to load the first firmware, LED data"),
           "leds": (50, 92, 54, 10, "16 LEDs in one data chain, four rows")},
    arrows=[([(50, 37), (44, 37), (44, 81), (50, 81)], "HEARD1 to 4, PING:\nwho is next door", (24, 48)), ([(22, 33), (50, 33)], "20 V from\na neighbor", (24, 28.6)), ([(104, 33), (134, 33)], "20 V on to\nthe neighbors", (108, 28.6)),
            ([(77, 40), (77, 48)], "20V", (79, 44)), ([(114, 55), (104, 55)], "20V", (107, 52)), ([(130, 62), (130, 74), (104, 74)], "CHARGER", (132, 68)), ([(134, 77), (104, 77)], "Wi-Fi: phone app,\nHome Assistant, updates", (108, 79)),
            ([(64, 62), (64, 70)], "3V3", (57, 66)), ([(77, 62), (77, 70)], "TEMP: how warm\nthe board is", (79, 66)),
            ([(50, 55), (40, 55), (40, 97), (50, 97)], "4 V", (35, 76)), ([(77, 84), (77, 92)], "LED_DATA: one wire carries every color", (79, 88))])
