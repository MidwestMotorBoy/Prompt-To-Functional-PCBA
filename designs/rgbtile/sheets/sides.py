"""Four equal switches with their spring pins and metal blocks, one per side of the tile, two rows of two."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import cell
TITLE_TEXT = "Four sides"
def draw(s):
    s.head(purpose="Each side touches the next park with three spring pins and three metal blocks. A side puts out 15 V only while the neighbor's HERE pin rests on its DETECT block, so an open side is always dead.")
    for k in range(1, 5): cell(s, 5 + 77.5 * ((k - 1) % 2), 21 + 41 * ((k - 1) // 2), k, f"Side {k}")
    s.para("On: the neighbor's 27k resistor pulls DETECT down, and C4x1 makes the big transistor Qx open slowly. Off: when that pin leaves, Q4x shuts Qx within milliseconds. Locked: if a ground pin slips onto DETECT, the pull is too strong and Q5x keeps the side off. (x is the side's number.)", 6, 107, 100)
