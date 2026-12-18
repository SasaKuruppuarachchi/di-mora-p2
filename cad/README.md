# CAD: DI-MORA P2 renders

This folder holds renders of the car's CAD only. The CAD itself is kept private and is not in this repository:

* the 2018 SolidWorks assembly (`Chassis_ColumnMount.SLDASM`, Jan 2018) and everything recovered from it in 2026
  (the exact-geometry STEP, the display meshes, the subassembly meshes of the frame, dash, steering wheel, paddle
  shifter and gear actuator);
* the 2026 3D harness model (the SolidCraft design of the firewall and the nine sub-harnesses, its STEP and meshes).

Earlier versions of this repository published some of these files. They have been removed from the whole history.

## Where the renders come from

The car's CAD was a SolidWorks 2016 "final assembly" pack (`Chassis_ColumnMount.SLDASM`, about 120 part and
assembly files, last saved 17 January 2018). In 2026 the pack no longer opened cleanly: Pack and Go had left out
the Toolbox fasteners, and the E-stop's two parts were virtual components that pointed into a temporary folder.
It was recovered twice:

1. **Exact geometry (STEP).** The pack was imported into Onshape (which regenerates SolidWorks 2016 files without
   needing SolidWorks), and the top assembly was exported as STEP AP242: 142 products, 294 solid bodies. SolidCraft
   rendered it (`renders/exact_*.png`).
2. **Display meshes, recovered without any CAD tool**, by decoding the tessellation SolidWorks caches inside each part
   and placing the parts with the assembly's own transforms (`renders/car_*.png`, `renders/sub_*.png`). It is an
   approximation.

| Exact (STEP, rendered with SolidCraft) | Display-mesh recovery |
|---|---|
| ![Car from STEP, iso](renders/exact_iso.png) | ![Car mesh, iso](renders/car_iso.png) |

Missing from both: the Toolbox fasteners and the E-stop body/button (not in the archive). In the exact renders the
seat, coil holders, coils, casing, shifter lid, NeoPixel strip and dash outer shell, which were see-through in the
original, are recoloured opaque grey. Colours of the display-mesh renders are approximate (the frame comes out grey;
the real frame was red).

## Contents

| Path | What |
|---|---|
| `renders/exact_*.png` | SolidCraft renders of the exact STEP (iso, left, top, front) |
| `renders/car_*.png` | Renders of the display-mesh recovery of the whole car (iso, front, back, left, right, top) |
| `renders/sub_*.png` | Renders of the team-designed subassemblies (frame, dash panel, steering wheel, paddle shifter, gear actuator); `*_as_assembled.png` show the dash and wheel with their bought-in components |
| `renders/solidworks-previews/` | The preview images SolidWorks had stored inside the original files |
| `renders/harness_*.png` | SolidCraft renders of the car with the 2026 harness model; the firewall grommet from the engine side |

| Frame | Dash panel | Steering wheel | Paddle shifter | Gear actuator |
|---|---|---|---|---|
| ![](renders/sub_frame.png) | ![](renders/sub_dash.png) | ![](renders/sub_steering_wheel.png) | ![](renders/sub_shifter.png) | ![](renders/sub_gear_actuator.png) |

## How the display meshes were recovered

1. **The archive was fine.** Every file in the RAR tested OK. The "error" came from opening the assembly: missing
   Toolbox fasteners, the missing E-stop parts, and in-context references to folders that no longer exist.
2. **File format.** The files are SolidWorks 2016 (file format 9000, Parasolid 28.0). Since 2015 a SolidWorks file is
   a set of named sections, each raw-deflate compressed, so the sections can be read without SolidWorks.
3. **Tessellation.** Each part file keeps the shaded display tessellation SolidWorks last drew. That cache was
   decoded and the vertices welded, giving one mesh per part.
4. **Assembly.** Each part was placed with the transforms stored in the assembly's component-instance tree, and
   colours were taken from assembly colour overrides or sampled from the part's preview image.
5. **Validation.** The "TSR" lettering on the steering wheel reads correctly; the whole-car render matches
   SolidWorks' own stored preview; the chassis is about 2.34 m long; and the triangle count (597k) is close to the
   top assembly's own cache (625k), the gap matching the missing fasteners, E-stop and four parts with no cached
   mesh.

## Licence

The renders and previews are under **CC-BY-4.0** (credit: Team SHARK Racing, University of Moratuwa). Vendor parts
seen in the whole-car renders (Haltech ECU, igniter and wideband boxes, Tilton master cylinders, Bosch sensors, the
Yamaha engine, the Adafruit displays and NeoPixel strips, switches, the wheel quick-release) remain the property of
their owners. See the top-level [`LICENSE`](../LICENSE).
