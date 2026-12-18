# DI-MORA P2 electrical and systems architecture (2017-18)

This page describes the electrical system of DI-MORA P2 as it was designed in 2017-18. It is based on the 2018
electrical-system report, the early-2018 progress-review slides, the July 2017 design notebook and the recovered
design files. Where a detail comes from a single source or could not be checked, the text says so.

## Design approach

The electrical system was the main change from the team's 2016 and 2017 cars, which used a conventional loom around
the ECU. Development followed a fixed sequence: concept, system blocks, diagrams, functional blocks, and only then
schematics and PCBs.

![Development flow](img/architecture/arch_system_development_flowchart.png)

The functions were first ranked by what one season could deliver (2018 report, section 2):

| Required | Desirable | Barely attainable |
|---|---|---|
| Engine management | Suspension and wheel data | Remote pit-station telemetry display |
| Semi-automatic gearbox | On-board data logging | Custom steering wheel, dash and driver interface |
| | GPS and telemetry | Launch control and traction control |
| | Electronic throttle control (ETC) | |
| | CAN connectivity | |

An earlier notebook version (July 2017) also listed video recording, rev-matching and tyre-temperature sensing.

| Function priorities and sensor list (notebook, 2017) | Critical and desirable sensors (notebook, 2017) |
|---|---|
| ![Functions](img/architecture/arch_functions_priority_and_sensor_list_notebook.jpg) | ![Sensors](img/architecture/arch_critical_vs_desirable_sensors_notebook.jpg) |

| System block 1: functions and links | System block 2: functions grouped by where they sit on the car |
|---|---|
| ![Block 1](img/architecture/arch_system_block_01_hand_sketch.jpg) | ![Block 2](img/architecture/arch_system_block_02_physical_placement_sketch.jpg) |

![Main functional block: wheel sensors, steering wheel, ECU, ETC and aero sensors around the main board, radio link to the pit station (notebook, 2017)](img/architecture/arch_main_functional_block_sketch.jpg)

## Two CAN buses

The car has two separate CAN buses. The notebook gives the reason: *"isolate two CAN bus to prevent propagation of
non-critical data to ECU"*.

* **CAN0 (critical):** the Haltech Elite 1500 ECU and the main control board. Only engine-critical traffic.
* **CAN1 (DAQ / auxiliary):** the main control board, the dashboard, the ETC control unit, the gear control unit and
  the four wheel (upright) sensor boards.

The main control board is the only node on both buses, so ECU data needed by the dash and the logger (RPM,
temperatures, pressures) has to pass through it. The bridging firmware was not recovered.

```mermaid
flowchart LR
  subgraph CAN0["CAN0: critical"]
    ECU["Haltech Elite 1500 ECU<br/>engine sensors, injection, ignition"]
  end
  subgraph CAN1["CAN1: DAQ / auxiliary"]
    DASH["Dashboard<br/>Teensy 3.5"]
    ETC["ETC + BSPD<br/>Teensy 3.2"]
    GCU["Gear control unit<br/>solenoid drivers"]
    WB["4x wheel sensor boards<br/>Teensy 3.2"]
  end
  MB["Main control board<br/>Teensy 3.6 (2x native CAN)<br/>logging, GPS, IMU"]
  ECU <--> MB
  MB <--> DASH
  MB <--> ETC
  MB <--> GCU
  MB <--> WB
  MB -- "XTend 900 MHz radio" --> PIT["Laptop: TSR MINI DAQ Logger (C#)"]
  PWR["Power management<br/>LT3501 buck, 2x ACS713, LT1084"] --> MB
  BAT["Antigravity AG-801 Li-ion"] --> PWR
  ETC -. "Advanced Shutdown: fuel-pump cut via ECU" .-> ECU
```

Naming caveat: the 2018 report text says the wheel boards connect to "CAN 2", but the system-layout slide puts them on
the auxiliary bus with the dash, ETC and gear unit. This page follows the slide (CAN1).

![Main board concept: two CAN ports, GPS, IMU (notebook, 2017)](img/architecture/mainboard_concept_sketch_dual_can_gps_imu.jpg)

CAN groundwork in the notebook covered CAN 2.0A (11-bit identifiers) and 2.0B (29-bit), 120 ohm termination,
differential signalling, bit stuffing, the frame layout and the error types. End-to-end CAN was first tested on
Arduinos.

![CAN notes (notebook, 2017)](img/architecture/can_bus_frame_and_differential_signalling_notes.jpg)

## Nodes

