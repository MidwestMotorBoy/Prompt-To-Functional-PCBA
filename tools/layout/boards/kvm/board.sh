# Board pack: KVM (designs/kvm): two computers share an HDMI 2.0 monitor and a four-port USB 3.0 hub. TS3DV642 HDMI
# switch, HD3SS6126 USB switch, TUSB8041 hub, TPS56637 5 V 4 A buck, TPS562201 1.1 V buck, STM32G030, six USB-C ports (HD3SS3220 at each), 253 parts,
# 116 x 74 mm, 6 layers (JLC06161H-3313: F.Cu 1 oz, In1.Cu GND, In2.Cu 5V + port supplies + signal, In3.Cu 3V3 + 1V1 + port supplies + signal,
# In4.Cu GND, B.Cu 1 oz; 1.6 mm). The hard part (2026-12-27): 69 stretches of USB and HDMI pairs.
# Clean start: the template holds the connectors, the button and the holes; the rest is parked east of the outline.
#   stack, plane layers, rules: template/board.kicad_pcb (In1 and In4 "power" = the planes), .kicad_pro (net classes USB
#     0.15 mm tracks, 0.16 mm gap = 90 ohm; HDMI 0.13 / 0.22 = 100 ohm; from tools/layout/si/zcalc.py), .kicad_dru
#   budgets and layout rules: designs/kvm/budgets.json; placement rules: place_rules.json
#   pairs are drawn by the agent (L pair); the router leaves them alone and takes the slow nets on F, In2, In3, B
: "${BOARD_NAME=kvm}"
: "${BOARD_CONSTRAINTS=$REPO/designs/kvm/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/kvm/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/kvm/budgets.json}"
: "${HOT_LOOPS=HL_5V;HL_1V1}"
: "${SOFTNETS=GND}"
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(SW5|BOOT5|SW1V1|BOOT1V1)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FB5|FB1V1|XI|XO|USB_R1)$'
export BOARD_BUDGETS
: "${IC_PASS_TERMINALS=1}"; export IC_PASS_TERMINALS   # the port switches, the reverse FET and the LDO carry current between power nets
