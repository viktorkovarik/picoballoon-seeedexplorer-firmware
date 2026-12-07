"""Add a GND copper pour on B.Cu (and F.Cu) over the whole board outline, fill and save.

    <kicad-python> add_gnd_pour.py <board.kicad_pcb>
"""
import sys

import pcbnew

path = sys.argv[1]
board = pcbnew.LoadBoard(path)
gnd = board.FindNet('/GND')
bbox = board.GetBoardEdgesBoundingBox()
for z in list(board.Zones()):
    if z.GetNetname() == '/GND':
        board.Remove(z)
for layer in (pcbnew.B_Cu, pcbnew.F_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetLocalClearance(pcbnew.FromMM(0.4))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIsFilled(False)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(bbox.GetLeft(), bbox.GetTop()), (bbox.GetRight(), bbox.GetTop()),
                 (bbox.GetRight(), bbox.GetBottom()), (bbox.GetLeft(), bbox.GetBottom())]:
        ol.Append(x, y)
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(path)
print('GND pours added on F.Cu and B.Cu')
