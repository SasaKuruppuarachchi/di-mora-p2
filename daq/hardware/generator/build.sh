#!/bin/bash
# Regenerate the three DAQ schematics and their exports.
# Needs python3 and either a local kicad-cli 9.x or docker image kicad/kicad:9.0.
# KICAD_SYMBOL_DIR must point at the stock KiCad 9 symbol libraries
# (default /usr/share/kicad/symbols; copy them out of the docker image if needed).
set -u
G=$(cd "$(dirname "$0")" && pwd)
HW=$(dirname "$G")
export KICAD_SYMBOL_DIR=${KICAD_SYMBOL_DIR:-/usr/share/kicad/symbols}
kc() {  # kc <dir> <kicad-cli args>
  local d=$1; shift
  if command -v kicad-cli >/dev/null; then (cd "$d" && kicad-cli "$@")
  else docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$d":/w -w /w kicad/kicad:9.0 kicad-cli "$@"; fi
}
for b in wheel-sensor-board main-control-board power-management-board; do
  case $b in wheel-sensor-board) s=wheel_board;; main-control-board) s=main_board;; *) s=power_board;; esac
  d=$HW/$b
  mkdir -p "$d/exports"
  rm -f "$d/$b.kicad_sch" "$d/$b.kicad_pro"; rm -rf "$d/DAQ_2026.pretty" "$d/fp-lib-table"
  python3 -I "$G/$s.py" "$d"
  case $b in
    wheel-sensor-board) python3 -I "$G/footprints.py" "$d/DAQ_2026.pretty"; rm "$d/DAQ_2026.pretty/Teensy36_Module.kicad_mod";;
    main-control-board) python3 -I "$G/footprints.py" "$d/DAQ_2026.pretty"; rm "$d/DAQ_2026.pretty/Teensy32_Module.kicad_mod";;
  esac
  [ -d "$d/DAQ_2026.pretty" ] && printf '(fp_lib_table\n  (version 7)\n  (lib (name "DAQ_2026")(type "KiCad")(uri "${KIPRJMOD}/DAQ_2026.pretty")(options "")(descr "Teensy module footprints, 2026 reconstruction"))\n)\n' > "$d/fp-lib-table"
  kc "$d" sch erc --severity-all -o exports/$b-erc.rpt $b.kicad_sch
  kc "$d" sch export pdf -o exports/$b-schematic.pdf $b.kicad_sch
  kc "$d" sch export netlist --format kicadsexpr -o exports/$b.net $b.kicad_sch
  kc "$d" sch export bom -o exports/$b-bom.csv \
     --fields 'Reference,Value,Footprint,${QUANTITY},Description,Provenance' \
     --labels 'Refs,Value,Footprint,Qty,Description,Provenance' \
     --group-by 'Value,Footprint,Provenance' $b.kicad_sch
  pdftoppm -r 150 -png -singlefile "$d/exports/$b-schematic.pdf" "$d/exports/$b-schematic"
  grep "ERC messages" "$d/exports/$b-erc.rpt"
done
