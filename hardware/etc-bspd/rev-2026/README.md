# ETC + BSPD board, rev 2026 (revision of TSR_ETC, DI-MORA P2)

> **2026 revision, not the as-built 2018 board.** The design files of the board that was fabricated in April 2018
> ("TSR_ETCcontrol", photo in [`../docs/img/`](../docs/img/2018-04_TSR_ETCcontrol_board.jpg)) and the ETC firmware
> are lost. What survives is the January-2018 Altium project (unrouted, in [`../hardware/`](../hardware/)), the
> progress slides and the photo. This folder is a new, generated KiCad 9 design that keeps the 2018 architecture
> (Teensy 3.2 controller, external IBT-2 motor driver as on the built board, a separate non-programmable BSPD) and
> fixes every problem in [`../docs/design-review.md`](../docs/design-review.md). It has **not** been built or
> tested. The firmware for it is in [`firmware/etc/`](../../../firmware/etc/) (also a 2026 reconstruction).

Original 2018 design: K.A.S. (Sasanka) Kuruppuarachchi, Chief Electrical & Systems Engineer, Team SHARK Racing.

| | |
|---|---|
| Schematic | [`etc-bspd-2026.kicad_sch`](etc-bspd-2026.kicad_sch), PDF [`exports/etc-bspd-2026-schematic.pdf`](exports/etc-bspd-2026-schematic.pdf) |
| PCB | [`etc-bspd-2026.kicad_pcb`](etc-bspd-2026.kicad_pcb): 2 layers, 100 x 70 mm, 175 footprints (passives on both sides), autorouted with Freerouting (deterministic), 241 vias, GND pour on both layers |
| Checks | ERC: 0 errors, 0 warnings. DRC: 0 errors, 0 unconnected, 0 footprint errors (warnings: silkscreen overlap/clipping and a test-point BOM-flag mismatch only) ([`exports/etc-bspd-2026-drc.rpt`](exports/etc-bspd-2026-drc.rpt)) |
| Fabrication | Gerbers + drill [`exports/etc-bspd-2026-gerbers.zip`](exports/etc-bspd-2026-gerbers.zip), pick-and-place [`exports/etc-bspd-2026-pos.csv`](exports/etc-bspd-2026-pos.csv), BOM [`exports/etc-bspd-2026-bom.csv`](exports/etc-bspd-2026-bom.csv) |
| Harness contract | [`connectors.yaml`](connectors.yaml) (pin -> signal -> current, Micro-Fit 3.0 throughout) |
| Generator | [`generator/`](generator/): `build.sh` rebuilds everything (schematic, ERC, placement, Freerouting, DRC, exports) |

![Top render](exports/etc-bspd-2026-3d-top.png)

## Block diagram

```mermaid
flowchart LR
  J1["J1 CAN1 + 12 V"] --> PROT["PTC, reverse diode, TVS,<br/>10 uH LC"] --> V12["+12V"]
  V12 --> R78["R-78E5.0 (U1)<br/>+5V: Teensy, CAN, buffers, gates"]
  V12 --> LB["78L05 (U2)<br/>+5V_BSPD"]
  V12 --> LA["78L05 (U3/U4)<br/>+5V_SA / +5V_SB sensor supplies"]
  J2["J2 APPS1/APPS2"] & J3["J3 BSE"] & J4["J4 DV-E5 TPS1/TPS2"] --> F["1k + 100n filter,<br/>470k open-wire pulls"]
  F --> BUF["MCP6004/6002 RRIO buffers<br/>+ 10k/20k ADC dividers"] --> MCU["Teensy 3.2 (A1)"]
  F --> BSPD
  subgraph BSPD["BSPD (non-programmable, own 5 V)"]
    CMP["MCP6569 comparators<br/>BSE>BREF, TPS1>T1REF, TPS2<T2REF"] --> NAND["74HC00<br/>brake AND (T1 OR T2)"] --> RC["430k x 1u timer (0.3 s)<br/>+ comparator"] --> LATCH["74HC74 SR latch<br/>MCP100 power-on reset"]
  end
  LATCH -->|BSPD_OK| K1["K1 relay"]
  MCU -->|MCU_SDC_OK| K2["K2 relay"]
  K1 --- K2 --> J6["J6 shutdown circuit<br/>(K1 and K2 in series)"]
  MCU -->|"RPWM/LPWM, MCU_EN"| GATE["74AHCT1G08 x3<br/>EN = MCU_EN AND BSPD_OK"]
  LATCH -->|BSPD_OK| GATE
  GATE --> J5["J5 IBT-2 (BTS7960)"] --> TB["DV-E5 motor"]
  MCU <--> CAN["MCP2562 on pins 3/4"] <--> J1
```

