"""label.py <exploded.png> <copper.png> <out folder>: names on the two pulled-apart pictures. Points are in units of a 1000 wide picture made with the default view and PX=2400 PY=3000 (zoom .5 and .55)."""
import sys, os, matplotlib; from PIL import Image, ImageDraw, ImageFont
F = os.path.join(matplotlib.get_data_path(), "fonts/ttf/DejaVuSans%s.ttf")
def label(src, out, crop, left, right, names, dots=(), key=""):
    im = Image.open(src).convert("RGB"); k = im.width / 1000; x0, y0, x1, y1 = crop; im = im.crop([int(v * k) for v in crop])
    c = Image.new("RGB", (int((x1 - x0 + left + right) * k), im.height), "white"); c.paste(im, (int(left * k), 0)); d = ImageDraw.Draw(c); f = ImageFont.truetype(F % "", int(13 * k)); fb = ImageFont.truetype(F % "-Bold", int(12 * k))
    X = lambda x: (x - x0 + left) * k; Y = lambda y: (y - y0) * k
    for (x, y), side, ty, s in names:
        r = side == "r"; tx = X(x1) + 8 * k if r else X(x0) - 8 * k; q = (tx, Y(ty)); d.line([(X(x), Y(y)), q], fill="black", width=int(1.1 * k)); d.ellipse([X(x) - 3 * k, Y(y) - 3 * k, X(x) + 3 * k, Y(y) + 3 * k], fill="black")
        w = max(d.textlength(t, font=f) for t in s.split("\n")); d.multiline_text((tx + 4 * k if r else tx - 4 * k - w, Y(ty)), s, font=f, fill="black", anchor="lm", align="left" if r else "right")
    for (x, y), n, col in dots: d.ellipse([X(x) - 10 * k, Y(y) - 10 * k, X(x) + 10 * k, Y(y) + 10 * k], fill="white", outline=col, width=int(2 * k)); d.text((X(x), Y(y)), n, font=fb, fill=col, anchor="mm")
    if key: e = Image.new("RGB", (c.width, c.height + int((16 * (key.count("\n") + 1) + 14) * k)), "white"); e.paste(c, (0, 0)); ImageDraw.Draw(e).multiline_text((12 * k, c.height + 8 * k), key, font=f, fill="black"); c = e
    c.thumbnail((2000, 2000), Image.LANCZOS); c.save(out)
label(sys.argv[1], sys.argv[3] + "/stack-exploded.png", (215, 470, 850, 1240), 150, 200, [((725, 590), "r", 545, "upper core halves\n(big: transformer,\nsmall: inductor)"), ((810, 675), "r", 640, "board 1"), ((765, 712), "r", 700, "0.2 mm polyimide film"), ((803, 795), "r", 760, "board 2, same design"), ((765, 838), "r", 820, "0.2 mm polyimide film"), ((797, 910), "r", 880, "board 3, same design"),
    ((712, 1000), "r", 945, "lower core halves"), ((780, 1045), "r", 1010, "pin headers\n(pins drawn stretched)"), ((776, 1112), "r", 1085, "sockets on the\nmain board"), ((790, 1135), "r", 1160, "main board (part)"), ((637, 1090), "l", 1130, "P2, mains\n(P1 behind it)"), ((272, 860), "l", 830, "S2, S4, S3, S1\noutput")])
RED, BLU = "#b01810", "#0a48b0"
label(sys.argv[2], sys.argv[3] + "/current-path.png", (185, 55, 910, 815), 120, 215, [((895, 188), "r", 150, "L1: mains, 4 turns,\nand 1 inductor turn"), ((879, 348), "r", 320, "L2: output, 5 turns,\nand 1 inductor turn"), ((863, 496), "r", 480, "L3: output, 5 turns,\nand 1 inductor turn"), ((848, 634), "r", 620, "L4: mains, 4 turns,\nand 1 inductor turn"), ((840, 700), "r", 740, "board outline"),
    ((197, 140), "l", 140, "S2 pins, middle"), ((272, 200), "l", 200, "S4 pins, end"), ((322, 98), "l", 104, "S3 pins, middle"), ((398, 92), "l", 72, "S1 pins, start")],
    [((837, 665), "1", RED), ((620, 655), "2", RED), ((520, 147), "3", RED), ((547, 420), "4", RED), ((400, 530), "5", RED), ((655, 755), "6", RED), ((385, 215), "A", BLU), ((610, 325), "B", BLU), ((350, 330), "C", BLU), ((600, 465), "D", BLU), ((287, 440), "E", BLU)],
    "Mains (red, inductor orange): 1 P1 pins, 2 inductor, one turn on each layer going up, 3 four turns on L1, 4 vias down, 5 four turns on L4, 6 P2 pins.\nOutput (blue): A S1 pins, B five turns on L2, C vias down, also brought out to S2 and S3, D five turns on L3, E S4 pins.\nOne board, layers pulled apart. The pins carry on through the other two boards.")
