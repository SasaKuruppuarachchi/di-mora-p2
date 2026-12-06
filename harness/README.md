# DI-MORA P2 wiring harness: 2026 reconstruction

> **This is a reconstruction, not the original.** The 2018 wire-harness drawings of DI-MORA P2 (Team SHARK
> Racing, FSUK 2018) are lost (`docs/architecture.md`, "What was not recovered"). This folder is a new design,
> made in 2026 for the car as it is recorded in the 2018 CAD, the 2018 report and slides, and the 2026
> reconstructions of the boards in this repository. Every choice is listed in the [provenance table](#provenance)
> as a 2018 fact or a 2026 assumption. **Nothing here has been built or tested.** Haltech Elite 1500 pins come from
> Haltech's published wiring diagram; the Yamaha MT-07 parts' wire colours and terminals come from the 2014
> MT07A factory service manual (see [ECU side](#ecu-side-and-mt-07-sensors)).

Original harness design: K.A.S. (Sasanka) Kuruppuarachchi, Chief Electrical & Systems Engineer, Team SHARK
Racing, 2018.

## Contents

| What | Where |
|---|---|
| System diagrams (SVG, PDF, PNG) | [`schematic/1-power-distribution`](schematic/1-power-distribution.svg), [`2-shutdown-circuit`](schematic/2-shutdown-circuit.svg), [`3-can-topology`](schematic/3-can-topology.svg) |
| Harness drawings + per-harness BOM (WireViz 0.4.1) | [`wireviz/`](wireviz/): `<harness>.yml` (input), `.svg`/`.png` (drawing), `.bom.tsv`, `.html` |
| Routing on the car (top + side view) | [`img/harness-routing.svg`](img/harness-routing.svg) |
| 3D model in the car CAD (SolidCraft design, STEP, GLB) | [`../cad/harness/`](../cad/harness/), see [3D model](#3d-model) |
| Consolidated BOM | [`bom/harness-bom.tsv`](bom/harness-bom.tsv) |
| Wire gauge calculation, branch lengths | [`calc/wire-gauge.tsv`](calc/wire-gauge.tsv), [`calc/branch-lengths.tsv`](calc/branch-lengths.tsv) |
| Fuse/relay box as a "board" | [`fuse-relay-box/connectors.yaml`](fuse-relay-box/connectors.yaml) |
| ECU pins used (Haltech connector A/B pins) | [`ecu/haltech-elite-1500.yaml`](ecu/haltech-elite-1500.yaml) |
| Consistency check | [`check.py`](check.py), last result in [`check-report.txt`](check-report.txt) |
| Sources of all the above | [`tools/`](tools/): `defs.py` (the harness), `geometry.py` (positions), `fusebox.py`, `build.sh` |

Regenerate everything with `harness/tools/build.sh` (python3 + PyYAML locally; docker image built from
[`tools/Dockerfile`](tools/Dockerfile) for WireViz 0.4.1, graphviz, matplotlib and rsvg-convert). Edit
`tools/defs.py`, never the generated YAML. CI: [`.github/workflows/harness.yml`](../.github/workflows/harness.yml)
regenerates the YAML, fails if it differs from the committed files, renders it with WireViz and runs `check.py`.

## Overview

![Harness routing](img/harness-routing.png)

Nine sub-harnesses. Designators that appear in two harnesses are one mating pair (inline Deutsch connector) or a
shared stud.

| Harness | Location | Connectors | Cables | Wires | Wire length m |
|---|---|---|---|---|---|
| [`main`](wireviz/main.svg) | electronics bay (under the seat) and engine bay | 26 | 21 | 32 | 30.1 |
| [`ecu`](wireviz/ecu.svg) | electronics bay, through the firewall grommet at the main hoop, engine bay | 36 | 31 | 66 | 45.1 |
| [`chassis-front`](wireviz/chassis-front.svg) | cockpit floor, front-hoop side tube, pedal box, dash | 34 | 29 | 96 | 91.6 |
| [`steering-wheel`](wireviz/steering-wheel.svg) | steering wheel and column | 10 | 3 | 18 | 7.2 |
| [`rear-gear`](wireviz/rear-gear.svg) | engine bay left side, main-hoop bracing, rear suspension box | 19 | 13 | 42 | 26.4 |
| [`corner-fl`](wireviz/corner-fl.svg) | FL upright and wishbones | 11 | 6 | 23 | 13.1 |
| [`corner-fr`](wireviz/corner-fr.svg) | FR upright and wishbones | 11 | 6 | 23 | 13.1 |
| [`corner-rl`](wireviz/corner-rl.svg) | RL upright and wishbones | 11 | 6 | 23 | 13.1 |
| [`corner-rr`](wireviz/corner-rr.svg) | RR upright and wishbones | 10 | 5 | 19 | 10.5 |

| Interface | Type | Between | Carries |
|---|---|---|---|
| FB-A | DT04-08PA / DT06-08SA | fuse box - `ecu` | ECU power, IGN/INJ/WB 12 V (from K1), K2/K3 coil low sides, ground |
| FB-B | DT04-12PB / DT06-12SB | fuse box - `main` | fuel pump, fan, brake light, starter-relay coil, shutdown circuit (rear part), K_ALT coil |
| FB-C | DT04-12PC / DT06-12SC | fuse box - `chassis-front` | shutdown circuit (front part), ETC logic, IBT-2 power, dash power, brake-light switch, start button |
| FB-D | DTP04-4P / DTP06-4S | fuse box - `rear-gear` | 12->48 V boost input (25 A), GCU logic 12 V |
| S1-S6 | M5/M6 studs | fuse box - `main`, `ecu` | B+MAIN, star ground, power board J1/J2/J3, rectifier |
| XFW1 | DTM 12, inline just behind the firewall grommet (engine side) | `chassis-front` - `rear-gear` | CAN1 backbone (4 wires), GCU paddle lines (dash J3 -> GCU J2), screen |
| XFL, XFR, XRL, XRR | DTM 8 | chassis harness - `corner-xx` | CAN1 in (1-4) and back out (5-8) through the wheel board |
| XSW | DTM 12 at the column | `chassis-front` - `steering-wheel` | wheel lines = dash J2 pinout, pin 11 screen |
| XEA | DTM 2 | `chassis-front` - `ecu` | TPS1 tap for the ECU |
| XEG | DTM 2, inline just behind the firewall grommet (engine side) | `rear-gear` - `ecu` | GCU ignition-cut opto (collector, emitter) |

**One hole in the firewall.** Every cable between the driver cell and the engine bay (18 cables in four looms:
`main`, `ecu`, `chassis-front`, `rear-gear`) passes through a single rubber grommet in the firewall on the car's
centreline just above the floor tube (route node `FW`). The grommet's bore is sized to the four looms packed 2 x 2
(about 35 mm, so a 37 mm hole in the panel and a 45 mm grommet flange). The two inline connectors that cross from the
cockpit side to the engine side (XFW1, XEG) sit just behind the grommet (`FWX`), so no connector has to pass
through the panel and the panel has no bulkhead cut-outs.

## Power distribution

![Power distribution](schematic/1-power-distribution.png)

* **Battery and master switch.** Battery + goes to the LV master switch (LVMS) on the right side of the main
  hoop. All battery current, including cranking, passes the LVMS. After the LVMS: the starter relay (6 AWG,
  unfused, short and double-insulated, the usual practice for starter cables) and the 50 A main fuse MF1 to the
  fuse/relay box bus B+MAIN (8 AWG). Battery - goes to the engine block (6 AWG, starter return) and to the star
  ground stud S2 in the fuse box (8 AWG); the frame is bonded to S2 (10 AWG).
* **Alternator.** Stator -> MT-07 regulator/rectifier -> F_ALT 30 A -> K_ALT (normally closed) -> power board J2.
  The power board measures the alternator current (ACS713 #1), joins it to the battery node (J1 <- F01 30 A <-
  B+MAIN), and measures what leaves through VLOAD (ACS713 #2, TOT_CURRENT). Because the rectifier output is on the
  switched side, the LVMS also disconnects the alternator. The main board can open K_ALT (ALT_CUT, power board J5)
  to shed the alternator load, the 2018 "advanced power management" idea (TSR p.43).
* **ENG bus.** Power board J3 (VLOAD, 15 A fuse on the board) returns to the fuse box as the ENG bus, so
  TOT_CURRENT measures the whole engine-management load. It feeds the ECU (F11) and the main relay K1. K1's
  output ENG_RUN feeds the fuel pump (via K2, ECU-controlled), igniter and coils, injectors, the wideband and the
  start circuit. **K1's coil is the end of the shutdown circuit.**
* **Everything else** hangs on B+MAIN with its own fuse: fan (K3, ECU-controlled), throttle-motor bridge (K5,
  coil on ENG_RUN, so the throttle motor is dead when the shutdown circuit is open and the spring closes the
  plate), the 12->48 V boost for the gear solenoids, brake light, shutdown circuit, dash, GCU and ETC logic.
* **48 V for the shifter.** A 500 W-class 12->48 V boost module next to the GCU (2018: "500W Boost 48V @ 10A")
  feeds GCU J5 (XT30, < 0.5 m, 16 AWG). Coils are switched to ground on the GCU; the gear actuator connector
  carries 48 V on two pins and the two coil returns, in 16 AWG twisted pairs, orange sleeve.
* **Node supplies.** The main board's 12V_NODES (1.1 A PTC) feeds only the four wheel boards through the CAN1
  backbone. Dash (1.6 A worst case), ETC (0.4 A) and GCU (0.5 A) each have a fuse-box fuse, because together they
  would exceed the PTC.

### Fuses

| Fuse | Rating | From | Feeds | Design current | Wire |
|---|---|---|---|---|---|
| MF1 | 50 A MIDI | LVMS out (B+SW) | main bus B+MAIN (fuse box stud S1) | 40 A | 8 AWG |
| F01 | 30 A ATO | B+MAIN | power board J1 battery node (VBAT_RAW, stud S3) | 25 A | 12 AWG |
| F_ALT | 30 A ATO | rectifier B+ (stud S4) | K_ALT (NC) -> power board J2 ALT_IN (stud S5) | 25 A | 12 AWG |
| F02 | 10 A ATO | B+MAIN | K3 -> radiator fan (FB-B3) | 8 A | 16 AWG |
| F03 | 10 A ATO | B+MAIN | K5 -> IBT-2 throttle motor bridge (FB-C5) | 5 A | 18 AWG |
| F04 | 25 A ATO | B+MAIN | 12->48 V boost module for the gear solenoids (FB-D1) | 18 A | 12 AWG |
| F05 | 5 A ATO | B+MAIN | brake light via pressure switch (FB-C9 -> FB-C10 -> FB-B5) | 0.5 A | 20 AWG |
| F06 | 3 A ATO | B+MAIN | shutdown circuit (SDC_1, FB-B8) -> K1 coil | 0.3 A | 20 AWG |
| F07 | 5 A ATO | B+MAIN | spare | 0 A | - |
| F08 | 3 A ATO | B+MAIN | dashboard J1 (FB-C7) | 1.6 A | 18 AWG |
| F09 | 2 A ATO | B+MAIN | gear-shift controller logic J1.4 (FB-D3) | 0.5 A | 14 AWG |
| F10 | 1 A ATO | B+MAIN | ETC + BSPD logic J1.4 (FB-C3) | 0.4 A | 20 AWG |
| PB-F1 | 15 A ATO on the power board | power board VLOAD (after TOT_CURRENT) | ENG bus (fuse box stud S6) | 10 A | 14 AWG |
| F11 | 5 A ATO | ENG bus | ECU main power (FB-A1) | 1.0 A | 18 AWG |
| F12 | 10 A ATO | ENG_RUN (K1) | K2 -> fuel pump (FB-B1) | 5 A | 16 AWG |
| F13 | 10 A ATO | ENG_RUN (K1) | igniter + 2 coils (FB-A2) | 4 A | 18 AWG |
| F14 | 5 A ATO | ENG_RUN (K1) | 2 injectors (FB-A3) | 2 A | 20 AWG |
| F15 | 5 A ATO | ENG_RUN (K1) | wideband controller + LSU heater (FB-A4) | 2.5 A | 20 AWG |
| F16 | 5 A ATO | ENG_RUN (K1) | relay coils K2/K3/K4/K5, start button, starter-relay coil via K4 | 3.5 A | 18 AWG |

### Relays

| Relay | Part | Coil | Contact | Function |
|---|---|---|---|---|
| K1 | mini ISO 280, SPST-NO 30 A, coil 12 V ~150 mA, diode-suppressed | coil = end of the shutdown circuit (SDC_6) to GND | ENG bus -> ENG_RUN | main engine relay: ignition, injectors, fuel pump, wideband, start circuit, K5. Opens whenever any shutdown device opens |
| K2 | mini ISO 280, SPST-NO 20 A | coil + ENG_RUN (F16), coil - ECU DPO 'fuel pump' (FB-A5) | F12 -> FB-B1 | fuel pump |
| K3 | mini ISO 280, SPST-NO 20 A | coil + B+MAIN (F02 side), coil - ECU DPO 'fan' (FB-A6) | F02 -> FB-B3 | radiator fan (runs on with the LVMS on) |
| K4 | micro ISO 280, SPST-NO 20 A | coil + START_RET (dash start button fed from F16), coil - GND | F16 -> FB-B7 | starter-relay coil. Fed from ENG_RUN, so the engine cannot be cranked with the shutdown circuit open |
| K5 | mini ISO 280, SPST-NO 20 A | coil + ENG_RUN, coil - GND | F03 -> FB-C5 | IBT-2 bridge supply: throttle motor unpowered (spring closes the plate) when the shutdown circuit is open |
| K_ALT | mini ISO 280, SPDT 30/20 A, NC contact used | coil from power board J5 (12VFIL / RELAY_K, ALT_CUT) | F_ALT -> 87a -> S5 | alternator cut: energised = alternator disconnected from the power board (load shedding, TSR p.43) |

## Shutdown circuit

![Shutdown circuit](schematic/2-shutdown-circuit.png)

F06 (3 A) -> side shutdown button -> inertia switch -> cockpit shutdown button (the dash E-stop) -> brake
over-travel switch -> ETC J6 (BSPD relay and ETC-MCU relay, in series on the ETC board) -> K1 coil -> ground.

How this matches the intent of the Formula Student rules (paraphrased; check the article numbers of the rule
edition you build to):

* **One series loop that stops the engine.** Opening any device in the loop removes power from ignition,
  injectors and fuel pump. Here the loop carries K1's coil current and K1 carries the ignition, injector and
  pump current; the start circuit and the throttle-motor bridge also hang on ENG_RUN, so nothing can crank the
  engine or open the throttle while the loop is open.
* **Master switch.** One switch that kills the whole LV system, alternator included, with a removable key,
  reachable from the outside at the main hoop. Here: the LVMS ahead of everything; the rectifier is on its
  switched side.
* **Shutdown buttons.** One the belted driver can reach (dash E-stop) and one outside the car (right side of the
  main hoop, next to the LVMS). Both are normally-closed contacts wired directly, not read by software.
* **Inertia switch.** Opens the loop in a crash; mounted rigidly to the frame in the electronics bay.
* **Brake over-travel switch.** Opens the loop if the pedal travels past its normal range (brake failure);
  non-self-resetting.
* **BSPD.** A non-programmable circuit that latches when hard braking and open throttle happen together and opens
  the loop until power is cycled. 2018 design: analogue comparators + 74LS74 latch on the ETC board
  (`hardware/etc-bspd/`). In 2018 its output was a logic line ("Advanced Shutdown": throttle closed and fuel pump
  cut through the ECU for 1 s). The 2026 ETC board puts a relay contact in the loop instead (rev-2026 J6), which
  is what this harness wires.
* **ETC plausibility.** The ETC MCU's plausibility check (APPS1/APPS2, TPS) also opens the loop through the second
  relay on J6. The dash only *reads* the loop state (J4, through a 0.5 A in-line fuse); no programmable device can
  close it.
* **Brake light** is on B+MAIN, switched by a hydraulic pressure switch, so it works with the engine stopped.

## CAN topology

![CAN topology](schematic/3-can-topology.png)

* **CAN0** (1 Mbit/s, pinmap): main board J1 (120 R on JP1) -> ECU stub 0.15 m -> wideband stub 0.15 m -> TERM0
  (120 R in a DTM04-2P plug). The main board only listens. Twisted pair, 22 AWG, 40 twists/m. **Assumption:** the
  CAD's "HaltechWB" is a CAN wideband (Haltech WB1 type), so CAN0 gets a third node. The pinmap's intent (only
  engine-critical traffic on CAN0) is kept. If the controller is analogue, wire it to a spare AVI and drop the
  stub. If the ECU or the wideband has termination switched on, remove TERM0 (measure 60 R between CANH and CANL
  with power off).
* **CAN1** (500 kbit/s): one linear backbone of 2 twisted pairs (CAN_L/CAN_H and GND/12V_NODES): main board J2
  (end, 120 R on JP2) -> dash tee -> FR -> FL -> ETC tee -> XFW1 (through the firewall grommet) -> GCU tee -> RL -> RR (end, 120 R jumper
  on the RR wheel board). The wheel boards are daisy-chained through their J1/J2 (the bus goes out to the upright
  and back through the DTM-8 corner connector), so they add no stubs. Stubs: dash 0.30 m, ETC 0.25 m, GCU 0.15 m.
  Total backbone about 10 m including the corner loops.
* Every CAN node connector and every inline CAN connector uses the 2018 pinout 1 CAN_L, 2 CAN_H, 3 GND, 4 +12 V
  (TSR Fig.17 P4/P5, `daq/spec/pinmap.yaml`).

## Wire gauge

Method, for every power-carrying cable (`tools/build.py`, results in `calc/wire-gauge.tsv`):

1. **Fuse protects the wire:** fuse rating <= design ampacity of the gauge.
2. **Current:** design current <= design ampacity.
3. **Voltage drop:** dV = I x 2L x R'(60 C) <= 3 % of 12 V (0.36 V), with L the harness length from the CAD
   estimate and 2L for supply plus return. Cranking is checked as one series path (battery + -> LVMS -> starter
   relay -> starter, return starter -> battery -) against 8 % (0.96 V).

Design ampacity (2026 choice): about 60 % of the single-wire free-air rating of 150 C ETFE wire, for bundles of up
to ~15 wires at 60 C. R' at 20 C x 1.16 for 60 C.

| AWG | 6 | 8 | 10 | 12 | 14 | 16 | 18 | 20 | 22 | 24 |
|---|---|---|---|---|---|---|---|---|---|---|
| R' 20 C (mOhm/m) | 1.30 | 2.06 | 3.28 | 5.21 | 8.28 | 13.2 | 21.0 | 33.3 | 52.9 | 84.2 |
| design ampacity (A) | 75 | 55 | 40 | 30 | 22 | 17 | 13 | 10 | 7 | 4.5 |

Signal wires are 22 AWG (24 AWG for the short I2C legs at the uprights and inside the steering wheel), the smallest
that is robust in a car harness and fits DTM (20-24 AWG) and Micro-Fit (20-24 AWG) crimps.

| Harness | Cable | Circuit | Fuse A | AWG | I design A | Ampacity A | Length m | Drop V | Drop % | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| main | W01 | starter (unfused, short, double-insulated) |  | 6 | 150 | 75 | 1.30 | 0.294 | 2.45 | see path total |
| main | W02 | starter |  | 6 | 150 | 75 | 0.25 | 0.057 | 0.47 | see path total |
| main | W03 | starter |  | 6 | 150 | 75 | 1.05 | 0.238 | 1.98 | see path total |
| main | W04 | starter return |  | 6 | 150 | 75 | 1.10 | 0.249 | 2.07 | see path total |
| main | W05 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.75 | 0.143 | 1.19 | OK |
| main | W06 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.25 | 0.048 | 0.40 | OK |
| main | W07 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.55 | 0.105 | 0.88 | OK |
| main | W08 | bond |  | 10 | 0 | 40 | 0.35 | 0.000 | 0.00 | OK |
| main | W10 | F01 30 A | 30.0 | 12 | 25 | 30 | 0.90 | 0.272 | 2.27 | OK |
| main | W11 | F_ALT 30 A | 30.0 | 12 | 25 | 30 | 0.90 | 0.272 | 2.27 | OK |
| main | W12 | PB F1 15 A | 15.0 | 14 | 10 | 22 | 0.90 | 0.173 | 1.44 | OK |
| main | W13 | PB internal |  | 20 | 0.25 | 10 | 0.90 | 0.017 | 0.14 | OK |
| main | W14 | F_ALT 30 A | 30.0 | 12 | 25 | 30 | 0.40 | 0.121 | 1.01 | OK |
| main | W15 | stator (unfused AC) |  | 14 | 17 | 22 | 1.05 | 0.343 | 2.86 | OK |
| main | W16 | F12 10 A | 10.0 | 16 | 5 | 17 | 0.90 | 0.138 | 1.15 | OK |
| main | W17 | F02 10 A | 10.0 | 16 | 8 | 17 | 1.30 | 0.318 | 2.65 | OK |
| main | W18 | F05 5 A | 5.0 | 20 | 0.5 | 10 | 1.25 | 0.048 | 0.40 | OK |
| main | W19 | F16 5 A | 5.0 | 18 | 3 | 13 | 0.90 | 0.132 | 1.10 | OK |
| main | W20 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.25 | 0.029 | 0.24 | OK |
| main | W21 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.45 | 0.034 | 0.28 | OK |
| main | W22 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 0.35 | 0.008 | 0.07 | OK |
| ecu | E01 | F11 5 A | 5.0 | 18 | 1.0 | 13 | 0.25 | 0.012 | 0.10 | OK |
| ecu | E27 | F16 5 A (relay coils) | 5.0 | 22 | 0.2 | 7 | 0.25 | 0.006 | 0.05 | OK |
| ecu | E02 | ECU ground |  | 16 | 2 | 17 | 0.25 | 0.015 | 0.13 | OK |
| ecu | E03 | FB-A GND |  | 18 | 2 | 13 | 0.25 | 0.024 | 0.20 | OK |
| ecu | E04 | FB-A GND |  | 18 | 2 | 13 | 0.45 | 0.044 | 0.37 | OK |
| ecu | E28 | F15 5 A | 5.0 | 20 | 2.5 | 10 | 0.35 | 0.068 | 0.56 | OK |
| ecu | E05 | F13 10 A | 10.0 | 18 | 4 | 13 | 0.45 | 0.088 | 0.73 | OK |
| ecu | E29 | F13 10 A | 10.0 | 18 | 0.5 | 13 | 0.15 | 0.004 | 0.03 | OK |
| ecu | E07 | F13 10 A | 10.0 | 18 | 4 | 13 | 1.55 | 0.302 | 2.52 | OK |
| ecu | E08 | F13 10 A | 10.0 | 18 | 2 | 13 | 0.25 | 0.024 | 0.20 | OK |
| ecu | E09 | F14 5 A | 5.0 | 20 | 2 | 10 | 1.30 | 0.201 | 1.67 | OK |
| ecu | E10 | F14 5 A | 5.0 | 20 | 1 | 10 | 0.20 | 0.015 | 0.13 | OK |
| ecu | E26 | F15 5 A (heater) | 5.0 | 20 | 2.5 | 10 | 0.75 | 0.145 | 1.21 | OK |
| chassis-front | C10 | MB PTC 1.1 A | 1.1 | 22 | 0.5 | 7 | 1.10 | 0.068 | 0.56 | OK |
| chassis-front | C11 | MB PTC 1.1 A | 1.1 | 22 | 0.5 | 7 | 0.95 | 0.058 | 0.49 | OK |
| chassis-front | C12 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.65 | 0.032 | 0.27 | OK |
| chassis-front | C13 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.55 | 0.020 | 0.17 | OK |
| chassis-front | C14 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.95 | 0.035 | 0.29 | OK |
| chassis-front | C17 | F10 1 A | 1.0 | 20 | 0.4 | 10 | 1.00 | 0.031 | 0.26 | OK |
| chassis-front | C18 | F08 3 A | 3.0 | 18 | 1.6 | 13 | 1.75 | 0.136 | 1.14 | OK |
| chassis-front | C19 | F03 10 A | 10.0 | 18 | 4 | 13 | 1.05 | 0.205 | 1.71 | OK |
| chassis-front | C21 | F03 10 A | 10.0 | 16 | 4 | 17 | 2.35 | 0.288 | 2.40 | OK |
| chassis-front | C27 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.70 | 0.039 | 0.33 | OK |
| chassis-front | C28 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 0.35 | 0.008 | 0.07 | OK |
| chassis-front | C29 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.90 | 0.044 | 0.37 | OK |
| chassis-front | C30 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.45 | 0.034 | 0.28 | OK |
| chassis-front | C31 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.35 | 0.031 | 0.26 | OK |
| chassis-front | C34 | F05 5 A | 5.0 | 20 | 0.5 | 10 | 2.10 | 0.081 | 0.68 | OK |
| chassis-front | C35 | F16 5 A | 5.0 | 20 | 0.2 | 10 | 1.75 | 0.027 | 0.23 | OK |
| rear-gear | R01 | F04 25 A | 25.0 | 12 | 18 | 30 | 1.25 | 0.272 | 2.27 | OK |
| rear-gear | R02 | GCU F1 15 A | 15.0 | 16 | 4 | 17 | 0.35 | 0.043 | 0.36 | OK |
| rear-gear | R03 | GCU F1 15 A | 15.0 | 16 | 3 | 17 | 0.55 | 0.051 | 0.42 | OK |
| rear-gear | R04 | F09 2 A | 2.0 | 14 | 0.5 | 22 | 1.35 | 0.013 | 0.11 | OK |
| rear-gear | R05 | F09 2 A | 2.0 | 20 | 0.5 | 10 | 0.15 | 0.006 | 0.05 | OK |
| rear-gear | R10 | MB PTC 1.1 A | 1.1 | 22 | 0.2 | 7 | 0.50 | 0.012 | 0.10 | OK |
| rear-gear | R11 | MB PTC 1.1 A | 1.1 | 22 | 0.2 | 7 | 1.10 | 0.027 | 0.23 | OK |
| rear-gear | R13 | MB PTC 1.1 A | 1.1 | 22 | 0.1 | 7 | 0.60 | 0.007 | 0.06 | OK |
| corner-fl | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.60 | 0.029 | 0.25 | OK |
| corner-fl | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.60 | 0.022 | 0.18 | OK |
| corner-fr | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.60 | 0.029 | 0.25 | OK |
| corner-fr | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.60 | 0.022 | 0.18 | OK |
| corner-rl | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.65 | 0.032 | 0.27 | OK |
| corner-rl | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.65 | 0.024 | 0.20 | OK |
| corner-rr | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.65 | 0.032 | 0.27 | OK |
| main | W01+W02+W03+W04 | starter path total (battery + > LVMS > relay > motor, return motor > battery -) |  | 6 | 150 | n/a (cranking) |  | 0.837 | 6.97 | OK |

## Connectors

| Where | Family | Why |
|---|---|---|
| Inline between sub-harnesses, sensors on the chassis | Deutsch DTM (size 20, 7.5 A, 20-24 AWG) | sealed, light, FS standard; CAN, sensors, signal bulkheads |
| Fuse box, power to loads (fan, pump, brake light, gear actuator) | Deutsch DT (size 16, 13 A, 14-20 AWG) | sealed, higher current |
| Boost feed (25 A) | Deutsch DTP (size 12, 25 A, 10-14 AWG) | current |
| PCBs (main, wheel, ETC, dash, GCU) | Molex Micro-Fit 3.0 (5 A, 20-24 AWG), as the boards define | the boards' own choice (connectors.yaml) |
| Power board | XT60 / XT30 | the board's own choice |
| GCU coils | Molex Mini-Fit Jr | the board's own choice (16 AWG) |
| Main/power board link | 2x5 IDC, 1.27 mm ribbon, 100 mm, inside the MCB enclosure | the boards' own choice |
| Battery, LVMS, MF1, starter, fuse-box studs | ring lugs M5-M8 | high current |
| ECU, igniter, wideband, MT-07 sensors and actuators | the parts' own connectors | ECU and wideband CAN pins from Haltech documents; MT-07 wires from the 2014 service manual; igniter pins to verify |

PCB connectors sit inside enclosures; the harness enters through glands with the Micro-Fit plugs on the end. All
CAN pairs are twisted; crank, wideband, TPS, APPS, BSE, gear position, paddle lines and the I2C legs are
screened, the screen grounded at the controller end only.

## ECU side and MT-07 sensors

The Haltech Elite 1500 connector pins are taken from Haltech's **"Elite 1500 Wiring Diagram"** (document
revision 3, 1 September 2015, premium harness HT-140904; published on Haltech's wiring-diagram downloads page,
a public copy is at <https://cdn.z1motorsports.com/upload/Elite_1500_Wiring_Diagram_V3.pdf>). The CAN pins also
match Haltech's "Elite Series CAN Communications" sheet (version 1.0: B23 CAN H, B24 CAN L, B11 12 V, B15 ground),
and the fixed-function pins match the A/B tables in Haltech's "Upgrading to Elite 2500 from Platinum Sport"
pinout sheet. `ecu/haltech-elite-1500.yaml` lists the 26 pins the car uses:

| Pin | Net | Function | Allocation |
|---|---|---|---|
| B11 | ECU_PWR | +12 V switched ECU supply | fixed |
| A13 | ECU_PWR | 12 V ignition input | fixed |
| A26 | INJ_12V | ECU injector power input (Haltech: required for the ECU to operate) | fixed |
| A10, A11 | GND | battery ground | fixed |
| B14, B15 | SENS_GND | signal ground (B14 crank cable screen, B15 trunk and flat-shift) | fixed |
| A9 | SENS_5V | +5 V sensor supply | fixed |
| A19, A20 | INJ1, INJ2 | injector 1, 2 | fixed |
| A3, A4 | IGN1_TRIG, IGN2_TRIG | ignition 1, 2 to the igniter | fixed |
| B1, B5 | CRANK_SIG, CRANK_NEG | trigger (+) and trigger (-): MT-07 crank VR pickup (gray to B1, black to B5), reluctor mode | fixed |
| B23, B24 | CAN0_H, CAN0_L | CAN | fixed |
| A14 | TPS1 | AVI 10 | Haltech recommended (TPS) |
| A15 | MAP_SIG | AVI 9 | Haltech recommended (MAP) |
| B4 | CLT_SIG | AVI 8 | Haltech recommended (coolant temperature) |
| B3 | IAT_SIG | AVI 7 | Haltech recommended (air temperature) |
| A24 | FPUMP_RLY_K | DPO 5 | Haltech recommended (fuel pump) |
| A16 | OILP_SIG | AVI 2 | 2026 choice |
| B20 | OILT_SIG | AVI 5 | 2026 choice (the diagram's oil-temperature example) |
| B19 | FAN_RLY_K | DPO 4 | 2026 choice (the diagram's thermofan example) |
| B7 | IGNCUT | SPI 4 as switch input (the Elite 1500 has no DPI) | 2026 choice |

The user-definable pins (AVI, SPI, DPO) must match the I/O assignment in the tune. A25 (DPO 6, ECR output) is not
used: F11 is switched upstream by the LVMS. A26 is fed from INJ_12V (F14, via splice S_INJP at the fuse box) and
A13 from the ECU feed (splice S_EPWR at the ECU), as the Haltech diagram requires; both were missing before the
pinout was checked. The wideband CAN connector WBC uses Haltech's DTM-4 CAN pinout (1 +12 V, 2 ground, 3 CAN H,
4 CAN L, from the CAN Communications sheet and the main-harness CAN connector on the Elite 1500 diagram); the WB1
quick start guide has no pin table of its own. The igniter model is not recorded, so its pins stay "verify" (the
note on IGNR gives the Haltech HPI4 pinout in case it is one). The 2018 CAD part `HaltechIgnighter` is only a
placeholder box (80 x 45 x 25 mm) and does not match the HPI4 (104 x 55 x 40 mm, retailer listing of Haltech's
specification), so the CAD cannot identify the model either.

The MT-07 parts follow the Yamaha MT07A 2014 factory service manual (chapter 8 circuit diagrams and component
checks; a copy is hosted publicly by a parts retailer, https://www.veloxracing.com/downloads/manuals/MT07%201XB.pdf).
It changed three 2026 assumptions:

* **Crank sensor:** a 2-wire variable-reluctance pickup (terminal 1 gray, 2 black, 228-342 ohm), not the Hall
  sensor in the 2017 notebook. It runs in a twisted, screened pair to trigger (+) B1 and trigger (-) B5; set the
  Haltech trigger to reluctor and check the polarity on the trigger scope.
* **No cam sensor:** the engine has no cylinder identification sensor, so the CAM connector and its cable are
  gone, home input B2 is unused, and the tune runs crank-only (wasted spark; batch or semi-sequential injection).
* **Gear position:** a 7-position switch with one wire per position, grounded in that position (1 Sb neutral,
  2 P 1st, 3 W 2nd, 4 Gy 3rd, 5 O 4th, 6 W/R 5th, 7 Y/W 6th). The neutral wire is the GCU's NSW input (the
  separate neutral-switch connector is gone). The six gear wires go through an inline potted resistor ladder
  (`GPLAD`: 649R, 1k54, 2k87, 4k99, 9k09, 19k6, 1 % 0.25 W) to GEAR_POS, and the GCU's 4.7k pull-up is fitted. The
  firmware's ratio table matches (gears 1-6: 0.119-0.721, ladder open: 0.872).

Wire colours on the other OEM parts: injectors R/L supply, R/B (#1) and G/B (#2) ECU side, no polarity, 12.0 ohm;
coils R/B +12 V (shared), O (#1) and Gy/R (#2) to the igniter, primary 1.19-1.61 ohm; coolant sensor 2-way NTC,
2510-2780 ohm at 20 C (use it for the Haltech calibration); stator 3 x white, phases interchangeable; regulator
R = B+, B = ground; starter relay (with the main fuse) R battery, B motor, coil R/W (+) and L/W (-). The OEM
couplers have no numbered pins in the circuit diagrams, so the harness names them by function and colour.

The ECU's throttle input is a tap of the DV-E5 TPS1 track (powered by the ETC board at 5 V); turn the ECU's AVI
pull-up off.

## Length estimate

Positions come from the exact STEP of the car (`cad/step`): the bounding box of each electrical part in
`cad_recovery/step_out/eval.json` (battery box, rectifier, fuse box, MCB enclosure, ETC box, ECU, igniter,
wideband, gear controller, dash, steering quick-release, pedal box with its Bosch TPS bodies, coils, alternator
wire, gear actuator), extracted by [`tools/extract_geometry.py`](tools/extract_geometry.py) into
`geometry/car_geometry.json` together with a chassis outline from the cached mesh. Parts that are not in the 2018
CAD (suspension, sensors, fuel tank, radiator, switches, boost module) are placed by estimate (`EST` in
[`tools/geometry.py`](tools/geometry.py)); the uprights use a 1525 mm wheelbase (front axle at the front
suspension box, rear axle at the differential) and 1200/1160 mm track.

Each cable has a route through these points (the electronics bay over the boxes, the floor rails, the front-hoop
side tube, past the pedal-tray crossmember, and the one firewall grommet at the main hoop). The 3D router
([`tools/route3d.py`](tools/route3d.py), see [3D model](#3d-model)) then lays every cable along the frame tubes
between its two ends. Cut length = **1.10 x the 3D path length + 0.10 m**, rounded up to 50 mm: +10 % for bends,
sag and service loops, +2 x 50 mm for breakouts. Cables the router does not lay (jumpers inside an enclosure)
keep the old estimate, 1.10 x the Manhattan length of their route + 0.10 m. A few lengths are fixed (stubs,
jumpers, the coiled steering-wheel lead). Expect +-15 %; check on the car with a string before cutting. Total
copper: about 290 m of wire in 120 cables (99 m of cut cable lengths; the earlier Manhattan estimate was 89 m).

## 3D model

![Harness in the car CAD](../cad/renders/harness_iso.png)

| Side view: the trunk along the left lower rail, through the grommet at the hoop base | Firewall from the engine side |
|---|---|
| ![Side view](../cad/renders/harness_firewall_side.png) | ![Firewall from the engine side](../cad/renders/harness_firewall_grommet.png) |

![Top view: the cockpit harness runs round the frame, clear of the seat and the driver's legs](../cad/renders/harness_top.png)

The harness is modelled in SolidCraft in the frame of the car's STEP (`cad/step`). It is laid out the way a loom
is built on a car: along the frame tubes and tied to them, clear of the driver. Three scripts do it:

1. [`tools/extract_tubes.py`](tools/extract_tubes.py) reads the exact car STEP and writes the centreline of every
   straight and bent section of the space frame (271 sections, 25.4 mm tube) to
   [`geometry/chassis_tubes.json`](geometry/chassis_tubes.json). It needs build123d; its output is committed.
2. [`tools/route3d.py`](tools/route3d.py) builds a routing graph and lays every cable in it, writing
   [`geometry/routes3d.json`](geometry/routes3d.json). Needs numpy, scipy and trimesh.
   * **Lanes:** one lane per tube section, running beside the tube 6 mm off its surface, on the side that is clear
     of the car's parts (every non-frame body of `cad/mesh/DI-MORA_P2_exact.glb`, sampled every 2 mm), of the
     other tubes and of the driver, preferring the inside of the frame. Main-hoop tubes take the driver side (the
     firewall is on the engine side). Floor tubes never get a lane underneath (that is the floor panel).
   * **Driver envelope:** the seat shell (its convex hull) plus boxes for the legs, the feet and the shoulders.
     No lane or jog may enter it.
   * **Joins:** short jog edges (under 110 mm, checked clear) join lanes of tubes that meet.
   * **Drops:** each cable end (connector lead point, splice, tee) drops onto up to eight lane nodes within
     350 mm by a clear straight run.
   * **Hubs:** the inline connectors at the firewall, the corners and the dash tee sit on a lane.
   * **The firewall:** no edge may cross the firewall panel except the one through the grommet.
   * **Routing:** Dijkstra, one cable at a time, biggest bundle first. An edge that already carries cables costs
     0.55 x, so cables gather into trunks.
   * **Direct runs:** wheel-corner sensor leads (the 2018 CAD has no uprights or suspension) and the engine
     sub-harness between engine-mounted sensors run straight.
   * **Result:** 106 cables laid (30 of them direct), 76.5 m of path, 16 through the grommet, none failed.
3. [`tools/harness3d.py`](tools/harness3d.py) turns the routes into SolidCraft batches, one per harness plus one for
   the firewall, in [`../cad/harness/batch/`](../cad/harness/batch/). Each harness becomes a component with:
   * **Route sketch:** a 3D sketch (`Route <harness>`) of fixed 3D lines and true arcs (0 degrees of freedom).
     Each run between branch points is simplified, then filleted at every corner with a bend radius of
     4 x the bundle OD (at least 12 mm).
   * **Bundles:** one **pipe** per run, along that run's lines and arcs, its diameter the OD of every cable on the run.
   * **Layering:** where several harnesses share a tube they are **layered** outward from it, in a fixed order
     (main, ecu, chassis-front, rear-gear), each on top of the ones below.
   * **Cable ties:** a tie ring round the tube and the whole stack every 150 mm along each tube the harness
     follows, 20 mm in from the ends; there are 99.
   * **Breakouts:** a breakout boot (sphere) at each branch.
   * **Connectors:** a **box per connector**. Connectors that plug into a part (battery, fuse box, ECU, MCB, ETC,
     igniter, wideband, rectifier, coils, gear controller, dash, gear actuator) sit on that part's face, with the
     cable leaving along the face normal. Inline connectors at a hub sit off the tube, stacked along it.
     A short breakout pipe joins each connector that is offset from its bundle's end.

The firewall component is a 1 mm aluminium panel on the engine side of the main hoop, from the floor tube up to
Z 1055 (under the gear controller and the seat back). It has **one hole**, with a grommet at X 381, Z 770, low on
the hoop. The four looms pass through it in a 2 x 2 pack (33.1 mm), hole 35.1 mm, grommet OD 43.1 mm.

Outputs:

| File | What |
|---|---|
| [`../cad/harness/DI-MORA_P2_harness.sc`](../cad/harness/DI-MORA_P2_harness.sc) | SolidCraft design: firewall + nine harness components with their route sketches and features (598 bodies) |
| [`../cad/step/DI-MORA_P2_harness.step.zip`](../cad/step/DI-MORA_P2_harness.step.zip) | the same solids as STEP AP242, mm, car frame (35 MB unzipped: SolidCraft writes the swept bends as B-splines) |
| [`../cad/mesh/DI-MORA_P2_harness.glb`](../cad/mesh/DI-MORA_P2_harness.glb), [`DI-MORA_P2_exact_with_harness.glb`](../cad/mesh/DI-MORA_P2_exact_with_harness.glb) | light meshes for the web viewer, the second with the car ([`../cad/scripts/harness_glb.py`](../cad/scripts/harness_glb.py)) |
| [`calc/harness-3d.tsv`](calc/harness-3d.tsv) | per cable: how it is laid (lanes, direct, local), 3D path length, Manhattan length, cut length |

To put the harness into the car in SolidCraft, open `cad/step/DI-MORA_P2_Chassis_ColumnMount.step` (unzipped).
Then either insert `DI-MORA_P2_harness.sc` (`component.insert_design`), or run the batch files in order
(`00-firewall.json` first). To regenerate everything after a change to `defs.py` or `geometry.py`:

```
python3 -I harness/tools/route3d.py      # routes  (numpy, scipy, trimesh)
python3 -I harness/tools/harness3d.py    # batches
harness/tools/build.sh                   # drawings, cut lengths, BOM, checks
```

A run whose sweep fails in SolidCraft can be listed in [`../cad/harness/sweep_split.txt`](../cad/harness/sweep_split.txt).
It is then swept entity by entity, with a sphere at each joint.

**Checked in SolidCraft.** The car and the harness were checked together with `inspect.interference`: every
harness body against every car body and against the other harnesses, 974 bodies in all.

* **Bodies:** all 598 harness bodies are present and closed. The total volume, 2 421 717 mm³, matches the value
  computed independently from the batches to within 1 mm³.
* **Driver:** no run passes through the cockpit. SolidCraft's boolean fails on the seat shell, so the seat was
  checked offline (`qcheck`: every bundle sampled every 3 mm against the driver envelope used for routing).
  The only harness inside the envelope is at the ends of runs:
  * the last leads into parts that sit there in the 2018 CAD: the ETC, IBT, MCB and power-board connectors, where
    the electronics-bay boxes reach into the seat shell's hull (Z 790-830);
  * the pedal-box sensors;
  * 30 mm of the R01/R04 drop into the fuse box.
* **Firewall:** the firewall and grommet touch nothing. The four looms pass through the grommet bore without
  touching the panel.
* **Parts:** no bundle passes through the battery box, fuse box, MCB, ETC, ECU, igniter, wideband, rectifier or
  gear controller. Connector bodies overlap the part they plug into, which is intended.

**Known issues, to settle at the fit check:**

* **Gear actuator solenoid:** the rear-gear trunk (R01-R11, OD 13.9) passes through the solenoid of the gear
  actuator. The solenoid sits on the inboard side of the left upper tube behind the hoop (tube 37), and the trunk
  is the outermost of four layers on that tube. Moving that lane to the clear upper side of the tube cuts off the
  drop to the actuator connector. On the car, route the trunk over the top of the tube there, or tie it outboard.
* **Free-air convergence:** where harnesses leave a tube for the same place, their bundles converge in free air
  and overlap in the model, about 61 000 mm³ in all (bundles and breakouts). That happens at the drops to the battery (main, ecu,
  chassis-front) and on the short run from the grommet exit to the first tube. On the car these are one taped
  bundle. Pushing them apart in the model only moved the overlaps into other runs.
* **Frame tube contacts:** bundles touch frame tubes at 11 places, under 950 mm³ in all; the largest is
  C11/C12 at the front box (479 mm³). Each needs a P-clip standoff. Breakout boots touch tubes at 18 lane
  jogs, by design: the loom is tied there.
* **Tight bends:** 19 bends are tighter than 3 x the bundle OD, at lane jogs where tubes meet (listed when
  `harness3d.py` runs). Most are 1.4-2.7 x OD on thin looms: fine for TXL wire, but avoid them with screened cable.
* **CAN stub C16:** the stub from the backbone tee T_ETC to the ETC is drawn out to a lane and back (419 mm)
  because the ETC box blocks a straight lead in the model. Its cut length is fixed at 0.30 m (the CAN stub limit):
  place the tee on the backbone beside the box.
* **Pairs not checked:** 257 harness-car pairs failed SolidCraft's boolean and are not checked there: the pedal
  box (121), the seat shell (19), the steering-wheel hub and mount (28), frame tubes (about 30) and others. The
  offline check covers the seat and the tubes.
* **Expected contacts:** connectors and leads sit inside the pedal box (the APPS, BSE, BOTS and brake-light switch
  are mounted there) and the steering wheel (its harness runs inside the wheel).

**Assumptions** (the 2018 team never modelled the harness):

* **Tubes and wire:** frame tube OD 25.4 mm. Wire ODs are SAE J1128 TXL (GXL 8 AWG, SGX 6 AWG). Jacketed and
  screened cables as such; loom OD = 1.2 x sqrt(sum OD²) + 0.6 mm heat-shrink.
* **Connectors:** connector bodies are generic boxes sized from the pin count, not the real housings.
* **Positions:** the sensor, upright and fuel-pump positions are the same estimates the lengths use (`EST` in
  `tools/geometry.py`).
* **Ties and lanes:** ties are drawn as rings 1.6 mm thick. Lanes sit 6 mm off the tube for the first layer.

## Bill of materials

[`bom/harness-bom.tsv`](bom/harness-bom.tsv) merges the nine WireViz BOMs (cables by type and gauge in metres,
connectors and housings by count) and adds the fuse-box content (19 fuses, 6 relays, enclosure) and the
consumables. Per-harness BOMs are next to each drawing in `wireviz/`. Cable lengths in the BOM are the cut lengths
above, without scrap allowance.

## Consistency check

`python3 -I harness/check.py` cross-checks the harness against the boards' connector contracts:
`daq/hardware/{main-control-board,wheel-sensor-board,power-management-board}/connectors.yaml`,
`hardware/etc-bspd/rev-2026/connectors.yaml`, `hardware/dashboard/connectors.yaml`,
`hardware/gear-shift-controller/connectors.yaml`, the fuse box and the ECU function list, and
`daq/spec/pinmap.yaml`. Board net names that are renamed on the car (for example a node's `CAN_L` is the car's
`CAN1_L`, a node's `+12V_IN` is the fuse it is fed from) are listed in [`nets.yaml`](nets.yaml).

| Check | What |
|---|---|
| C1 | every harness connector that mates a board connector: the board and connector exist, same pin count, every pin label = the board's net name |
| C2 | the two halves of every inline connector have the same pins and labels |
| C3 | union of all wires, mates, splices and same-net board pins: every electrical node carries exactly one car-level net name (catches swaps, shorts and mislabels) |
| C4 | CAN connectors and J_PWR follow the pinmap; every CAN1 node and the ECU are on the right bus; CAN0 and CAN1 are separate |
| C5 | exactly two terminations per bus |
| C6 | CAN stubs <= 0.3 m |
| C7 | wire ampacity >= the current the board specifies on every wired pin |
| C8 | board pins and connectors not wired (information) |

**Last result (2026-12-06): PASS - 0 errors, 0 warnings, 10 information notes**

```
DI-MORA P2 harness consistency check (harness/check.py)
harnesses: 9   connectors: 168   wires: 342   board pins checked: 263   electrical nodes: 150
boards: main-control-board (daq/hardware/main-control-board/connectors.yaml), wheel-sensor-board (daq/hardware/wheel-sensor-board/connectors.yaml), power-management-board (daq/hardware/power-management-board/connectors.yaml), etc-bspd-2026 (hardware/etc-bspd/rev-2026/connectors.yaml), dashboard (hardware/dashboard/connectors.yaml), gear-shift-controller (hardware/gear-shift-controller/connectors.yaml), fuse-relay-box (harness/fuse-relay-box/connectors.yaml), haltech-elite-1500 (harness/ecu/haltech-elite-1500.yaml)

ERRORS: 0

WARNINGS: 0

INFO: 10
  - C8 dashboard J4 pin 2 unwired (intended: dash grounds through J1)
  - C8 main-control-board J1 pin 3 unwired (intended: CAN0 is a 2-wire pair; ground reference via the star ground)
  - C8 main-control-board J1 pin 4 unwired (intended: 12V_NODES not sent to the ECU/wideband (own supplies))
  - C8 wheel-sensor-board J7 not in the harness (intended: AIO auxiliary inputs, spare)
  - C8 power-management-board J6 not in the harness (intended: analog rails for external sensors, spare)
  - C8 dashboard J5 not in the harness (intended: panel buttons, inside the dash shell)
  - C8 dashboard J6 not in the harness (intended: NeoPixel expansion, inside the dash shell)
  - C8 dashboard J7 not in the harness (intended: OLED socket on the PCB)
  - C8 dashboard J8 not in the harness (intended: 7-segment backpack socket on the PCB)
  - C8 gear-shift-controller J7 not in the harness (intended: clutch solenoid channel, DNP (not fitted))

RESULT: PASS
```

Mutation test: swapping CAN_L/CAN_H at one wheel board or renaming one sensor pin makes C1/C3 fail, as expected.

### Points to settle with the board designers

These are resolved in the harness as stated, but differ from wording in another folder:

1. **GCU logic supply.** `gear-shift-controller/connectors.yaml` J1.4 says "2 A fuse at the power board". The power
   board has no such output; the harness feeds it from fuse-box F09 (2 A) instead.
2. **Dash supply.** `dashboard/connectors.yaml` J1.4 says "3 A fuse at the power board"; the harness uses fuse-box
   F08 (3 A). For the same reason neither the dash nor the ETC/GCU take 12V_NODES: the main board's 1.1 A PTC
   cannot carry them together with the wheel boards.
3. **CAN0 third node.** `daq/spec/pinmap.yaml` describes CAN0 as "ECU + main board only"; the harness adds the
   wideband controller as a CAN0 stub (assumption, see CAN topology). The termination note "120R on main board +
   ECU end" is implemented as the TERM0 plug at the far end of CAN0.
4. **Main board J1 pins 3/4** (GND, 12V_NODES) are not wired on CAN0: the ECU and wideband have their own supply
   and share the star ground.
5. **pinmap J_PWR** names pin 1/2 "+12V_FIL"; both boards' connectors.yaml call the net "+12V". Same net
   (12VFIL); `nets.yaml` maps both.
6. **ETC IBT-2 power.** The ETC contract leaves "switched by the shutdown circuit / ETC relay" open; the harness
   uses relay K5 on ENG_RUN (F03 10 A).

## Provenance

| Item | Status | Source / reason |
|---|---|---|
| 12 V system, Antigravity AG-801 battery | 2018 | TSR p.18 |
| Haltech Elite 1500, Haltech igniter, Haltech wideband controller | 2018 | TSR p.14-16; CAD parts `Haltech Elite 1500`, `HaltechIgnighter`, `HaltechWB` |
| Positions of battery box, rectifier, fuse box, MCB enclosure, ETC box, ECU, igniter, wideband, gear controller, dash, E-stop, steering wheel, pedal box, coils, alternator wire, gear actuator | 2018 | CAD `Chassis_ColumnMount` (Jan 2018), exact STEP bounding boxes |
| Positions of sensors, uprights, dampers, fuel pump, fan, brake light, LVMS, side button, inertia switch, boost module, throttle body | 2026 | estimates (`EST` in `tools/geometry.py`) |
| Two CAN buses, CAN0 ECU-only, CAN1 for dash/ETC/GCU/4 wheel boards | 2018 | TSR Fig.13, PROG slide 3, notebook |
| CAN connector pinout 1 CANL, 2 CANH, 3 GND, 4 +12 V | 2018 | TSR Fig.17 P4/P5 |
| Bit rates, terminations, wheel-board daisy chain | 2026 | `daq/spec/pinmap.yaml`, wheel-board J2 |
| Wideband on CAN0 | 2026 assumption | Haltech WB1-type controller assumed |
| Main board, power board, wheel board connectors | 2026 | their `connectors.yaml` |
| ETC/BSPD connectors and SDC relay contacts | 2026 | `hardware/etc-bspd/rev-2026/connectors.yaml`; 2018 board had a "To SSR relay" header and separate Shutdown / Adv. Shutdown outputs |
| BSPD, ETC Shutdown / Advanced Shutdown concept | 2018 | ETC notice of intent, `hardware/etc-bspd/` |
| Paddles wired to the GCU through the dash, 48 V boost, coil switching | 2018 topology, 2026 connectors | `hardware/gear-shift-controller/connectors.yaml` (2018 driver schematic and blog) |
| Ignition-cut wire GCU -> ECU | 2026 | GCU J4; the main board does not transmit on CAN0 |
| Fuse/relay box content (fuses, relays, studs, DT connectors) | 2026 | box outline from the 2018 CAD, content unknown |
| LVMS, MF1, K1 shutdown relay, ENG bus via power board J3 | 2026 | design; power board J3 "ECU out" is 2026 |
| K_ALT alternator-cut relay | 2026, 2018 intent | TSR p.43 "cut alternator load"; power board J5 |
| Shutdown circuit order and devices | 2026; BOTS listed in 2018 | notebook 2017 sensor list (brake over-travel switch) |
| Start interlock (K4 from ENG_RUN) | 2026 | design |
| Brake light by pressure switch | 2026 | design |
| Connector families (Deutsch DT/DTM/DTP inline, Micro-Fit at PCBs) | 2026 | FS practice; boards' own choices |
| Wire gauges, colours, ampacity table | 2026 | `tools/build.py` |
| Haltech Elite 1500 pin numbers | 2026, from Haltech documents | Haltech "Elite 1500 Wiring Diagram" rev 3 (2015); user-definable I/O allocation is a 2026 choice |
| Wideband CAN connector pins (DTM-4: 1 +12 V, 2 GND, 3 CAN H, 4 CAN L) | 2026, from Haltech documents | Haltech DTM-4 CAN port pinout (Elite CAN Communications sheet v1.0); WB1 model itself assumed |
| One firewall pass-through (grommet on the centreline above the floor tube), firewall panel outline and height | 2026 | design; the 2018 CAD has no firewall panel |
| 3D harness model: straight runs between route points, bundle ODs, generic connector bodies | 2026 | `tools/harness3d.py` |
| Igniter pin numbers | **not given** | igniter model unknown (the CAD part is a placeholder box) |
| MT-07 crank sensor, gear position switch, injectors, coils, coolant sensor, stator, regulator, starter relay | OEM, checked 2026 | Yamaha MT07A 2014 service manual, chapter 8 (pp. 8-1, 8-7, 8-13, 8-33, 8-134 to 8-141) |
| LSU 4.9, DV-E5, IBT-2 pin orders | 2026, to verify | Bosch data / 2018 ETC P3 order / IBT-2 module header |

*Licence: see the top-level [`LICENSE`](../LICENSE) (documentation and drawings CC-BY-4.0, design files as the rest of the hardware).*
