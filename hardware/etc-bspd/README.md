# TSR ETC + BSPD: Electronic Throttle Control board (Team SHARK Racing, 2018)

This folder holds the recovered hardware design of the **Electronic Throttle Control (ETC) unit and its hard-wired
Brake System Plausibility Device (BSPD)**. Both were designed for **DI-MORA P2**, Team SHARK Racing's Formula Student
car (University of Moratuwa, Sri Lanka), which competed at FSUK 2018.

> **Status: archival.** This is the Altium project as it was last saved on **11 January 2018**. The schematic is
> complete. The PCB has all parts placed, but **it is not routed** (0 tracks, 0 vias, 153 open connections).
> A later routed revision was fabricated as **"TSR_ETCcontrol"** (photographed in April 2018, see below). That
> revision's design files were **not** found in the backup.

![Fabricated TSR_ETCcontrol board, April 2018](docs/img/2018-04_TSR_ETCcontrol_board.jpg)

*The fabricated board (later revision, April 2018): the Teensy 3.2 MCU at the top, the BSPD (trim pots, op-amps and
74LS logic) at the bottom. On this revision the throttle motor driver has moved off-board, to headers labelled `IBT2in`
and `IBT2out`.*

## What it does

The pedal no longer moves the throttle through a cable. Two pedal sensors (APPS1/APPS2) are read by a
**Teensy 3.2**, which drives the **Bosch DV-E5 (40 mm)** electronic throttle body through an H-bridge. The Teensy
closes the loop on the throttle body's two position sensors (TPS1/TPS2). The goals, from the 2018 design report:

* custom throttle maps per driver and per weather condition
* clutch-less (blipped) gear shifts
* a basis for launch control and traction control later

The competition rules allow a software-controlled throttle only if a **non-programmable** safety circuit sits
beside it. The **BSPD** on the same board watches the brake pressure signal (BSE) and both throttle position
signals. It uses only analogue comparators and discrete logic. If the driver brakes hard while the throttle is open,
the BSPD **latches** a shutdown output ("advanced shutdown"). That output stays latched until the power is cycled.
The Teensy has its own software "shutdown" output for plausibility faults it detects itself, such as APPS1/APPS2
disagreement.

```mermaid
flowchart LR
  APPS["Pedal sensors<br/>APPS1 / APPS2 (P1)"] --> MCU
  BSE["Brake pressure<br/>BSE (P2)"] --> MCU
  BSE --> BSPD
  TB_TPS["DV-E5 TPS1 / TPS2 (P3)"] --> MCU
  TB_TPS --> BSPD
  MCU["Teensy 3.2 (U1)<br/>control loop + software plausibility"] -->|"IN1 / IN2 / EN_A (PWM)"| HB["L298N H-bridge (IC1)<br/>+ 8x 1N5820 clamps"]
  HB -->|"motor +/- (P3)"| TB["Bosch DV-E5 throttle body"]
  HB -->|"current sense"| MCU
  MCU -->|SHUTDOWN| OR{{"diode OR<br/>D9 / D10"}}
  BSPD["BSPD (non-programmable)<br/>4x comparator, AND/OR, D-latch"] -->|ADVSHUTDOWN| OR
  OR --> SD["Shutdown header (P5)"]
  CAN["CAN bus + 12 V (P4)"] <--> XCVR["MCP2551 (U3)"] <--> MCU
  CAN -->|"12 V via LC filter"| PWR["LT1084-5 (U2): 5 V<br/>Teensy 3.3 V: sensors"]
```

The block-level circuit description is in [`docs/circuit-description.md`](docs/circuit-description.md).

## Repository layout

| Path | Contents |
|---|---|
| `hardware/altium/` | Original Altium Designer project, as last saved 10-11 Jan 2018: `TSR_ETC.PrjPcb`, `ETC_Main.SchDoc`, `ETC_BSPD.SchDoc`, `ETCMainWithBSPD.PcbDoc` |
| `hardware/kicad/` | KiCad 9 conversion: a root sheet plus two sub-sheets, the PCB, and the symbol library the import generated (see [conversion notes](docs/conversion-notes.md)) |
| `exports/schematic/` | Schematic as PDF, SVG and PNG (one image per sheet) |
| `exports/pcb/` | Layer SVGs (top, bottom, fab), a multi-page layer PDF, and 3D renders (bare board: the footprints have no 3D models) |
| `exports/bom/` | BOM (grouped and flat CSV), placement CSV, KiCad netlist |
| `docs/` | Circuit description, revision history, design-review notes, conversion notes, images |

