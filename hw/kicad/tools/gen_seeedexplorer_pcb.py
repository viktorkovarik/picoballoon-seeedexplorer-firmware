"""Create seeedexplorer.kicad_pcb from the KiCad netlist (run with KiCad's bundled Python).

    <kicad-python> gen_seeedexplorer_pcb.py <project-dir> <kicad-netlist>

Mechanics from PiVoyager (docs/HW_PLAN.md section 6): Ø60 mm circle, 3x 2.0 mm NPTH on R = 28 mm, solar pads at
x = +-26 mm, supercaps in the lower half. Coordinates below are mm relative to the board centre (+x right, +y down).
Adds a 0.6 mm no-track/no-via ring along the edge (Freerouting ignores edge clearance). No routing here.
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import find, first, parse  # noqa: E402

proj, netfile = sys.argv[1:3]
LIB = 'seeedexplorer'
C0 = 100.0
R_BOARD = 30.0

# ref: (x, y, rotation deg)
PLACE = {
    # top half: MCU left (USB-C to the top edge), radio right. Hand-soldered parts (XIAO, supercaps, solar pads)
    # keep >= 2 mm to their neighbours for the soldering iron; SMD parts >= ~0.5 mm courtyard gap.
    'U1': (-9.0, -12.0, 0), 'U4': (11.5, -11.0, 0),
    'C8': (23.0, -11.6, 0), 'C9': (23.0, -9.6, 0), 'JP3': (23.3, -15.4, 90),
    'R6': (5.4, -0.6, 0), 'R5': (9.2, -0.6, 0), 'JP2': (4.0, -23.4, 0),
    # solar input + VCAP divider (row under the XIAO, away from its castellated pads)
    'J1': (-26.0, 0.0, 0), 'J2': (26.0, 0.0, 0), 'D1': (-22.0, -7.2, 90),
    'R3': (-19.6, 1.2, 0), 'R4': (-16.0, 1.2, 0), 'C7': (-12.4, 1.2, 0),
    # supercaps side by side at the bottom: centres 11 mm apart -> holes at x = -8 (VCAP), -3, +3 (VMID), +8 (GND).
    # Two radial caps in series use all four holes; a 2-cell module (AVX 5.5 V 2.5 F, 16 mm lead pitch) goes into
    # the two outer holes only (VCAP / GND), the inner VMID holes stay empty.
    'C1': (-5.5, 21.5, 0), 'C2': (5.5, 21.5, 0),
    # buck-boost block between the caps
    'U2': (-4.5, 6.0, 0), 'L1': (-0.7, 6.0, 270), 'C3': (-3.4, 2.6, 180), 'C4': (-7.0, 2.6, 180),
    'C5': (-4.6, 9.8, 180), 'C6': (-0.6, 10.2, 0), 'R1': (-8.3, 6.2, 90), 'JP1': (2.6, 2.4, 0),
    # start-up logic (supervisor + OR diode) on the right, well away from C1
    'U3': (3.6, 8.4, 0), 'D2': (8.2, 8.4, 0), 'R2': (8.2, 11.8, 0),
    # test points
    'TP1': (-8.5, 13.8, 0), 'TP2': (-5.5, 13.8, 0), 'TP3': (-2.5, 13.8, 0), 'TP4': (0.5, 13.8, 0), 'TP5': (3.5, 13.8, 0),
    # sensors on the right (former C2 spot), away from the regulator
    'U5': (15.6, 8.4, 0), 'C10': (12.6, 9.4, 90), 'U6': (-16.0, 5.6, 0), 'C11': (-13.4, 5.6, 90),
    'R7': (12.4, 12.8, 90), 'R8': (15.2, 12.8, 90),
}
HOLES = [(0.0, -28.0), (-24.25, 14.0), (24.25, 14.0)]


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x + C0), mm(y + C0))


root = parse(open(netfile).read())
comps = {}
for c in find(first(root, 'components'), 'comp'):
    ref = str(first(c, 'ref')[1])
    props = {str(p[1][1]): str(p[2][1]) for p in find(c, 'property') if len(p) > 2}
    comps[ref] = {'fp': str(first(c, 'footprint')[1]), 'value': str(first(c, 'value')[1]),
                  'uuid': str(first(c, 'tstamps')[1]), 'sheet': str(first(first(c, 'sheetpath'), 'tstamps')[1]),
                  'props': props, 'descr': str((first(c, 'description') or [None, ''])[1])}
pin_net = {}
for n in find(first(root, 'nets'), 'net'):
    name = str(first(n, 'name')[1])
    for node in find(n, 'node'):
        pin_net[(str(first(node, 'ref')[1]), str(first(node, 'pin')[1]))] = name

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
nets = {}
for name in sorted(set(pin_net.values())):
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    nets[name] = ni

circ = pcbnew.PCB_SHAPE(board)
circ.SetShape(pcbnew.SHAPE_T_CIRCLE)
circ.SetCenter(pt(0, 0))
circ.SetEnd(pt(R_BOARD, 0))
circ.SetLayer(pcbnew.Edge_Cuts)
circ.SetWidth(mm(0.1))
board.Add(circ)

libpath = os.path.join(proj, LIB + '.pretty')
missing = sorted(set(comps) - set(PLACE))
assert not missing, missing
for ref, c in sorted(comps.items()):
    lib, name = c['fp'].split(':', 1)
    fp = pcbnew.FootprintLoad(libpath, name)
    assert fp is not None, name
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref)
    fp.SetValue(c['value'])
    fp.SetPath(pcbnew.KIID_PATH('/%s/%s' % (c['sheet'].strip('/'), c['uuid'])))
    fp.SetField('LCSC', c['props'].get('LCSC', ''))
    fp.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(c['descr'])
    for f in fp.GetFields():
        if f.GetName() == 'LCSC':
            f.SetVisible(False)
            f.SetLayer(pcbnew.F_Fab)
    if ref in ('JP2', 'R5'):  # DNP in the schematic
        fp.SetDNP(True)
    fp.SetExcludedFromBOM(ref.startswith(('TP', 'JP')))
    x, y, rot = PLACE[ref]
    fp.SetPosition(pt(x, y))
    fp.SetOrientationDegrees(rot)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
    fp.Reference().SetTextThickness(mm(0.12))
    for pad in fp.Pads():
        net = pin_net.get((ref, pad.GetNumber()))
        if net:
            pad.SetNet(nets[net])
    board.Add(fp)

# ---- hand pre-routes around the TPS63900 (locked, Freerouting keeps them): short LX loop, input/output cap loops,
# GND vias in the exposed pad (TI land pattern DSK0010A shows vias there)
def pad(ref, num):
    for p in board.FindFootprintByReference(ref).Pads():
        if p.GetNumber() == num:
            return p
    raise KeyError((ref, num))


def track(points, width, net, layer=pcbnew.F_Cu):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pt(x1, y1))
        t.SetEnd(pt(x2, y2))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(nets[net])
        t.SetLocked(True)
        board.Add(t)


def xy(ref, num):
    p = pad(ref, num).GetPosition()
    return pcbnew.ToMM(p.x) - C0, pcbnew.ToMM(p.y) - C0


u9, u7, u10, u6 = xy('U2', '9'), xy('U2', '7'), xy('U2', '10'), xy('U2', '6')
l1, l2 = xy('L1', '1'), xy('L1', '2')
track([u9, (u9[0] + 0.55, u9[1])], 0.25, '/LX1')
track([(u9[0] + 0.55, u9[1]), l1], 0.4, '/LX1')
track([u7, (u7[0] + 0.55, u7[1])], 0.25, '/LX2')
track([(u7[0] + 0.55, u7[1]), l2], 0.4, '/LX2')
c3v, c3g = xy('C3', '1'), xy('C3', '2')          # C3 rotated 180: VCAP pad right (next to VIN), GND pad left
track([c3v, (u10[0], c3v[1] + 0.9), u10], 0.4, '/VCAP')
c5v, c5g = xy('C5', '1'), xy('C5', '2')          # C5 rotated 180: 3V3 pad right (under VOUT), GND pad left
track([u6, (u6[0], c5v[1] - 0.5), c5v], 0.4, '/3V3')
track([xy('U2', '1'), xy('U2', '2')], 0.25, '/EN')    # SEL = EN
c4v = xy('C4', '1')                               # C4 (100n) VCAP pad -> C3 VCAP pad around the C3 GND pad
track([c4v, (c4v[0], c4v[1] - 1.1), (c3v[0], c3v[1] - 1.1), c3v], 0.4, '/VCAP')
ep = xy('U2', '11')
track([c3g, (c3g[0], ep[1] - 0.7)], 0.4, '/GND')
track([c5g, (c5g[0], ep[1] + 1.4), (ep[0], ep[1] + 0.7)], 0.4, '/GND')
for dy in (-0.45, 0.45):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(ep[0], ep[1] + dy))
    v.SetWidth(mm(0.6))
    v.SetDrill(mm(0.3))
    v.SetNet(nets['/GND'])
    v.SetLocked(True)
    board.Add(v)

# ---- hand pre-routes around the sensors (Freerouting alone fails on the small pads of MS5611 / SHT40)
def via(x, y, net):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pt(x, y))
    v.SetWidth(mm(0.6))
    v.SetDrill(mm(0.3))
    v.SetNet(nets[net])
    v.SetLocked(True)
    board.Add(v)


# BMP388 (LGA-10, 0.5 mm pitch): fan every used pad out with short 0.2 mm stubs so Freerouting (0.4 mm 3V3) only
# connects to open stub ends. Pads (top view): 1 VDDIO, 2 SCL bottom; 3 GND, 4 SDA, 5 SDO right; 6 CSB, 7 NC top;
# 8, 9 GND, 10 VDD left.
b = {n: xy('U5', str(n)) for n in range(1, 11)}
W = 0.2
track([b[8], b[9]], W, '/GND')                                          # left GND pair
gv = (b[9][0] - 0.95, b[9][1])
track([b[9], gv], W, '/GND')
via(*gv, '/GND')
for n, dy in ((5, -0.85), (3, 0.85)):                                    # right GND pads: own vias, SDA stays between
    v = (b[n][0] + 0.85, b[n][1] + dy * 0.6)
    track([b[n], v], W, '/GND')
    via(*v, '/GND')
track([b[10], (b[10][0], b[1][1]), b[1]], W, '/3V3')                     # VDD -> VDDIO
p3 = (b[1][0] - 0.55, b[1][1] + 0.6)
track([b[1], (b[1][0], b[1][1] + 0.3), p3], W, '/3V3')
c10v, c10g = xy('C10', '1'), xy('C10', '2')
track([p3, (c10v[0] + 0.6, p3[1]), c10v], 0.3, '/3V3')
track([c10g, (gv[0] - 0.3, c10g[1]), gv], 0.3, '/GND')
track([b[6], (b[6][0], b[6][1] - 0.6), (b[6][0] + 0.5, b[6][1] - 1.1)], W, '/3V3')    # CSB high = I2C
track([b[2], (b[2][0], b[2][1] + 0.3), (b[2][0] + 0.55, b[2][1] + 0.85)], W, '/I2C_SCL')
track([b[4], (b[4][0] + 1.6, b[4][1])], W, '/I2C_SDA')

s1, s2, s3, s4 = (xy('U6', n) for n in '1234')    # SHT40 left of the board, next to the XIAO I2C pins; SDA/SCL left, GND/3V3 right
# start the tracks at the outer pad ends: the Sensirion footprint has a no-copper keepout under the body
s1, s2 = ((x - 0.2, y) for x, y in (s1, s2))
s3, s4 = ((x + 0.2, y) for x, y in (s3, s4))
c11v, c11g = xy('C11', '1'), xy('C11', '2')
track([s3, (s3[0] + 0.6, c11v[1]), c11v], 0.25, '/3V3')
track([s4, (s4[0] + 0.6, c11g[1]), c11g], 0.25, '/GND')
track([c11g, (c11g[0], c11g[1] - 0.95)], 0.4, '/GND')
via(c11g[0], c11g[1] - 0.95, '/GND')

# ---- silkscreen tidy-up: solar pads have their SOLAR +/- labels, module refs go inside the module outline
for ref in ('J1', 'J2'):
    board.FindFootprintByReference(ref).Reference().SetVisible(False)
for ref, (x, y) in {'U1': (-9.0, -5.0), 'U4': (11.5, -11.0)}.items():
    board.FindFootprintByReference(ref).Reference().SetPosition(pt(x, y))

for i, (x, y) in enumerate(HOLES, start=1):
    fp = pcbnew.FootprintLoad(libpath, 'MountingHole_2.0mm_NPTH')
    fp.SetFPID(pcbnew.LIB_ID(LIB, 'MountingHole_2.0mm_NPTH'))
    fp.SetReference(f'H{i}')
    fp.SetPosition(pt(x, y))
    board.Add(fp)

# 0.6 mm no-track/no-via ring along the circular edge
z = pcbnew.ZONE(board)
z.SetIsRuleArea(True)
z.SetDoNotAllowTracks(True)
z.SetDoNotAllowVias(True)
z.SetDoNotAllowPads(False)
z.SetDoNotAllowFootprints(False)
z.SetDoNotAllowZoneFills(False)
ls = pcbnew.LSET()
ls.AddLayer(pcbnew.F_Cu)
ls.AddLayer(pcbnew.B_Cu)
z.SetLayerSet(ls)
ol = z.Outline()
ol.NewOutline()
for k in range(96):
    a = 2 * math.pi * k / 96
    ol.Append(pt((R_BOARD + 1) * math.cos(a), (R_BOARD + 1) * math.sin(a)))
ol.NewHole()
for k in range(96):
    a = -2 * math.pi * k / 96
    ol.Append(pt((R_BOARD - 0.6) * math.cos(a), (R_BOARD - 0.6) * math.sin(a)))
board.Add(z)

title = pcbnew.PCB_TEXT(board)
title.SetText('SeeedExplorer v0.1')
title.SetLayer(pcbnew.B_SilkS)
title.SetMirrored(True)
title.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
title.SetTextThickness(mm(0.25))
title.SetPosition(pt(0, -3.0))
board.Add(title)
for txt, (x, y) in [('+', (-26.0, -3.4)), ('SOLAR', (-26.0, 3.4)), ('-', (26.0, -3.4)), ('SOLAR', (26.0, 3.4)), ('ANT', (21.0, -2.2)), ('-', (9.9, 21.5))]:
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0)))
    t.SetTextThickness(mm(0.15))
    t.SetPosition(pt(x, y))
    board.Add(t)

out = os.path.join(proj, LIB + '.kicad_pcb')
board.Save(out)
print('saved', out, 'footprints', len(comps), 'holes', len(HOLES))
