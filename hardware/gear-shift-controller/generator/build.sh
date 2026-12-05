#!/bin/bash
# Regenerate the gear-shift controller (schematic, PCB, fab outputs) from the Python sources.
#
#   generator/build.sh            all stages
#   generator/build.sh sch        schematic + ERC + schematic exports only
#   generator/build.sh place      ... + placed PCB (no routing)
#   generator/build.sh route      ... + hand routes + Freerouting + pours
#   generator/build.sh fab        DRC + fab outputs from the existing routed PCB
#
# Needs: python3, docker images kicad/kicad:9.0 and ghcr.io/freerouting/freerouting:latest
# (owner-approved autorouter, run headless), pdftoppm. KICAD_SYMBOL_DIR must point at the stock
# KiCad 9 symbol libraries (default /usr/share/kicad/symbols; copy them out of the image if needed).
# Freerouting is not deterministic: a re-run gives a different (equally DRC-clean) track set.
set -euo pipefail
G=$(cd "$(dirname "$0")" && pwd)
HW=$(dirname "$G")
K=$HW/kicad
E=$HW/exports
N=gear-shift-controller
STAGE=${1:-all}
# The schematic generator runs on the host and reads the stock KiCad 9 symbol libraries. Use
# KICAD_SYMBOL_DIR if set, else /usr/share/kicad/symbols if present, else copy them once from the image.
if [ -z "${KICAD_SYMBOL_DIR:-}" ]; then
  if [ -f /usr/share/kicad/symbols/Device.kicad_sym ]; then
    KICAD_SYMBOL_DIR=/usr/share/kicad/symbols
  else
    KICAD_SYMBOL_DIR=${XDG_CACHE_HOME:-$HOME/.cache}/di-mora-p2/kicad9-symbols
    if [ ! -f "$KICAD_SYMBOL_DIR/Device.kicad_sym" ]; then
      mkdir -p "$KICAD_SYMBOL_DIR"
      docker run --rm --user "$(id -u):$(id -g)" -v "$KICAD_SYMBOL_DIR":/o kicad/kicad:9.0 \
        sh -c 'cp -r /usr/share/kicad/symbols/. /o/'
    fi
  fi
fi
export KICAD_SYMBOL_DIR
FILTER='Fontconfig|couldn.t be created|library table|Preferences menu|CvPcb|footprint libraries not|^See the|^You must'
dk() {  # run a command in the KiCad container with the board folder mounted at the same path
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HW":"$HW" -w "$K" kicad/kicad:9.0 "$@" 2>&1 \
    | { grep -Ev "$FILTER" || true; }
}
mkdir -p "$K" "$E"/{schematic,pcb,fab,bom}

# ---------------------------------------------------------------- schematic
rm -f "$K/$N.kicad_sch"
python3 -I "$G/gcu_sch.py" "$K"
rm -rf "$K/GCU_2026.pretty"
python3 -I "$G/footprints.py" "$K/GCU_2026.pretty"
printf '(fp_lib_table\n  (version 7)\n  (lib (name "GCU_2026")(type "KiCad")(uri "${KIPRJMOD}/GCU_2026.pretty")(options "")(descr "Teensy 3.2 module footprint, 2026 reconstruction"))\n)\n' > "$K/fp-lib-table"
dk kicad-cli sch erc --severity-all -o "$E/schematic/$N-erc.rpt" "$N.kicad_sch"
grep "ERC messages" "$E/schematic/$N-erc.rpt"
dk kicad-cli sch export pdf -o "$E/schematic/$N-schematic.pdf" "$N.kicad_sch"
dk kicad-cli sch export netlist --format kicadsexpr -o "$K/gcu.net" "$N.kicad_sch"
sed -i "s#$HW/##g" "$K/gcu.net"   # keep machine-specific absolute paths out of the repo
dk kicad-cli sch export bom -o "$E/bom/$N-bom.csv" \
   --fields 'Reference,Value,Footprint,${QUANTITY},${DNP},MPN,Provenance' \
   --labels 'Refs,Value,Footprint,Qty,DNP,MPN,Provenance' \
   --group-by 'Value,Footprint,${DNP},MPN,Provenance' "$N.kicad_sch"
