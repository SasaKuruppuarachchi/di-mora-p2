#!/bin/bash
# Regenerate the ETC/BSPD rev-2026 KiCad project and all exports.
#
#   generator/build.sh [sch|place|route|finish|all]      (default: all)
#
#   sch     schematic + symbol lib + Teensy footprint, ERC, schematic PDF/PNG, netlist, BOM
#   place   new .kicad_pcb from the netlist (placement from layout.json, outline, net classes)
#   route   export Specctra DSN, autoroute with Freerouting (docker), import SES, GND pours
#   finish  DRC, Gerbers + drill (zip), pick-and-place, PCB PDF, 3D renders
#
# Needs: python3, docker images kicad/kicad:9.0 (kicad-cli + pcbnew python) and
# ghcr.io/freerouting/freerouting (2.6.0, pinned by digest in FR_IMAGE), python3 with PIL.
# KICAD_SYMBOL_DIR must point at the stock KiCad 9 symbol libraries; by default they are
# copied out of the kicad/kicad:9.0 image into $SCRATCH.
set -eu
G=$(cd "$(dirname "$0")" && pwd)
D=$(dirname "$G")                       # rev-2026/
N=etc-bspd-2026
SCRATCH=${SCRATCH:-$(mktemp -d)}
stage=${1:-all}
# Freerouting 2.6.0 (build 2026-11-25), pinned: another router version gives another (valid) route.
FR_IMAGE=${FR_IMAGE:-ghcr.io/freerouting/freerouting@sha256:f6df0fc0b8319bee735c37f773f00f1e8c02e4dd0de06e2e752a750718842e96}
mkdir -p "$SCRATCH" "$D/exports"
dk() {  # run a command in the KiCad image with $D and $G mounted at the same paths
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$D":"$D" -v "$SCRATCH":"$SCRATCH" -w "$D" kicad/kicad:9.0 "$@" 2>&1 |
    grep -v "Fontconfig\|couldn't be created\|library table\|Preferences menu\|^See the\|^You must\|footprint libraries not" || true
}
if [ -z "${KICAD_SYMBOL_DIR:-}" ]; then
  if [ ! -d "$SCRATCH/symbols" ]; then
    docker run --rm --user "$(id -u):$(id -g)" -v "$SCRATCH":/o kicad/kicad:9.0 cp -r /usr/share/kicad/symbols /o/
  fi
  export KICAD_SYMBOL_DIR=$SCRATCH/symbols
fi

if [ "$stage" = all ] || [ "$stage" = sch ]; then
  rm -f "$D/$N.kicad_sch" "$D/ETC_2026.kicad_sym"; rm -rf "$D/ETC_2026.pretty"
  python3 -I "$G/etc_board.py" "$D"
  python3 -I "$G/footprints.py" "$D/ETC_2026.pretty"
  printf '(fp_lib_table\n  (version 7)\n  (lib (name "ETC_2026")(type "KiCad")(uri "${KIPRJMOD}/ETC_2026.pretty")(options "")(descr "Teensy 3.2 module footprint, 2026"))\n)\n' > "$D/fp-lib-table"
  dk kicad-cli sch erc --severity-all -o exports/$N-erc.rpt $N.kicad_sch
  dk kicad-cli sch export pdf -o exports/$N-schematic.pdf $N.kicad_sch
  dk kicad-cli sch export netlist --format kicadsexpr -o exports/$N.net $N.kicad_sch
  sed -i "s#$D/##g" "$D/exports/$N.net"   # keep machine-specific absolute paths out of the repo
  dk kicad-cli sch export bom -o exports/$N-bom.csv \
     --fields 'Reference,Value,Footprint,${QUANTITY},Description,Provenance' \
     --labels 'Refs,Value,Footprint,Qty,Description,Provenance' \
     --group-by 'Value,Footprint,Provenance' $N.kicad_sch
  pdftoppm -r 110 -png -singlefile "$D/exports/$N-schematic.pdf" "$D/exports/$N-schematic"
  grep "ERC messages" "$D/exports/$N-erc.rpt"
fi

if [ "$stage" = all ] || [ "$stage" = place ]; then
  rm -f "$D/$N.kicad_pcb" "$D/$N.kicad_prl"
  dk python3 "$G/pcb_build.py" "$D" $N "$G/layout.json" place
fi

