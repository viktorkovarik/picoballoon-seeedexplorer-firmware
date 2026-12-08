#!/bin/bash
# Place, route and export the SeeedExplorer board from the schematic (KiCad closed; overwrites the board).
#   hw/kicad/tools/build_pcb.sh [freerouting passes=100]
# Steps: netlist -> placement (gen_seeedexplorer_pcb.py) -> solid GND pads -> Freerouting + GND pours + DRC
#        (route.sh) -> renders (docs/images) -> JLC Gerbers/BOM/CPL (production/).
set -euo pipefail
cd "$(dirname "$0")/.."
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
P=seeedexplorer
quiet() { grep -v -e Fontconfig -e 'assert' || true; }
$KC sch export netlist -o $P/$P.net $P/$P.kicad_sch 2>&1 | quiet
$KP tools/gen_seeedexplorer_pcb.py $P $P/$P.net 2>&1 | quiet
rm -f $P/$P.net
$KP tools/solid_gnd_pads.py $P/$P.kicad_pcb 2>&1 | quiet
bash tools/route.sh $P $P "${1:-100}"
$KP tools/remove_dangling_vias.py $P/$P.kicad_pcb 2>&1 | quiet
$KC pcb drc --schematic-parity --severity-all -o $P/.last_drc.rpt $P/$P.kicad_pcb 2>&1 | quiet | grep Found
grep -E '^\[' $P/.last_drc.rpt | sed 's/(.*//' | sort | uniq -c
mkdir -p ../../docs/images
$KC pcb render --side top -w 1400 -h 1400 --quality basic -o ../../docs/images/seeedexplorer_top.png $P/$P.kicad_pcb >/dev/null 2>&1
$KC pcb render --side bottom -w 1400 -h 1400 --quality basic -o ../../docs/images/seeedexplorer_bottom.png $P/$P.kicad_pcb >/dev/null 2>&1
python3 -I tools/export_jlc.py $P $P
