"""cover.py <same folder as closed_tile.py>: heat with the printed cover underneath (3D Print Slop, 2026-12-31): every side closed but two small contact windows, 0.4 mm between parks, open middle 62 x 62 mm underneath.
No air is counted through the sides or the bottom. Hollow PLA park (5 mm shell, 20 mm air) resting on a PETG collar 34.6 mm above the table, and for comparison solid rock 5 mm above the board.
'collar': PLA where it carries the park. 'rim': PLA skirt beside the band, carries nothing. Both from the 2-D section in rim.py. Hand model with guessed plastics: a third of the rise either way."""
import closed_tile as c, rim as r
def row(ma, ta, free, solid):
    a = (.15 + .7 * ma / 240) if free < 4 else (.03 + .09 * ma / 240)
    v = c.case("", ma=ma, amps=a, ta=ta, joined=free < 4, free=free, show=False, **({} if solid else dict(rock=5, gap=.020, kr=.17)))
    lid = max(v["rock"], v["ice"]); tin = (v["board"] + lid) / 2
    return v, [r.section(v["board"], tin, ta, closed) for closed in ((False,) if free == 4 else (True,))][0]
if __name__ == "__main__":
    print(f"{'park':7}{'sides open':>11}{'room':>6}{'LED mA':>8}{'board':>7}{'U6':>6}{'hottest':>9}{'PLA above':>11}{'collar':>8}{'rim':>6}")
    for solid in (0, 1):
        for free in (4, 1, 0):
            for ta in (25, 30):
                for ma in (80, 100, 120):
                    v, (col, rm) = row(ma, ta, free, solid)
                    print(f"{'solid' if solid else 'hollow':7}{free:>11}{ta:>6}{ma:>8}{v['board']:7.1f}{v['U6']:6.1f}{v['hot']:9.1f}{v['rock']:11.1f}" + (f"{'':>14}" if solid else f"{col:8.1f}{rm:6.1f}"), flush=True)
