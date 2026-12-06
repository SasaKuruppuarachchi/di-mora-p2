#!/bin/bash
# Regenerate the three DAQ schematics, PCBs and their exports.
# Needs python3 and either a local kicad-cli 9.x or docker image kicad/kicad:9.0.
# The PCB steps need docker: kicad/kicad:9.0 (pcbnew Python API) and
# ghcr.io/freerouting/freerouting:latest (Freerouting 2.x autorouter). SKIP_PCB=1 skips them.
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
pngq() {  # keep the committed PNGs small: 256-colour palette (needs Pillow; skipped without it)
  python3 -I - "$@" <<'PY' || echo "PNG quantize skipped (no Pillow?)"
import sys
from PIL import Image
for f in sys.argv[1:]:
    im = Image.open(f)
    if im.mode != "P":
        im.convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(f, optimize=True)
PY
}
for b in wheel-sensor-board main-control-board power-management-board; do
  case $b in wheel-sensor-board) s=wheel_board;; main-control-board) s=main_board;; *) s=power_board;; esac
  d=$HW/$b
  mkdir -p "$d/exports"
  rm -f "$d/$b.kicad_sch" "$d/$b.kicad_pro"; rm -rf "$d/DAQ_2026.pretty" "$d/fp-lib-table"
  python3 -I "$G/$s.py" "$d"
  case $b in
    wheel-sensor-board) python3 -I "$G/footprints.py" "$d/DAQ_2026.pretty" Teensy32_Module;;
    main-control-board) python3 -I "$G/footprints.py" "$d/DAQ_2026.pretty" Teensy36_Module XTend_900_Socket \
                          Adafruit_Ultimate_GPS_Socket Adafruit_BNO055_Socket;;
  esac
  [ -d "$d/DAQ_2026.pretty" ] && printf '(fp_lib_table\n  (version 7)\n  (lib (name "DAQ_2026")(type "KiCad")(uri "${KIPRJMOD}/DAQ_2026.pretty")(options "")(descr "Teensy and plug-in module footprints, 2026 reconstruction"))\n)\n' > "$d/fp-lib-table"
  kc "$d" sch erc --severity-all -o exports/$b-erc.rpt $b.kicad_sch
  kc "$d" sch export pdf -o exports/$b-schematic.pdf $b.kicad_sch
  kc "$d" sch export netlist --format kicadsexpr -o exports/$b.net $b.kicad_sch
  sed -i -E 's#\((source|uri) "[^"]*/([^"/]+)"#(\1 "\2"#' "$d/exports/$b.net"   # no absolute paths
  kc "$d" sch export bom -o exports/$b-bom.csv \
     --fields 'Reference,Value,Footprint,${QUANTITY},Description,Provenance' \
     --labels 'Refs,Value,Footprint,Qty,Description,Provenance' \
     --group-by 'Value,Footprint,Provenance' $b.kicad_sch
  pdftoppm -r 150 -png -singlefile "$d/exports/$b-schematic.pdf" "$d/exports/$b-schematic"
  pngq "$d/exports/$b-schematic.png"
  grep "ERC messages" "$d/exports/$b-erc.rpt"
done

# ---------------------------------------------------------------------------- PCBs
[ "${SKIP_PCB:-0}" = 1 ] && exit 0
U="$(id -u):$(id -g)"
kd() {  # kd <board> <cmd...>: run inside kicad/kicad:9.0 with the stock library tables
  local b=$1; shift
  docker run --rm --user "$U" -e HOME=/tmp -v "$HW":/hw -w /hw/$b kicad/kicad:9.0 /hw/generator/kenv.sh "$@"
}
for b in wheel-sensor-board main-control-board power-management-board; do
  d=$HW/$b
  echo "== $b PCB"
  kd $b python3 /hw/generator/pcbgen.py place /hw/$b || exit 1
  # single thread: Freerouting is then deterministic for a given DSN
  docker run --rm --user "$U" -e HOME=/tmp -v "$d/exports/route":/w ghcr.io/freerouting/freerouting:latest \
    java -jar /app/freerouting-executable.jar -de /w/$b.dsn -do /w/$b.ses -mp 30 -mt 1 --gui.enabled=false \
    > "$d/exports/route/freerouting.log" 2>&1
  sed -i "s#'/w/#'#g" "$d/exports/route/freerouting.log"
  grep -E "Auto-routing stage completed" "$d/exports/route/freerouting.log" | sed 's/.*\] //' | cut -c1-120
  kd $b python3 /hw/generator/pcbgen.py finish /hw/$b || exit 1
  rm -f "$d/exports/route/$b-placed.kicad_pcb" "$d/exports/route/$b-placed.kicad_pro" "$d/exports/route/$b-placed.kicad_prl"
  kd $b kicad-cli pcb drc --schematic-parity --severity-all -o exports/$b-drc.rpt $b.kicad_pcb | grep -E "Found"
  grep -E "^\[" "$d/exports/$b-drc.rpt" | sort | uniq -c
  rm -rf "$d/exports/fab"; mkdir -p "$d/exports/fab/gerber"
  kd $b kicad-cli pcb export gerbers -l F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask --use-drill-file-origin -o exports/fab/gerber/ $b.kicad_pcb >/dev/null
  kd $b kicad-cli pcb export drill --format excellon --excellon-separate-th --drill-origin plot -u mm \
    --generate-map --map-format gerberx2 -o exports/fab/gerber/ $b.kicad_pcb >/dev/null
  python3 -I "$G/fabzip.py" "$d/exports/fab/gerber" "$d/exports/fab/$b-gerbers-drill.zip" && rm -rf "$d/exports/fab/gerber"
  kd $b kicad-cli pcb export pos --format csv --units mm --side both --use-drill-file-origin \
    -o exports/fab/$b-pos.csv $b.kicad_pcb >/dev/null
  kd $b kicad-cli pcb export pdf --mode-multipage --include-border-title \
    -l F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Fab,B.Fab --common-layers Edge.Cuts \
    -o exports/pdf/ $b.kicad_pcb >/dev/null
  rm -rf "$d/exports/$b-pcb.pdf"; mv "$d/exports/pdf/$b.pdf" "$d/exports/$b-pcb.pdf"; rmdir "$d/exports/pdf"
  for v in "top::" "bottom::" "top:-40,0,30:--perspective"; do
    IFS=: read -r side rot persp <<< "$v"
    name=$side; [ -n "$rot" ] && name=iso
    kd $b kicad-cli pcb render --side $side ${rot:+--rotate $rot} $persp --quality high -w 1200 -h 860 \
      --background opaque --zoom 0.95 -o exports/$b-3d-$name.png $b.kicad_pcb >/dev/null
  done
  pngq "$d"/exports/$b-3d-*.png
  python3 -I "$G/connectors.py" "$d"
done

