#!/bin/bash
# Full headless route + verify pass for a placed board. KiCad GUI must be closed.
#   route.sh <project-dir> <name> [freerouting passes=100]
# Steps: Freerouting (DSN/SES round trip) -> GND pours -> widen necked tracks -> DRC with schematic parity
#        (refill + save) -> summary.  Before it, on the placed board: edge_keepout.py (strips ALL copper incl. old
#        rule areas, adds 0.6 mm edge keepouts), then antenna_keepout.py / other keepouts, solid_gnd_pads.py.
set -e
P=$1; N=$2; PASSES=${3:-100}
D=$(cd "$(dirname "$0")" && pwd)
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
FR=${FREEROUTING_JAR:-$HOME/.local/share/freerouting/freerouting-2.5.0.jar}
T=$(mktemp -d)
q() { grep -v -e Fontconfig -e 'assert ""traits""' || true; }
B=$P/$N.kicad_pcb
$KP "$D/route_board.py" export "$B" "$T/b.dsn" 2>&1 | q
java -Djava.awt.headless=true -jar "$FR" -de "$T/b.dsn" -do "$T/b.ses" -mp "$PASSES" -da 2>&1 \
  | grep -oE "finished with state: [A-Z]+|[0-9]+ unrouted" | tail -2
$KP "$D/route_board.py" import "$B" "$T/b.ses" 2>&1 | q
$KP "$D/add_gnd_pour.py" "$B" 2>&1 | q
$KP "$D/min_track_width.py" "$B" 2>&1 | q
$KC pcb drc --schematic-parity --refill-zones --save-board --severity-all -o "$T/drc.rpt" "$B" 2>&1 | q | grep Found
grep -E "^\[" "$T/drc.rpt" | sort | uniq -c
cp "$T/drc.rpt" "$P/.last_drc.rpt"
echo "full report: $P/.last_drc.rpt"