| Node | MCU | Bus | Job | What survives |
|---|---|---|---|---|
| **ECU**: Haltech Elite 1500 | (Haltech) | CAN0 | Speed-density fuel and ignition (MAP, IAT, RPM, lambda feedback). Chosen over MoTeC for cost, processor speed, dual CAN, UI and online help, and because it was already owned from the 2016 car. Tuned on a braking-type dynamometer. | Nothing (tune files not recovered) |
| **Main control board** (`TSR_ES_MB_01`) | Teensy 3.6 (180 MHz, 2 native CAN) | CAN0 + CAN1 | Hub between the buses; data logging; GPS (UART breakout); absolute-orientation IMU (I2C breakout, probably a BNO055); Digi XTend 900 MHz telemetry radio (UART); dual-CAN transceiver adapter. "Tested using final components" (progress review). | Schematic image only |
| **Power management** (`TSR_ES_MB_01_Pwr`, 27 Sep 2017) | - | - | LC-filtered 12 V; LT3501 dual buck for 5 V and 3.3 V; LT1084 LDOs for clean analogue rails (5VA, 3.3VA); two ACS713 Hall current sensors (alternator current and total current). Planned to cut alternator load during high power demand. | Schematic image only |
| **Dashboard** | Teensy 3.5 | CAN1 | Driver display: 8-LED NeoPixel shift lights, single-digit 7-segment gear indicator, 4-digit 7-segment display, small OLED, E-stop and switches, on a carbon-fibre panel. The Teensy 3.5 was the only 5 V-tolerant MCU in the selection study. | CAD (kept private; renders in `cad/renders/`), photos; 2026 rebuild in [`hardware/dashboard/`](../hardware/dashboard/) |
| **ETC + BSPD** (`TSR_ES_ETC_01`) | Teensy 3.2 | CAN1 | Drive-by-wire throttle (Bosch DV-E5 40 mm), APPS/TPS plausibility, and a non-programmable analogue/TTL BSPD that latches Advanced Shutdown. | **Full design**, see [`hardware/etc-bspd/`](../hardware/etc-bspd/) |
| **Gear control unit** | (not recorded) | CAN1 | Drives the clutch and double-acting gear solenoids from the steering-wheel paddles. The coils were sized for a pulse of about 43 V; the driver (an n-MOSFET stage, from the owner's description) was not recovered. | Solenoid CAD and calculations, see [`solenoid/`](solenoid/); 2018 driver schematic image; 2026 rebuild in [`hardware/gear-shift-controller/`](../hardware/gear-shift-controller/) |
| **Wheel sensor boards** x4 (`TSR_ES_WB_01`, "TSR_V3_WheelBoard", 1 Nov 2017) | Teensy 3.2 | CAN1 | One per upright: wheel speed, damper displacement, tyre temperature, brake-disc temperature. MCP2551 transceiver, LT1084-5, LC-filtered 12 V. 3D-printed waterproof enclosure on the upright. "Tested and ready to manufacture" (progress review). | Schematic and PCB images; Grid-EYE prototype code in [`daq/legacy-2018/tyre-thermal/`](../daq/legacy-2018/tyre-thermal/) |
| **Pit laptop** | PC | radio | "TSR MINI DAQ Logger", a C# WinForms logger that plots channels against time next to synchronised on-board video. | Screenshot only |

MCU selection (2018 report, Table 2) compared the Arduino Due, TI MSP432, TI TM4C129 and Teensy 3.2, 3.5 and 3.6. The
Teensy 3.6 went on the main board for its two CAN controllers and 180 MHz clock; the Teensy 3.5 and 3.2 went on the
other nodes.

### Main control board

| Main board (Teensy 3.6, XTend 900, IMU, GPS, dual CAN) | Power management (LT3501, 2x ACS713, LT1084) |
|---|---|
| ![Main board](img/architecture/mainboard_schematic_teensy36_xtend900_imu_gps_dualcan.png) | ![Power](img/architecture/mainboard_power_schematic_lt3501_acs713.png) |

### Wheel sensor board

| Schematic (`TSR_ES_WB_01`) | PCB (`TSR_V3_WheelBoard`) |
|---|---|
| ![Wheel board schematic](img/architecture/daq_wheel_sensor_board_schematic.png) | ![Wheel board PCB](img/architecture/daq_wheel_sensor_board_pcb.png) |

| Enclosure on the upright | Prototype sensor hub (TMP007 breakout) |
|---|---|
| ![Enclosure](img/architecture/daq_wheel_board_enclosure_upright_mount.png) | ![Hub](img/architecture/daq_wheel_sensor_hub_prototype_tmp007.jpg) |

### Dashboard and steering wheel

| Dash CAD on the chassis | Dash panel CAD | Steering-wheel render |
|---|---|---|
| ![Dash on chassis](img/architecture/dashboard_cad_on_chassis.png) | ![Dash panel](img/architecture/dashboard_cad_carbon_panel.jpg) | ![Wheel](img/architecture/steering_wheel_render_shift_lights_buttons.png) |

| Dash installed (2018 report) | On-board in daylight: shift LEDs and gear digit |
|---|---|
| ![Dash installed](img/architecture/dashboard_installed_photo.jpg) | ![On-board dash](img/photos/onboard-dash-in-use.jpg) |

The new carbon-fibre steering wheel replaced the earlier oversized steel wheel and carries the paddle shifters
(one micro-switch per paddle in the CAD) and the clutch control.

## Electronic throttle control and BSPD

ETC was new for 2018 (the 2016 and 2017 cars had a cable throttle). Goals: throttle maps per driver and per weather,
clutch-less shifts (blips and cuts), and a path to launch and traction control. The system, as described in the
FSUK 2018 ETC notice of intent:

1. Pedal box with two accelerator pedal position sensors (APPS) and a brake sensor (BSE).
2. Bosch DV-E5 40 mm throttle body with two opposite-slope position sensors.
3. Control unit: a Teensy 3.2 runs the plausibility checks (rule CV1.6.8), drives the throttle motor and talks CAN;
   a non-programmable BSPD compares BSE and TPS (CV1.6.13). **Shutdown** returns the throttle to idle;
   **Advanced Shutdown** cuts the throttle and, through a signal to the ECU, the fuel pump.

Details, schematics, the KiCad conversion and a design review are in [`hardware/etc-bspd/`](../hardware/etc-bspd/).

## Sensors

The full list, with part numbers, nodes and purpose, is in [`sensors.csv`](sensors.csv). In summary:

* **Engine (ECU, CAN0):** lambda (wideband), throttle position, MAP, crank position (Hall per the 2017 notebook; the OEM
  MT-07 pickup is a 2-wire VR sensor per the Yamaha service manual), oil temperature and
  pressure, coolant temperature, intake-air temperature, battery voltage.
* **ETC (CAN1):** APPS1/APPS2, TPS1/TPS2 (in the DV-E5), brake pressure (BSE).
* **Wheel boards (CAN1):** wheel speed (Cherry GS101201 Hall), damper displacement (LVDT or rotary; the report's part
  number "ASS035" is unverified), tyre temperature (Panasonic AMG8833 8x8 Grid-EYE, 10 Hz), brake-disc temperature
  (TI TMP006 in the report text, TMP007 on the prototype and schematic).
* **Main board:** GPS, absolute-orientation IMU, alternator and total current (2x ACS713).
* **Listed in the 2017 notebook but not confirmed as fitted:** fuel flow/level, rotary steering position, brake
  temperature beyond the disc sensor, valve pressure sensors.

## Battery

Antigravity AG-801 (8-cell lithium): chosen for safety, low weight, small size and operation when tilted.

## What was not recovered

Dashboard firmware and PCB, main-board and power-board design files, wheel-board firmware and PCB, gear-control
driver, ETC firmware, the C# logger, the wire-harness drawings and the Haltech tune. The 2018 board images on this
page are the only record of those boards.

2026 reconstructions (designed from the surviving facts, not copies of the lost files):
[`daq/`](../daq/) (main, wheel and power boards, firmware, ground station),
[`hardware/dashboard/`](../hardware/dashboard/) + [`firmware/dashboard/`](../firmware/dashboard/),
[`hardware/gear-shift-controller/`](../hardware/gear-shift-controller/) + [`firmware/gear-controller/`](../firmware/gear-controller/),
[`hardware/etc-bspd/rev-2026/`](../hardware/etc-bspd/rev-2026/) + [`firmware/etc/`](../firmware/etc/), and the wiring
and harness in [`harness/`](../harness/). Their CAN messages are in the DBC
([`daq/spec/protocol.md`](../daq/spec/protocol.md)); the reasoning behind them is in
[`daq/spec/dbc_change_requests/`](../daq/spec/dbc_change_requests/).

The 2026 mechanical reconstruction moves the wheel sensor boards onto aluminium adapter plates on the new uprights;
see [`mechanical.md`](mechanical.md).

*Figures: Team SHARK Racing, University of Moratuwa (2017-18 report, slides and notebook). CC-BY-4.0.*
