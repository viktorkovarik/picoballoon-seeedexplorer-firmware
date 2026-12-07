"""Widen every track narrower than a minimum (Freerouting necks down next to fine-pitch pads).

    <kicad-python> min_track_width.py <board.kicad_pcb> [min_mm=0.15]
"""
import sys

import pcbnew

path = sys.argv[1]
mn = pcbnew.FromMM(float(sys.argv[2]) if len(sys.argv) > 2 else 0.15)
board = pcbnew.LoadBoard(path)
n = 0
for t in board.GetTracks():
    if t.GetClass() == 'PCB_TRACK' and t.GetWidth() < mn:
        t.SetWidth(mn)
        n += 1
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(path)
print('widened', n, 'track segments to', pcbnew.ToMM(mn), 'mm')
