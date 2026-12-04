# Circuit description (revision of 10-11 January 2018)

This description comes from reading the schematics in `exports/schematic/` and the netlist. The KiCad conversion's
netlist matches the original Altium PCB netlist exactly (36 of 36 multi-pin nets), so the connections below are the
original ones. Designators are the final Altium ones: BSPD parts are numbered from 100.

## 1. Connectors

| Ref | Name | Pinout (pin: net) |
|---|---|---|
| P1 | APPS | 1: 3.3VA, 2: APPS1, 3: GND, 4: 3.3VA, 5: APPS2, 6: GND (two 3-wire pedal sensors) |
| P2 | BSE | 1: 3.3VA, 2: BSE, 3: GND (brake pressure / brake system encoder) |
| P3 | ThrottleBody | 1: motor A, 2: GND, 3: 3.3VA, 4: motor B, 5: TPS1, 6: TPS2 (Bosch DV-E5) |
| P4 | CAN | 1: CANL, 2: CANH, 3: +12 V in (through the LC filter), 4: GND. The board takes its power over the CAN harness. |
| P5 | Shutdown | 1: diode-OR of ADVSHUTDOWN and SHUTDOWN, 2: GND |

On 10 Jan 2018 the sensor supply pins (P1-1, P1-4, P2-1, P3-3) were moved from 5 V to **3.3VA**, the Teensy's
3.3 V output. This keeps every sensor signal inside the Teensy's 0-3.3 V ADC range.

## 2. Power

* **Input filter:** +12 V from P4-3 passes through a pi filter (C5 100 uF, C6/C7 10 uF, L1 10 uH, C8 100 pF,
  C9 10 uF, C10 100 uF) to the 12V rail. The 12V rail feeds the L298 motor supply (VS) and the regulator.
* **5 V:** U2 (LT1084CT-5, 5 A LDO) with C3/C4 (100 uF) supplies the Teensy VIN, the L298 logic supply (VSS pin 9),
  the MCP2551 and all of the BSPD logic.
* **3.3VA:** the Teensy 3.2's on-board 3.3 V regulator (pin "3.3V"), used as the supply for all sensors.

## 3. ETC main section (sheet `ETC_Main`)

### MCU: Teensy 3.2 (U1)

| Teensy pin | Net | Use |
|---|---|---|
| 0 (RX1) / 1 (TX1) | to MCP2551 TXD / RXD | CAN transceiver connection (but see design-review note 1) |
| 3 | IN1 | H-bridge input 1+3 (PWM capable) |
| 4 | IN2 | H-bridge input 2+4 (PWM capable) |
| 5 | EN_A | H-bridge enable A+B, pulled up by R1/R2 (10 k) |
| 6 | SHUTDOWN | software shutdown request to P5 (through D10) |
| 16 / A2 | Sen | L298 current-sense voltage |
| 17 / A3 | TPS1 | throttle position 1 |
| 18 / A4 | TPS2 | throttle position 2 |
| 19 / A5 | BSE | brake pressure |
| 20 / A6 | APPS1 | pedal sensor 1 |
| 21 / A7 | APPS2 | pedal sensor 2 |
| VIN | 5V | supply from U2 |
| 3.3V | 3.3VA | sensor supply |

The Teensy runs the throttle position loop: APPS sets the target, TPS1/TPS2 give the feedback, and the output is a
PWM to the H-bridge. It also runs the software plausibility checks that the rules require (APPS1 vs APPS2, TPS1 vs
TPS2, sensor out of range). On a fault it drives `SHUTDOWN`. The firmware was **not** found in the backup.

### Motor driver: L298N (IC1)

* Both full bridges are paralleled to double the current: IN1+IN3 (pins 5, 10) drive OUT1+OUT3 (pins 2, 13), which
  go to P3-1. IN2+IN4 (pins 7, 12) drive OUT2+OUT4 (pins 3, 14), which go to P3-4. ENABLE_A and ENABLE_B are tied
  together (`EN_A`).
* Eight 1N5820 Schottky diodes (D1-D4 to 12 V, D5-D8 to GND) clamp the inductive kick of the DC motor.
* SENSE_A and SENSE_B (pins 1, 15) are tied together and go to ground through R3/R4. The node (`Sen`) goes to the
  Teensy ADC for current measurement.
* C1 (100 uF electrolytic) and C2 (1 uF) decouple the motor supply.

The DV-E5 has a return spring that sets a "limp-home" position. The motor drives the throttle plate against that
spring in both directions, so the H-bridge needs to drive current both ways.

### CAN: MCP2551 (U3)

