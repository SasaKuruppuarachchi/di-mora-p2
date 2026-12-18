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
| 3D model in the car CAD (SolidCraft design, STEP, GLB) | kept private (not in the repository); renders and method in [3D model](#3d-model) |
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
| [`main`](wireviz/main.svg) | electronics bay (under the seat), engine bay, rear frame (brake light) | 26 | 21 | 32 | 32.3 |
| [`ecu`](wireviz/ecu.svg) | electronics bay, through the firewall grommet at the main hoop, engine bay | 36 | 31 | 66 | 60.1 |
| [`chassis-front`](wireviz/chassis-front.svg) | cockpit floor, front-hoop side tube, pedal box, dash | 34 | 29 | 96 | 96.8 |
| [`steering-wheel`](wireviz/steering-wheel.svg) | steering wheel and column | 10 | 3 | 18 | 13.2 |
| [`rear-gear`](wireviz/rear-gear.svg) | firewall cockpit face (boost, clutch control unit), through the grommet, engine bay left side (GCU, gear and clutch actuators), main-hoop bracing, rear suspension box | 28 | 21 | 59 | 52.0 |
| [`corner-fl`](wireviz/corner-fl.svg) | FL upright and wishbones | 11 | 6 | 23 | 12.9 |
| [`corner-fr`](wireviz/corner-fr.svg) | FR upright and wishbones | 11 | 6 | 23 | 12.9 |
| [`corner-rl`](wireviz/corner-rl.svg) | RL upright and wishbones | 11 | 6 | 23 | 10.1 |
| [`corner-rr`](wireviz/corner-rr.svg) | RR upright and wishbones | 10 | 5 | 19 | 9.6 |

| Interface | Type | Between | Carries |
|---|---|---|---|
| FB-A | DT04-08PA / DT06-08SA | fuse box - `ecu` | ECU power, IGN/INJ/WB 12 V (from K1), K2/K3 coil low sides, ground |
| FB-B | DT04-12PB / DT06-12SB | fuse box - `main` | fuel pump, fan, brake light, starter-relay coil, shutdown circuit (rear part), K_ALT coil |
| FB-C | DT04-12PC / DT06-12SC | fuse box - `chassis-front` | shutdown circuit (front part), ETC logic, IBT-2 power, dash power, brake-light switch, start button |
| FB-D | DTP04-4P / DTP06-4S | fuse box - `rear-gear` | 12->48 V boost input (25 A), GCU logic 12 V |
| FB-E | DTP04-4P / DTP06-4S | fuse box - `rear-gear` | clutch control unit: H-bridge supply (F17 20 A), logic 12 V (F07 2 A) |
| S1-S6 | M5/M6 studs | fuse box - `main`, `ecu` | B+MAIN, star ground, power board J1/J2/J3, rectifier |
| XFW1 | DTM 12, inline on the grommet lead, cockpit side | `chassis-front` - `rear-gear` | CAN1 backbone (4 wires), shift-paddle lines (dash J3 -> GCU J2), clutch-paddle pot (dash J3 -> CCU J3), screens |
| XFL, XFR, XRL, XRR | DTM 8 | chassis harness - `corner-xx` | CAN1 in (1-4) and back out (5-8) through the wheel board |
| XSW | DTM 12 on a bracket on the static column-support tube | `chassis-front` - `steering-wheel` (coiled lead) | wheel lines = dash J2 pinout, pin 11 screen |
| XEA | DTM 2 | `chassis-front` - `ecu` | TPS1 tap for the ECU |
| XEG | DTM 2, inline on the grommet lead, engine side | `rear-gear` - `ecu` | GCU ignition-cut opto (collector, emitter) |

**One hole in the firewall.** Every cable between the driver cell and the engine bay (24 cables in four looms:
`main`, `ecu`, `chassis-front`, `rear-gear`, including the 48 V gear feed and the clutch motor leads) passes through a
single rubber grommet in the main-hoop firewall panel (FW-A) at X 225, Z 856, beside the boost module's terminals
(route node `FW`). Iteration 8 moved it from X 381, Z 770: the left radiator's cold hose now runs 4 mm behind the
panel there, and the exhaust primaries and the hot hose box in the engine side above it; at X 225 a 33 mm radius is
clear on both faces and the exhaust is 119 mm away. The grommet's bore is sized to the four looms packed 2 x 2
(34.7 mm, so a 36.7 mm hole in the panel and a 44.7 mm grommet flange). The two inline connectors that cross the
firewall (XFW1 on the cockpit side, XEG on the engine side) sit on the grommet's straight leads, so no connector
has to pass through the panel and the panel has no bulkhead cut-outs.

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
  plate), the 12->48 V boost for the gear solenoids, the clutch control unit, brake light, shutdown circuit, dash,
  GCU and ETC logic.
* **48 V for the shifter.** A 500 W-class 12->48 V boost module (2018: "500W Boost 48V @ 10A") on the cockpit face
  of the firewall (iteration 8) feeds GCU J5 (XT30, 16 AWG) through the grommet: R02 is 1.4 m (cut), not the
  < 0.5 m the GCU's J5 note asks for, so keep the bulk capacitor at J5. Coils are switched to ground on the GCU; the gear actuator connector
  carries 48 V on two pins and the two coil returns, in 16 AWG twisted pairs, orange sleeve. The boost feeds only
  the gear solenoids: the clutch runs on 12 V (next point).
* **Clutch by wire (2026).** The 2018 car pulled the clutch with a solenoid on a GCU channel (GCU J7, kept on the
  board as history and not fitted). The 2026 design replaces it with a clutch control unit (CCU,
  [`hardware/clutch-control-unit`](../hardware/clutch-control-unit/README.md), firmware in
  [`firmware/clutch-controller`](../firmware/clutch-controller/README.md)): a full H-bridge of four 40 V MOSFETs
  with a gate driver, an ACS724 current sensor, a Teensy 3.2 and CAN1. It drives a 12 V brushed DC motor and ball
  screw that pulls a cable to the MT-07 release lever, under position control from a 3-wire pot on the actuator.
  The CCU sits on the cockpit face of the firewall, beside the boost module (iteration 8). Power comes from the fuse box on FB-E:
  F17 20 A feeds the bridge (R16, 14 AWG; 7 A rms design, about 18 A for 40 ms at the start of a disengage, when
  the drop on R16 is about 0.45 V), F07 2 A feeds the logic (R19/R19A). The motor leads R17 are a 14 AWG twisted
  pair, the position pot R18 is screened. The hand-clutch paddle pot on the steering wheel goes through the dash
  and XFW1 to CCU J3 (R20): the CCU, not the GCU, reads it and supplies it. The GCU asks for a clutch dip with the
  CAN1 frame CLUTCH_REQ (0x0A5); the CCU reports on CCU_STATUS/CCU_DIAG (0x0A6/0x0A7).