if [ "$stage" = all ] || [ "$stage" = route ]; then
  dk python3 "$G/pcb_build.py" "$D" $N "$G/layout.json" dsn
  mv "$D/$N.dsn" "$SCRATCH/$N.dsn"
  rm -f "$SCRATCH/$N.ses"
  # Deterministic route: canonical DSN order (KiCad exports in random UUID order), one thread, fixed pass
  # limit, pinned image. --router.neck_width_um: where a track cannot get its class width, Freerouting may neck
  # it down to this width (its own fallback is 0.15 mm). 0.3 mm keeps the power nets (class 0.5 mm) at >= 0.3 mm
  # and is wider than the 0.25 mm signal class, so signals are not necked at all.
  python3 -I "$G/dsn_canon.py" "$SCRATCH/$N.dsn"
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$SCRATCH":/w -w /w "$FR_IMAGE" \
    java -Djava.awt.headless=true -Duser.home=/tmp -jar /app/freerouting-executable.jar \
      -de /w/$N.dsn -do /w/$N.ses -mp "${FR_PASSES:-100}" --router.max_threads=1 --router.optimizer.max_threads=1 \
      --router.neck_width_um="${FR_NECK:-300}" --gui.enabled=false > "$SCRATCH/freerouting.log" 2>&1 || true
  grep -E "Auto-routing stage completed" "$SCRATCH/freerouting.log" | sed 's/.*completed in/  autorouter: completed in/' | cut -c1-120
  [ -f "$SCRATCH/$N.ses" ] || { echo "freerouting produced no SES"; exit 1; }
  cp "$SCRATCH/$N.ses" "$D/$N.ses"
  dk python3 "$G/pcb_build.py" "$D" $N "$G/layout.json" ses
  rm -f "$D/$N.ses"
  dk python3 "$G/widen_power.py" $N.kicad_pcb   # widen necked-down power tracks where DRC allows
fi

if [ "$stage" = all ] || [ "$stage" = finish ]; then
  E=exports
  dk kicad-cli pcb drc --severity-error --schematic-parity -o $E/$N-drc.rpt $N.kicad_pcb
  dk kicad-cli pcb drc --severity-all --schematic-parity -o $E/$N-drc-all.rpt $N.kicad_pcb
  rm -rf "$SCRATCH/gerber"; mkdir -p "$SCRATCH/gerber"
  dk kicad-cli pcb export gerbers -o "$SCRATCH/gerber/" \
     --layers F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts --subtract-soldermask $N.kicad_pcb
  dk kicad-cli pcb export drill -o "$SCRATCH/gerber/" --format excellon --excellon-separate-th --generate-map --map-format gerberx2 $N.kicad_pcb
  rm -f "$D/$E/$N-gerbers.zip"; (cd "$SCRATCH/gerber" && zip -q -X "$D/$E/$N-gerbers.zip" ./*)
  dk kicad-cli pcb export pos --format csv --units mm --side both -o $E/$N-pos.csv $N.kicad_pcb
  # multipage mode writes <dir>/<board>.pdf, so export to scratch and move the file
  rm -rf "$D/$E/$N-pcb-top.pdf" "$D/$E/$N-pcb.pdf" "$SCRATCH/pdf_top" "$SCRATCH/pdf_all"
  dk kicad-cli pcb export pdf --layers F.Cu,F.SilkS,F.Mask,Edge.Cuts --mode-multipage -o "$SCRATCH/pdf_top" $N.kicad_pcb
  dk kicad-cli pcb export pdf --layers F.Cu,B.Cu,F.SilkS,B.SilkS,Edge.Cuts --mode-multipage -o "$SCRATCH/pdf_all" $N.kicad_pcb
  mv "$SCRATCH/pdf_top/$N.pdf" "$D/$E/$N-pcb-top.pdf"; mv "$SCRATCH/pdf_all/$N.pdf" "$D/$E/$N-pcb.pdf"
  dk kicad-cli pcb export svg --layers F.Cu,F.SilkS,Edge.Cuts --mode-single --fit-page-to-board -o $E/$N-pcb-top.svg $N.kicad_pcb
  dk kicad-cli pcb export svg --layers B.Cu,B.SilkS,Edge.Cuts --mode-single --fit-page-to-board --mirror -o $E/$N-pcb-bottom.svg $N.kicad_pcb
  dk kicad-cli pcb render --side top --width 1600 --height 1100 --quality high -o $E/$N-3d-top.png $N.kicad_pcb
  dk kicad-cli pcb render --side bottom --width 1600 --height 1100 --quality high -o $E/$N-3d-bottom.png $N.kicad_pcb
  dk kicad-cli pcb render --rotate '-40,0,30' --width 1600 --height 1100 --quality high -o $E/$N-3d-iso.png $N.kicad_pcb
  grep -E "Found [0-9]+ (DRC violations|unconnected|Footprint)" "$D/$E/$N-drc.rpt" || head -20 "$D/$E/$N-drc.rpt"
fi

# keep the committed PNGs small: 256-colour palette (needs python3-pil)
python3 -I -c "import sys; from PIL import Image; [Image.open(f).convert('RGB').quantize(256).save(f, optimize=True) for f in sys.argv[1:]]" "$D"/exports/*.png