The MCP2551 is a high-speed CAN transceiver. Its TXD/RXD pins connect to the Teensy. CANH and CANL go to P4, with
R5 across the bus and R6 on the RS (slope-control) pin. The ETC was intended as a node on the car's CAN 1 network,
which also carried the main control board, dashboard and gear control unit.

### Shutdown output

D9 (anode on ADVSHUTDOWN, from the BSPD) and D10 (anode on SHUTDOWN, from the Teensy) have their cathodes joined at
P5-1: a diode OR. The 2018 slides show two separate outputs, "Shutdown" (software) and "Adv. Shutdown" (BSPD), both
feeding the car's shutdown circuit.

## 4. BSPD (sheet `ETC_BSPD`)

The BSPD is a self-contained, non-programmable circuit on its own 5 V supply rail. It uses the same sensor signals
as the Teensy but no part of the Teensy.

```mermaid
flowchart LR
  BSE["BSE"] --> DIV["R104/R105<br/>divide by 2"] --> C1["U101 741<br/>BSE/2 > BSEREF ?"]
  REF1["R100 trim: BSEREF"] --> C1
  C1 --> RC["R103 100k / C102 11uF<br/>(D100 fast reset)"] --> C2["U100 741<br/>Vc > BSEREF ?"]
  REF1 --> C2
  TPS1["TPS1"] --> C3["U104 741<br/>TPS1 > TPSREF1 ?"]
  REF2["R101 trim: TPSREF1"] --> C3
  TPS2["TPS2"] --> C4["U106 741<br/>TPS2 < TPSREF2 ?"]
  REF3["R102 trim: TPSREF2"] --> C4
  C3 --> OR["U105 74LS32<br/>OR"]
  C4 --> OR
  C2 --> AND["U102 74LS08<br/>AND"]
  OR --> AND
  AND --> F["C106/R106<br/>RC filter"] --> FF["U103 74LS74<br/>D-FF latch"]
  FF -->|"1Q-bar"| ADV["ADVSHUTDOWN<br/>(low = tripped)"]
```

1. **Thresholds.** Three 10 k trimmers (R100-R102) between 5 V and GND set `BSEREF` (the hard-braking threshold),
   `TPSREF1` and `TPSREF2` (the throttle-open thresholds).
2. **Hard-braking detector.** R104/R105 halve the BSE signal. U101 (uA741 used as a comparator) goes high when
   BSE/2 > BSEREF.
3. **Persistence timer.** U101's output charges C102 (11 uF) through R103 (100 k), a time constant of about 1.1 s.
   D100, a Schottky diode across R103, discharges C102 quickly when the brake is released. U100 compares the
   capacitor voltage with BSEREF, so its output goes high only if hard braking lasts longer than the delay. The delay
   is a fraction of a second; the exact value depends on the BSEREF setting and the 741's output swing.
4. **Throttle-open detector.** The DV-E5's two TPS tracks have opposite slopes. U104 goes high when TPS1 > TPSREF1.
   U106 goes high when TPS2 < TPSREF2. U105 (74LS32) ORs the two, so either sensor alone can report "throttle open".
   This keeps the check working if one track fails.
5. **Plausibility.** U102 (74LS08) ANDs "hard braking (persisting)" with "throttle open".
6. **Latch.** The AND output passes through a small RC filter (C106 1 uF, R106 1 k) into the D and CLK inputs of
   U103 (74LS74). PRE and CLR are tied high, so once the flip-flop sets, only removing power clears it. The inverted
   output 1Q-bar is `ADVSHUTDOWN`: high in normal running, low after a trip.

The breadboard prototype of this circuit was tested on an oscilloscope in January 2018
(`docs/img/2018_breadboard_test.png`, `docs/img/2018_bspd_scope_test.png`).

## 5. PCB

* 129.1 x 88.3 mm, two copper layers, 60 footprints, 36 nets.
* All parts are placed, the BSPD in its own area labelled "BSPD", but the board is **not routed**: 153 ratsnest
  connections, no tracks or vias. The routed layout appears only as a screenshot in the 2018 progress-review slides
  (`docs/img/2018_routed_pcb_screenshot.png`).
* The fabricated "TSR_ETCcontrol" board (`docs/img/2018-04_TSR_ETCcontrol_board.jpg`, April 2018) is a later
  revision. The L298 section is gone and new headers appear: `DVE5out`, `IBT2in` (2x4), `IBT2out`, `BSPDin`,
  `BSPDout`, `Shutdown`, and a header that seems to read "To SSR relay". This suggests the motor driver moved to an
  external IBT-2 (BTS7960) module and that the shutdown output drove a solid-state relay. These are inferences from
  the photo; no design files for that revision were recovered.
