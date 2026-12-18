# DI-MORA P2: electrical & systems (Team SHARK Racing, 2017-18)

Electrical, electronics and systems work for **DI-MORA P2**, the Formula Student Class 1 car that
**Team SHARK Racing** (University of Moratuwa, Sri Lanka) designed, built and raced at **Formula Student UK 2018**,
Silverstone. The 2018 files were scattered across old backups; in 2026 they were recovered, converted to open formats
where possible, and documented here. Some parts are original, some recovered, and some reconstructed: the
[status table](#subsystems-and-status) says which.

![DI-MORA P2 render](docs/img/architecture/car_render_project_progress_card_tsr_bd.jpg)

| The lit dash at the unveiling | The ETC + BSPD board as built (April 2018) | On-board, gear digit reading "2" |
|---|---|---|
| ![Dash](docs/img/photos/cockpit-dash-lit.jpg) | ![ETC board](docs/img/photos/etc-bspd-pcb-assembled.jpg) | ![Onboard](docs/img/photos/onboard-gear-indicator.jpg) |

## The car

| | |
|---|---|
| Engine | Yamaha MT-07, 689 cc parallel twin, naturally aspirated, 65 bhp / 62 Nm, dry sump |
| ECU | Haltech Elite 1500 (speed-density, tuned on a dynamometer) |
| Chassis | 4130 steel tube space frame, carbon-fibre body |
| Drivetrain | Chain, limited-slip differential |
| Shifting | Steering-wheel paddles driving a custom solenoid gear actuator; the 2018 design added a solenoid clutch actuator on the gear control unit (the 2026 reconstruction replaces it with clutch by wire, see below) |
| Throttle | Electronic throttle control (Bosch DV-E5 40 mm) with a hard-wired BSPD |
| Mass | **209 kg** at FSUK 2018 scrutineering (target 210 kg) |

### FSUK 2018 results (car #44)

| Overall | Design | Endurance | Skid pad | Acceleration |
|---|---|---|---|---|
| **33rd** | 22nd | 22nd (completed) | 11th | 26th |

More in [`docs/results.md`](docs/results.md).

## 2026 mechanical reconstruction (CAD and simulation only)

In 2026 the car was also rebuilt mechanically, in CAD: the surviving 2018 frame, engine and drivetrain, plus new
suspension corners, frame joints, aero package, two radiators, firewall and the 2018 livery. Each aero part stayed
only if full-car CFD showed a real gain, and every structural check had its pass rule fixed before the run.

**None of it has been built or tested.** All 2026 numbers are calculated or simulated. The car's CAD (the 2018
SolidWorks assembly, the 2026 mechanical model and the 2026 harness model) is kept private; renders only.

| 2026 reconstruction, at 60 km/h | Value |
|---|---|
| Downforce / drag (CFD) | 273 ± 6 N / 200 ± 3 N (L/D 1.36) |
| Front-axle share of downforce | 48.5 ± 0.9 % |
| Diffuser gain, same car with and without | +36.9 N (27.9 N after uncertainties, pass line 20 N) |
| Frame torsional stiffness at the wheels | about 1100 Nm/deg, up from about 940 (calculated) |
| Mass, CAD estimate (not a weighing) | 241.8 kg without driver, with full fuel (4.87 L), oil and coolant; 316.8 kg with a 75 kg driver |

