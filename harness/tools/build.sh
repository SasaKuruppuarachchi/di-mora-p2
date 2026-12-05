#!/bin/bash
# Rebuild everything in harness/: WireViz YAML + calc tables (build.py), WireViz diagrams/BOMs,
# consolidated BOM, top-view routing plot, system schematic, then run check.py.
# Needs python3 + PyYAML locally and docker. The docker image holds WireViz 0.4.1, graphviz,
# matplotlib and rsvg-convert (see tools/Dockerfile).
set -eu
H=$(cd "$(dirname "$0")/.." && pwd)
IMG=${HARNESS_IMG:-di-mora-p2-harness:wireviz-0.4.1}
if ! docker image inspect "$IMG" >/dev/null 2>&1; then docker build -q -t "$IMG" "$H/tools"; fi
run() { docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e MPLCONFIGDIR=/tmp -v "$H":/h -w /h "$IMG" "$@"; }
python3 -I "$H/tools/build.py"
run sh -c 'cd wireviz && for f in *.yml; do wireviz -f hpst "$f" >/dev/null || exit 1; done'
python3 -I "$H/tools/bom.py"
run python -I tools/topview.py
python3 -I "$H/tools/schematic.py"
run sh -c 'cd schematic && for f in *.svg; do rsvg-convert -f pdf -o "${f%.svg}.pdf" "$f"; rsvg-convert -z 1.5 -b white -o "${f%.svg}.png" "$f"; done'
python3 -I "$H/check.py" | tee "$H/check-report.txt"
