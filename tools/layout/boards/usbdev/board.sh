# Board pack: USB Dev (designs/usbdev): RP2040 (QFN-56, 0.4 mm pitch) development board. USB-C full-speed pair through
# an ESD array and 27 ohm resistors, 12 MHz crystal, QSPI flash, 3.3 V LDO from VBUS, two header rows, SWD, Qwiic,
# SHT40, two buttons, two LEDs, ten test pads. 67 parts, 67 x 20.4 mm (header rows 17.78 mm apart), 4 layers (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane, In2.Cu
# power + signal, B.Cu 1 oz; 1.6 mm). Test-set board (2026-12-16): the hard part is digital, not power.
# Clean start: the template holds only the connectors, the two buttons and the four holes; the other 60 parts are
# parked east of the outline at 0 degrees. There is no worked example.
#   NO HOT LOOPS: the board has no switching converter. HOT_LOOPS is empty on purpose.
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro
#     (net classes Power, GND and USB: 0.25 mm tracks with a 0.15 mm gap for the 90 ohm pair), .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   the design's budgets and layout rules (USB pair, crystal, QSPI, decoupling, loss): designs/usbdev/budgets.json
#   part limits: designs/usbdev/limits (found beside designs/usbdev/out/constraints.json)
: "${BOARD_NAME=usbdev}"
: "${BOARD_CONSTRAINTS=$REPO/designs/usbdev/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/usbdev/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/usbdev/budgets.json}"
: "${HOT_LOOPS=}"
: "${SOFTNETS=GND}"
# the nets with fast edges and the nets to keep away from them (route quiet step; the coupling grade's groups and
# victims). The only net declared kind "switching" in the circuit code is the flash clock.
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(QSPI_SCLK)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(XIN|XOUT|XOUT_X|ADC_AVDD|GP26|GP27|GP28|GP29|SDA|SCL|ILIM)$'
export BOARD_BUDGETS