* **Node supplies.** The main board's 12V_NODES (1.1 A PTC) feeds only the four wheel boards through the CAN1
  backbone. Dash (1.6 A worst case), ETC (0.4 A), GCU (0.5 A) and CCU logic (0.4 A) each have a fuse-box fuse,
  because together they would exceed the PTC.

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
| F07 | 2 A ATO | B+MAIN | clutch control unit logic J1.4 (FB-E3) | 0.4 A | 14 AWG |
| F08 | 3 A ATO | B+MAIN | dashboard J1 (FB-C7) | 1.6 A | 18 AWG |
| F09 | 2 A ATO | B+MAIN | gear-shift controller logic J1.4 (FB-D3) | 0.5 A | 14 AWG |
| F10 | 1 A ATO | B+MAIN | ETC + BSPD logic J1.4 (FB-C3) | 0.4 A | 20 AWG |
| F17 | 20 A ATO | B+MAIN | clutch control unit H-bridge J2.1 -> clutch actuator motor (FB-E1) | 7 A | 14 AWG |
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
  FS Rules 2018 T5.3, which FSUK 2018 used:
  * Lamp: a red LED lamp, 2 rows of 8 LEDs at 12 mm pitch behind a diffusing lens.
  * Lens: 100 x 50 mm (50 cm2, minimum 15 cm2) in a black 120 x 70 mm housing; about 0.5 A at 12 V.
  * Position: vertical, on the car centreline, lens Z 932-982. That is between the wheel centreline (Z 902.5) and
    the driver's shoulders.
  * Mounting: it sits on an angle bracket on the diff-mount cross strut, just behind the blue dry-sump oil tank,
    which fills the space over the diff.
  * Visibility: in CAD, rays from straight behind, from 20 deg either side and from 1.7 m eye height all reach the lens.
    It sits below the rear-wing X-stays and above the diffuser.
  * Wiring: W18 (2 x 20 AWG twisted, 2.45 m cut) runs from FB-B5/B6 through the firewall grommet and along the
    left side and the rear lower cross tube. It ends at the lamp's DT06-2S plug `BL` (455, -843, 957), beside the
    housing. The router keeps out of the oil tank (`KEEPOUT` in `tools/route3d.py`).
  * The lamp and its bracket are modelled in the body CAD (component `Brake light`), which is not published
    yet; renders only.

## CAN topology

![CAN topology](schematic/3-can-topology.png)

* **CAN0** (1 Mbit/s, pinmap): main board J1 (120 R on JP1) -> ECU stub 0.15 m -> wideband stub 0.15 m -> TERM0
  (120 R in a DTM04-2P plug). The main board only listens. Twisted pair, 22 AWG, 40 twists/m. **Assumption:** the
  CAD's "HaltechWB" is a CAN wideband (Haltech WB1 type), so CAN0 gets a third node. The pinmap's intent (only
  engine-critical traffic on CAN0) is kept. If the controller is analogue, wire it to a spare AVI and drop the
  stub. If the ECU or the wideband has termination switched on, remove TERM0 (measure 60 R between CANH and CANL
  with power off).
