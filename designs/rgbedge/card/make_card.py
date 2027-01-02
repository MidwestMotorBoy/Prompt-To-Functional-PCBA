"""make_card.py <out.kicad_pcb>   (KiCad's python). The gold contact card of the light tiles: 15 x 6.4 x 1.6 mm, both faces equal and equal end for end, so there is no wrong way to solder it.
Three pads 5 mm apart, 3.2 mm wide, bare for 2.2 mm each way from the middle line; above and below that three vias a pad join front and back under solder mask, out of the spring pin's reach.
It stands on the board's edge with its middle line level with the board's top face. A pin meets it 0.8 mm above that line, and with 0.95 mm of height error and its 0.45 mm radius stays on bare gold.
Gold (ENIG) is needed: the pins are gold plated, and gold on tin is not recommended. Sized for OSH Park's two-layer service: at least 6.35 mm a side, copper 0.38 mm from the edge, drill 0.254 mm or more."""
import sys, pcbnew
mm = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(mm(100 + x), mm(100 + y)); W, H, P, PW, BARE, VY = 15.0, 6.4, 5.0, 3.2, 2.2, 2.45
b = pcbnew.BOARD(); b.SetCopperLayerCount(2); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(1.6)); ds.m_CopperEdgeClearance = mm(.38); ds.m_MinThroughDrill = mm(.25)
q = [(-W/2, -H/2), (W/2, -H/2), (W/2, H/2), (-W/2, H/2)]
for a, c in zip(q, q[1:] + q[:1]):
    s = pcbnew.PCB_SHAPE(b); s.SetLayer(pcbnew.Edge_Cuts); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c)); s.SetWidth(mm(.1)); b.Add(s)
f = pcbnew.FOOTPRINT(b); f.SetReference("CARD"); f.SetValue("gold card"); f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetPosition(V(0, 0)); f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES); b.Add(f)
def pad(num, x, y, w, h, layers, drill=0):
    p = pcbnew.PAD(f); p.SetNumber(str(num)); p.SetNet(nets[num]); p.SetSize(pcbnew.VECTOR2I(mm(w), mm(h))); ls = pcbnew.LSET(); [ls.AddLayer(l) for l in layers]
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if drill else pcbnew.PAD_SHAPE_RECTANGLE); p.SetAttribute(pcbnew.PAD_ATTRIB_PTH if drill else pcbnew.PAD_ATTRIB_SMD)
    if drill: p.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
    p.SetLayerSet(ls); f.Add(p); p.SetPosition(V(x, y))
F, B = pcbnew.F_Cu, pcbnew.B_Cu; nets = {}
for i in (1, 2, 3):
    nets[i] = pcbnew.NETINFO_ITEM(b, f"PAD{i}"); b.Add(nets[i]); x = (i - 2) * P
    for c, m in ((F, pcbnew.F_Mask), (B, pcbnew.B_Mask)):
        pad(i, x, 0, PW, 2 * BARE, [c, m])                                      # bare gold
        pad(i, x, 0, PW, 2 * (H / 2 - .4), [c])                                  # the copper goes on under the mask to the vias
    for y in (-VY, VY):
        for d in (-1.1, 0, 1.1): pad(i, x + d, y, .55, .55, [F, B], .254)
for z in f.Pads(): z.SetLocalSolderMaskMargin(0)
pcbnew.SaveBoard(sys.argv[1], b)
