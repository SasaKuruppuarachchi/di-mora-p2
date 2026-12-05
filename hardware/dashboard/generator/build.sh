#!/bin/bash
# Regenerate the dashboard schematic, PCB and all exports (2026 reconstruction).
#
#   ./build.sh            schematic + exports, PCB place + route + exports
#   ./build.sh sch        schematic + schematic exports only
#   ./build.sh pcb        PCB only (needs the schematic netlist)
#   ./build.sh exports    PCB exports only (Gerbers, drill, PnP, PDF, renders, DRC)
#
# Needs python3, docker images kicad/kicad:9.0 and ghcr.io/freerouting/freerouting:latest
# (or a local kicad-cli 9.x / freerouting jar). KICAD_SYMBOL_DIR must point at the stock KiCad 9
# symbol libraries (copy /usr/share/kicad/symbols out of the docker image if KiCad is not installed).
set -euo pipefail
G=$(cd "$(dirname "$0")" && pwd)
D=$(dirname "$G")
B=dashboard
export KICAD_SYMBOL_DIR=${KICAD_SYMBOL_DIR:-/usr/share/kicad/symbols}
stage=${1:-all}
UIDG="$(id -u):$(id -g)"
filt() { grep -v "Fontconfig\|couldn't be created\|library table\|Preferences menu\|CvPcb\|footprint libraries not\|^See the\|^You must" || true; }
kc() {   # kc <kicad-cli args>   (runs in $D)
  if command -v kicad-cli >/dev/null; then (cd "$D" && kicad-cli "$@")
  else docker run --rm --user "$UIDG" -e HOME=/tmp -v "$D":"$D" -w "$D" kicad/kicad:9.0 kicad-cli "$@" 2>&1 | filt; fi
}
kpy() {  # kpy <script args>  python with pcbnew
  if python3 -c "import pcbnew" 2>/dev/null; then (cd "$D" && python3 "$@")
  else docker run --rm --user "$UIDG" -e HOME=/tmp -v "$D":"$D" -v "$G":"$G" -w "$D" kicad/kicad:9.0 python3 "$@" 2>&1 | filt; fi
}
mkdir -p "$D/exports"

if [ "$stage" = all ] || [ "$stage" = sch ]; then
  rm -f "$D/$B.kicad_sch"
  python3 -I "$G/dashboard.py" "$D"
  rm -rf "$D/DASH_2026.pretty"; python3 -I "$G/footprints.py" "$D/DASH_2026.pretty"
  printf '(fp_lib_table\n  (version 7)\n  (lib (name "DASH_2026")(type "KiCad")(uri "${KIPRJMOD}/DASH_2026.pretty")(options "")(descr "Dashboard module footprints, 2026 reconstruction"))\n)\n' > "$D/fp-lib-table"
  kc sch erc --severity-all -o exports/$B-erc.rpt $B.kicad_sch
  kc sch export pdf -o exports/$B-schematic.pdf $B.kicad_sch
  kc sch export netlist --format kicadsexpr -o exports/$B.net $B.kicad_sch
  sed -i "s#$D/##g" "$D/exports/$B.net"   # keep machine-specific absolute paths out of the repo
  kc sch export bom -o exports/$B-bom.csv \
     --fields 'Reference,Value,Footprint,${QUANTITY},MPN,Description,Provenance' \
     --labels 'Refs,Value,Footprint,Qty,MPN,Description,Provenance' \
     --group-by 'Value,Footprint,Provenance' $B.kicad_sch
  sed -i "s#(.*Encoding UTF8)#(generated, Encoding UTF8)#" "$D/exports/$B-erc.rpt" || true
  pdftoppm -r 100 -png -singlefile "$D/exports/$B-schematic.pdf" "$D/exports/$B-schematic"
  grep "ERC messages" "$D/exports/$B-erc.rpt"
fi

if [ "$stage" = all ] || [ "$stage" = pcb ]; then
  rm -f "$D/$B.kicad_pcb" "$D/$B.dsn" "$D/$B.ses"
  kpy "$G/pcb_build.py" "$D" $B place
  kpy "$G/pcb_build.py" "$D" $B dsn
  # Freerouting (headless). Owner-approved autorouter.
  if [ -n "${FREEROUTING_JAR:-}" ]; then
    java -Djava.awt.headless=true -jar "$FREEROUTING_JAR" -de "$D/$B.dsn" -do "$D/$B.ses" -mp 30 --gui.enabled=false
  else
    docker run --rm --user "$UIDG" -e HOME=/tmp -v "$D":"$D" -w "$D" --entrypoint java \
      ghcr.io/freerouting/freerouting:latest -Djava.awt.headless=true -jar /app/freerouting-executable.jar \
      --user_data_path=/tmp/fr -de "$D/$B.dsn" -do "$D/$B.ses" -mp 30 --gui.enabled=false 2>&1 \
      | grep -i "pass\|complete\|unrouted\|error\|incomplete" | tail -15 || true
  fi
  kpy "$G/pcb_build.py" "$D" $B ses
  rm -f "$D/$B.dsn"
fi

if [ "$stage" = all ] || [ "$stage" = pcb ] || [ "$stage" = exports ]; then
  E=exports
  kc pcb drc --severity-all --schematic-parity -o $E/$B-drc.rpt $B.kicad_pcb
  sed -i "s#(.*Encoding UTF8)#(generated, Encoding UTF8)#" "$D/$E/$B-drc.rpt" || true
  rm -rf "$D/$E/gerbers"; mkdir -p "$D/$E/gerbers"
  kc pcb export gerbers --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
     --subtract-soldermask --use-drill-file-origin -o $E/gerbers/ $B.kicad_pcb
  kc pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
     -o $E/gerbers/ $B.kicad_pcb
  (cd "$D/$E" && rm -f $B-gerbers.zip && zip -q -j $B-gerbers.zip gerbers/*)
  kc pcb export pos --format csv --units mm --side both --use-drill-file-origin -o $E/$B-pos.csv $B.kicad_pcb
  kc pcb export pdf --layers F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts,F.Fab --mode-single -o $E/$B-pcb.pdf $B.kicad_pcb
  kc pcb export step --subst-models --force -o $E/$B.step $B.kicad_pcb >/dev/null || true
  for side in top bottom; do
    kc pcb render --side $side --width 1800 --height 1000 --quality high --background opaque \
       -o $E/$B-render-$side.png $B.kicad_pcb >/dev/null || true
  done
  kc pcb render --rotate "-35,0,25" --perspective --width 1800 --height 1100 --quality high --background opaque \
     -o $E/$B-render-iso.png $B.kicad_pcb >/dev/null || true
  grep -E "violations|unconnected|parity" "$D/$E/$B-drc.rpt"
fi
