"""Four equal switches with their spring pins and gold card, one per side of the tile, two rows of two."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import cell
TITLE_TEXT = "Four sides"
def draw(s):
    s.head(purpose="Each side touches the next park with three spring pins and a gold card with three pads. A side puts out 20 V only while the neighbor's HERE pin rests on its DETECT pad, so an open side is always dead. The same two contacts tell the parks who sits next to whom.")
    for k in range(1, 5): cell(s, 5 + 77.5 * ((k - 1) % 2), 20 + 42 * ((k - 1) // 2), k, f"Side {k}")
    s.para("On: the neighbor's 27k resistor pulls DETECT down, and C4x1 makes the big transistor Qx open slowly. Off: when that pin leaves, Q4x shuts Qx within milliseconds. Locked: if a ground pin slips onto DETECT, the pull is too strong and Q5x keeps the side off. (x is the side's number.)", 6, 102, 100)
    s.para("Map: PING dips all four DETECT lines for some 20 µs, in a rhythm that spells this park's number. On each side Q6x listens to the neighbor the same way: HEARDx is low while a live neighbor is there, and jumps up at each of its dips.", 6, 108, 100)