pdftoppm -r 110 -png -singlefile "$E/schematic/$N-schematic.pdf" "$E/schematic/$N-schematic"
[ "$STAGE" = sch ] && exit 0

# ---------------------------------------------------------------- PCB
python3 -I "$G/layout.py"
if [ "$STAGE" != fab ]; then
  rm -f "$K/$N.kicad_pcb" "$K/$N.dsn" "$K/$N.ses"
  dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" place
  [ "$STAGE" = place ] && exit 0
  dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" hand
  dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" dsn
  cp "$K/$N.kicad_pcb" "$K/$N.hand.kicad_pcb"
  # Freerouting is randomised: retry until KiCad DRC is clean (0 violations, 0 unconnected)
  for try in $(seq 1 "${FR_TRIES:-5}"); do
    cp "$K/$N.hand.kicad_pcb" "$K/$N.kicad_pcb"; rm -f "$K/$N.ses"
    docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$K":"$K" -w "$K" --entrypoint java \
      ghcr.io/freerouting/freerouting:latest -Djava.awt.headless=true -Duser.home=/tmp \
      -jar /app/freerouting-executable.jar -de "$K/$N.dsn" -do "$K/$N.ses" -mp "${FR_PASSES:-40}" \
      --gui.enabled=false > "$K/freerouting.log" 2>&1 || true
    grep -E "incomplete connections" "$K/freerouting.log" | tail -1 | sed 's/.*incomplete/  incomplete/' | cut -c1-90
    [ -f "$K/$N.ses" ] || continue
    dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" ses
    dk kicad-cli pcb drc --severity-error --schematic-parity -o "$K/try-drc.rpt" "$N.kicad_pcb" >/dev/null
    v=$(grep -oE "Found [0-9]+ DRC violations" "$K/try-drc.rpt" | grep -oE "[0-9]+")
    u=$(grep -oE "Found [0-9]+ unconnected" "$K/try-drc.rpt" | grep -oE "[0-9]+")
    echo "route try $try: $v DRC errors, $u unconnected"
    [ "$v" = 0 ] && [ "$u" = 0 ] && break
  done
  rm -f "$K/$N.dsn" "$K/$N.hand.kicad_pcb" "$K/try-drc.rpt"
fi

# ---------------------------------------------------------------- DRC + fab outputs
dk kicad-cli pcb drc --severity-all --schematic-parity -o "$E/pcb/$N-drc.rpt" "$N.kicad_pcb"
grep -E "Found [0-9]+ (DRC violations|unconnected|schematic parity)" "$E/pcb/$N-drc.rpt" || true
rm -rf "$E/fab/gerbers"; mkdir -p "$E/fab/gerbers"
dk kicad-cli pcb export gerbers --no-protel-ext -l F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
   -o "$E/fab/gerbers/" "$N.kicad_pcb"
dk kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
   -o "$E/fab/gerbers/" "$N.kicad_pcb"
(cd "$E/fab/gerbers" && rm -f ../"$N-gerbers.zip" && zip -q -r ../"$N-gerbers.zip" .)
dk kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp -o "$E/fab/$N-pnp.csv" "$N.kicad_pcb"
dk kicad-cli pcb export pdf -l F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,Edge.Cuts --mode-multipage \
   -o "$E/pcb/$N-pcb.pdf" "$N.kicad_pcb"
for side in top bottom; do
  dk kicad-cli pcb render --side $side --quality high --width 1600 --height 1280 --background opaque \
     -o "$E/pcb/$N-3d-$side.png" "$N.kicad_pcb"
done
dk kicad-cli pcb render --side top --rotate '-35,0,25' --perspective --quality high --width 1600 --height 1200 \
   --background opaque -o "$E/pcb/$N-3d-iso.png" "$N.kicad_pcb"
dk kicad-cli pcb export svg -l F.Cu,F.Silkscreen,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
   -o "$E/pcb/$N-top-copper.svg" "$N.kicad_pcb"
dk kicad-cli pcb export svg -l B.Cu,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet \
   -o "$E/pcb/$N-bottom-copper.svg" "$N.kicad_pcb"
echo done
