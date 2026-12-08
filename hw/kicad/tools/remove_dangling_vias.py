"""Remove vias that only connect on one copper layer (Freerouting leftovers), refill zones, save.

    <kicad-python> remove_dangling_vias.py <board.kicad_pcb>

A via whose tracks all sit on one layer adds nothing: the tracks still meet at the via point.
Vias on the GND net are kept (they stitch the two pours).
"""
import sys

import pcbnew

path = sys.argv[1]
b = pcbnew.LoadBoard(path)
tracks = [t for t in b.GetTracks() if t.GetClass() != 'PCB_VIA']
removed = 0
for v in [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']:
    if v.GetNetname() == '/GND':
        continue
    p = v.GetPosition()
    layers = {t.GetLayer() for t in tracks
              if t.GetNetCode() == v.GetNetCode() and (t.GetStart() == p or t.GetEnd() == p)}
    if len(layers) < 2:
        b.Remove(v)
        removed += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(path)
print('removed', removed, 'dangling vias')
