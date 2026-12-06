"""Test geometries for the coupling solver (groundup/compare/coup.py), written as tiny KiCad boards so the solver
reads them exactly as it reads a real board.  A conductor is a net made of rectangles (zones), tracks and vias.
  rect  = ('R', layer, x0, y0, x1, y1)
  track = ('T', layer, x1, y1, x2, y2, width)
  via   = ('V', x, y, size, drill)               (through via, all copper layers)"""
LAYERS = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']


def pcb(conds):
    """conds: {net: [items]} -> kicad_pcb text"""
    o = ['(kicad_pcb (version 20240108) (generator "coupling_calibration")']
    for net, items in conds.items():
        for i, it in enumerate(items):
            if it[0] == 'R':
                _, L, x0, y0, x1, y1 = it
                pts = " ".join(f"(xy {x} {y})" for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
                o.append(f'(zone (net "{net}") (layer "{L}") (name "{net}{i}") (polygon (pts {pts})) '
                         f'(filled_polygon (layer "{L}") (pts {pts})))')
            elif it[0] == 'T':
                _, L, x1, y1, x2, y2, w = it
                o.append(f'(segment (start {x1} {y1}) (end {x2} {y2}) (width {w}) (layer "{L}") (net "{net}"))')
            elif it[0] == 'V':
                _, x, y, s, d = it
                o.append(f'(via (at {x} {y}) (size {s}) (drill {d}) (layers "F.Cu" "B.Cu") (net "{net}"))')
    return "\n".join(o) + "\n)\n"
