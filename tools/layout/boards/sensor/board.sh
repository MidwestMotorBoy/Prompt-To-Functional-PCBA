# Board pack: Sensor (designs/sensor): mixed-signal load-cell board. 12-24 V in, LMR16006X buck to 5 V (one hot loop),
# LP5907 analog 3.3 V and AP2112K digital 3.3 V, ADS1220 24-bit ADC on a 4-wire bridge (ratiometric, reference sensed
# at the connector), STM32G030, RS-485. 85 parts (13 of them test pads), 54 x 36 mm, 4 layers (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane,
# In2.Cu power + signal, B.Cu 1 oz; 1.6 mm). Test-set board (2026-12-16): the hard part is quiet analog beside a
# switcher and digital, not power.
# Clean start: the template holds only the four connectors and the four holes; the other 81 parts are parked east of
# the outline at 0 degrees (place/park.py). There is no worked example: a placement names every movable part.
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro, .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   coupling groups: coup_groups.json (the buck's switch node; the six SPI nets as ONE group, so the grade solves two
#   fields and not seven: derived groups are one per switching net). Victims, rubric scales: derived from the constraints
#   what the layout must reach (loss, rise, pickup per sensitive net, analog rules): designs/sensor/budgets.json
: "${BOARD_NAME=sensor}"
: "${BOARD_CONSTRAINTS=$REPO/designs/sensor/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/sensor/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/sensor/budgets.json}"
export BOARD_BUDGETS
: "${HOT_LOOPS=HL_BUCK}"
: "${SOFTNETS=GND}"
# the switching nets and the nets to keep away from them (route quiet step; the coupling grade's groups and victims)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(SW|BOOT|SPI_SCLK|SPI_MOSI|SPI_MISO|ADC_SCLK|ADC_DIN|ADC_DOUT)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FB|EXC_P|EXC_N|SIG_P|SIG_N|REFP|REFN|AIN_P|AIN_N)$'
export QUIET_AGG QUIET_NETS
# coupling solve: the box round each aggressor group reaches 4 mm out (kit default 1.5). The analog inputs sit 3 mm
# from the SPI pins across the ADC package; with 1.5 mm they fall outside the box and read as no coupling at all.
# Costs time: a grade with coupling takes about 3 min on this board instead of 1.
: "${MARGIN=4}"
export MARGIN
: "${BOARD_EXAMPLE=$BOARD/examples/none}"   # clean start: no worked example exists for this board
