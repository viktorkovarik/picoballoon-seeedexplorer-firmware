"""Connect GND pads to the pour solidly (no thermal relief) - fixes DRC 'starved_thermal', which after every
Freerouting run shows up on random pads.

    <kicad-python> solid_gnd_pads.py <board.kicad_pcb> [net=/GND] [REF ...]

Default: every SMD pad on the net (reflow-soldered by the assembler, so solid is fine) plus the pads of the
footprints named on the command line (e.g. hand-soldered connectors). THT pads of other parts keep thermals.
Run before routing (or refill afterwards: kicad-cli pcb drc --refill-zones --save-board).
"""
import sys

import pcbnew

path = sys.argv[1]
net = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2].startswith('/') else '/GND'
refs = set(a for a in sys.argv[2:] if not a.startswith('/'))
board = pcbnew.LoadBoard(path)
n = 0
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetname() == net and (pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD or fp.GetReference() in refs):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            n += 1
board.Save(path)
print('solid zone connection on', n, 'pads of', net)
