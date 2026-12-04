# Altium to KiCad conversion notes

## How it was converted

* Tool: KiCad **9.0.9** (official `kicad/kicad:9.0` Docker image). The import used *File > Import Non-KiCad Project >
  Altium Project* on `TSR_ETC.PrjPcb`, so both schematics and the PCB came in together.
* Exports (PDF, SVG, BOM, netlist, placement, layer plots, 3D renders) were made with `kicad-cli` 9.0.9.
* Source: the backup copy of the project (last saved 10/11 Jan 2018). The Recycle Bin copy is byte-identical.

## Changes made after import

1. **Sheet names.** The importer left both sub-sheets unnamed, which gives duplicate sheet names and colliding export
   file names. They are now named `ETC_BSPD` and `ETC_Main`, and the root sheet is page 1.
2. **Net labels made global.** The Altium project is flat (no ports or sheet entries), so its net labels connected
   across sheets. The importer created *local* labels. They only appeared connected because both sheets had the same
   empty name. All 49 labels were converted to **global labels**, which matches the Altium connectivity.
3. **Component values.** The importer put the library symbol name ("Cap", "Res3", "RPot", "Op Amp") into the KiCad
   `Value` field and stored the real value in `ALTIUM_VALUE`. `Value` is now copied from `ALTIUM_VALUE` where that
   value is meaningful (33 parts), so BOMs show 0.1uF, 100K, UA741CN and so on. On three parts (R5, R6, L1) both
   fields were visible, so the value was printed twice. The duplicate `ALTIUM_VALUE` field is now hidden on those
   parts.

## Fidelity check

* **Connectivity:** the KiCad schematic netlist was compared with the pad nets of the imported PCB (which come
  straight from the Altium PcbDoc). All **36 of 36** multi-pin nets match exactly. They also agree with the final
  Altium PCB ECO logs.
* **Import warnings:** "Parameter Set not currently supported" and "Record 'IEEE_SYMBOL' not handled" (Altium IEEE
  symbol decorations are dropped). Neither affects connectivity.
* **PCB layers:** the Altium layer map was auto-matched. Unused Altium layers (internal planes 1-16, keep-out,
  multi-layer, mechanical layers without content) were skipped. 28 small Altium polygon objects became KiCad rule
  areas with no restrictions; they are harmless.
* **Footprints** are embedded in the board file. There are no KiCad library links, so footprint-link warnings appear
  in ERC. They have no 3D models, so the 3D renders show a bare board.
* **ERC** lists roughly 540 items. Most are `endpoint_off_grid` (Altium's 10 mil grid against KiCad's 50 mil grid),
  missing library links, and the 741 offset/NC pins being unconnected. None of them indicates a conversion error.
* **Gerbers** were deliberately not generated, because the design is unrouted.

## Not carried over

* Altium output-job settings and the local history (`History/*.Zip`, 30 snapshots) remain in the original backup.
* `TSR_ETC.PrjPcb` contains an absolute output path from the original PC (`D:\Documents\...\TeamSHARK\2018\PCBs\...`).
  It is harmless, but you can remove it before publishing if you prefer.
