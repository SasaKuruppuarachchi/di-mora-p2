# DAQ hardware: 2026 reconstruction

> **This is a reconstruction, not the original.** The 2017-18 Altium projects for the
> DI-MORA P2 data-acquisition boards are lost. These KiCad 9 schematics were rebuilt in
> 2026 from what survives: the TSR training report, the progress-review slides, the
> handwritten OneNote pages and photos. Every design decision is listed in the
> [Provenance](#provenance) table as either taken from a 2018 source or a 2026 assumption.
> Where the 2018 drawings contain an obvious mistake, the reconstruction corrects it and
> says so. The PCB layouts are entirely 2026 work (no 2018 layout files survive). Nothing here
> has been built or tested.

Original design: K.A.S. (Sasanka) Kuruppuarachchi, Chief Electrical & Systems Engineer,
Team SHARK Racing, Formula Student UK 2018 (car DI-MORA P2).

| Board | Folder | MCU | CAN bus | 2018 drawing it is based on |
|---|---|---|---|---|
| Main control board | [`main-control-board/`](main-control-board/) | Teensy 3.6 | CAN0 + CAN1 | TSR Fig.17 "Main board HL schematic" (TSR PDF p.28) |
| Wheel sensor board (x4) | [`wheel-sensor-board/`](wheel-sensor-board/) | Teensy 3.2 | CAN1 | TSR Fig.19 `TSR_ES_WB_01`, 1/11/2017 (TSR PDF p.30) |
| Power management board | [`power-management-board/`](power-management-board/) | none | none | TSR Fig.27 `TSR_ES_MB_01_Pwr`, 27/9/2017 (TSR PDF p.35) |

The MCU pin assignments are in [`../spec/pinmap.yaml`](../spec/pinmap.yaml), which is the
contract with the firmware. Every schematic follows it.

Source abbreviations used below:

* **TSR**: `extra_sources/TEAM SHARK RACING FSUK 2018/TSR work.pdf` (training report, 51 pages). "p." is the printed page number and "PDF p." is the page in the PDF file.
* **PROG**: `extra_sources/TEAM SHARK RACING FSUK 2018/Electrical_Final_Progress.pdf` (progress-review slides).
* **ONE**: the OneNote notebook `Project notes electrical system.one`. The images carved from it are in `docs_mining/figures/` (main-board concept sketch, sensor list, CAN notes).
* **ENR**: `docs_mining/BLOG_ENRICHMENT.md` (the docs agent's digest of the above).

## System

```mermaid
flowchart LR
  BAT[Antigravity AG-801<br/>Li battery] --> PWR
  ALT[Alternator] --> PWR
  PWR[Power management board<br/>2x ACS713, LT3501, LT1084] -- "J4 to J_PWR: +12V_FIL, +5V, +3V3,<br/>ALT_CURRENT, TOT_CURRENT, ALT_CUT" --> MCB
  PWR -- "ECU 12 V" --> ECU
  MCB[Main control board<br/>Teensy 3.6, GPS, BNO055 IMU,<br/>XTend 900 MHz, microSD log]
  ECU[Haltech Elite 1500] <-- CAN0 (ECU bus) --> MCB
  MCB <-- CAN1 (aux bus) --> DASH[Dashboard]
  MCB <-- CAN1 --> ETC[ETC control unit]
  MCB <-- CAN1 --> GCU[Gear control unit]
  MCB <-- CAN1 --> WB[4x wheel sensor board<br/>FL / FR / RL / RR]
  MCB -. "900 MHz UART telemetry" .-> PIT[Pit laptop<br/>logger software]
```

CAN0 carries only the ECU and the main board. The notebook says "isolate two CAN bus to
prevent propagation of non-critical data to ECU" (ONE main-board sketch). Everything else
is on CAN1. All CAN harness connectors use the same pinout: 1 CANL, 2 CANH, 3 GND,
4 +12 V node supply. This is the P4/P5 pinout in TSR Fig.17.

## Main control board

The CAN hub of the car. It also logs data, estimates the vehicle state and sends telemetry.

```mermaid
flowchart TB
  JPWR[J3 J_PWR 2x5 IDC<br/>from power board] --> P5[+5V] & P33[+3V3] & P12[+12V_FIL]
  P5 -- MBR0520 --> T36
  P12 -- 1.1 A PTC --> NODES[12V_NODES to pin 4 of J1/J2]
  T36[Teensy 3.6<br/>on-module SDIO microSD]
  T36 -- "29/30 + Rs 28" --> U1[SN65HVD230] --> J1[J1 CAN0 Micro-Fit 4<br/>120R solder jumper]
  T36 -- "33/34 + Rs 35" --> U2[SN65HVD230] --> J2[J2 CAN1 Micro-Fit 4<br/>120R solder jumper]
  T36 -- "Serial1 0/1, SHDN 24" --> XT[Digi XTend 900 MHz<br/>DO via 1k/1.8k divider]
  T36 -- "Serial2 9/10, FIX 25, PPS 26" --> GPS[GPS breakout MTK3339]
  T36 -- "I2C 18/19, INT 20, RST 21" --> IMU[BNO055 breakout]
  JPWR -- "ALT_CURRENT, TOT_CURRENT<br/>10k/20k + 100n" --> T36
  P12 -- "47k/10k" --> T36
  T36 -- "pin 2 via 100R: ALT_CUT" --> JPWR
```

* Teensy 3.6 sits in sockets (custom `DAQ_2026:Teensy36_Module` footprint, 2x24, DIP pad order).
* The data log goes to the microSD socket on the Teensy 3.6 module (`BUILTIN_SDCARD`). The board has no second SD socket.
* The Teensy 3.6 is **not** 5 V tolerant. Every signal into it is 3.3 V or divided down to 3.3 V.

## Wheel sensor board

One board per upright, inside a 3D-printed waterproof box (TSR Fig.21). Each board measures
wheel speed (for slip), damper position (roll, dive and set-up), tyre temperature and
brake-disc temperature (fade and brake bias) (TSR p.17 and p.24; PROG "Wheel Sensor Board").

```mermaid
flowchart TB
  J1[J1/J2 CAN1 + 12 V<br/>Micro-Fit 4, daisy chain] -- SS14 + SMBJ16CA --> LC[10 uH LC filter<br/>2018 values] --> LDO[LT1084-5] --> P5[+5V]
  P5 -- MBR0520 --> T32[Teensy 3.2]
  T32 -- "3V3 out" --> P33[+3V3] -- 10R/10u --> A33[+3.3VA]
  T32 -- "CAN 3/4, STBY 5" --> CAN[MCP2562 VDD 5 V / VIO 3.3 V] --> J1
  HALL[J3 Cherry GS101201 Hall<br/>4.7k pull-up to 5 V] -- "1k/1n + 74LVC1G17" --> T32
  DMP[J4 damper pot, 3.3VA excitation] -- "1k/1u + BAT54S clamp" --> T32
  T32 -- "I2C 18/19, 4.7k pull-ups" --> AMG[J5 AMG8833 Grid-EYE] & IR[J6 brake IR TMP007 / MLX90614]
  T32 --- AIO[J7 AIO: A1 A2 A6 A7]
  T32 --- ID[JP2/JP3 corner ID]
```

## Power management board

In 2018 this was the "Main Board Power" sheet of the main board (`TSR_ES_MB_01_Pwr`). Here it
is a separate board, connected to the main board by a 10-way harness. TSR §2.7.5 lists what
it must do: sense charging current, sense total circuit current, provide a filtered 12 V
output, and make 3.3 V and 5 V both with switching and with linear regulators.

```mermaid
flowchart LR
  ALT[J2 alternator XT60] --> U1[ACS713-30A<br/>ALT_CURRENT] --> NODE((battery node))
  BAT[J1 battery XT60] --- NODE
  NODE --> U2[ACS713-30A<br/>TOT_CURRENT] --> VLOAD((VLOAD))
  VLOAD -- "F1 15 A" --> ECU[J3 ECU out XT30]
  VLOAD -- "F2 3 A" --> Q1[AO3401A reverse-polarity<br/>+ SMBJ16CA] --> LC[10 uH LC] --> F12[+12V = 12VFIL]
  F12 --> LT[LT3501 dual buck] --> V33[+3V3] & V5[+5V]
  F12 --> L5[LT1084-5] --> V5A[+5VA for ACS713]
  F12 --> L33[LT1084-3.3] --> V33A[+3.3VA to J6]
  F12 & V5 & V33 --> J4[J4 to main J_PWR]
  J4 -- ALT_CUT --> Q2[AO3400A] --> RLY[J5 external alternator relay coil]
```

The 30 A path through the ACS713s is drawn by hand as copper pours on both layers (see
[PCB layout](#pcb-layout-2026)).

## Interconnect: J4 (power board) to J3 "J_PWR" (main board), 2x5 IDC

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +12V_FIL | 2 | +12V_FIL |
| 3 | +5V | 4 | +5V |
| 5 | +3V3 | 6 | GND |
| 7 | GND | 8 | ALT_CURRENT (ACS713 out, 0.5-4.5 V) |
| 9 | TOT_CURRENT (ACS713 out, 0.5-4.5 V) | 10 | ALT_CUT (3.3 V logic, high = open relay) |

## PCB layout (2026)

All three boards are laid out, routed and checked. **The layout is entirely a 2026 design**:
no 2018 PCB file survives, and the only 2018 layout reference is the photo of the wheel board
PCB (TSR Fig.20), which the wheel layout follows loosely (Teensy in the middle, sensor headers on
top, CAN at the bottom, M3 hole in each corner).

| | Wheel sensor board | Main control board | Power management board |
|---|---|---|---|
| Size | 60 x 45 mm | 100 x 80 mm | 100 x 70 mm |
| Layers | 2 (1.6 mm FR-4) | 2 | 2 (2 oz copper recommended) |
| Track segments / total length | 449 / 1.4 m | 490 / 2.9 m | 463 / 1.6 m |
| Vias: total = routed + stitching / pour arrays | 55 = 31 + 24 | 170 = 56 + 114 | 286 = 45 + 241 (147 in the 30 A pours, 8 under the LT3501, 86 GND stitching) |
| Hand-routed copper | none | none | 30 A pours, LT3501 power pins, EP thermal vias |
| `kicad-cli pcb drc --schematic-parity --severity-all` | 0 violations, 0 unconnected, 0 parity issues | same | same |
| `kicad-cli sch erc --severity-all` | 0 errors, 0 warnings | same | same |

![Wheel board](wheel-sensor-board/exports/wheel-sensor-board-3d-iso.png)
![Main board](main-control-board/exports/main-control-board-3d-top.png)
![Power board](power-management-board/exports/power-management-board-3d-iso.png)

The renders show the bare boards (pads, silkscreen, copper): the `kicad/kicad:9.0` image has no
3D models. Top, bottom and iso views of each board are in its `exports/` folder.

### How it is made

`generator/pcbgen.py` (pcbnew Python API in the `kicad/kicad:9.0` image) builds each board from
the exported netlist and the placement data in `generator/layouts.py`: outline with 2 mm corner
radii, four M3 holes, footprints placed by courtyard centre, net classes, hand-drawn power copper
and edge keep-outs. It exports a Specctra DSN, Freerouting 2.6 (`ghcr.io/freerouting/freerouting`,
single thread, so the result is repeatable) routes every other net, and `pcbgen.py finish` reads
the session back, pours GND on both layers, adds stitching vias and checks connectivity.
Footprints keep their schematic links (UUIDs are now deterministic), so `--schematic-parity`
compares the board against the schematic.

* **Wheel board.** Sensor connectors (Hall J3, damper J4, AMG8833 J5) on the top edge, I2C/AIO
  (J6, J7) on the right edge, the CAN daisy chain J1/J2 on the bottom edge. The 12 V protection,
  LC filter and LT1084 are in a column on the left, next to J1 pin 4. The Teensy 3.2 sits in the
  middle with its USB end towards the regulator. Low SMD parts (MCP2562, Hall conditioning,
  damper RC, ID jumpers) sit between the two socket rows, under the module. The Teensy footprint
  courtyard covers only the socket rows to allow this. The ID jumpers must be set before the
  Teensy is plugged in. The board fits a 60 x 45 mm upright box.
* **Main board.** The plug-in modules decide the layout. Their bodies are drawn on F.Fab and do
  not overlap: XTend (70.7 x 35.6 mm) top left, Adafruit GPS (antenna up, nothing above it)
  bottom left, BNO055 bottom middle, Teensy 3.6 on the right. The Teensy 3.6 has USB at the top
  edge and its microSD slot at the bottom end, with 10 mm free in front of it so the log card can
  be pulled. CAN connectors are on the top edge, with each SN65HVD230 and its termination
  jumper straight below, under the XTend. J_PWR is on the bottom edge. The 220 uF XTend bulk cap
  is now a 3.1 mm polymer tantalum, so it fits under the radio.
* **Power board.** The 30 A section is on the left. The XT60/XT30 ground pins face the edge and
  are joined by a ground pour on both layers. ALT_IN, VBAT_RAW, VLOAD and ECU_12V are
  hand-drawn pours on both layers, tied together by 0.8/0.4 mm via arrays. Both ACS713s are in
  one column, so the current goes J2 -> U1 -> J1 / U2 -> F1 (ECU) and F2 (electronics). Their
  signal pins face away from the current path. The 12 V branch (Q1, TVS, LC filter) runs along
  the bottom edge. The LT3501 is turned so that all its power pins face the inductors and
  J_PWR. Its power pins are hand-routed: 0.4 mm necks out of the 0.65 mm-pitch pins, then
  0.8 mm. Each VIN pin has its own 10 uF cap, and there are 8 thermal vias in the exposed pad.
  The LDOs and the analog-rail header are on the top edge, and the relay driver is next to J5.

### Net classes and trace widths

IPC-2221 external layer, 10 degC rise (`layouts.ipc2221()`). Widths are for 1 oz (35 um) unless
noted.

| Board | Class | Nets | Design current | IPC-2221 min | Used |
|---|---|---|---|---|---|
| all | Default | signals | < 0.1 A | 0.01 mm | 0.25 mm |
| all | CAN (diff pair) | CAN_H/L | 0.1 A | - | 0.3 mm, 0.25 mm gap |
| wheel | PWR | +12V_IN (daisy chain), 12V_PROT, +12V, +5V, VIN_T32 | 1.1 A (main-board PTC) | 0.34 mm | 0.6 mm |
| wheel, main | P3V3 | +3V3, +3.3VA | 0.1 A | 0.02 mm | 0.4 mm |
| main | PWR | +12V, 12V_NODES, +5V, VIN_T36 | 1.1 A / 0.9 A (XTend TX) | 0.34 mm | 0.6 mm |
| power | P12 | VFUSED, VPROT, +12V | 3 A (fuse F2) | 1.37 mm | 1.4 mm |
| power | P5 | +5V, +3V3 (LT3501 out) | 1.5 A per channel | 0.53 mm | 0.8 mm; 0.6 mm between the inductors |
| power | BUCK | SW1/2, IND1/2 | 1.5 A | 0.53 mm | 0.8 mm hand-routed, 0.4 mm necks < 3 mm long at the pins |
| power | PA | +5VA, +3.3VA, RELAY_K | < 0.3 A | 0.06 mm | 0.5 mm |
| power | HC (pours) | ALT_IN, VBAT_RAW | 30 A | 32.7 mm (1 oz), 16.4 mm (2 oz) | 2 x 11.5 mm (ALT), 2 x 15 mm (VBAT) |
| power | HC (pours) | VLOAD, ECU_12V | 18 A / 15 A (fuses) | 16.2 / 12.6 mm | 2 x 7.3 mm / 2 x 7.9 mm |
| all | GND | ground | | | 0.4-0.5 mm tracks + pours both layers |

The LT3501 can deliver 3 A per channel. The DAQ needs less than 1 A at 5 V and less than 0.2 A
at 3.3 V, so the buck copper is sized for 1.5 A per channel. With 1 oz copper the narrowest
30 A pour (ALT_IN, 23 mm in total) carries 23 A for a 10 degC rise, or 30 A for about 19 degC.
**Order the power board with 2 oz copper.** Then ALT_IN carries 30 A at about 6 degC rise and
every other pour stays below 4 degC. The wheel and main boards are fine with 1 oz.

### Fabrication notes

* Exports per board: `exports/<board>-schematic.pdf` / `.png`, `<board>.net` (KiCad netlist),
  `-bom.csv` (grouped, with Footprint and Provenance columns), `-erc.rpt`, `-drc.rpt`,
  `-pcb.pdf`, `-3d-top/bottom/iso.png` and `fab/`.
* Rules are JLCPCB standard 2-layer with margin: 0.15 mm track and gap minimum, 0.2 mm default
  clearance, 0.6/0.3 mm vias (0.8/0.4 mm in the power pours), 0.4 mm copper to edge, 0.5 mm hole
  to hole. Silkscreen text is at least 0.8 mm.
* `exports/fab/<board>-gerbers-drill.zip`: Gerber X2 (Protel extensions), Excellon PTH and NPTH,
  drill maps, job file. The origin is the bottom-left board corner.
* `exports/fab/<board>-pos.csv`: pick-and-place, mm, same origin. All parts are on the top side.
  For JLCPCB, rename the columns to Designator / Mid X / Mid Y / Rotation / Layer, and check the
  rotations of the polarised parts in their preview.
* `exports/<board>-pcb.pdf`: one page per layer (F/B copper, silk, mask, fab) with the outline.
* `exports/<board>-drc.rpt`: the DRC report, including the schematic parity check.
* Through-hole parts are hand-soldered. GND pads connect to the pours solidly (no thermal
  spokes), so use a hot iron on the connector ground pins, especially the XT60s.
* Fit 2 mm 2x10 sockets in U3 (XTend), 1x9 / 1x10 2.54 mm sockets in U4 / U5 (GPS / IMU), and
  2.54 mm sockets for both Teensys. Their footprints are the header hole patterns.
* `exports/route/`: Freerouting input (`.dsn`), output (`.ses`) and log, kept so the routing can
  be traced.

### Layout open issues

1. **LT3501 pinout.** The layout follows the 2018 Altium symbol (VIN, SW, IND and VOUT on pins
   1-4 and 7-10), which is still unverified. If the datasheet pinout differs, the U3 area of the
   power board has to be re-placed and re-routed. Do not order the power board before this is
   checked.
2. **Module outlines.** The XTend, GPS and BNO055 body sizes and their header positions come from
   vendor drawings as remembered in 2026. Check them against the real modules before ordering the
   main board.
3. **XT60/XT30 polarity.** Pin 1 is negative, as the KiCad AMASS footprints mark it (silk "-",
   chamfered outline). Check against a real housing.
4. **J_PWR ribbon.** The two IDC ground conductors carry about 1 A each, which is the rating of
   28 AWG ribbon. For a vibrating car, a 2x5 Micro-Fit would be more robust. That needs a
   pinmap change, so it is not done here.
5. **Autorouted.** Freerouting routes are DRC-clean but not tidy. The CAN pairs are short
   (< 25 mm) and are not length-matched, which does not matter at 1 Mbit/s.

## Provenance

"2018" means the item is visible in a surviving 2018 document. "2018, corrected" means the
2018 drawing shows it but the reconstruction changes it, for the reason given. "2026" means
there was no evidence and the reconstruction made the choice.

### System level

| Decision | Status | Source / reason |
|---|---|---|
| Two CAN buses: CAN0 for the ECU only, CAN1 for the auxiliary nodes | 2018 | TSR Fig.13 (PDF p.25); PROG slide 3; ONE main-board sketch ("isolate two CAN bus...") |
| Wheel boards sit on the aux bus | 2018, naming | TSR p.24 calls it "CAN 2". The layout figures show them on the aux side, so they are treated as CAN1 |
| ECU is a Haltech Elite 1500 | 2018 | TSR p.14-16 (PDF 19-21) |
| CAN bit rates (CAN0 1 Mbit/s, CAN1 500 kbit/s) | 2026 | The 2018 documents give no bit rate. ONE `file_019` has notes on CAN 2.0A/B only |
| CAN harness pinout 1 CANL, 2 CANH, 3 GND, 4 12 V | 2018 | TSR Fig.17 P4/P5 |
| Molex Micro-Fit 3.0 connectors | 2026 | The 2018 schematics use generic headers |

### Main control board

| Decision | Status | Source / reason |
|---|---|---|
| Teensy 3.6 as the MCU (two native CAN controllers, 180 MHz) | 2018 | TSR p.16-17 (PDF 21-22) MCU comparison table; TSR Fig.17 |
| Two CAN transceivers on 3.3 V with Rs pins on Teensy pins 28 and 35, CAN0 on 29/30 (ALT pins), CAN1 on 33/34 | 2018 | TSR Fig.17 "Dual CAN adapter" block (pins 28-30, 33-35, 3.3 V supply) |
| Transceiver part is SN65HVD230 | 2026 (inferred) | The 2018 block is only labelled "Dual CAN adapter". A 3.3 V supply plus an Rs pin matches the SN65HVD230 |
| 120 R termination on solder jumpers | 2026 | The main board is one physical end of each bus |
| XTend 900 MHz radio on Serial1 (pins 0/1), SHDN on pin 24 | 2018 | TSR Fig.17 U3 "XTend900" (GND 1, VCC 2, DI 5, DO 6, SHDN 7). ONE sensor list "900 MHz XTend transceiver" (per ENR) |
| XTend on 5 V, DO through a 1k/1.8k divider | 2026 | Protects the 3.3 V-only Teensy 3.6. The 2018 supply rail is not legible in Fig.17 |
| XTend pins other than 1/2/5/6/7 | 2026 | From the Digi XTend OEM pinout, not checked against a datasheet here |
| Telemetry radio may have been an XBee-PRO 900HP | open question | The TSR Fig.13 architecture figure uses a stock XBee-PRO S3B photo, but the schematic and notebook both say XTend. The reconstruction follows the schematic |
| GPS on a UART breakout ("GPS Backpack"), with a LED/FIX pin on pin 25 | 2018 | TSR Fig.17 C30 "GPS Backpack" (GND, TX, RX, LED) |
| GPS moved to Serial2 (pins 9/10) | 2018, corrected | Fig.17 wires the GPS to pins 26/27, which are the *alternate* Serial1 pins and clash with the XTend on pins 0/1 |
| GPS module is an Adafruit Ultimate GPS (MTK3339), PPS on pin 26 | 2026 | Only "GPS Backpack" survives |
| IMU is an absolute-orientation breakout on I2C pins 18/19 | 2018 | TSR Fig.17 "AbsOrientIMU" (Vin, 3.3V, GND, SDA, SCL) |
| IMU is a BNO055 (Adafruit breakout), INT on pin 20, RST on pin 21 | 2026 (inferred) | "AbsOrientIMU" is the usual name for the Adafruit BNO055 part |
| Logging to the microSD on the Teensy 3.6 module | 2026 | PROG/TSR show a "Data Logging" block on the main board but no SD hardware. The on-module SDIO slot is the obvious choice |
| 12VFIL passed to the CAN headers as node supply | 2018 | TSR Fig.17 (12VFIL to P4/P5 pin 4) |
| 1.1 A PTC on that node supply | 2026 | Protection only |
| ALT/TOT current and battery voltage sensed on A0/A1/A2 through dividers | 2026 | The 2018 nets ALTCURRENT/CCTCURRENT exist (TSR Fig.27) but their MCU pins do not survive. The dividers are needed because ACS713 outputs reach 4.5 V |
| ALT_CUT output (pin 2) to the power board | 2026 | Implements the "cut alternator load at high power demand" intent (TSR p.43). The ONE main-board sketch also shows "Relays" |
| Status LEDs on pins 5, 6, 36 | 2026 | |

### Wheel sensor board

| Decision | Status | Source / reason |
|---|---|---|
| One board per upright, four sensor types | 2018 | TSR p.17 Table 3, p.24; PROG "Wheel Sensor Board" |
| Teensy 3.2 | 2018 | TSR Fig.19 U3 |
| 12 V input, LC filter (10 uH, 100 u/10 u/10 u/100 p/10 u/100 u), LT1084CT-5 | 2018 | TSR Fig.19 U2, L1, C1-C6, C24/C25 |
| SS14 reverse diode, SMBJ16CA TVS | 2026 | Not in the 2018 drawing |
| CAN transceiver MCP2562 (5 V bus, VIO 3.3 V) | 2018, corrected | 2018 used an MCP2551-I/SN. Its TXD input needs VIH >= 3.5 V at 5 V VDD, which a 3.3 V Teensy output does not reach |
| CAN on Teensy pins 3/4 | 2018, corrected | Fig.19 wires the MCP2551 to pins 0/1 (the UART), but FlexCAN is on 3/4 |
| 120 R termination on a jumper, fitted on the far-end node only | 2018, corrected | Fig.19 draws a 1k resistor across CANH/CANL |
| Daisy-chain CAN connector J2 | 2026 | |
| Wheel speed sensor is a Cherry GS101201 Hall sensor, signal on pin 2 | 2018 | TSR Table 3; Fig.19 net WS_OUT on pin 2 |
| 4.7k pull-up to 5 V, 1k/1nF RC, 74LVC1G17 Schmitt buffer | 2026 | Input conditioning for an open-collector sensor on a long harness |
| Damper position by pot/LVDT (TSR Table 3 lists "ASS035") | 2018 | TSR Table 3 |
| Damper signal on A0 (pin 14) with 3.3VA excitation, 1k/1uF RC and BAT54S clamp | 2018, corrected | The 2018 net "SD_OUT" is on pin 13, which is not an ADC input |
| AMG8833 Grid-EYE 8x8 for tyre temperature, I2C, 10 Hz | 2018 | TSR Table 3, p.26-27; the GridEYE sketches |
| AMG8833 on the same I2C pins (18/19) as the disc sensor | 2018, corrected | Fig.19 brings the header SDA/SCL out on pins 16/17 (alternate Wire pins) while the TMP007 uses 18/19, so both cannot run at once |
| Brake-disc IR sensor TMP007 on I2C | 2018 | Fig.19 U4 "TMP007"; prototype photo shows an Adafruit TMP007 breakout. TSR Table 3 says TMP006 |
| MLX90614 as an alternative on the same 4-pin header | 2026 | The TMP006/7 are obsolete. **No 2018 source mentions the MLX90614** |
| AIO header with A1, A2, A6, A7 | 2018 | Fig.19 P1 "AIO". Its supply changed from 5VA to 3.3VA to match the 3.3 V ADC |
| Board ID solder jumpers on pins 11/12, status LED on pin 6 | 2026 | Lets one firmware image serve all four corners |
| 3D-printed waterproof enclosure on the upright | 2018 | TSR Fig.21 (no CAD in this folder) |

### Power management board

| Decision | Status | Source / reason |
|---|---|---|
| Two ACS713 Hall current sensors (alternator/charging and total circuit), 5VA supply, 100 nF FILTER caps | 2018 | TSR Fig.27 UP1/UP2, C7/C8 |
| ACS713 30 A grade | 2026 | The 2018 drawing does not give the grade |
| Battery, alternator and ECU-out connectors | 2018 | TSR Fig.27 P1 BatINPUT, P3 Alternator, P2 ECUout |
| Measurement topology (alternator to U1 to battery node to U2 to loads) | 2026 (inferred) | The 2018 wiring between UP1/UP2 is only partly legible |
| XT60/XT30 connectors, ATO fuses (15 A ECU, 3 A electronics) | 2026 | The 2018 drawing shows no fusing |
| AO3401A P-FET reverse-polarity protection with a 10 V gate zener; SMBJ16CA TVS | 2026 | |
| 12 V LC filter (10 uH, 100 u/10 u/10 u, 100 p/10 u/100 u), giving 12VFIL | 2018 | TSR Fig.27 L1, C1-C6 |
| LT3501 dual buck making 3.3 V and 5 V; RT 10k; SS caps 100 nF; 4.7 uH inductors | 2018 | TSR Fig.27 B1, R4, C17/C19, L3/L4 |
| LT3501 pin names/numbers (including "IND1/IND2") | 2018, **unverified** | Transcribed from the 2018 Altium symbol. Check them against the LT3501 datasheet before any layout |
| Feedback dividers 31.6k/10k (3.33 V) and 52.3k/10k (4.98 V), assuming VFB = 0.8 V | 2018, corrected | Fig.27 draws 10k/10k on both channels, which cannot give 3.3 V and 5 V |
| Compensation 10k + 1 nF, 22 pF; boost diodes BAT54W; catch diodes B340A | 2026 | 2018 used 0.1 uF compensation caps and 10TQ040 TO-220 diodes. Values need checking in LTspice |
| 2018 output post-filters L2/L5 "10mH" | omitted | The value looks like a typo for 10 uH. Not reproduced |
| LT1084-5 (5VA) and LT1084-3.3 (3.3VA) linear analog rails | 2018 | TSR Fig.27 U1/U2 |
| Alternator relay driver (AO3400A low-side switch, external relay) | 2026 | Implements the intent in TSR p.43 |
| Separate board linked by the J4/J_PWR harness | 2026 | In 2018 this was a sheet of the main board |

### PCB layout and layout-driven schematic changes (all 2026)

| Decision | Status | Reason |
|---|---|---|
| Board sizes, placement, routing, net classes, pours | 2026 | No 2018 layout survives. The wheel board loosely follows the TSR Fig.20 photo |
| Wheel board: 4 M3 holes (H3, H4 added), 100 uF 25 V caps in 6.3 x 7.7 mm cans | 2026 | Fit 60 x 45 mm with a hole in each corner |
| Main board: C8 220 uF as a low-profile polymer tantalum (7343-31) | 2026 | It sits under the XTend module |
| Power board: XT60 male on the board for battery and alternator | 2026 | The live harness side keeps the shrouded female |
| Power board: XT60/XT30 pin 1 = ground | 2026 | Matches the polarity marking of the KiCad AMASS footprints |
| Power board: C27, a second 10 uF at LT3501 VIN | 2026 | One local input cap per VIN pin |
| Power board: BZX84C10 uses the SOT-23 zener symbol (1 A, 3 K) | 2026, fix | The generic 2-pin zener symbol mapped K/A onto the wrong SOT-23 pads |
| Power board: J6 analog rails limited to 0.1 A each | 2026 | TO-220 LDOs without heatsinks, dropping from 12 V |
| Teensy footprints: courtyard on the socket rows only | 2026 | Lets low SMD parts sit under the socketed module |

## Problems found in the 2018 drawings

These are corrected in the reconstruction and listed above. They are collected here because
they are useful when reading the old figures:

1. Main board: the GPS is wired to Teensy 3.6 pins 26/27, the alternate pins of Serial1, which the XTend already uses on pins 0/1.
2. Wheel board: the MCP2551 TXD/RXD go to pins 0/1 (UART) instead of the CAN pins 3/4.
3. Wheel board: an MCP2551 at 5 V does not accept 3.3 V logic on TXD reliably.
4. Wheel board: "SD_OUT" (damper) is on pin 13, which has no ADC.
5. Wheel board: the AMG8833 header and the TMP007 use different I2C pin pairs of the same Wire controller.
6. Wheel board: 1k across CANH/CANL instead of 120 R.
7. Power: the LT3501 feedback dividers are 10k/10k on both outputs.

The prototype photo (TSR Fig.25, "Finalized Sensor hub") shows a working board, so the
build may have been patched by hand. The drawings may also be earlier revisions than the
board that was built.

## Regenerating

The schematics are generated by Python scripts in [`generator/`](generator/). They place
KiCad library symbols, draw a short wire stub on every pin and attach a net label, power
symbol or no-connect flag. Each project is self-contained: `DAQ_2026.kicad_sym` holds every
symbol used, and `DAQ_2026.pretty` holds the Teensy module footprints.

```sh
KICAD_SYMBOL_DIR=/usr/share/kicad/symbols daq/hardware/generator/build.sh
```

The script needs `python3`, `pdftoppm`, and `kicad-cli` 9.x (or the docker image
`kicad/kicad:9.0`). The PCB stage needs docker with `kicad/kicad:9.0` and
`ghcr.io/freerouting/freerouting:latest`. It takes about 2 minutes, and `SKIP_PCB=1` skips it.
Edit the board scripts and `generator/layouts.py`, not the generated `.kicad_sch` /
`.kicad_pcb` files. Changes made in Eeschema or Pcbnew are lost the next time the script runs.

| Script | Does |
|---|---|
| `wheel_board.py`, `main_board.py`, `power_board.py` (+ `parts.py`, `schgen.py`) | schematics |
| `footprints.py` | Teensy module footprints |
| `layouts.py` | PCB outline, placement, net classes, hand-routed copper |
| `pcbgen.py` | builds the board, exports the DSN, imports the Freerouting session, pours, stitching |
| `connectors.py` | writes `<board>/connectors.yaml` (harness pinout, part numbers, currents) from the netlist |
| `kinet.py`, `kenv.sh`, `fabzip.py` | netlist reader, docker library-table setup, Gerber zip |

Each board folder has a `connectors.yaml` with the harness connector pinouts for the wiring
harness design.