Gerbers are **not** included on purpose. The recovered PCB is unrouted, so Gerbers made from it could not be used to
build a board.

## Schematics

| BSPD (`ETC_BSPD`) | ETC main board (`ETC_Main`) |
|---|---|
| ![BSPD](exports/schematic/sheet2_ETC_BSPD.png) | ![ETC main](exports/schematic/sheet3_ETC_Main.png) |

## PCB (placement stage, January 2018)

| KiCad 3D render (unrouted) | Routed version, from a 2018 progress-review slide |
|---|---|
| ![3D](exports/pcb/TSR_ETC_3d_top.png) | ![routed](docs/img/2018_routed_pcb_screenshot.png) |

The board is 129 x 88 mm, two layers, mostly through-hole. The BSPD is laid out in its own area at the bottom of the
board.

## Main components

| Function | Part |
|---|---|
| MCU | PJRC Teensy 3.2 (MK20DX256, Cortex-M4, 72 MHz) |
| Throttle body | Bosch DV-E5, 40 mm (dual TPS, DC motor) |
| H-bridge | ST L298N (both bridges in parallel), 8x 1N5820 Schottky clamps |
| CAN transceiver | Microchip MCP2551-I/SN |
| Regulator | LT1084CT-5 (5 V LDO); the sensors run from the Teensy's 3.3 V rail |
| BSPD comparators | 4x uA741CN |
| BSPD logic | SN74LS08 (AND), SN74LS32 (OR), SN74LS74 (D flip-flop latch) |
| Thresholds | 3x 10 kOhm trimmers (BSEREF, TPSREF1, TPSREF2) |

Full lists: [`exports/bom/TSR_ETC_bom_grouped.csv`](exports/bom/TSR_ETC_bom_grouped.csv).

## History and caveats

* [Revision history](docs/revision-history.md): from the first BSPD sketch (15 Sep 2017), through an SMD
  rail-to-rail op-amp version (Dec 2017), to the through-hole DIP version (9-10 Jan 2018) that was breadboard-tested
  and then fabricated.
* [Design-review notes](docs/design-review.md): problems found while reading the January 2018 schematic, for anyone
  who wants to rebuild it. Some may have been fixed in the fabricated revision, but there are no files to check
  against. **Do not use this design on a vehicle as-is.**

## Context

DI-MORA P2's electrical system was built around a Haltech Elite 1500 ECU and a Teensy-based, two-bus CAN network with
a main control board, the ETC unit, a custom dashboard, wheel/upright sensor boards and a solenoid gear-shift unit
(see [`docs/architecture.md`](../../docs/architecture.md) at the top of this repository). This folder covers only the
ETC/BSPD board. The tyre-temperature (AMG8833 Grid-EYE) prototype code is in
[`daq/legacy-2018/tyre-thermal/`](../../daq/legacy-2018/tyre-thermal/).

## Licence

The hardware design files in this folder (Altium originals, KiCad conversion, exports, BOM) are released under the
**CERN Open Hardware Licence v2, Permissive (CERN-OHL-P-2.0)**: see [`LICENSES/CERN-OHL-P-2.0.txt`](../../LICENSES/CERN-OHL-P-2.0.txt).
The documentation and images are under **CC-BY-4.0**. See the top-level [`LICENSE`](../../LICENSE) for the split.

Images in `docs/img/` come from Team SHARK Racing's 2018 progress-review slides and team photos
(credit: Team SHARK Racing, University of Moratuwa).

The two personal file-system paths that Altium had stored in `TSR_ETC.PrjPcb` and `ETCMainWithBSPD.PcbDoc` were
replaced in 2026 (a same-length substitution in the binary PCB file); nothing else in the originals was changed.

## Credits

Designed by Sasanka Kuruppuarachchi (Chief Electrical & Systems Engineer), Team SHARK Racing 2017-18,
University of Moratuwa.
