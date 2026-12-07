#!/bin/bash
# Regenerate the SeeedExplorer schematic + libraries and check them (KiCad must be closed).
#   hw/kicad/tools/build.sh
set -euo pipefail
cd "$(dirname "$0")/.."
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
P=seeedexplorer
quiet() { grep -v -e Fontconfig -e 'assert' || true; }
python3 -I tools/gen_seeedexplorer.py $P
$KC sch erc --severity-all -o $P/erc.rpt $P/$P.kicad_sch 2>&1 | quiet
grep -E '^\[' $P/erc.rpt | sed 's/(.*//' | sort | uniq -c || true
$KC sch export pdf -o $P/${P}_schematic.pdf $P/$P.kicad_sch >/dev/null 2>&1
echo "schematic PDF: $P/${P}_schematic.pdf"
