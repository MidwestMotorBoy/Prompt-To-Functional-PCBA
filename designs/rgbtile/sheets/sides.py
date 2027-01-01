"""Four equal sides with their spring pins and metal blocks, one per side of the tile."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import live
TITLE_TEXT = "Four sides"
def draw(s):
    s.paper = (297, 210, "A4")
    s.head(purpose="Each side touches the next park with two spring pins and two metal blocks. All four sides sit straight on the shared 20 V, so they are live whenever any part of the set has power.")
    for k in range(1, 5): live(s, 18 + 58 * ((k - 1) % 2), 20 + 27 * ((k - 1) // 2), k, f"Side {k}")
    s.para("Seen from outside the tile, a pin is always 6 or 16 mm right of the middle and a block 6 or 16 mm left of it, so every pin lands on a block of its own kind. Each circuit crosses a joint twice, side by side.", 6, 71, 56)