## Errata -> fixes

Numbers are those of [`../docs/design-review.md`](../docs/design-review.md) (January-2018 schematic).

| # | 2018 problem | rev 2026 fix |
|---|---|---|
| 1 | CAN transceiver wired to UART1 (pins 0/1); FlexCAN pins 3/4 used for IN1/IN2 | MCP2562 TXD/RXD on Teensy **pins 3/4** (FlexCAN); motor PWM moved to pins 5/6 (FTM0) |
| 2 | MCP2551 VSS not connected to GND | MCP2562 VSS to GND; STBY on pin 2 with 10k pull-down (high-speed mode by default); Vio from the Teensy 3.3 V so the logic levels match (the MCP2551's TXD threshold is above 3.3 V) |
| 3 | 1 kOhm across CANH/CANL | 120 R behind an open solder jumper JP1 (fit only at a bus end) |
| 4 | L298 sense resistors 1 kOhm | on-board L298 removed. The motor is driven by an external **IBT-2 (BTS7960)** module, as on the April-2018 board; its current-sense outputs go to two ADCs (10k/20k dividers) |
| 5 | 0402 inductor carrying the motor current; polarised 2512 "100 pF" | motor current never enters the board (IBT-2 -> DV-E5 directly). Input LC filter uses a 2 A SRP7028A inductor; correct capacitor types |
| 6 | uA741 comparators on a single 5 V rail feeding 74LS logic | **MCP6569** quad rail-to-rail-input open-drain comparator (10k pull-ups, 1M hysteresis) feeding **74HC** CMOS logic, all on the BSPD's own 5 V |
| 7 | 74LS74 latch with D tied to CLK (race), no power-on reset, second flip-flop floating | 74HC74 used as an **SR latch**: preset = trip (from the timer comparator), clear = **MCP100-450 power-on reset**; D and CLK tied low; unused flip-flop and NAND gate tied off. The latch clears only at power-up (or a brown-out of the BSPD rail, which is itself a power cycle) |
| 8 | only the brake path delayed; delay reused BSEREF | the **combined** condition brake AND throttle-open is delayed: 430k x 1 uF into a comparator at Vcc/2 (t = 0.69 RC = 0.30 s, < 0.5 s with tolerances), own reference DREF, BAT54W fast reset |
| 9 | diode-OR of BSPD and MCU shutdown outputs (one masks the other); a logic gate cannot drive a relay | two relays with **contacts in series** in the shutdown circuit (J6): K1 driven only by the BSPD latch, K2 by the MCU. Either de-energised opens the circuit. 2N7002 drivers, flyback diodes |
| 10 | H-bridge enable pulled up (motor enabled with the MCU in reset) | enables pulled **down**; `IBT_EN = MCU_EN AND BSPD_OK` in hardware (74AHCT1G08), and the two PWM lines are gated by `IBT_EN` too. A dead MCU or a tripped BSPD switches the bridge off; the DV-E5 spring closes the throttle |
| 11 | Teensy VIN back-feeds USB | MBR0520 from +5V to VIN; cut the VIN-VUSB pad on the Teensy (note on the schematic) |
| 12 | "Break System...", wrong diode descriptions | fixed ("Brake"); stock KiCad symbols with correct descriptions |

Other 2026 changes:

* **Sensor supplies**: 2018 fed all sensors from the Teensy's 3.3 V regulator. Rev 2026 gives the sensors two
  separate, short-circuit-limited 5 V supplies (78L05: A = APPS1 + BSE, B = APPS2 + throttle-body TPS), so a
  short in one harness leg cannot take out both redundant sensors, and the Bosch sensors run at their rated 5 V.
  Both rails are measured by the MCU.
* **Open/short detection**: every sensor input has a 1k/100 nF filter and a 470k pull to a rail chosen so an open
  wire reads out of range for the MCU **and** fails toward a trip in the BSPD (BSE and TPS1 pulled up, TPS2 and
  the APPS pulled down). Rail-to-rail CMOS buffers (MCP6004/6002, pA input current) keep the 470k pulls valid.
* **BSPD independence**: own 78L05 regulator, own comparators/logic/latch/relay; it reads the filtered sensor
  nodes before the MCU buffers. Nothing from the MCU enters the BSPD; the MCU only reads `BSPD_OK` back
  through 10k.
* **Connectors**: Molex Micro-Fit 3.0 for every harness connection (2018 used 2.54 mm headers). The CAN/12 V
  connector follows the car-wide node pinout (1 CANL, 2 CANH, 3 GND, 4 +12 V) of `daq/spec/pinmap.yaml`.
* **Test points** on every BSPD node (references, timer, trip, latch), the sensor nodes and all rails;
  calibration button and three LEDs (5 V, ETC fault, BSPD tripped).

## BSPD

Rule intent (FS 2018, paraphrased; check the rulebook text before scrutineering): a stand-alone,
non-programmable circuit must open the shutdown circuit when hard braking and a significant throttle opening
occur together for longer than a short time (the response must come within 500 ms), and it must stay latched
until the system is power-cycled.

Trip condition: `BSE > BREF` AND (`TPS1 > T1REF` OR `TPS2 < T2REF`) continuously for about 0.3 s. The two TPS
tracks of the DV-E5 run in opposite directions; either one reporting "open" is enough, so a single failed track
cannot hide an open throttle. Thresholds are set with three 25-turn trimmers (as in 2018: RV1 BREF, RV2 T1REF,
RV3 T2REF), measured at TP6-TP8. Suggested procedure: set BREF to the BSE voltage at the hard-braking pressure
agreed with scrutineering, T1REF/T2REF to the TPS voltages at the throttle threshold (for example 25 % opening;
verify the number in the rules), then check the trip and the timing with the pedal box on the bench (TP9 DLY,
TP11 TRIP_N, TP12 BSPD_OK).

Timer: 430 kOhm x 1 uF X7R, threshold Vcc/2 -> 0.30 s nominal. With 10 % capacitor and 1 % resistor tolerance the
delay stays well below 0.5 s; the relay drop-out adds about 5 ms.

## PCB

Generated by `generator/pcb_build.py` from `generator/layout.json` and routed by Freerouting; see the renders
in `exports/` (`-3d-top.png`, `-3d-bottom.png`, `-3d-iso.png`) and the layer PDFs.

- 2 layers, 1 oz, 100 x 70 mm, 4 x M3 corner holes, 0.5 mm copper keep-out along the edge.
- Layout: connectors J1-J4 along the top edge, SDC connector J6 and the relays K1/K2 on the right, power
  (12 V protection, R-78E5.0, three 78L05) top left, sensor front end top centre, BSPD (U11-U13, RV1-RV3, its
  passives on the bottom side) centre left, Teensy 3.2 along the bottom edge, IBT-2 header J5 and gates bottom right.
- Net classes: default 0.25 mm; power nets 0.5 mm; shutdown-circuit nets SDC_IN/SDC_MID/SDC_OUT 1.5 mm with
  0.4 mm clearance. GND is a pour on both layers.
- Routing: where a track cannot get its class width, Freerouting necks it down. Its built-in fallback is
  0.15 mm, which left about 99 mm of +12V and +5V_SB at 0.15 mm (and many signals) in the previous revision.
  The route stage now sets `--router.neck_width_um=300`: power tracks may neck to 0.3 mm at most, and signals
  (0.25 mm class) are not necked at all. After routing, `generator/widen_power.py` tries every power segment
  under 0.5 mm at 0.5, then 0.4 mm, and every SDC segment at 2.8, 2.4, then 2.0 mm, keeping a width only if
  KiCad DRC still passes; the GND pours are refilled afterwards. Result of this build: 9 of 14 necked power
  segments back to 0.5 mm (41.9 mm of +5V_SB stays at 0.3 mm), 8 of 14 SDC segments widened.
- The route is deterministic: the DSN is put into a canonical order (`generator/dsn_canon.py`; KiCad exports
  in random UUID order) and Freerouting runs single-threaded with a fixed pass count from a pinned image. Two
  builds in separate copies gave identical SES files and the same copper after the widening pass (SHA-256 over
  the sorted track and via list: `e38d207d0d038a21697b44d119bb95ee408fc2e17c834e237eb4e4852aa05f3f`, 2132
  tracks + vias), which is the committed board.

### Current and track widths

1 oz (35 um) copper. Required width = IPC-2221 external layer, 10 K rise. Currents from `connectors.yaml`.
Narrowest = narrowest routed track of the net (pcbnew).

| Net | Design current | IPC-2221 width, 10 K | Narrowest before | Narrowest now | OK |
|---|---|---|---|---|---|
| +12V_IN, 12V_F, 12V_PROT | 0.4 A (board + relay coils; harness fuse 1 A) | 0.09 mm (1 A: 0.30 mm) | 0.5 mm | 0.5 mm | yes |
| +12V | < 0.4 A | 0.09 mm | **0.15 mm** (49.8 mm) | 0.5 mm | yes |
| +5V, +3V3, VIN_T32 | < 0.15 A | < 0.04 mm | 0.5 mm | 0.5 mm | yes |
| +5V_SA, +5V_BSPD | < 0.05 A (sensors, BSPD logic) | < 0.01 mm | 0.5 mm | 0.5 mm | yes |
| +5V_SB | < 0.05 A (APPS2, TPS sensors) | < 0.01 mm | **0.15 mm** (49.1 mm) | 0.3 mm (41.9 mm) | yes |
| K1_COIL, K2_COIL | 0.04 A (G5Q coil) | < 0.01 mm | 0.5 mm | 0.5 mm | yes |
| SDC_IN, SDC_MID, SDC_OUT | 5 A design limit per J6 pin (Micro-Fit) | 2.77 mm | 1.5 mm | 1.5 mm (SDC_OUT 2.4 mm; 23 mm of 2.0-2.8 mm on the others) | see below |
| Signals | mA | - | 0.15 mm | 0.25 mm | yes |

The shutdown circuit carries the AIR / relay coil current of the car, typically 1-2 A. A 1.5 mm track in 1 oz
carries 3.2 A at a 10 K rise and 4.4 A at 20 K; at the full 5 A pin limit the 1.5 mm segments (about 49 mm)
would rise about 27 K. If the car's shutdown current can exceed 3 A, order the board in 2 oz or widen those
segments by hand.

- DRC: 0 errors and 0 unconnected (`exports/etc-bspd-2026-drc.rpt`). The remaining warnings in `-drc-all.rpt` are
  silkscreen overlap/clipping and a "exclude from BOM" mismatch on the test points; they are cosmetic.
- Not yet reviewed by a person: tidy the silkscreen, check that the relay and connector footprints match the parts
  you buy, and check the clearances of the 12 V and SDC copper against your manufacturer and the rules.

## Provenance

| Item | Source |
|---|---|
| Function split (Teensy 3.2 ETC controller + BSPD on one board, shutdown and advanced shutdown) | 2018 schematic, NOI, slides |
| Teensy 3.2, Bosch DV-E5, CAN1 node | 2018 |
| External IBT-2 (BTS7960) motor driver, header order 1 RPWM ... 8 GND | 2018 built board (photo: `IBT2in` 2x4 header) |
| Three trimmer thresholds BREF/T1REF/T2REF, OR of the two TPS, AND with brake, RC timer with diode reset, latch | 2018 BSPD schematic (architecture kept) |
| Shutdown relay output | 2018 photo ("To SSR relay" header); rev 2026 puts the relays on board |
| Pin order of the APPS (J2) and BSE (J3) connectors | 2018 P1/P2 |
| Comparators, logic family, latch circuit, POR, timer values, gate logic, sensor supplies and pulls, buffers, relays, connectors, test points, pin assignment, CAN transceiver | 2026 |
| Board size 100 x 70 mm, layout, routing | 2026 (2018: 129 x 88 mm, unrouted) |

## Regenerating

```
hardware/etc-bspd/rev-2026/generator/build.sh          # all stages
hardware/etc-bspd/rev-2026/generator/build.sh sch      # schematic + ERC + exports only
```

`etc_board.py` writes the schematic (copy of the DAQ generator `daq/hardware/generator/schgen.py`, extended for
multi-unit symbols and with a stub-overlap check), `pcb_build.py` runs inside `kicad/kicad:9.0` (pcbnew) for
placement (`layout.json`), DSN export and SES import, and Freerouting 2.6.0 runs from the image pinned in
`build.sh` (`FR_IMAGE`). Set `SCRATCH` to keep the DSN, SES and router log (default: a temporary directory). Footprints and symbols are KiCad 9 stock parts except the Teensy 3.2
module footprint. The 3D renders show bare footprints where KiCad's 3D models are not installed in the image.

## Open issues

* Not built. Check footprints against the parts actually bought (Micro-Fit 43650/43045 vertical, G5Q-1 coil
  voltage 12 V, SOT-89 78L05 pinout).
* Confirm the DV-E5 connector pinout and the APPS part number before making the harness (`connectors.yaml`).
* BSPD thresholds and the 0.3 s timer must be verified against the rulebook of the event and on the bench.
* The MCU relay K2 is held open for the first ~200 ms after power-up (firmware init); the engine cannot crank
  until the ETC is ready. Intended, but check it fits the car's start-up sequence.
* IBT-2 B+ must come from its own fused feed; whether it is switched by the shutdown circuit is a harness
  decision (calibration needs it powered with the engine off).
