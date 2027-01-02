COMPANY = "pdtap: USB-C to 5 V, 3 A, measured and switched"
PAGES = ["power", "controller"]
OVERVIEW = dict(title="PD Tap", purpose="Takes 9 V from a USB-C charger and makes a 5 V, 3 A output that is measured and can be switched off. A small controller watches it and reports over a header.",
    boxes={"power": (50, 30, 54, 12, "USB-C input and 9 V request, 5 V converter, current sense, output switch, screw terminal"),
           "controller": (50, 58, 54, 12, "3.3 V supply, STM32G030, voltage and temperature measurements, programming and data headers, lights, button")},
    arrows=[([(24, 36), (50, 36)], "9 V from the charger", (26, 33.6)), ([(104, 36), (134, 36)], "5 V, 3 A out", (108, 33.6)),
            ([(82, 42), (82, 58)], "5 V supply, ISENSE\n(output current)", (66, 47)), ([(94, 58), (94, 42)], "OUT_EN\n(output on or off)", (95, 47)), ([(104, 64), (134, 64)], "I2C, UART, SWD", (108, 61.6))])
