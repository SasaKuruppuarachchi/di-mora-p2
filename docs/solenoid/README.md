# Solenoid clutch and gear actuators (2017-18)

DI-MORA P2 shifted with custom electromagnetic solenoids: a single-acting **clutch** solenoid and a double-acting
**gear** solenoid on the Yamaha MT-07 shift shaft, driven from the steering-wheel paddles through the gear control
unit (see [`../architecture.md`](../architecture.md)). This folder holds what survives of the design: the trade
study, the first-iteration coil calculation (reproduced in [`coil_calc.py`](coil_calc.py)), and the Ansoft Maxwell
results. Renders of the solenoid CAD are in [`../../cad/renders/`](../../cad/renders/) (`sub_gear_actuator.png`); the CAD
itself is kept private. The driver electronics were not
recovered.

## Why solenoids

| Year | Clutch | Gear |
|---|---|---|
| 2016 car | manual | solenoid |
| 2017 car | pneumatic | pneumatic |
| 2018 (DI-MORA P2) | **custom solenoid** | **custom solenoid** |

The pneumatic system "has reliability issues, and for the clutch a mechanical sub-system must be used for the
launch" (2018 report). The clutch and gear loads and displacements were measured with a load cell: the shift needed
about **230 N through a 5 cm lever arm**.

### Trade study: off-the-shelf linear actuators

Ten electric linear actuators were compared ([`actuator_trade_study.csv`](actuator_trade_study.csv), transcribed from
Table 4 of the 2018 report). *Effective speed* is the rated speed scaled by how far the actuator's peak load exceeds
the 230 N requirement (speed x peak load / 230 N; this reproduces every value in the table). The short-listed
PA-04-2-100 still gave about **0.33 s** of clutch lag at 2.09 kg; the fastest option (SDA263, about 0.11 s) weighed
**4 kg**.

![Trade study table (2018)](img/solenoid_linear_actuator_trade_study_table.png)

A morphological comparison of pneumatics, linear actuators and solenoids then selected solenoids.

## First-iteration coil (hand calculation)

The constraints were the power loss during a shift pulse (490 W) and the coil inner radius (18.5 mm). The spreadsheet
then gave the turns, layers, wire length, resistance and drive point:

![Coil properties calculation (2018, Table 5)](img/solenoid_coil_properties_calculation_table.png)

### Copper in the calculation, aluminium in the car

**The coils were wound with aluminium wire, but the 2018 table used copper values**: R' = 0.0333 ohm/m is the
resistance of copper AWG 20 (0.812 mm). Every electrical number in the table (R, I, ampere-turns, time constant and
the 299 N force) is therefore for a copper coil. `coil_calc.py` reproduces the table exactly in copper and then
recomputes it for aluminium:

```
python3 -I coil_calc.py          # text report
python3 -I coil_calc.py --json   # all cases as JSON
```

Results (20 C, bare conductor; output of the script):

| Case | Wire | R (ohm) | L (mH) | tau = L/R (ms) | Drive | I (A) | Power (W) | Ampere-turns | Force (N) | Wire mass (g) |
|---|---|---|---|---|---|---|---|---|---|---|
| **2018 calc, copper** | 0.812 mm Cu, 760 turns | 3.83 | 78.7 | 20.6 | 43.3 V | 11.3 | 490 | 8600 | 299 (recorded) | 533 |
| **Same coil, aluminium** | 0.812 mm Al, 760 turns | 6.27 | 78.7 | 12.5 | 43.3 V | 6.9 | 299 | 5250 | about 111 | 161 |
| Same coil, aluminium, same 490 W | 0.812 mm Al, 760 turns | 6.27 | 78.7 | 12.5 | 55.4 V | 8.8 | 490 | 6720 | about 182 | 161 |
| Aluminium AWG 18 | 1.024 mm Al, 760 turns, R2 36.2 mm | 4.48 | about 90 | about 20 | 43.3 V | 9.7 | 418 | 7340 | about 218 | 290 |
| Aluminium AWG 17 | 1.150 mm Al, 760 turns, R2 40.8 mm | 3.86 | about 98 | about 25 | 43.3 V | 11.2 | 486 | 8540 | about 295 | 397 |

How to read this:

* **Resistance** rises by the resistivity ratio, 2.826 / 1.724 = **1.64x** (EC-grade aluminium vs annealed copper).
* **Inductance** depends on the geometry and the turns, not on the metal, so the same coil keeps the recorded
  78.7 mH, and the **time constant falls** from 20.6 ms to about 12.5 ms. The coil current rises faster, but to a
  lower final value.
