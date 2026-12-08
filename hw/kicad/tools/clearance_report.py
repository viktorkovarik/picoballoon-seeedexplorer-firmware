"""Courtyard-to-courtyard gaps on the placed board (KiCad Python).

    <kicad-python> clearance_report.py <board.kicad_pcb> [min_mm=1.0]

Lists every footprint pair closer than min_mm, and every hand-soldered part (no LCSC number) closer than
2 mm to anything (soldering-iron access), smallest first.
"""
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
lim = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
fps = [f for f in b.GetFootprints() if not f.GetReference().startswith('H')]
shapes = {f.GetReference(): f.GetCourtyard(pcbnew.F_CrtYd) for f in fps}
hand = {f.GetReference() for f in fps if not f.GetFieldText('LCSC') and not f.GetReference().startswith(('TP', 'JP'))}
rows = []
for i, a in enumerate(fps):
    for c in fps[i + 1:]:
        ra, rc = a.GetReference(), c.GetReference()
        sa, sc = shapes[ra], shapes[rc]
        if sa.OutlineCount() == 0 or sc.OutlineCount() == 0:
            continue
        best = 1e9
        for p in range(sa.Outline(0).PointCount()):
            best = min(best, sc.Outline(0).SquaredDistance(sa.Outline(0).CPoint(p)) ** 0.5)
        for p in range(sc.Outline(0).PointCount()):
            best = min(best, sa.Outline(0).SquaredDistance(sc.Outline(0).CPoint(p)) ** 0.5)
        best = pcbnew.ToMM(best)
        if best < lim or ((ra in hand or rc in hand) and best < 2.0):
            rows.append((best, ra, rc, 'ruční pájení' if (ra in hand or rc in hand) else ''))
for d, a, c, note in sorted(rows):
    print(f'{d:5.2f} mm  {a:5s} - {c:5s} {note}')
print('hand-soldered:', ' '.join(sorted(hand)))