* **CAN1** (500 kbit/s): one linear backbone of 2 twisted pairs (CAN_L/CAN_H and GND/12V_NODES): main board J2
  (end, 120 R on JP2) -> dash tee -> FR -> FL -> ETC tee -> XFW1 (through the firewall grommet) -> CCU tee -> GCU tee -> RL -> RR (end, 120 R jumper
  on the RR wheel board). The wheel boards are daisy-chained through their J1/J2 (the bus goes out to the upright
  and back through the DTM-8 corner connector), so they add no stubs. Stubs: dash 0.20 m, ETC 0.30 m, CCU 0.15 m, GCU 0.15 m.
  Total backbone about 14 m including the corner loops.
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
| main | W01 | starter (unfused, short, double-insulated) |  | 6 | 150 | 75 | 1.20 | 0.271 | 2.26 | see path total |
| main | W02 | starter |  | 6 | 150 | 75 | 0.35 | 0.079 | 0.66 | see path total |
| main | W03 | starter |  | 6 | 150 | 75 | 1.60 | 0.362 | 3.02 | see path total |
| main | W04 | starter return |  | 6 | 150 | 75 | 0.95 | 0.215 | 1.79 | see path total |
| main | W05 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.80 | 0.153 | 1.27 | OK |
| main | W06 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.20 | 0.038 | 0.32 | OK |
| main | W07 | MF1 50 A | 50.0 | 8 | 40 | 55 | 0.40 | 0.076 | 0.64 | OK |
| main | W08 | bond |  | 10 | 0 | 40 | 0.75 | 0.000 | 0.00 | OK |
| main | W10 | F01 30 A | 30.0 | 12 | 25 | 30 | 0.75 | 0.227 | 1.89 | OK |
| main | W11 | F_ALT 30 A | 30.0 | 12 | 25 | 30 | 0.75 | 0.227 | 1.89 | OK |
| main | W12 | PB F1 15 A | 15.0 | 14 | 10 | 22 | 0.75 | 0.144 | 1.20 | OK |
| main | W13 | PB internal |  | 20 | 0.25 | 10 | 0.75 | 0.014 | 0.12 | OK |
| main | W14 | F_ALT 30 A | 30.0 | 12 | 25 | 30 | 0.30 | 0.091 | 0.76 | OK |
| main | W15 | stator (unfused AC) |  | 14 | 17 | 22 | 1.00 | 0.327 | 2.72 | OK |
| main | W16 | F12 10 A | 10.0 | 16 | 5 | 17 | 1.50 | 0.230 | 1.91 | OK |
| main | W17 | F02 10 A | 10.0 | 16 | 8 | 17 | 1.10 | 0.269 | 2.25 | OK |
| main | W18 | F05 5 A | 5.0 | 20 | 0.5 | 10 | 2.50 | 0.097 | 0.80 | OK |
| main | W19 | F16 5 A | 5.0 | 18 | 3 | 13 | 0.70 | 0.102 | 0.85 | OK |
| main | W20 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.00 | 0.023 | 0.19 | OK |
| main | W21 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.10 | 0.025 | 0.21 | OK |
| main | W22 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 0.50 | 0.012 | 0.10 | OK |
| ecu | E01 | F11 5 A | 5.0 | 18 | 1.0 | 13 | 0.20 | 0.010 | 0.08 | OK |
| ecu | E30 | F11 5 A | 5.0 | 20 | 1.0 | 10 | 0.15 | 0.012 | 0.10 | OK |
| ecu | E31 | F14 5 A | 5.0 | 20 | 2 | 10 | 0.10 | 0.015 | 0.13 | OK |
| ecu | E32 | F14 5 A | 5.0 | 20 | 0.5 | 10 | 0.20 | 0.008 | 0.06 | OK |
| ecu | E27 | F16 5 A (relay coils) | 5.0 | 22 | 0.2 | 7 | 0.20 | 0.005 | 0.04 | OK |
| ecu | E02 | ECU ground |  | 16 | 2 | 17 | 0.20 | 0.012 | 0.10 | OK |
| ecu | E03 | FB-A GND |  | 18 | 2 | 13 | 0.30 | 0.029 | 0.24 | OK |
| ecu | E04 | FB-A GND |  | 18 | 2 | 13 | 0.60 | 0.058 | 0.49 | OK |
| ecu | E28 | F15 5 A | 5.0 | 20 | 2.5 | 10 | 0.80 | 0.155 | 1.29 | OK |
| ecu | E05 | F13 10 A | 10.0 | 18 | 4 | 13 | 1.35 | 0.263 | 2.19 | OK |
| ecu | E29 | F13 10 A | 10.0 | 18 | 0.5 | 13 | 0.15 | 0.004 | 0.03 | OK |
| ecu | E07 | F13 10 A | 10.0 | 16 | 4 | 17 | 1.90 | 0.233 | 1.94 | OK |
| ecu | E08 | F13 10 A | 10.0 | 18 | 2 | 13 | 0.25 | 0.024 | 0.20 | OK |
| ecu | E09 | F14 5 A | 5.0 | 20 | 2 | 10 | 1.95 | 0.301 | 2.51 | OK |
| ecu | E10 | F14 5 A | 5.0 | 20 | 1 | 10 | 0.20 | 0.015 | 0.13 | OK |
| ecu | E26 | F15 5 A (heater) | 5.0 | 20 | 2.5 | 10 | 1.80 | 0.348 | 2.90 | OK |
| chassis-front | C10 | MB PTC 1.1 A | 1.1 | 22 | 0.5 | 7 | 1.70 | 0.104 | 0.87 | OK |
| chassis-front | C11 | MB PTC 1.1 A | 1.1 | 22 | 0.5 | 7 | 1.20 | 0.074 | 0.61 | OK |
| chassis-front | C12 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 1.05 | 0.052 | 0.43 | OK |
| chassis-front | C13 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.85 | 0.031 | 0.26 | OK |
| chassis-front | C14 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 1.80 | 0.066 | 0.55 | OK |
| chassis-front | C17 | F10 1 A | 1.0 | 20 | 0.4 | 10 | 1.20 | 0.037 | 0.31 | OK |
| chassis-front | C18 | F08 3 A | 3.0 | 18 | 1.6 | 13 | 1.90 | 0.148 | 1.23 | OK |
| chassis-front | C19 | F03 10 A | 10.0 | 18 | 4 | 13 | 0.95 | 0.185 | 1.54 | OK |
| chassis-front | C21 | F03 10 A | 10.0 | 16 | 4 | 17 | 1.30 | 0.159 | 1.33 | OK |
| chassis-front | C27 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.40 | 0.032 | 0.27 | OK |
| chassis-front | C28 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 0.25 | 0.006 | 0.05 | OK |
| chassis-front | C29 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.35 | 0.031 | 0.26 | OK |
| chassis-front | C30 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.15 | 0.027 | 0.22 | OK |
| chassis-front | C31 | F06 3 A | 3.0 | 20 | 0.3 | 10 | 1.20 | 0.028 | 0.23 | OK |
| chassis-front | C34 | F05 5 A | 5.0 | 20 | 0.5 | 10 | 2.15 | 0.083 | 0.69 | OK |
| chassis-front | C35 | F16 5 A | 5.0 | 20 | 0.2 | 10 | 1.90 | 0.029 | 0.24 | OK |
| rear-gear | R01 | F04 25 A | 25.0 | 12 | 18 | 30 | 1.55 | 0.337 | 2.81 | OK |
| rear-gear | R02 | GCU F1 15 A | 15.0 | 16 | 4 | 17 | 0.40 | 0.049 | 0.41 | OK |
| rear-gear | R03 | GCU F1 15 A | 15.0 | 16 | 3 | 17 | 0.75 | 0.069 | 0.57 | OK |
| rear-gear | R04 | F09 2 A | 2.0 | 14 | 0.5 | 22 | 1.70 | 0.016 | 0.14 | OK |
| rear-gear | R05 | F09 2 A | 2.0 | 20 | 0.5 | 10 | 0.15 | 0.006 | 0.05 | OK |
| rear-gear | R10 | MB PTC 1.1 A | 1.1 | 22 | 0.2 | 7 | 0.30 | 0.007 | 0.06 | OK |
| rear-gear | R14 | MB PTC 1.1 A | 1.1 | 22 | 0.2 | 7 | 0.55 | 0.014 | 0.11 | OK |
| rear-gear | R16 | F17 20 A | 20.0 | 14 | 7 | 22 | 1.35 | 0.182 | 1.51 | OK |
| rear-gear | R17 | F17 20 A | 20.0 | 14 | 7 | 22 | 0.60 | 0.081 | 0.67 | OK |
| rear-gear | R19 | F07 2 A | 2.0 | 14 | 0.4 | 22 | 1.35 | 0.010 | 0.09 | OK |
| rear-gear | R19A | F07 2 A | 2.0 | 20 | 0.4 | 10 | 0.15 | 0.005 | 0.04 | OK |
| rear-gear | R11 | MB PTC 1.1 A | 1.1 | 22 | 0.2 | 7 | 0.80 | 0.020 | 0.16 | OK |
| rear-gear | R13 | MB PTC 1.1 A | 1.1 | 22 | 0.1 | 7 | 1.30 | 0.016 | 0.13 | OK |
| corner-fl | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.65 | 0.032 | 0.27 | OK |
| corner-fl | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.65 | 0.024 | 0.20 | OK |
| corner-fr | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.65 | 0.032 | 0.27 | OK |
| corner-fr | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.65 | 0.024 | 0.20 | OK |
| corner-rl | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.55 | 0.027 | 0.23 | OK |
| corner-rl | K2 | MB PTC 1.1 A | 1.1 | 22 | 0.3 | 7 | 0.55 | 0.020 | 0.17 | OK |
| corner-rr | K1 | MB PTC 1.1 A | 1.1 | 22 | 0.4 | 7 | 0.55 | 0.027 | 0.23 | OK |
| main | W01+W02+W03+W04 | starter path total (battery + > LVMS > relay > motor, return motor > battery -) |  | 6 | 150 | n/a (cranking) |  | 0.927 | 7.73 | OK |

## Connectors

| Where | Family | Why |
|---|---|---|
| Inline between sub-harnesses, sensors on the chassis | Deutsch DTM (size 20, 7.5 A, 20-24 AWG) | sealed, light, FS standard; CAN, sensors, signal bulkheads |
| Fuse box, power to loads (fan, pump, brake light, gear actuator) | Deutsch DT (size 16, 13 A, 14-20 AWG) | sealed, higher current |
| Boost feed (25 A), clutch control unit feed and motor (20 A) | Deutsch DTP (size 12, 25 A, 10-14 AWG) | current |
| PCBs (main, wheel, ETC, dash, GCU, CCU) | Molex Micro-Fit 3.0 (5 A, 20-24 AWG), as the boards define | the boards' own choice (connectors.yaml) |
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
checks).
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

## Tyre-temperature sensor

**Decision (2026): keep the 2018 sensor family, fit the low-gain AMG8834 instead of the AMG8833.**

| Option | For | Against |
|---|---|---|
| AMG8833 (2018 part) | the original sensor; 2018 code and viewer | object range 0..80 C; hot slick shoulders pass that, so the hot end of the data saturates |
| **AMG8834** (chosen) | same 8x8 Grid-EYE, footprint, 5-pin pod, I2C address 0x69 and register map, so the 2018 sketches, Adafruit_AMG88xx and the wheel board stay as they are; object range -20..100 C | accuracy +-3.0 C instead of +-2.5 C; still 8x8 |
| MLX90640 32x24 | resolution | cost; about 20 KB of RAM and heavy calibration maths on the Teensy 3.2; 1 MHz I2C over the 0.5 m corner lead is marginal; from the wishbone it still sees only the inner shoulder |
| MLX90621 16x4 | strip format | end of life |
| single-point IR (MLX90614 class) | cheap, simple | loses the inner/middle/outer split and the 2018 heritage |

