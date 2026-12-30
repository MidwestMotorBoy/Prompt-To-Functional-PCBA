"""label.py <exploded.png> <out.png>: names on the pulled-apart picture."""
import sys; from PIL import Image, ImageDraw, ImageFont
im = Image.open(sys.argv[1]).convert("RGB"); w, h = im.size; k = w / 900; im = im.crop((int(140 * k), int(250 * k), int(900 * k), int(790 * k)))
c = Image.new("RGB", (im.width + int(150 * k), im.height), "white"); c.paste(im, (0, 0)); d = ImageDraw.Draw(c); f = ImageFont.truetype(sys.argv[3] if len(sys.argv) > 3 else "DejaVuSans.ttf", int(12.5 * k))
for (x, y), ty, s in [((655, 355), 290, "upper core halves\n(big: transformer,\nsmall: inductor)"), ((730, 436), 400, "board 1"), ((655, 490), 470, "0.2 mm polyimide film"), ((719, 546), 545, "board 2, same design"), ((650, 597), 600, "0.2 mm polyimide film"), ((711, 648), 655, "board 3, same design"), ((632, 735), 725, "lower core halves")]:
    p, q = ((x - 140) * k, (y - 250) * k), (755 * k - 60, (ty - 250) * k); d.line([p, q], fill="black", width=int(1.2 * k)); d.ellipse([p[0] - 3 * k, p[1] - 3 * k, p[0] + 3 * k, p[1] + 3 * k], fill="black"); n = s.count("\n") + 1
    b = d.multiline_textbbox((q[0] + 6 * k, q[1]), s, font=f, anchor="lm"); d.rectangle([b[0] - 4 * k, b[1] - 3 * k, b[2] + 4 * k, b[3] + 3 * k], fill="white"); d.multiline_text((q[0] + 6 * k, q[1]), s, font=f, fill="black", anchor="lm")
c.resize((c.width * 2 // 3, c.height * 2 // 3), Image.LANCZOS).save(sys.argv[2])
