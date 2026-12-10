# DI-MORA P2 data acquisition system (DAQ)

> **This is a 2026 reconstruction, not the original code.** The DAQ firmware and ground-station software written
> for Team SHARK Racing's 2017-18 Formula Student car were lost. Only the AMG8833 tyre-temperature prototype
> survives (in [`legacy-2018/tyre-thermal/`](legacy-2018/tyre-thermal/)). Everything in `firmware/`, `software/`
> and `spec/` (apart from `spec/pinmap.yaml`, which belongs to the hardware design) was written in 2026 from the
> surviving design documents. It compiles and its tests pass, but **it has not run on the car or on real boards.**
> The [Provenance](#provenance) section lists what comes from 2018 and what was assumed in 2026.

| Folder | Contents |
|---|---|
| [`spec/`](spec/) | [`protocol.md`](spec/protocol.md) (CAN IDs, rates, scaling, radio framing, SD log format), the DBC files in [`can_dbc/`](spec/can_dbc/) and the hardware pin map [`pinmap.yaml`](spec/pinmap.yaml) |
| [`firmware/main-control-board/`](firmware/main-control-board/) | Teensy 3.6: dual CAN hub, GPS, IMU, EKF, SD logging, XTend telemetry, power management, dashboard feed |
| [`firmware/wheel-node/`](firmware/wheel-node/) | Teensy 3.2, one per upright: wheel speed, damper position, tyre and brake-disc temperature |
| [`firmware/lib/`](firmware/lib/) | Shared code: `dimora_core` (EKF, NMEA, framing, log format, filters; no Arduino dependency) and `dimora_can` (pack/unpack C generated from the DBC by cantools) |
| [`software/`](software/) | Python package `dimora_daq`: telemetry receiver, live dashboard, SD-log converter, reference EKF, lap simulator, tests |
| [`hardware/`](hardware/) | KiCad reconstruction of the boards (separate work) |
| [`legacy-2018/`](legacy-2018/) | The surviving 2018 tyre-thermal prototype code, unchanged |

The car-level 2018 architecture and sensor list are in [`../docs/architecture.md`](../docs/architecture.md) and
[`../docs/sensors.csv`](../docs/sensors.csv).

## 1. What the 2018 DAQ was meant to do

The 2018 electrical-system report sets the DAQ's job as "sensing all the data related to engine, suspension,
brakes and chassis; logging them onboard and transmitting them real time to a remote computer for further
analysis", so that engine and suspension tuning becomes faster and simulation models can be checked against
measurements (TSR p.41). In the function ranking, suspension/wheel data, onboard logging, GPS and telemetry and CAN
connectivity were *desirable*, and a live pit-station display was *barely attainable* (TSR p.9; notebook page
`arch_functions_priority_and_sensor_list_notebook.png`).

The architecture that survives in the 2018 documents:

```mermaid
flowchart LR
  subgraph CAN0["CAN0: ECU / critical bus"]
    ECU["Haltech Elite 1500 ECU"]
  end
  subgraph MCB["Main control board (Teensy 3.6)"]
    direction TB
    GPS["GPS (UART)"]
    IMU["Absolute-orientation IMU (I2C)"]
    LOG["Data logging"]
    PWR["Power management<br/>2x ACS713 current sense"]
  end
  subgraph CAN1["CAN1: auxiliary bus"]
    DASH["Dashboard + steering wheel"]
    GCU["Gear control unit"]
    ETC["ETC control unit"]
    WN["4x wheel sensor boards (Teensy 3.2)"]
  end
  ECU <--> MCB
  MCB <--> DASH
  MCB <--> GCU
  MCB <--> ETC
  MCB <--> WN
  MCB -- "UART" --> XT["Digi XTend 900 MHz"] -. radio .-> PIT["Pit laptop: C# 'TSR MINI DAQ Logger'<br/>(plots + synced video)"]
```

* **Two isolated CAN buses** so that non-critical traffic never reaches the ECU: CAN0 for the ECU and critical data,
  CAN1 for the dash, ETC, gear control and wheel boards. The main control board is the hub (TSR p.20-22, Fig.13;
  progress deck slide 3; notebook "isolate two CAN bus to prevent propagation of non-critical data to ECU").
* **Main control board:** Teensy 3.6, chosen from six MCUs largely for its two native CAN controllers; XTend 900 MHz
  radio on UART, an "AbsOrientIMU" on I2C, a GPS breakout on UART and a dual-CAN transceiver (TSR p.16-17 Table 2,
  p.22-23 Fig.17). Power stage: two ACS713 Hall current sensors (alternator and total circuit), LT3501 dual buck,
  LT1084 LDOs (TSR p.29-30 Fig.27), with the intent to "automatically cut alternator load at high power demanding
  situations" (TSR p.43).
* **Wheel sensor board** on each upright, in a 3D-printed waterproof box: Teensy 3.2 + MCP2551 + LT1084-5
  (schematic `TSR_ES_WB_01`, 1/11/2017). Sensors (TSR p.17 Table 3, p.24-27):
  * Cherry GS101201 Hall-effect wheel speed, "to detect slippage";
  * suspension position (LVDT / rotary, part number illegible), "to detect roll and dive and to set suspension
    settings";
  * AMG8833 Grid-EYE 8x8 IR array at 10 Hz for tyre temperature, with bicubic up-sampling of the 64 pixels for
    display;
  * TI TMP006/TMP007 IR thermopile for brake-disc temperature, "to detect brake fade and adjust brake bias".
* **Ground software:** a Visual C# "TSR MINI DAQ Logger" with Load Data / Car Operation / Video tabs, selectable
  channels (RPM, coolant temperature, oil pressure, rear left/right, electrical current, lambda, speed) and video
  synchronised to the plot (TSR p.28 Fig.26).
* **State estimation:** the owner's summary deck describes the main board's DAQ software as an EKF fusing GPS, IMU
  and wheel speed. The project blog states that the localisation reached about 5-8 cm. That figure is the owner's
  claim; it does not appear in the 2018 report or progress deck, and nothing in this reconstruction reproduces or
  verifies it.

## 2. The 2026 reconstruction

```mermaid
flowchart LR
  subgraph WN["wheel-node x4 (Teensy 3.2)"]
    HALL["Hall ISR<br/>period -> rad/s"] --> FAST
    POT["damper pot<br/>1 kHz ADC + Butterworth"] --> FAST["WHEEL_FAST 100 Hz"]
    AMG["AMG8833 8x8<br/>inner/middle/outer"] --> SLOW["WHEEL_TYRE + WHEEL_BRAKE 10 Hz"]
    IR["TMP007 or MLX90614"] --> SLOW
  end
  subgraph MCB["main-control-board (Teensy 3.6)"]
    C0["CAN0 1 Mbit/s<br/>Haltech decode"]
    C1["CAN1 500 kbit/s"]
    EKF["EKF 100 Hz<br/>IMU predict, wheel + GPS update"]
    SD["SD logger<br/>LOGnnnnn.DPL"]
    TLM["telemetry scheduler<br/>A5 5A ... CRC16"]
    DASHF["DASH_DISPLAY 20 Hz"]
    PM["POWER_STATUS + ALT_CUT"]
  end
  FAST --> C1
  SLOW --> C1
  BNO["BNO055"] --> EKF
  GPSM["MTK3339 GPS 10 Hz"] --> EKF
  C1 --> EKF
  C0 --> SD
  C1 --> SD
  EKF --> C1
  C0 --> DASHF --> C1
  C0 --> TLM
  C1 --> TLM
  TLM --> XT["XTend 9600 baud"] -.-> RX["dimora-daq rx / dash"]
  SD -.-> CONV["dimora-daq log2csv<br/>CSV / Parquet"]
```

### Firmware

* **wheel-node** ([`src/main.cpp`](firmware/wheel-node/src/main.cpp)): reads its corner (FL/FR/RL/RR) from two
  solder jumpers, time-stamps Hall edges in an interrupt and converts them to wheel angular speed (12-tooth trigger
  wheel assumed), samples the damper pot at 1 kHz through a 25 Hz Butterworth low-pass and differentiates it for
  damper velocity, splits the Grid-EYE grid into inner/middle/outer tread bands (Adafruit_AMG88xx; AMG8834 on the 2026 build), reads a TMP007
  or, if absent, an MLX90614 on the same I2C bus, and transmits at fixed rates. All four corners share one frame
  layout at `base + corner`.
* **main-control-board** ([`src/main.cpp`](firmware/main-control-board/src/main.cpp)): FlexCAN_T4 on both
  controllers (CAN0 on the ALT pins 29/30, CAN1 on 33/34, per the 2018 schematic), NMEA GGA/RMC parsing with an
  MTK3339 set to 115200 baud and 10 Hz, BNO055 at 100 Hz, the EKF, logging of every frame on both buses plus its own
  transmissions to the built-in SD card, the XTend downlink, the dashboard frames, node-alive monitoring, and
  power management (battery voltage, two ACS713 channels, an alternator load-shed output with hysteresis and a
  10 s cap).
* **EKF** ([`dimora_ekf.h`](firmware/lib/dimora_core/src/dimora_ekf.h)): a planar kinematic model with state
  `[x, y, yaw, v, gyro bias, accel bias]`; the IMU's longitudinal acceleration and yaw rate drive the prediction;
  updates come from the mean front (undriven) wheel speed at 100 Hz and GPS position (sigma from HDOP), speed and
  course at 10 Hz. Chi-square gates reject GPS jumps and wheel lock-ups. The same filter is in Python
  ([`ekf.py`](software/src/dimora_daq/ekf.py)), and a test compiles the C++ header with g++ and checks that both
  produce the same state on the same input (to 1e-6 m in double precision, and within 1 cm for the float build
  that runs on the Teensy).

### Ground-station software (`dimora_daq`)

| Command | What it does |
|---|---|
| `dimora-daq rx --port /dev/ttyUSB0 --record run.bin --csv run.csv` | Receive the XTend stream, check CRCs, decode with the DBC, record the raw bytes |
| `dimora-daq dash --port /dev/ttyUSB0` (or `--file run.bin`, or `--sim`) | Live matplotlib dashboard: track map, speed, rpm, dampers, tyre bands, brake temperatures |
| `dimora-daq log2csv LOG00001.DPL out/ [--format parquet] [--layout long]` | Convert an SD log to one CSV/Parquet per message, or one long table |
| `dimora-daq sim --track circuit\|skidpad --plot ekf.png --log sim.DPL --telemetry sim.bin` | Synthetic lap with noisy sensors -> EKF -> plot, plus a synthetic SD log and radio stream |
| `dimora-daq codegen [--check]` | Regenerate the firmware's C pack/unpack code from the DBC |

The original logger's video synchronisation is not reconstructed. `GPS_TIME` (UTC, 1 Hz) and `LOG_MARKER` records
(driver button, power-up) are in the log so that video can be aligned afterwards.

![Dashboard replaying a simulated lap](software/docs/dashboard_sim.png)

*Dashboard replaying the simulator's radio stream (simulated data).*

### Simulated EKF results

The simulator drives a generic 1.27 km loop (not a survey of any real track) and the FS skid-pad, with a
BNO055-class IMU (gyro bias 0.008 rad/s, accel bias 0.12 m/s^2) and a 10 Hz GPS with 0.9 m white noise per axis.
On the default seeds:

| Run | GPS fix error (RMS) | EKF position error (RMS / 95th pct) | Yaw error (RMS) |
|---|---|---|---|
| circuit, 2 laps | 1.30 m | 0.28 m / 0.46 m | 0.32 deg |
| skid-pad | 1.28 m | 0.30 m | 0.45 deg |

These numbers only show that the filter works on its own model with these noise levels. They are not a
measurement of the 2018 system, and they say nothing for or against the 5-8 cm figure, which would need much
better GPS input (for example RTK) than the one simulated here.

![EKF on the simulated circuit](software/docs/sim_circuit_ekf.png)

## 3. Build and run

Firmware (PlatformIO, Teensy platform 6.1):

```bash
pip install --user platformio
cd daq/firmware/wheel-node         && pio run      # Teensy 3.2 (board id teensy31)
cd daq/firmware/main-control-board && pio run      # Teensy 3.6
pio run -t upload                                  # with the board connected
```

Library dependencies are fetched by PlatformIO: Adafruit AMG88xx, Adafruit BNO055 and Adafruit Unified Sensor.
FlexCAN_T4, SD and Wire come with the Teensy framework.

Software (Python 3.9+):

```bash
cd daq/software
pip install -e ".[test]"          # numpy, cantools, pyserial, matplotlib (+ pytest, pyyaml, pandas, pyarrow)
pytest -q                         # 38 tests; the native ones need g++
dimora-daq sim --track skidpad --plot skid.png
dimora-daq dash --sim
```

CI: [`.github/workflows/daq-firmware.yml`](../.github/workflows/daq-firmware.yml) builds both firmware images,
checks that the DBC and generated C code are up to date, and runs the tests.

Before driving with it:

1. The Haltech frames in [`can_dbc/di_mora_p2_can0_haltech.dbc`](spec/can_dbc/di_mora_p2_can0_haltech.dbc) are
   checked against Haltech's broadcast protocol V2.35.0 (see below). Confirm with a CAN capture from the car's ECU
   (its firmware and the frames enabled in the tune), and check the DLC, which the document does not state.
2. Calibrate each damper (`DAMPER_ZERO_COUNTS`, `DAMPER_STROKE_MM`), count the trigger teeth (`TRIGGER_TEETH`),
   measure the rolling radius (`EkfParams.wheel_radius`), and set the IMU mounting (`IMU_AXIS`, `IMU_SIGN`).
3. Point each Grid-EYE (AMG8834) so that its columns span the tread, and check which side is inboard on each corner.

## 4. Known limitations

* **Sensor ranges.** The 2018 AMG8833 read only up to 80 C, which hot slicks exceed; the 2026 build fits the
  low-gain AMG8834 of the same family (object -20..100 C, same footprint, address and registers; decision in
  [`harness/README.md`](../harness/README.md)), and the wheel node flags pixels at 99.5 C as saturated. The TMP007 is obsolete and its object range is far below brake-disc temperatures, so in practice the
  wheel node also accepts an MLX90614 (a high-temperature variant is needed for discs).
* **Vehicle model.** The EKF assumes the car moves along its heading (no side-slip), a flat road, and a known
  rolling radius; GPS latency is ignored. The simulator has the same simplifications, which flatters the results.
* **Timestamps** in the SD log are taken when the main loop handles a frame, not at the CAN controller.
* **Radio budget.** The telemetry schedule (about 740 bytes/s) is sized for the XTend's 9600-baud factory setting.
* **Untested on hardware.** Both firmware images compile without warnings; none of it has run on a Teensy yet.

## Provenance

### From the 2018 sources

"TSR" is the 2018 electrical-system report (`TSR work.pdf`). Page numbers are the printed ones; the PDF page is
5 higher. "Deck" is the 2018 progress-review deck (`Electrical_Final_Progress.pdf`). "Notebook" is the July 2017
OneNote notebook of handwritten pages.

| Fact used here | Source |
|---|---|
| DAQ purpose; DAQ enables the ECU's traction control | TSR p.41-42 |
| Function ranking (required / desirable / barely attainable) | TSR p.8-9; notebook page with the functions and sensor list |
| Two independent CAN networks; CAN0 = ECU + data logging, CAN1 = dash, ETC, gear control, wheel boards; main board as hub | TSR p.20-22 Fig.13, p.42; deck slide 3; notebook |
| Wheel boards on "CAN 2" in one place (treated as CAN1) | TSR p.24 |
| CAN groundwork: 2.0A/2.0B, 120 R termination, frame layout, error types; first tests on Arduinos | Notebook CAN page; TSR p.21 |
| Teensy 3.6 main board, Teensy 3.2 nodes | TSR p.16-17 Table 2 |
| Main board: XTend 900 MHz on UART, AbsOrientIMU on I2C, GPS on UART, dual-CAN adapter (CAN0 pins 29/30, CAN1 33/34) | TSR p.23 Fig.17 |
| Power: two ACS713 (alternator, total), LT3501, LT1084; alternator load cut at high demand | TSR p.29-30 Fig.27, p.43 |
| Wheel board: Teensy 3.2, MCP2551, LT1084-5, sensor header; TMP007 on I2C; WS_OUT on pin 2 | TSR p.24-26 Fig.19 (`TSR_ES_WB_01`, 1/11/2017) |
| Wheel sensors and their purposes (slip; roll, dive, set-up; tyre temperature; fade and brake bias) | TSR p.17 Table 3, p.24 |
| AMG8833 at 10 Hz; bicubic up-sampling of the 8x8 grid | TSR p.26-27; [`legacy-2018/tyre-thermal`](legacy-2018/tyre-thermal/) |
| C# logger with channel selection and synced video | TSR p.28 Fig.26 |
| Haltech Elite 1500 with dual CAN | TSR p.14-16 |
| EKF from GPS + IMU + wheel speed; 5-8 cm localisation | Owner's summary deck and project blog (claim, not verified) |

### 2026 assumptions and choices

| Item | Choice | Why / status |
|---|---|---|
| Every CAN ID, rate, scaling and layout on CAN1 | See [`protocol.md`](spec/protocol.md) | Original lost |
| CAN1 bit rate 500 kbit/s; CAN0 1 Mbit/s | From `pinmap.yaml` | Assumed (Haltech default for CAN0) |
| Haltech CAN0 frames 0x360-0x3E0 | Checked against "Haltech CAN Broadcast Protocol (V2.35.0)" (Haltech document; public copy https://www.ptmotorsport.com.au/wp-content/uploads/2022/09/Haltech-CAN-Broadcast-Protocol-V2.35.0-1.pdf, Haltech's copy attached to https://support.haltech.com/portal/en/kb/articles/haltech-can-ecu-broadcast-protocol). Two independent open-source implementations agree (rusEFI `can_dash_haltech.cpp`, ColoradoStateFSAE `haltech-can` DBC) | IDs, byte ranges, sign, scaling, offsets, units, rates verified; ThrottlePosition made unsigned, IgnAngleTrailing removed (not in V2.35.0). DLC (8) and exact periods not stated by the document. Not yet compared with a capture from the car |
| Telemetry framing, CRC-16/CCITT-FALSE, schedule; XTend at 9600 baud | `protocol.md` section 4 | The 2018 report only says a UART protocol was "proposed" |
| SD log format (`.DPL`, 16-byte records) | `protocol.md` section 5 | Original lost |
| IMU = BNO055 at 0x28; GPS = MTK3339 (Adafruit Ultimate GPS) | `pinmap.yaml` | 2018 schematic only says "AbsOrientIMU" and "GPS Backpack" |
| Pins not on the 2018 schematics (GPS moved to Serial2, wheel-board CAN on pins 3/4, damper on A0, ID jumpers, LEDs, ADC dividers) | `pinmap.yaml`, mirrored in `firmware/*/include/pins.h` (a test checks they match) | Hardware reconstruction |
| EKF model, states, noise values, gates | `dimora_ekf.h` / `ekf.py` | Original lost; only "EKF from GPS + IMU + wheel speed" is known |
| 12-tooth trigger wheel, 75 mm damper pot, 0.2286 m rolling radius, 1.2 m track | Firmware constants / simulator | Unknown, to be measured |
| Tyre bands = column thirds of rows 2-5; mirror-image mounting left/right | `dimora_signal.h` | Assumed mounting |
| MLX90614 accepted as brake-disc sensor | Wheel node auto-detect | TMP007 is obsolete |
| Shift-light rpm, warning thresholds, alternator load-shed rule (TPS > 90 %, battery > 12.6 V, max 10 s) | `main-control-board/src/main.cpp` | 2018 intent, 2026 numbers |
| Python ground station (matplotlib dashboard) instead of C# WinForms; no video sync | `software/` | Lightweight stand-in |
| Simulated circuit, skid-pad, sensor noise | `sim.py` | Synthetic; the circuit is generic and not a real track |

The code is MIT-licensed with the rest of the repository. cantools generates the C files in
`firmware/lib/dimora_can/` and they keep cantools' MIT notice.