The pod is clamped to the upper-wishbone front leg about 170 mm from the inner shoulder; at the Grid-EYE's 60 deg
field of view the footprint is about 190 mm wide, about 24 mm per pixel. No point on the wishbones or upright sees
the tread centre (see [3D model](#3d-model)), so the bands are an inner-shoulder profile. If the team wants the full
tread, a bracket ahead of the tyre with an MLX90641 (16x12, 55 deg) is the upgrade path; that is a mechanical change
and not part of this harness. Consistency: the corner harness part (`TT_xx`, 5-pin pod) and the BOM name the
AMG8834; the wheel node flags a pixel at 99.5 C as saturated (`WHEEL_BRAKE_xx.Status` bit6), and
`daq/README.md` and `daq/spec/protocol.md` say the same.

## Length estimate (snapshot of 2026-12-06)

Positions come from the exact STEP of the car (kept private): the bounding box of each electrical part (battery
box, rectifier, fuse box, MCB enclosure, ETC box, ECU, igniter,
wideband, gear controller, dash, steering quick-release, pedal box with its Bosch TPS bodies, coils, alternator
wire, gear actuator), extracted by [`tools/extract_geometry.py`](tools/extract_geometry.py) into
`geometry/car_geometry.json` (kept private, like the rest of `geometry/`) together with a chassis outline from the cached mesh. Parts that are not in the 2018
CAD (suspension, sensors, fuel tank, radiator, switches, boost module) are placed by estimate (`EST` in
[`tools/geometry.py`](tools/geometry.py)). The corners come from the 2026 corner model: wheelbase 1637.8 mm
(front axle Y -2561.5, rear axle Y -923.7) and 1200/1160 mm track. The 2026 powertrain parts (GCU, 48 V boost
module, clutch control unit, clutch actuator motor and position sensor, dry-sump oil tank) are bounding boxes from
the 2026 mechanical layout in `geometry/powertrain_aux_2026.json`.

Each cable has a route through these points (the electronics bay over the boxes, the floor rails, the front-hoop
side tube, past the pedal-tray crossmember, and the one firewall grommet at the main hoop). The 3D router
([`tools/route3d.py`](tools/route3d.py), see [3D model](#3d-model)) then lays every cable along the frame tubes
between its two ends. Cut length = **1.10 x the 3D path length + 0.10 m**, rounded up to 50 mm: +10 % for bends,
sag and service loops, +2 x 50 mm for breakouts. Cables the router does not lay (jumpers inside an enclosure)
keep the old estimate, 1.10 x the Manhattan length of their route + 0.10 m. A few lengths are fixed (stubs,
jumpers, the coiled steering-wheel lead). Expect +-15 %; check on the car with a string before cutting. Total
copper: 299.9 m of wire in 128 cables (112 laid in 3D, 80.6 m of path; 105.8 m of cut cable lengths). The earlier
Manhattan estimate was 280 m of wire and 99 m of cut cable.

## 3D model

![Harness in the car CAD](../cad/renders/harness_iso.png)

| Side view: the trunk along the left lower rail, through the grommet at the hoop base | Firewall from the engine side |
|---|---|
| ![Side view](../cad/renders/harness_firewall_side.png) | ![Firewall from the engine side](../cad/renders/harness_firewall_grommet.png) |

![Top view: the cockpit harness runs round the frame, clear of the seat and the driver's legs](../cad/renders/harness_top.png)

The harness is modelled in SolidCraft in the frame of the car's STEP (the car CAD and the 3D harness model are
kept private; this section describes the method, and the renders above show the result). It is laid out the way a loom
is built on a car: along the frame tubes and tied to them, clear of the driver. Three scripts do it:

1. [`tools/extract_tubes.py`](tools/extract_tubes.py) reads the exact car STEP and writes the centreline of every
   straight and bent section of the space frame (271 sections, 25.4 mm tube) to
   `geometry/chassis_tubes.json`. It needs build123d. Its output, like everything in `geometry/`, is data extracted from the car CAD and is kept private (not in the repository).
2. [`tools/route3d.py`](tools/route3d.py) builds a routing graph and lays every cable in it, writing
   `geometry/routes3d.json`. Needs numpy, scipy and trimesh.
   * **Car mesh:** `--glb PATH`, else the environment variable `DIMORA_CAR_GLB`, else
     `cad/mesh/DI-MORA_P2_exact.glb` (the 2018 CAD, not in the repository: the car model is kept private, so a
     run needs a car GLB from outside it). The committed routes were made against the final 2026
     full assembly: iteration 8 plus the CAD close-out (FW-A with its single grommet, floor shear panels, undertray,
     radiator lids) (iteration 7: 2026 suspension, uprights, dry-sump engine and oil tank, GCU, clutch
     actuator, floor panels, coolant hoses, wing struts; iteration 8 adds the firewall panels FW-A..FW-E, the boost
     module and clutch control unit moved to the firewall's cockpit face, the left-route exhaust with its firewall
     heat shield, the left radiator and its hoses, the M4 fuel tank and the trimmed seat). That assembly is not in the
     repository; pass its GLB with `--glb`. The harness's own bodies in that mesh (`main`, `ecu`, `Route`, ..., the
     corner IR brackets and the FW-A harness grommet) are not obstacles; FW-A itself is. The obstacle cache is keyed on the mesh path, size and date. A mesh is taken as quantized
     (int16 positions) only if its positions are whole numbers: the re-meshed seat is float millimetres.
   * **Lanes:** a lane per tube section, running beside the tube 6 mm off its surface, on the side that is clear
     of the car's parts (every non-frame body of the car mesh, sampled every 2 mm), of the other tubes and of the
     driver, preferring the inside of the frame. Where the opposite half of the tube is clear too, it gets a second
     lane, so a loom can change sides at a joint where a clamp or a hose blocks the first one. Lane points that
     would sit inside the neighbouring tube at a joint are dropped. Main-hoop tubes take the driver side (the
     firewall is on the engine side). Floor tubes never get a lane underneath (that is the floor panel).
   * **Panel run:** across the firewall's cockpit face above the boost and the CCU (X 240-490, Z 925), a lane with
     no tube: the loom is held 27 mm off the panel on standoff P-clips (no ties drawn); on the panel itself it would
     be 34 mm from exhaust primary P1 behind it. It reaches lanes within 250 mm. Without it the CCU cables lie on the
     hoop's bottom tube under the boost, as the outer of four layers, and touch it.
   * **Exhaust:** the primaries, collector, silencer and tailpipe are kept 50 mm from every lane, jog, drop and hub
     (`HOT_CLEAR`). A drop that cannot keep 50 mm is let through last, and the clash report lists it for a heat
     sleeve.
   * **Driver envelope:** the seat shell (its convex hull, stopped 34 mm ahead of the firewall so the space behind the
     seat back stays usable) plus boxes for the legs, the feet and the shoulders. No lane or jog may enter it.
   * **Joins:** short jog edges (under 110 mm, checked clear) join lanes of tubes that meet.
   * **Drops:** each cable end (connector lead point, splice, tee) drops onto up to eight lane nodes within
     350 mm by a clear straight run.
   * **Hubs:** the inline connectors at the corners and the dash tee sit on a lane; the two at the firewall (XFW1,
     XEG) sit on the grommet's straight leads.
   * **Boxed-in ends:** a part with no clear straight drop to the lanes gets a free-air run with one waypoint (an
     engine-mounted part tries that before a longer drop that may cut a part near its connector: the throttle body,
     coil 1 and the IAT sensor, among the intake and the tank); the
     side shutdown button runs its lead down beside the LVMS and joins that loom (the FW-D liner and closing strip
     box in the hoop leg above the LVMS).
   * **The firewall:** no edge may cross the main-hoop plane (the firewall panel and round the outside of the
     hoop, up to Z 1500) except the one through the grommet.
   * **Ends are not ways through:** a cable may not pass through another part's lead point.
   * **Jumpers:** two parts less than 300 mm apart with a clear straight line between them, on the same side of
     the firewall, are joined straight.
   * **Routing:** Dijkstra, one cable at a time, biggest bundle first. An edge that already carries cables costs
     0.55 x, so cables gather into trunks.
   * **Layer check:** after a pass, the tube layering of `harness3d.py` is rebuilt and each layer checked against
     the parts and the other tubes. Where the outer layer would touch a part, that harness is charged 40 x for
     that tube and all cables are routed again (up to 6 passes, the pass with the fewest failures and hits kept).
   * **Suspension:** the 2026 suspension (wishbones, rod ends, chassis tabs, pushrods, tie rods, rockers, dampers;
     `geometry/suspension_keepout.json`, cylinders and oriented boxes) is an
     obstacle like the car's parts, so no lane, jog, drop or hub enters it.
   * **Corners:** the corner looms follow the 2026 corner model,
     `geometry/corners3d.json` (from the suspension hardpoints v2 and the uprights).
     The wheel-sensor board sits on a pad on the inboard side of each upright, forward of the hub; its six
     connectors (U1xx..U6xx = J1..J6) plug into the board's inboard face. The trunk (K1, K2, K4, K5) leaves the
     board inboard, makes a **service loop** beside the upper ball joint (steering +-21.5 deg, checked against the
     wheel, tyre and upright swept about the kingpin axis), is tied along the top (front) or underside (rear) of
     the **upper-wishbone front leg** every 150 mm, and leaves the leg beside its inboard pivot (+-7 mm of bump
     motion there) for the frame lanes and the chassis connector Xxx. K4 goes on along the lanes to the damper pot
     (parallel to the damper, behind it). The Hall speed sensor's DTM sits on a 30 mm pigtail behind the sensor
     boss; K3 runs to it under the hub housing. The brake-disc IR head sits on a 3 mm strip bolted to the outer end
     of the board pad, forward of the hub at axle height, 14 mm from the disc's inboard face (clear of the caliper
     and the speed sensor). The Grid-EYE pod is clamped to the upper-wishbone front leg; no point on the wishbones
     or uprights sees the tread itself (13 in wheels, pickups inside the tyre's fore/aft span), so it looks at the
     inner shoulder.
   * **Direct runs:** the engine sub-harness between engine-mounted sensors runs straight.
   * **Layer passes:** the pass kept is the one with the fewest failures, then the fewest layer hits counted at
     2 m of harness each (a penalty pass can push a loom metres round for one tube, where a standoff clip does).
   * **Result (final car, with FW-A):** 112 cables laid (13 direct or jumpers, 20 on the corner model), 80.6 m of path,
     24 through the grommet, none failed; one (harness, tube) layer still touches a part (chassis-front on the
     cockpit side tube 161 against the seat shell).
3. [`tools/harness3d.py`](tools/harness3d.py) turns the routes into SolidCraft batches, one per harness, written
   to `cad/harness/batch/` (not in the repository: the 3D model is kept private; `00-firewall.json` is a legacy
   no-op, see below). Each harness
   becomes a component with:
   * **Route sketch:** a 3D sketch (`Route <harness>`) of fixed 3D lines and true arcs (0 degrees of freedom).
     Each run between branch points is simplified, then filleted at every corner with a bend radius of
     4 x the bundle OD (at least 12 mm). Every path is sweepable: a shallow corner gets a larger radius so its arc
     is at least 2 x OD long, and a corner the legs leave tighter than 2 x OD (or with a shorter arc) splits the
     run into two pipes with a breakout boot at the joint. Points are written to 4 decimals, so a short arc stays
     tangent to its legs (at 3 decimals SolidCraft refused the 2.8 mm arc of `main W20 W21`).
   * **Bundles:** one **pipe** per run, along that run's lines and arcs, its diameter the OD of every cable on the run.
   * **Layering:** where several harnesses share a tube lane they are **layered** outward from it, in a fixed order
     (main, ecu, chassis-front, rear-gear), each on top of the ones below. A tube's two lanes stack separately.
   * **Standoff:** a harness can leave the stack on a tube and lie beside it on its own P-clips (`STANDOFF` in
     `harness3d.py`). None at present: iteration 8 stood the rear-gear loom off the main hoop's bottom tube, 40
     degrees down, to clear the left radiator's cold hose; on the final car that put it into the seat-bay floor
     panel and the undertray, and on the horizontal lane below it is back in the stack, 4 mm or more from everything.
   * **Lane gap:** on the main hoop's bottom tube, engine side, the whole stack stands 7.5 mm off the tube
     (`LANE_GAP`), not 0.3 mm. FW-A hangs off the tube's aft face with its bottom edge just above the tube: on the
     lane 30 degrees up the main loom ran 0.5 mm into that edge. FW-A is now an obstacle for the router, which takes
     the tube's horizontal aft lane; the main loom (W15 W16 W18) is 7.5 mm off the tube and 12 mm from FW-A. The
     stack is held by standoff P-clips there, so no ties are drawn on that lane.
   * **Grommet leads:** the straight leads run 40 mm ahead of the panel (cockpit) and 20 mm behind it (engine
     side). The engine-side lead stops in front of the oil feed hose, 38 mm behind FW-A under the grommet, and the
     looms turn down there; at 35 mm a loom of the 2 x 2 pack ran 4 mm into the hose.
   * **Cable ties:** a tie ring round the tube and the whole stack every 150 mm along each tube (and wishbone
     leg) the harness follows, 20 mm in from the ends; a tie that would touch a suspension tab or rod end, or come
     within 3 mm of another part of the car (route3d's samples, `DIMORA_OBSTACLES`), slides along the tube (up to
     70 mm) or is left out; there are 81. Where ties are left out (the hoop's bottom tube against the firewall
     panel, the boost and the coolant hoses; the seat-bay floor) the loom is held by P-clips.
   * **Breakouts:** a breakout boot (sphere) at each branch.
   * **Connectors:** a **box per connector**. Connectors that plug into a part (battery, fuse box, ECU, MCB, ETC,
     igniter, wideband, rectifier, coils, gear controller, boost module, clutch control unit, clutch motor and
     position sensor, dash, gear actuator) sit on that part's face, with the cable leaving along the face normal.
     The GCU's J1-J4 are on its underside; the boost terminals and the CCU's J1-J3 are on their inboard (-X) faces
     on the firewall's cockpit face. Inline connectors at a hub sit off the tube, stacked along it.
     A short breakout pipe joins each connector that is offset from its bundle's end.

The firewall (FW-A, a 1 mm aluminium panel on the engine side of the main hoop, from the floor tube up to Z 1055)
belongs to the car assembly, which also holds its **one harness hole** and the grommet ("FW-A harness grommet") at
X 225, Z 856. The four looms pass through it in a 2 x 2 pack (34.7 mm), hole 36.7 mm, grommet OD 44.7 mm.
**`00-firewall.json` is legacy and empty**: it used to build its own panel, hole and grommet, which would double
FW-A. Skip it with the car assembly; `HARNESS_FIREWALL=1 python3 -I harness/tools/harness3d.py` fills it again for
a stand-alone harness model. route3d treats FW-A as an obstacle (only the harness's own bodies, the grommet and the
corner IR brackets are left out of the car mesh). The corner brackets of the mirrored corners (FL, RL) are placed
with proper rotations (det +1), not reflections.

Outputs:

| File | What |
|---|---|
| SolidCraft design `DI-MORA_P2_harness.sc` (kept private, not in the repository) | firewall + nine harness components with their route sketches and features (598 bodies) |
| STEP `DI-MORA_P2_harness.step` (kept private) | the same solids as STEP AP242, mm, car frame (35 MB: SolidCraft writes the swept bends as B-splines) |
| GLB meshes `DI-MORA_P2_harness.glb`, `DI-MORA_P2_exact_with_harness.glb` (kept private) | light meshes of the harness alone and with the car |
| [`calc/harness-3d.tsv`](calc/harness-3d.tsv) | per cable: how it is laid (lanes, direct, local), 3D path length, Manhattan length, cut length |

`routes3d.json` (and the batches made from it) is the iteration-8 routing. The `.sc`, STEP and GLB above (and the
renders) are still the earlier routing on the 2018 CAD: they are rebuilt by running the batches in the CAD session
that holds the car. The car CAD and the 3D harness model are kept private (renders only).

To put the harness into the car in SolidCraft, open the car STEP `DI-MORA_P2_Chassis_ColumnMount.step` (not in
the repository: the car CAD is kept private).
Then either insert `DI-MORA_P2_harness.sc` (`component.insert_design`), or run the batch files in order
(`00-firewall.json` is empty and is skipped when the car already holds FW-A and its grommet). To regenerate everything after a change to `defs.py` or `geometry.py`:

```
python3 -I harness/tools/route3d.py --glb <car>.glb   # routes (numpy, scipy, trimesh); or DIMORA_CAR_GLB=<car>.glb
python3 -I harness/tools/harness3d.py                 # batches
harness/tools/build.sh                   # drawings, cut lengths, BOM, checks
```

A run whose sweep fails in SolidCraft can be listed in `cad/harness/sweep_split.txt` (a local file, read by
`harness3d.py` if present; not in the repository).
It is then swept entity by entity, with a sphere at each joint.

**Checked in SolidCraft (final car, 2026-12-09).** Batches 01-03 and 05-09 were run unchanged in the CAD session
that holds the final car (04 kept from the previous insert, 00 skipped): no sweep or move failures, 0 warnings. The
full assembly rebuilds with 1328 features, 0 errors, 2070 bodies (batches 02-05 were regenerated after this for the
steering column, O-34, below). Clash check of the final GLB (3 mm threshold):

* **Firewall:** exactly four bundles cross FW-A, all through the single grommet bore (X 212-239, Z 842-869), 0.96-4.3 mm
  from the hole edge / grommet lip. No other harness body crosses FW-A, FW-B or FW-C, and none is within 3 mm of FW-A,
  its doubler or clip strip, FW-B or FW-C. `main W15 W16 W18` is more than 10.8 mm from FW-A (the 0.49 mm edge cut
  and the `main tie 11` face cut are gone).
* **Nose shell:** only the `main` FAN Deutsch DT (0.87 mm) and LVMS (1.50 mm) connectors are close to it. Both are
  connectors on their devices beside the shell, not penetrations.
* **Frame tubes:** looms clipped to their tubes sit 0.1-0.4 mm off them by design (not in the check's scope).

History: the earlier routing on the 2018 CAD was checked with `inspect.interference` (598 harness bodies, 974 in
all, volume matched to 1 mm³; the firewall, the grommet and the electronics-bay boxes clear, ends of runs only in
the driver envelope).

**Offline check against the final car (2026-12-09).** Bundles, ties and breakout boots sampled
every 3 mm against the final assembly GLB with the harness's own bodies, the grommet and the IR brackets left out,
sampled every 1.5 mm, and the frame tubes):

| Measure | Final car |
|---|---|
| Cables laid / failed | 112 / 0 |
| 3D path, cut wire | 80.6 m, 299.9 m (iteration 8: 79.6 m, 294.4 m; iteration 7: 75.0 m, 280.0 m) |
| Through the grommet | 24 (all that cross the firewall, including the 48 V gear feed and the clutch motor) |
| Bundle samples within 50 mm of the exhaust | 2 runs, both at the collector beside the GCU: the GCU loom (R02-R14, 13 mm, 16 mm gap over 155 mm) and the fuel-pump lead W16 (31 mm gap over 115 mm), plus 3 samples of R17 at 44 mm; heat-sleeved (below) |
| Inside a part, other than the ends tied to the engine, the pedal box, the 2018 steering wheel and the seat | connector leads (LVMS through the FW-D liner cut-out, stator, clutch motor, brake-light plug, chassis bond point) |
| Within 3 mm of the coolant hoses, the intake, the tank, the oil feed hose, the boost, the CCU, the floor panel, the undertray, FW-B/FW-C | none |
| Within 3 mm of FW-A | only the three looms in the grommet bore, 1.0-2.1 mm from the hole edge (the grommet is between); no tie |
| Inside a frame tube (places), deepest | 13, 2.7 mm (the GCU tee at tube 37) |
| Bends under 3 x OD | 31, 17 of them under 2 x OD and split into two pipes |
| Voltage-drop failures (> 3 %) | none (W15 stator now 12 AWG, E09 injectors 18 AWG: both got longer with the grommet move) |
| Mass vs the iteration-7 harness | **+0.22 kg** (final): wire +196 g (2198 -> 2394 g, TXL-class g/m; the longer coiled lead and the shorter C36 about cancel), DR-1 sleeve about 0.5 m +15 g, about 9 standoff P-clips +25 g, 41 fewer ties -20 g. Supersedes the +0.165 kg of the first iteration-8 routing |

**Offline check against the iteration-7 car (2026-12-09; history, superseded by the final-car check above).** Every bundle of the batches sampled every 3 mm against
the car's parts (the GLB, sampled every 2 mm) and the frame tubes. "Before" is the earlier routing as it lies in the
iteration-7 car; "after" is the committed routing.

| Measure | Before | After |
|---|---|---|
| Cables laid / failed | 106 / 0 | 112 / 0 (CCU cables added) |
| 3D path | 80.1 m | 75.0 m |
| Through the grommet | 16 (2 TB cables went round the outside of the hoop) | 19 (all that cross the firewall) |
| Bundle samples inside a part (part-harness pairs) | 453 (87) | 338 (62) |
| ... of them in the gear actuator, boost, GCU, CCU, clutch actuator, coolant hoses or wing struts | R01 through the gear-actuator casing and coil; hoses at the hoop | none |
| Bundle samples inside a frame tube (places), deepest | 104 (16), 10.3 mm | 100 (14), 3.4 mm |
| Bends under 3 x OD | 30 | 31 (21 of them on the corner looms, unchanged) |
| Voltage-drop failures (> 3 %) | E07, E09, E26, R01 | none (E07 now 16 AWG) |

**Known issues, to settle at the fit check:**

* **Heat sleeves (DR-1) at the collector:** the GCU loom where it climbs to the GCU beside the collector (R02 R03
  R04 R06 R07 R08 R11 R14, about X 632, Y -1400, Z 950; 250 mm of sleeve, 16 mm from the collector at the
  closest), its R17 branch (60 mm) and the fuel-pump lead W16 where it passes the collector (200 mm, 31 mm gap).
  The cable ties within 50 mm of the collector (5, 31-38 mm away) are stainless. 50 mm cannot be kept there: the
  GCU sits 76 mm from the exhaust and its connectors face down onto the collector's path.
* **Hoop bottom tube, engine side:** the main/ecu/chassis-front/rear-gear stack runs on the tube's horizontal aft
  lane, 7.5 mm off the tube on standoff P-clips (X 200-560), 12 mm or more from FW-A's bottom edge and 4 mm or more
  from the floor panel, the undertray and the left radiator's cold hose.
* **Front corner looms at the nose shell:** K1/K2/K4 leave the upper-wishbone front leg at its inboard pivot; CAD
  opened the shell's wishbone pass by 10 mm at the top edge (X 84 / 678, Y -2614, Z 1019) and the final car shows no
  contact there.
* **Throttle body:** C21/C23 reach the DV-E5 plug over the top of the intake duct (a waypoint at X 563, Y -1324,
  Z 1174, under the tank), 3 mm or more from the intake parts and the tank; the plug's place on the throttle body is
  an estimate, settle it with the real part.
* **LVMS and side shutdown button:** their leads leave the back of the switches through the FW-D liner's cut-out
  (1.4 mm overlap with the liner at the cut-out edge in the model).

**Known modelling contacts, not real clashes** (accepted for iteration 8):

* **Seat shell:** unchanged from iteration 7; the looms are routed under the seat shell's edge, which gets edge trim.
  The chassis-front loom on the cockpit side tube 161 is the outer layer of three there and touches
  the seat shell (C14-C35, up to 3.3 mm, under the seat at Y -1850..-1990); the ECU and fuse-box leads (E05, E25,
  S_IGN, FB-B, FB-D, ETC J4) reach the electronics-bay boxes under the seat shell, up to 2.8 mm into it (15 pairs in
  all). Tie that loom under the main and ecu looms there, or give the seat a 10 mm relief over the electronics bay.
* **Engine-mounted ends:** the crank, cam, gear-position, coil and injector leads (E09, E11, E13, E17, R06, GPOS,
  W15) touch the dry-sump engine body over their last 20-50 mm: they are tied to the engine there, by design.
* **Frame tube contacts:** bundles touch frame tubes at 13 places, at most 2.7 mm deep (the GCU tee and R03/E07 on
  tube 37, C10/C11/C15 at the dash tee (252/253), the LVMS trunk (167), C37 (18/84), C25 (216), the corner looms at
  their leg ends). The looms are tied to the tubes; the difference is the tie and bundle model (round bundles on
  a 0.3 mm gap), not a clash.
* **Steering wheel and pedal box:** the 2018 steering-wheel leads (below) and the pedal-box sensor ends sit inside
  those assemblies, where the parts are mounted.

**Other notes:**

* **Gear actuator:** no bundle passes through it any more. The rear-gear loom still follows tube 37 behind the
  hoop past it (R03 GCU -> actuator, 0.57 m, goes round the actuator because the GCU's inboard plug faces away
  from it).
* **Cockpit-face panel run:** the CCU cables cross the firewall's cockpit face at Z 925 on 27 mm standoff P-clips
  (X 240-490), at least 50 mm from primary P1 behind the panel and its heat shield; the clips need a strip or
  rivnuts on FW-A above the boost and the CCU.
* **Steering column (O-34):** nothing static runs along the column any more. XSW sits on a bracket clamped to the
  static column-support tube (Part2), below-left of the column (`geometry.COLUMN3D`), 27-57 mm off the axis and
  10.9 mm from the parts that turn, swept a full turn (more than the +-141 deg lock). C36 leaves it forward and up
  to dash J2, 13.4 mm from that sweep (was: down the column axis through the quick release and the spline-rod bore,
  and a loose XSW 150 mm behind the wheel). The steering-wheel side is a coiled lead (SW1): from the XSW plug,
  8.5 turns on a 32 mm mean diameter, 75 mm off the axis, to a gland in the wheel plate below-left of the hub, on
  the wheel side of the quick release; at rest it is 12 mm or more from the turning parts, at lock it stretches to
  about 150 mm and winds partly round the hub, by design. To take the wheel off, unplug XSW; the coil comes away
  with the wheel. route3d keeps every static run RB (6 mm) from the steering sweep (`steer_sweep`).
* **Steering wheel internals:** the wheel's own loom (switches, splices) is still drawn for the 2018 wheel; its
  leads end inside the new hub parts. Re-place it when the wheel's internal layout is fixed.
* **Free-air convergence:** where harnesses leave a tube for the same place, their bundles converge in free air
  and overlap in the model (drops to the battery, the short run from the grommet exit). On the car these are one
  taped bundle.
* **Tight bends:** 31 bends are tighter than 3 x the bundle OD (listed when `harness3d.py` runs). 17 of them,
  under 2 x OD (corner looms at the service loop and wishbone exits, the R16/R19 lead to SDB_SIDE, C21/C23 at the
  hoop's bottom tube), are not swept round a bend: the run splits there into two pipes with a breakout boot. The
  rest are 2-3 x OD at lane jogs and at the grommet exits. Fine for TXL wire; avoid them with screened cable.
* **CAN stub C16:** the stub from the backbone tee T_ETC to the ETC is drawn out to a lane and back because the
  ETC box blocks a straight lead in the model. Its cut length is fixed at 0.30 m (the CAN stub limit): place the
  tee on the backbone beside the box.
* **Expected contacts:** connectors and leads sit inside the pedal box (the APPS, BSE, BOTS and brake-light switch
  are mounted there).
* **SolidCraft files:** the final routing is checked in SolidCraft (above), but the harness `.sc`, STEP and GLB
  are still the earlier routing. They, and the car CAD, are kept private and are not in the repository.

**Assumptions** (the 2018 team never modelled the harness):

* **Tubes and wire:** frame tube OD 25.4 mm. Wire ODs are SAE J1128 TXL (GXL 8 AWG, SGX 6 AWG). Jacketed and
  screened cables as such; loom OD = 1.2 x sqrt(sum OD²) + 0.6 mm heat-shrink.
* **Connectors:** connector bodies are generic boxes sized from the pin count, not the real housings.
* **Positions:** the engine-sensor and fuel-pump positions are the same estimates the lengths use (`EST` in
  `tools/geometry.py`); the corner positions come from the 2026 corner model (`geometry/corners3d.json`). The
  wheel-board connectors are drawn at the catalogue size of their housings (Micro-Fit 3.0 43645, JST PHR); the
  board's connector layout (J1/J2 top row, J4/J5 middle, J3/J6 bottom) is an assumption.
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
`hardware/gear-shift-controller/connectors.yaml`, `hardware/clutch-control-unit/connectors.yaml`, the fuse box and
the ECU function list, and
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

**Last result (2026-12-09): PASS - 0 errors, 0 warnings, 13 information notes**

```
DI-MORA P2 harness consistency check (harness/check.py)
harnesses: 9   connectors: 177   wires: 359   board pins checked: 281   electrical nodes: 158
boards: main-control-board (daq/hardware/main-control-board/connectors.yaml), wheel-sensor-board (daq/hardware/wheel-sensor-board/connectors.yaml), power-management-board (daq/hardware/power-management-board/connectors.yaml), etc-bspd-2026 (hardware/etc-bspd/rev-2026/connectors.yaml), dashboard (hardware/dashboard/connectors.yaml), gear-shift-controller (hardware/gear-shift-controller/connectors.yaml), clutch-control-unit (hardware/clutch-control-unit/connectors.yaml), fuse-relay-box (harness/fuse-relay-box/connectors.yaml), haltech-elite-1500 (harness/ecu/haltech-elite-1500.yaml)

ERRORS: 0

WARNINGS: 0

INFO: 13
  - C8 dashboard J4 pin 2 unwired (intended: dash grounds through J1)
  - C8 main-control-board J1 pin 3 unwired (intended: CAN0 is a 2-wire pair; ground reference via the star ground)
  - C8 main-control-board J1 pin 4 unwired (intended: 12V_NODES not sent to the ECU/wideband (own supplies))
  - C8 gear-shift-controller J2 pin 4 unwired (intended: clutch-by-wire: the clutch control unit reads the hand-clutch pot (CCU J3.4))
  - C8 gear-shift-controller J2 pin 5 unwired (intended: clutch-by-wire: the clutch control unit supplies the pot (CCU J3.5))
  - C8 gear-shift-controller J3 pin 1 unwired (intended: the gear position switch grounds through the engine; +5V_SENS not needed)
  - C8 wheel-sensor-board J7 not in the harness (intended: AIO auxiliary inputs, spare)
  - C8 power-management-board J6 not in the harness (intended: analog rails for external sensors, spare)
  - C8 dashboard J5 not in the harness (intended: panel buttons, inside the dash shell)
  - C8 dashboard J6 not in the harness (intended: NeoPixel expansion, inside the dash shell)
  - C8 dashboard J7 not in the harness (intended: OLED socket on the PCB)
  - C8 dashboard J8 not in the harness (intended: 7-segment backpack socket on the PCB)
  - C8 gear-shift-controller J7 not in the harness (intended: 2018 clutch-solenoid channel, DNP (not fitted): the clutch control unit replaces it)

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
7. **Clutch paddle.** The hand-clutch pot is now read and supplied by the clutch control unit (CCU J3.4/J3.5,
   through XFW1 and R20); GCU J2.4/J2.5 are not wired. The GCU's clutch-solenoid channel (J7) stays not fitted.
8. **CCU on CAN1.** `MCB_STATUS.NodesAlive` has no spare bit for the CCU (bits 0-7 are used); the CCU's liveness is
   visible from CCU_STATUS (0x0A6) until the frame gets a second byte.
9. **CCU supply window.** The CCU disables its bridge below 9 V, so a cranking dip drops the clutch in: start the
   engine in neutral (the start interlock does not check the gear). The ACS724 has no fault output, so the 30 A
   cycle-by-cycle limit needs a separate comparator on the CCU board.

## Provenance

| Item | Status | Source / reason |
|---|---|---|
| 12 V system, Antigravity AG-801 battery | 2018 | TSR p.18 |
| Haltech Elite 1500, Haltech igniter, Haltech wideband controller | 2018 | TSR p.14-16; CAD parts `Haltech Elite 1500`, `HaltechIgnighter`, `HaltechWB` |
| Positions of battery box, rectifier, fuse box, MCB enclosure, ETC box, ECU, igniter, wideband, gear controller, dash, E-stop, steering wheel, pedal box, coils, alternator wire, gear actuator | 2018 | CAD `Chassis_ColumnMount` (Jan 2018), exact STEP bounding boxes |
| Positions of sensors, uprights, dampers, fuel pump, fan, LVMS, side button, inertia switch, boost module, throttle body | 2026 | estimates (`EST` in `tools/geometry.py`) |
| Two CAN buses, CAN0 ECU-only, CAN1 for dash/ETC/GCU/4 wheel boards | 2018 | TSR Fig.13, PROG slide 3, notebook |
| CAN connector pinout 1 CANL, 2 CANH, 3 GND, 4 +12 V | 2018 | TSR Fig.17 P4/P5 |
| Bit rates, terminations, wheel-board daisy chain | 2026 | `daq/spec/pinmap.yaml`, wheel-board J2 |
| Wideband on CAN0 | 2026 assumption | Haltech WB1-type controller assumed |
| Main board, power board, wheel board connectors | 2026 | their `connectors.yaml` |
| ETC/BSPD connectors and SDC relay contacts | 2026 | `hardware/etc-bspd/rev-2026/connectors.yaml`; 2018 board had a "To SSR relay" header and separate Shutdown / Adv. Shutdown outputs |
| BSPD, ETC Shutdown / Advanced Shutdown concept | 2018 | ETC notice of intent, `hardware/etc-bspd/` |
| Paddles wired to the GCU through the dash, 48 V boost, coil switching | 2018 topology, 2026 connectors | `hardware/gear-shift-controller/connectors.yaml` (2018 driver schematic and blog) |
| Solenoid clutch actuator on a GCU channel | 2018 design (history) | TSR p.42; GCU J7, not fitted in 2026 |
| Clutch by wire: clutch control unit (H-bridge, DC motor + ball screw + cable), FB-E, F07/F17, CAN1 frames 0x0A5-0x0A8 | 2026 | `hardware/clutch-control-unit/`, `firmware/clutch-controller/`, `daq/spec/can_dbc/gen_dbc.py` |
| GCU, boost module, CCU, clutch actuator and oil-tank positions | 2026 | mechanical layout, `geometry/powertrain_aux_2026.json` |
| Grid-EYE AMG8834 (low gain) instead of the 2018 AMG8833 | 2026 | object range -20..100 C; see [Tyre-temperature sensor](#tyre-temperature-sensor) |
| 3D routing on the final 2026 car (iteration 8 plus the CAD close-out) | 2026 | `tools/route3d.py --glb` (car mesh not in the repository) |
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
| One firewall pass-through: a single grommet in FW-A at X 225 / Z 856 (34.7 mm bore, 36.7 mm hole, 44.7 mm OD) | 2026 | design; the panel and grommet are built in the car assembly, the 2018 CAD has no firewall panel |
| 3D harness model: straight runs between route points, bundle ODs, generic connector bodies | 2026 | `tools/harness3d.py` |
| Igniter pin numbers | **not given** | igniter model unknown (the CAD part is a placeholder box) |
| MT-07 crank sensor, gear position switch, injectors, coils, coolant sensor, stator, regulator, starter relay | OEM, checked 2026 | Yamaha MT07A 2014 service manual, chapter 8 (pp. 8-1, 8-7, 8-13, 8-33, 8-134 to 8-141) |
| LSU 4.9, DV-E5, IBT-2 pin orders | 2026, to verify | Bosch data / 2018 ETC P3 order / IBT-2 module header |

*Licence: see the top-level [`LICENSE`](../LICENSE) (documentation and drawings CC-BY-4.0, design files as the rest of the hardware).*
