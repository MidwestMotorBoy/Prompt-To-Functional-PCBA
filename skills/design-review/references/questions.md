# Review questions

Each line is a question for any board. In brackets: the board that paid for it. Lines marked **U** are tested by
`tools/review/usecheck.py`, **S** by the sourcing gate: read their output instead of doing them by hand.

## Circuit and system

**The job**
- Read only the requirement sentence. What would a person expect in the first hour that is not there: switch, light with no firmware, fuse, usual cable?
- Does each promise in the requirements hold with numbers? ("Plugs into a breadboard" with rows 25.4 mm apart leaves no free hole beside one row: usbdev. "A 30 W charger is enough" while asking for 20 V, which is only guaranteed from 45 W: pdtap.)
- For a clone of a well-known board: does its stock firmware do something harmful or confusing here? (Pico blink drives the I2C clock: usbdev.)

**Parts**
- Connector gender, pin order seen from the mating side, and the plug's body. **U** for gender and spacing. (Four male USB-A plugs as "receptacles": usbhub.)
- Does the order code, not the MPN, describe the drawn value? **S** (25 MHz crystal for 24: usbhub. 16 V part behind a 6.3 V number: four boards.)
- Is any rating taken from a value string or from memory? Trace each number a gate used back to a page. (Inductor "2.6A" is 2.10 A: hvboost.)
- Compare every value with the maker's table row for this output voltage, including the small parts. (Missing 75 pF feed-forward: pdtap.)
- If the part is a substitute, what else changes with it: resistors, ratings, limits file? (CH224A for CH224K: pdtap.)

**Pins and drive**
- Every pin against the pin table; straps decoded; exposed pad net.
- What does each output drive in capacitance? (DAC rated 50 pF into 10 nF: hbridge.)
- Is the clock good enough for the interface over temperature? CAN and USB need a crystal or a named exception. (RC oscillator on CAN: hbridge.)
- Is each filter fast enough for the signal it passes: RC against pulse width? (10 us sense filter on a 50 us PWM: hbridge.)
- Bus pins against the highest supply in the same cable bundle. (16 V CAN pins beside 24 V: hbridge.)

**Power**
- Add up the maxima: load, plus one faulted output at its switch's **maximum** limit, against the converter's **minimum** limit. (kvm.)
- Worst-case voltage at the far connector: set point tolerance, copper, switch, cable. (4.74 V: kvm.)
- RMS ripple current in every bulk capacitor at full load: I x sqrt(D(1-D)) for a bridge or buck input. (5 A rms on cans rated 0.67 A: hbridge.)
- Losses from the efficiency curve at this input voltage, times the thermal resistance for the real pad.
- Capacitance at plug-in, also behind regulators; load capacitance the output switch can start.

**Faults: walk each one through, naming where the current flows**
- For every protection: short and open each part it depends on. Does it still act? Do two "independent" paths share a pin, a resistor, a via or a track? (Both over-voltage paths end on FBX, and hang on one via: hvboost.)
- Can the weakest allowed supply blow the fuse? Can the warm fuse carry the load? Does a folding regulator hide the short from it? (1 A supply, 2 A fuse: hvboost. 0.5 A polyfuse beside the LDO: usbdev.)
- Reversed, swapped and wrong-voltage plugs, above all where two connectors look the same. (Supply and motor terminals: hbridge.)
- Every state of a driver, "off" included: where does the load's current go, and does the shunt see it? (Brake current misses the shunt: hbridge.)
- Blank, held-in-reset and hung MCU: every enable, select and driver line. Does the boot loader drive a pin that switches power?
- Supervisor trip and reset delay against the slowest rail and the chip's minimum. (2.63 V trip for a 3.0 V chip: usbhub. RC reset of 1.7 ms where 3 ms is asked: kvm.)
- What stays live after "off"? A switched output with a large capacitor needs a discharge path. (kvm v2.)

**Bring-up**
- Read the bring-up plan against the circuit: are set points, register values and named protections still true? Can every step be done without firmware? (Second input not selectable: kvm.)

## Layout, manufacture and use

**Look first** at the render: could you wire it up from the board alone?

**Current**
- Pad to pad for each power net: narrowest copper, vias in series and their share, the return as well. Do two pours of one net meet on this layer or only through vias? (kvm 5 V.)
- **One break:** for each safety function (feedback, over-voltage, monitor, warning light) remove each via and track in turn. If one break takes away the function and its warning together, split them. (hvboost.)

**Heat**
- Take each converter's loss from the maker's efficiency curve, not from `mech.json`, and run the thermal solve again with it. Junction at the highest room temperature? (0.75 W declared, 1.1 W real, 76 K rise on a 60 K budget: pdtap.)
- Is the committed grade from today's kit? Did a part of it crash or get skipped? (pdtap.)

**Sensitive and fast**
- Taps at the sense resistor's pads; temperature sensor away from heat, with the error in kelvin; crystal and reference clear of switching copper.
- Whole plane under every pair on both neighbours, ground via at each layer change, ESD parts in line. Detail: `skills/high-speed-pairs`.

**Mechanics (most of the blockers were here)**
- Neighbouring plugs side by side, with a caliper on a real cable for the one that decides. **U**
- Connector mouth against the board edge as the maker's drawing wants it. Compare with other published boards when the drawing cannot be read. **U** (1.01 mm too far in on three boards.)
- Copper under screw heads and standoffs on both outer layers, also GND if the enclosure is metal. **U** (hbridge.)
- Copper under a connector's metal shell: mask is not insulation.
- A button pressed from above inside a case; a jumper or probe point beside switch-node or high-voltage copper.

**Labels**
- Function, polarity, voltage limit and pin names at every connector, button, jumper and LED. High-voltage warning. **U** tests that text is there, you test that it is true.
- Is each reference beside its own part? A reference on a neighbour sends the probe to the wrong net. **U** (C410 printed on C412, which is another rail: sensor.)

**Assembly**
- Compare each fine-pitch power footprint with the maker's land pattern, and look for a DRC rule relaxed to let it pass. (Gate to drain 0.14 mm, maker 0.35 mm: pdtap.)
- Open vias in **small** pads: neither `usecheck` nor the DFM gate counts them all. Count via centres inside pads on `board.e.json`. (22 in 0603 pads: pdtap.)
- Ground vias of an exposed pad: enough of them, and not open inside a paste window. **U** counts them.
- Hand-soldered ground pins joined solidly to planes. **U**
- Does the order package state layers, copper weight, stack-up and impedance, and was the fab check run with that rule set? `skills/fab-package`
- Rails, fiducials and V-cut clearance for the assembly service in use.

**Probing**
- A pad and a ground beside it for every rail and signal the bring-up plan measures. **U**
- (rgbtile, 2026-12-31) Is a metal part wider than its own pad? Other copper then has to stay clear of the metal, not of the pad: only mask separates them.
- (rgbtile, 2026-12-31) Does a resettable fuse hold 5 times what the branch draws or more? It then lets a slow fault burn for ever. And what in the design sees heat at a contact below every current limit?
- (rgbtile, 2026-12-31) Read one "expected" value of the bring-up plan per power transistor against its type: a P-channel part missing from the tool's list (`tools/bringup/design.py`) made the plan call a part fitted backwards right.