Details: [`docs/aero.md`](docs/aero.md), [`docs/mechanical.md`](docs/mechanical.md),
[`docs/livery.md`](docs/livery.md). Write-up:
[DI-MORA P2 in 2026: re-engineering a Formula Student car in CAD, CFD and FEA](https://sasakuruppuarachchi.github.io/projects:%20other/teamshark/2026/12/18/di-mora-p2-2026-re-engineering.html).

> **Safety:** the 2018 car should not be driven again before its old welds have been dye checked
> ([why](docs/mechanical.md#safety-note)).

| | |
|---|---|
| ![2026 reconstruction, front three-quarter](docs/img/2026/renders/hero-front34.jpg) | ![2026 reconstruction, rear three-quarter](docs/img/2026/renders/hero-rear34.jpg) |

## Architecture in one picture

Two separate CAN buses keep engine-critical traffic away from everything else:

* **CAN0** carries the **Haltech Elite 1500 ECU** and the main control board.
* **CAN1** (DAQ / auxiliary) carries the main control board, the **dashboard** (Teensy 3.5), the **ETC + BSPD**
  unit (Teensy 3.2), the **gear control unit** for the solenoids, and **four wheel sensor boards** (Teensy 3.2:
  wheel speed, damper travel, tyre temperature, brake-disc temperature). The 2026 reconstruction adds a **clutch
  control unit** (Teensy 3.2, H-bridge, DC-motor clutch actuator) on CAN1.

The **main control board** (Teensy 3.6, two native CAN controllers) is the only node on both buses. It also carries
the GPS, an absolute-orientation IMU, data logging, power management (LT3501 buck, ACS713 current sensors) and a
900 MHz XTend telemetry radio to a C# logger on a pit laptop.

```mermaid
flowchart LR
  ECU["Haltech Elite 1500 ECU"] <-- CAN0 --> MB["Main control board<br/>Teensy 3.6, GPS, IMU, logging"]
  MB <-- CAN1 --> DASH["Dashboard<br/>Teensy 3.5"]
  MB <-- CAN1 --> ETC["ETC + BSPD<br/>Teensy 3.2"]
  MB <-- CAN1 --> GCU["Gear control unit<br/>(solenoids)"]
  MB <-- CAN1 --> CCU["Clutch control unit (2026)<br/>Teensy 3.2, H-bridge"]
  MB <-- CAN1 --> WB["4x wheel sensor boards<br/>Teensy 3.2"]
  MB -. "XTend 900 MHz" .-> PIT["Pit laptop logger"]
```

Nodes, buses, sensors and their purpose: [`docs/architecture.md`](docs/architecture.md) and
[`docs/sensors.csv`](docs/sensors.csv).

## Subsystems and status

| Subsystem | Where | Status | What is there |
|---|---|---|---|
| ETC + BSPD board | [`hardware/etc-bspd/`](hardware/etc-bspd/) | **Original** (Altium, Jan 2018) + **converted** to KiCad 9 in 2026 | Schematics, placed (unrouted) PCB, BOM, netlist-verified KiCad conversion, circuit description, revision history, design review. The routed April 2018 revision survives only as a photo and a screenshot. |
| Tyre-temperature prototype (Grid-EYE) | [`daq/legacy-2018/tyre-thermal/`](daq/legacy-2018/tyre-thermal/) | **Original** code (Nov 2017 - Feb 2018), unchanged | Arduino sketches, Processing bicubic viewer, 2026 code review |
| Whole-car CAD | [`cad/`](cad/) | **Recovered** in 2026: exact STEP via Onshape, plus display meshes from the SolidWorks cache | Renders only (whole car, team-designed frame, dash, steering wheel, paddle shifter and gear actuator, SolidWorks previews). The CAD itself is kept private |
| Solenoid clutch and gear actuators | [`docs/solenoid/`](docs/solenoid/), [`cad/`](cad/) | **Recovered** (2018 figures, CAD renders) + coil calculator **reconstructed** in 2026 | Trade study, 2018 hand calc reproduced in copper and recomputed for the aluminium coils, Maxwell results |
| ETC + BSPD, 2026 revision | [`hardware/etc-bspd/rev-2026/`](hardware/etc-bspd/rev-2026/), [`firmware/etc/`](firmware/etc/) | **Reconstructed** in 2026 (the 2018 firmware is lost) | Board revision fixing the 2018 errata (CAN on the right pins, external IBT-2 bridge as built, an MCU-independent BSPD with a comparator and latch, relay in the shutdown circuit). Routed PCB, Gerbers. Firmware: APPS/TPS plausibility, PID with spring feed-forward, blip/cut over CAN, limp modes (543 host checks, CI-built) |
| Dashboard | [`hardware/dashboard/`](hardware/dashboard/), [`firmware/dashboard/`](firmware/dashboard/), [`cad/`](cad/) | CAD (renders only, the CAD is kept private) and photos **recovered**; PCB and firmware **reconstructed** in 2026 | Teensy 3.5 on CAN1, 8 NeoPixel shift lights, 4-digit display, gear digit, OLED. Routed 181 x 74 mm PCB sized from the dash CAD. Firmware: shift lights, warning priority, pages, daylight brightness (1056 host checks, CI-built) |
| Gear-shift controller | [`hardware/gear-shift-controller/`](hardware/gear-shift-controller/), [`firmware/gear-controller/`](firmware/gear-controller/) | 2018 driver schematic survives as an image; **reconstructed** in 2026 | Four 48 V low-side solenoid channels with gate drivers, current sense and a fast-decay clamp; ignition-cut output. Routed PCB. Firmware: up/down-shift sequences with cut/blip over CAN, gear sensing, interlocks, coil thermal model (27 host tests, 146 checks, CI-built) |
| Clutch by wire (2026 addition) | [`hardware/clutch-control-unit/`](hardware/clutch-control-unit/), [`firmware/clutch-controller/`](firmware/clutch-controller/) | **New** in 2026, replaces the 2018 solenoid clutch; not built or tested | Interface contract (connectors checked by `harness/check.py`): full H-bridge of four 40 V MOSFETs, ACS724 current sense, Teensy 3.2 on CAN1, driving a 12 V DC motor and ball screw on the MT-07 release lever. Firmware: position loop, hand-clutch paddle map, launch bite point, GCU clutch dips over CAN, fail-safes on CAN loss, over-current and supply (24 host tests, 4764 checks, CI-built) |
| Wiring and wire harness | [`harness/`](harness/) | **Reconstructed** in 2026 (the 2018 harness drawings are lost) | System diagrams (power distribution, shutdown circuit, CAN topology), 9 WireViz sub-harnesses with lengths from the car CAD, wire-gauge and fuse calcs, BOM, and `check.py`, which cross-checks every harness pin against the boards (CI). 3D model of the harness and a firewall with a single grommet in the car CAD (SolidCraft), checked for interference; the 3D model is kept private, renders only |
| System architecture and sensor list | [`docs/`](docs/) | **Reconstructed** in 2026 from the 2018 report, slides and notebook | Architecture write-up, sensor CSV, results |
| DAQ: main board, wheel boards, power board, logger | [`daq/`](daq/) | 2018 files **lost** (images only); **reconstructed** in 2026 | KiCad 9 schematics and routed 2-layer PCBs for 3 boards (ERC/DRC clean, Gerbers), Teensy firmware (PlatformIO, CI-built), CAN DBC + protocol, Python ground station with EKF + lap simulator (38 tests). Not yet run on hardware |
| Haltech tune, 2018 harness drawings, 2018 firmware | - | **Not recovered** | Haltech Elite 1500 pins and CAN broadcast frames are now checked against Haltech's published wiring diagram and CAN protocol V2.35; the MT-07 parts now follow Yamaha's 2014 service manual; the igniter is still marked "verify" |
| Mechanical reconstruction: frame joints, suspension corners | [`docs/mechanical.md`](docs/mechanical.md) | **Reconstructed** in 2026, CAD and FEA only; not built | Floor shear panels, five tubes with thicker walls, new pickup brackets, rocker joints, damper bridges; uprights, hubs, disc carriers, 7010 bearings; life limits and dye-check intervals. Mechanical CAD not published, renders only |
| Aero and cooling | [`docs/aero.md`](docs/aero.md) | **Reconstructed** in 2026, CFD only; the 2018 car raced without wings | Two-element wings, undertray and diffuser, engine cover, two radiators; full-car OpenFOAM results, diffuser A/B, balance trim, cooling margin |
| Livery | [`docs/livery.md`](docs/livery.md) | 2018 scheme **reconstructed** from photos and video; two 2026 additions | Stripes, marks, Yaka mask on the rear wing; renders in the unveiling state |

## Renders

All 2026 boards are generated by script (KiCad 9 in Docker) and autorouted with Freerouting, then checked with
KiCad's ERC and DRC (0 errors on every board). Routing is repeatable: the DSN is sorted and Freerouting runs
single-threaded from a pinned image, so a rebuild gives the same tracks. Module pinouts and power parts are checked
against public datasheets (sources in each board's README). None has been fabricated or tested yet.

| DAQ main board | ETC + BSPD rev 2026 | Dashboard | Gear-shift controller |
|---|---|---|---|
| ![Main](daq/hardware/main-control-board/exports/main-control-board-3d-iso.png) | ![ETC](hardware/etc-bspd/rev-2026/exports/etc-bspd-2026-3d-iso.png) | ![Dash](hardware/dashboard/exports/dashboard-render-iso.png) | ![GCU](hardware/gear-shift-controller/exports/pcb/gear-shift-controller-3d-iso.png) |

![Shutdown circuit](harness/schematic/2-shutdown-circuit.png)

| Whole car | Solenoid gear actuator | Steering wheel and paddles |
|---|---|---|
| ![Car](cad/renders/exact_iso.png) | ![Gear actuator](cad/renders/sub_gear_actuator.png) | ![Wheel](cad/renders/sub_steering_wheel.png) |

2026 mechanical reconstruction, in the unveiling livery (renders only; the 2026 mechanical CAD is kept private):

| Side | Top | Front |
|---|---|---|
| ![Side](docs/img/2026/renders/side.jpg) | ![Top](docs/img/2026/renders/top.jpg) | ![Front](docs/img/2026/renders/front.jpg) |

## Repository layout

```
hardware/etc-bspd/     ETC + BSPD board: Altium originals, KiCad 9 conversion, exports, docs; rev-2026/ redesign
hardware/dashboard/    2026 dashboard board (KiCad, generated + routed)
hardware/gear-shift-controller/  2026 solenoid driver / gear control unit board
hardware/clutch-control-unit/    2026 clutch-by-wire unit: interface contract (connectors.yaml)
firmware/              2026 firmware: etc/, dashboard/, gear-controller/, clutch-controller/ (PlatformIO, host tests)
harness/               2026 wiring + harness design (WireViz, system diagrams, check.py)
cad/                   renders of the car CAD (2018 and the 2026 harness model); the CAD itself is kept private
docs/                  architecture.md, sensors.csv, results.md, aero.md, mechanical.md, livery.md, solenoid/, img/
docs/img/2026/         renders and CFD plots of the 2026 mechanical reconstruction (no CAD)
daq/legacy-2018/       original 2017-18 DAQ code (tyre-thermal)
daq/                   2026 DAQ reconstruction (hardware/, firmware/, software/, spec/)
LICENSES/              licence texts
```

## Licences

* Hardware design files: **CERN-OHL-P-2.0**
* Code: **MIT**
* Documentation, figures, photos and renders: **CC-BY-4.0**

See [`LICENSE`](LICENSE) for which files fall under which licence and for the third-party exceptions (vendor parts
in the CAD renders). Nothing here is certified for use on a vehicle.

## Credits

**Team SHARK Racing, University of Moratuwa** (2017-18 season). The car, its photos and the 2018 figures are the
team's work.

Electrical and systems design, and the 2026 recovery: Sasanka Kuruppuarachchi
([@SasaKuruppuarachchi](https://github.com/SasaKuruppuarachchi)), Chief Electrical & Systems Engineer.
