# CAD: DI-MORA P2 recovered meshes

The car's CAD was a SolidWorks 2016 "final assembly" pack (`Chassis_ColumnMount.SLDASM`, about 120 part and
assembly files, last saved 17 January 2018). In 2026 the pack no longer opened cleanly: Pack and Go had left out
the Toolbox fasteners, and the E-stop's two parts were virtual components that pointed into a temporary folder.
Two recoveries live here:

1. **Exact geometry (STEP).** The pack was imported into Onshape (which regenerates SolidWorks 2016 files without
   needing SolidWorks), and the top assembly was exported as STEP AP242: 142 products, 294 solid bodies. SolidCraft
   converted that STEP to GLB and rendered it. This is the version to use for anything dimensional.
2. **Display meshes, recovered without any CAD tool**, by decoding the tessellation SolidWorks caches inside each part
   and placing the parts with the assembly's own transforms. Kept because it was done first and gives per-subassembly
   files; it is an approximation.

| Exact (STEP, rendered with SolidCraft) | Display-mesh recovery |
|---|---|
| ![Car from STEP, iso](renders/exact_iso.png) | ![Car mesh, iso](renders/car_iso.png) |

Missing from both: the Toolbox fasteners and the E-stop body/button (not in the archive). In the STEP-based GLB the
seat, coil holders, coils, casing, shifter lid, NeoPixel strip and dash outer shell, which were see-through in the
original, are recoloured opaque grey.

## Contents

| Path | What | Origin of the geometry |
|---|---|---|
| `step/DI-MORA_P2_Chassis_ColumnMount.step.zip` | **Whole car as STEP AP242**, exact B-rep, millimetres (41.5 MB unzipped), exported from Onshape | Team design **plus vendor models** (see below) |
| `mesh/DI-MORA_P2_exact.glb` | Whole car from the STEP via SolidCraft, simplified to about 3 % of the triangles and quantised for the web (4.2 MB), metres, Y up | as above |
| `renders/exact_*.png` | SolidCraft renders of the STEP (iso, left, top, front) | - |
| `mesh/Chassis_ColumnMount.glb` | Whole car, 79 part instances, about 597k triangles, metres, Y up, approximate colours (9.7 MB) | Team design **plus vendor models** (see below) |
| `mesh/Chassis_ColumnMount.stl.zip` | Same model merged into one binary STL, millimetres (29 MB unzipped) | as above |
| `mesh/Chassis_ColumnMount_instances.csv` | Every component instance with its status (ok / missing / suppressed / hidden / no mesh) | - |
| `mesh/subassemblies/frame.{glb,stl}` | 4130 tube space frame (`chassis 5.8`), in car coordinates | team |
| `mesh/subassemblies/dash.{glb,stl}` | Dash panel: top plate, base plate, outer shell | team |
| `mesh/subassemblies/steering_wheel.{glb,stl}` | Steering-wheel plate, grips, mount, spacers and paddle-shifter housings and levers | team |
| `mesh/subassemblies/shifter.{glb,stl}` | Paddle-shifter housing, lid and levers | team |
| `mesh/subassemblies/gear_actuator.{glb,stl}` | Double-acting solenoid gear actuator (`GearActuatorASS2`): coil holders, coils, plungers, plunger rods, end caps, casing, mounting bracket | team |
| `renders/car_*.png` | Whole-car renders (iso, front, back, left, right, top) | - |
| `renders/sub_*.png` | Renders of the subassembly meshes above; `*_as_assembled.png` show the dash and wheel with their bought-in components | - |
| `renders/solidworks-previews/` | The preview images SolidWorks had stored inside the original files | - |
| `harness/DI-MORA_P2_harness.sc`, `step/DI-MORA_P2_harness.step.zip` | **Wiring harness (2026 model)**: firewall with its one grommet and the nine sub-harnesses as SolidCraft components (3D route sketches along the frame tubes, swept bundles with true-arc bends, cable ties, connector bodies), and the same solids as STEP (zipped), in the car frame. See `harness/README.md`, "3D model" | 2026, from `harness/tools/harness3d.py` |
| `harness/batch/*.json` | SolidCraft batch files that build the harness model (run after inserting the car STEP) | generated |
| `mesh/DI-MORA_P2_harness.glb`, `mesh/DI-MORA_P2_exact_with_harness.glb` | Harness alone, and the exact-car GLB with the harness added (`scripts/harness_glb.py`) | 2026 |
| `renders/harness_*.png` | SolidCraft renders of the car with the harness; the firewall grommet from the engine side | - |
| `scripts/extract_subassembly.py` | Cuts named parts out of a GLB into a new GLB + STL (used to make `mesh/subassemblies/`) | - |
| `viewer.html` | 3D viewer for all of the above | - |

| Frame | Dash panel | Steering wheel | Paddle shifter | Gear actuator |
|---|---|---|---|---|
| ![](renders/sub_frame.png) | ![](renders/sub_dash.png) | ![](renders/sub_steering_wheel.png) | ![](renders/sub_shifter.png) | ![](renders/sub_gear_actuator.png) |

## Viewing

Browsers do not load GLB files from `file://`, so serve this folder over HTTP:

```
cd cad
python3 -m http.server 8000
# open http://localhost:8000/viewer.html
```

The viewer uses Google's `<model-viewer>` web component from a CDN. Any glTF viewer (Blender, the Windows 3D Viewer,
https://gltf-viewer.donmccurdy.com/) also opens the GLB files directly, and the STL files open in any slicer.

## How the meshes were recovered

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
   mesh. 80 of 95 parts import as closed solids; 15 (including the chassis, seat and engine) are open shells, which
   is fine for viewing but not for 3D printing as-is.

### Limits

* Display meshes, not exact B-rep: curved surfaces are faceted and there are no features or dimensions.
* Missing from the car: Toolbox fasteners, the E-stop, the spline rod, ignition coils, alternator wire and one
  column-mount bracket (no cached mesh).
* Colours are approximate (the frame comes out grey; the real frame was red).
* STEP or exact geometry needs SolidWorks 2016 or newer, or a CAD service that imports SolidWorks/Parasolid files.

## What is not here, and why

* **The original SolidWorks (`.SLDPRT`/`.SLDASM`) and Parasolid files.** They embed personal file-system paths and
  user names, and they contain vendor geometry that cannot be redistributed.
* **Separate meshes of vendor models**: Haltech ECU, igniter and wideband boxes; Tilton master cylinders and Bosch
  sensors in the pedal box; the Adafruit 7-segment display, NeoPixel strips, OLED and gear digit; the Yamaha engine;
  E-stop, push buttons, toggle switches, micro-switches, the IC184 and PB-2P-MPBS parts; the wheel quick-release and
  fasteners. The pedal box, intake, drivetrain and dry-sump pump are also left out as separate meshes (vendor-heavy or
  not part of the electrical work).
* **In the whole-car GLB/STL these vendor models are still present**, because they are baked into the one recovered
  assembly. They are there only as low-fidelity context (cached display meshes, approximate colours) and are not
  licensed for reuse by this repository.

## Licence

The team-designed meshes (`mesh/subassemblies/`) are hardware design files and are released under
**CERN-OHL-P-2.0**; the renders and previews are under **CC-BY-4.0** (credit: Team SHARK Racing, University of
Moratuwa); `scripts/` is MIT. Vendor geometry in the whole-car model remains the property of its owners. See the
top-level [`LICENSE`](../LICENSE).
