"""render_board.py <board> <out board>: copy of the main board with a 3D model on every part, for pictures only."""
import re, sys
s = open(sys.argv[1]).read(); L = "${KICAD10_3DMODEL_DIR}/"
for old, new in {"Converter_ACDC_MeanWell-IRM-10-xx_THT": "irm10", "Relay_SPST_Omron_G2RL-1A-E": "g2rl", "Fuse_Littelfuse_395Series": "fuse_395", "L_CommonMode_PulseElectronics_PH9455x405NL_1": "cm_choke",
                 "Fuseholder_Clip-6.3x32mm_Littelfuse_122_Inline_P34.21x7.62mm_D2.54mm_Horizontal": "fuse_6x32", "Transformer_CurrentSense_8.4x7.2mm": "ct_8x7", "USB_C_Receptacle_HRO_TYPE-C-31-M-12": "usb_c"}.items():
    s, n = re.subn(r'\(model "[^"]*/' + re.escape(old) + r'\.step"', f'(model "{L}own/{new}.step"', s); assert n, old
model = lambda name, z=0: f'(model "{L}own/{name}.step" (offset (xyz 0 0 {z})) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n'
def end(i):
    d, q = 0, False
    while True:
        c = s[i]
        if c == '"' and s[i - 1] != "\\": q = not q
        elif not q: d += (c == "(") - (c == ")")
        if d == 0 and not q: return i
        i += 1
for fp, add in {"acdc1k:L_Wuerth_WE-TORPFC_T37": model("choke_t37"), "acdc1k:MagneticsBoard_ELP64": "".join(model(m, 11 + 2.04 * i) for i in range(3) for m in ("xfmr_board", "xfmr_copper")) + model("transformer_parts")}.items():
    for m in reversed(list(re.finditer(re.escape(f'(footprint "{fp}"'), s))): e = end(m.start()); s = s[:e] + add + s[e:]
s = s[:s.rindex(")")] + '(footprint "heatsinks" (layer "F.Cu") (uuid "00000000-0000-4000-8000-00000000abcd") (at 100 100)\n' + "".join(model(n) for n in ("hs_live", "hs_bridge", "hs_rect")) + ")\n)\n"
open(sys.argv[2], "w").write(s)
