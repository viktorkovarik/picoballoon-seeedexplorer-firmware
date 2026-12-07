"""Freerouting round-trip for a KiCad board (run with KiCad's bundled Python, KiCad GUI closed).

    <kicad-python> route_board.py export <board.kicad_pcb> <out.dsn>
    <kicad-python> route_board.py import <board.kicad_pcb> <in.ses>

Net classes must already be defined in the .kicad_pro (see set_netclasses.py); the DSN carries their
track widths and clearances to Freerouting.
"""
import sys

import pcbnew

mode, board_path, other = sys.argv[1:4]
board = pcbnew.LoadBoard(board_path)
if mode == 'export':
    ok = pcbnew.ExportSpecctraDSN(board, other)
    print('export', ok, other)
elif mode == 'import':
    ok = pcbnew.ImportSpecctraSES(board, other)
    print('import', ok)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(board_path)
    print('saved', board_path, 'tracks', len(board.GetTracks()))
else:
    sys.exit('mode must be export or import')