* At the same **43 V** drive the current, and so the ampere-turns, fall to 61 %. If the magnetic circuit is not
  saturated, force goes with (NI)^2, which gives about **111 N** instead of 299 N. Near saturation the real loss is
  smaller, so treat this as a pessimistic first-order estimate, not a Maxwell result.
* At constant voltage the ampere-turns depend only on the wire cross-section and the mean turn length, not on the
  number of turns. Getting the copper ampere-turns back in aluminium needs about 1.64x the wire area (AWG 17-18),
  which makes the coil 7-11 mm larger in outer radius.
* The trade-off is **mass**: the same coil in aluminium has about 370 g less conductor (161 g vs 533 g), out of a
  gear actuator of about 1.1 kg.
* Copper and aluminium both gain about 0.4 %/K of resistance, so a hot coil (100 C) loses roughly another quarter of
  its current at a fixed voltage.

Two 2018 values could not be re-derived and are carried over as recorded: **L = 78.684 mH** (no closed-form air-core
formula gives it; a Wheeler multilayer estimate is about 16 mH, so the recorded value presumably includes the iron
plunger and shield) and **F = 299 N**. The script states these assumptions in its header.

**Open point:** the wire gauge and turn count of the aluminium coils as wound are not recorded. The table above
assumes the 2018 geometry (0.812 mm, 760 turns) for the "same coil" rows.

## Simulation and optimisation (Ansoft Maxwell)

After the hand calculation the actuator was modelled in SolidWorks and analysed with Ansoft Maxwell magnetostatic FEM
and parametric sweeps. The variables were the plunger (length, radius, end profile, material), the outer shield
(thickness, material) and the coil (length, layers, turns, wire gauge, material). Findings, from the 2018 report:

* **Plunger material:** about 25 soft-magnetic materials were compared by stored energy; the report names
  "Vulcoflux 48", most likely VACOFLUX 48 (a cobalt-iron alloy).
* **Plunger length:** beyond the coil length the gain in energy is minimal, so plunger length = coil length.
* **Plunger radius:** a solid plunger with the smallest possible gap to the coil gives the most energy.
* **Shield:** 1020 steel (cost and availability), thickened only where the flux density is high, found through a
  reluctance model and repeated simulations.

### Clutch solenoid (1258.4 g)

| CAD (section) | Flux density (Maxwell) |
|---|---|
| ![Clutch CAD](img/solenoid_clutch_actuator_cad_section.jpg) | ![Clutch flux](img/solenoid_clutch_actuator_maxwell_flux_density.png) |

![Clutch force vs displacement](img/solenoid_clutch_actuator_force_vs_displacement.png)

About 1050 N at the closed position, 350-390 N over 1-12 mm of stroke, falling to about 305 N at 15 mm.

![Maxwell parametric sweeps: force vs ampere-turns and vs displacement](img/solenoid_maxwell_parametric_sweep_force_plots.png)

### Gear solenoid, design 1 (1015 g)

Double-acting, 145-310 N over +/-13 mm. It allowed clutch-less shifting but "has practical issues".

| CAD | Flux density | Force curve |
|---|---|---|
| ![Design 1 CAD](img/gear_actuator_design1_cad.png) | ![Design 1 flux](img/gear_actuator_design1_maxwell_flux.png) | ![Design 1 force](img/gear_actuator_design1_force_curve.png) |

### Gear solenoid, final design (1105 g)

About 215-250 N across most of +/-15 mm, rising to about 340 N at the ends. Mounted on the MT-07 shift shaft with a
lever.

| CAD | Flux density | Force curve |
|---|---|---|
| ![Final CAD](img/gear_actuator_final_cad.png) | ![Final flux](img/gear_actuator_final_maxwell_flux.png) | ![Final force](img/gear_actuator_final_force_curve.png) |

| Mounting on the engine (CAD) | Wound coils and housing (2018) |
|---|---|
| ![Mounting](img/gear_actuator_engine_mounting_cad.jpg) | ![Coils](img/gear_actuator_wound_coils_prototype_photo.jpg) |

Weights are from the early-2018 progress review, which also notes that "test unit manufacturing is in progress".

## Files

| File | What |
|---|---|
| `coil_calc.py` | Coil calculator: reproduces the 2018 copper table and recomputes it for aluminium (MIT) |
| `actuator_trade_study.csv` | Table 4 of the 2018 report, transcribed |
| `img/` | Figures from the 2018 report and progress review (CC-BY-4.0, Team SHARK Racing) |

Four optimisation charts in the 2018 report (plunger material, plunger length and plunger radius vs energy, and the
shield reluctance sketch) are not reproduced here because their origin could not be confirmed.
