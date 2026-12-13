"""Export JLCPCB fabrication + assembly files for a KiCad project using kicad-cli.

    python3 -I export_jlc.py <project-dir> <project-name>

Writes <project-dir>/production/:
  <name>_gerbers.zip        Gerbers (2 layers) + Excellon drill files
  <name>_bom_jlc.csv        Comment, Designator, Footprint, LCSC Part #
  <name>_cpl_jlc.csv        Designator, Mid X, Mid Y, Layer, Rotation
Rotations are exported as KiCad reports them, plus per-part offsets from <project-dir>/jlc_rotation.json
({"U3": 270, ...}, degrees counter-clockwise, found in JLC's placement preview).
"""
import csv
import json
import os
import shutil
import subprocess
import sys
import zipfile

KC = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
proj, name = sys.argv[1], sys.argv[2]
pcb = os.path.join(proj, name + '.kicad_pcb')
sch = os.path.join(proj, name + '.kicad_sch')
out = os.path.join(proj, 'production')
tmp = os.path.join(out, '_tmp')
shutil.rmtree(out, ignore_errors=True)
os.makedirs(tmp)


def run(*args):
    r = subprocess.run([KC, *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'kicad-cli failed: {" ".join(args)}\n{r.stderr}')


# --- Gerbers + drill ---
gdir = os.path.join(tmp, 'gerbers')
os.makedirs(gdir)
run('pcb', 'export', 'gerbers', '--output', gdir + '/',
    '--layers', 'F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts',
    '--subtract-soldermask', '--no-x2', '--use-drill-file-origin', pcb)
run('pcb', 'export', 'drill', '--output', gdir + '/', '--format', 'excellon', '--excellon-separate-th',
    '--excellon-units', 'mm', '--generate-map', '--map-format', 'gerberx2', pcb)
zpath = os.path.join(out, name + '_gerbers.zip')
with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(gdir)):
        z.write(os.path.join(gdir, f), f)

# --- BOM (grouped by value + footprint + LCSC) ---
raw_bom = os.path.join(tmp, 'bom.csv')
run('sch', 'export', 'bom', '--output', raw_bom,
    '--fields', 'Value,Reference,Footprint,LCSC,${QUANTITY}',
    '--labels', 'Comment,Designator,Footprint,LCSC Part #,Qty',
    '--group-by', 'Value,Footprint,LCSC', '--ref-delimiter', ',', '--ref-range-delimiter', '',
    '--exclude-dnp', sch)
with open(raw_bom) as f, open(os.path.join(out, name + '_bom_jlc.csv'), 'w', newline='') as g:
    w = csv.writer(g)
    w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for row in csv.DictReader(f):
        if row['Designator'].startswith('#'):
            continue
        w.writerow([row['Comment'], row['Designator'], row['Footprint'].split(':', 1)[-1], row['LCSC Part #']])

# --- CPL (all SMD + THT parts, both sides) ---
rot_file = os.path.join(proj, 'jlc_rotation.json')
ROT_FIX = json.load(open(rot_file)) if os.path.exists(rot_file) else {}
raw_pos = os.path.join(tmp, 'pos.csv')
run('pcb', 'export', 'pos', '--output', raw_pos, '--format', 'csv', '--units', 'mm', '--side', 'both',
    '--use-drill-file-origin', pcb)
with open(raw_pos) as f, open(os.path.join(out, name + '_cpl_jlc.csv'), 'w', newline='') as g:
    w = csv.writer(g)
    w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for row in csv.DictReader(f):
        w.writerow([row['Ref'], row['PosX'] + 'mm', row['PosY'] + 'mm',
                    'Top' if row['Side'] == 'top' else 'Bottom',
                    '%g' % ((float(row['Rot']) + ROT_FIX.get(row['Ref'], 0)) % 360)])

shutil.rmtree(tmp)
print('wrote', sorted(os.listdir(out)))
