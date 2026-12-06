#!/bin/bash
# Regenerate the gear-shift controller (schematic, PCB, fab outputs) from the Python sources.
#
#   generator/build.sh            all stages
#   generator/build.sh sch        schematic + ERC + schematic exports only
#   generator/build.sh place      ... + placed PCB (no routing)
#   generator/build.sh route      ... + hand routes + Freerouting + pours
#   generator/build.sh fab        DRC + fab outputs from the existing routed PCB
#
# Needs: python3 (+ PIL), docker images kicad/kicad:9.0 and ghcr.io/freerouting/freerouting (pinned below)
# (owner-approved autorouter, run headless), pdftoppm. KICAD_SYMBOL_DIR must point at the stock
# KiCad 9 symbol libraries (default /usr/share/kicad/symbols; copy them out of the image if needed).
# The route is deterministic: the DSN is put into a canonical order (dsn_canon.py) and Freerouting runs
# single-threaded with a fixed pass count from a pinned image, so the same placement gives the same tracks
# (compare the "track hash" line printed after routing).
#
# Environment: SCRATCH (work dir for the DSN, SES and router log; default a mktemp dir), FR_PASSES (40),
# FR_IMAGE (pinned Freerouting 2.6.0 image digest), KICAD_SYMBOL_DIR (see below).
set -euo pipefail
G=$(cd "$(dirname "$0")" && pwd)
HW=$(dirname "$G")
K=$HW/kicad
E=$HW/exports
N=gear-shift-controller
STAGE=${1:-all}
SCRATCH=${SCRATCH:-$(mktemp -d)}
mkdir -p "$SCRATCH"
# Freerouting 2.6.0 (build 2026-11-25). Pinned by digest: another router version gives another (valid) route.
FR_IMAGE=${FR_IMAGE:-ghcr.io/freerouting/freerouting@sha256:f6df0fc0b8319bee735c37f773f00f1e8c02e4dd0de06e2e752a750718842e96}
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
dk_s() {  # as dk, with $SCRATCH mounted too
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HW":"$HW" -v "$SCRATCH":"$SCRATCH" -w "$K" kicad/kicad:9.0 "$@" 2>&1 \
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
  mv "$K/$N.dsn" "$SCRATCH/$N.dsn"; rm -f "$SCRATCH/$N.ses"
  # Deterministic route. KiCad writes the DSN in UUID order (random per build) and Freerouting routes in input
  # order, so the DSN is first put into a canonical order (dsn_canon.py). Then Freerouting runs with one
  # autorouter thread and one optimizer thread, a fixed pass limit and the default item-order seed.
  python3 -I "$G/dsn_canon.py" "$SCRATCH/$N.dsn"
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$SCRATCH":"$SCRATCH" -w "$SCRATCH" --entrypoint java \
    "$FR_IMAGE" -Djava.awt.headless=true -Duser.home=/tmp \
    -jar /app/freerouting-executable.jar -de "$SCRATCH/$N.dsn" -do "$SCRATCH/$N.ses" -mp "${FR_PASSES:-40}" \
    --router.max_threads=1 --router.optimizer.max_threads=1 --gui.enabled=false > "$SCRATCH/freerouting.log" 2>&1 || true
  grep -E "Auto-routing stage completed" "$SCRATCH/freerouting.log" | sed 's/.*completed in/  autorouter: completed in/' | cut -c1-120
  [ -f "$SCRATCH/$N.ses" ] || { echo "Freerouting wrote no SES (log: $SCRATCH/freerouting.log)"; exit 1; }
  cp "$SCRATCH/$N.ses" "$K/$N.ses"
  dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" ses
  rm -f "$K/$N.ses"
  dk python3 "$G/pcb_build.py" "$K" "$N" "$G/layout.json" hash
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
# multipage mode writes <dir>/<board>.pdf: export to scratch, then move the file to exports/pcb/<board>-pcb.pdf
rm -rf "$SCRATCH/pdf" "$E/pcb/$N-pcb.pdf"
dk_s kicad-cli pcb export pdf -l F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,Edge.Cuts --mode-multipage \
   -o "$SCRATCH/pdf/" "$N.kicad_pcb"
mv "$SCRATCH/pdf/$N.pdf" "$E/pcb/$N-pcb.pdf"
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
# keep the committed PNGs small: 256-colour palette (needs python3-pil)
python3 -I -c "import sys; from PIL import Image; [Image.open(f).convert('RGB').quantize(256).save(f, optimize=True) for f in sys.argv[1:]]" \
  "$E"/pcb/*.png "$E"/schematic/*.png
echo done
