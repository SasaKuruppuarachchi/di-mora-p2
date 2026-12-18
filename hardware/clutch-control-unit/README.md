# Clutch control unit (CCU): 2026 addition, interface only

> **2026 addition, not designed in detail, not built, not tested.** The 2018 DI-MORA P2 had no clutch-by-wire: the
> driver worked the clutch by hand. The 2018 design had a solenoid clutch actuator, driven from the gear control
> unit's clutch channel ([`../gear-shift-controller/`](../gear-shift-controller/) J7, DNP; the 1258 g solenoid of
> TSR p.42 existed as a design, whether it ran on the car is not recorded). The 2026 reconstruction replaces it with
> a 12 V DC-motor clutch actuator and this unit; GCU J7 stays not fitted. This folder fixes the electrical interface
> of the unit. There is no schematic or PCB yet.

| What | Where |
|---|---|
| Connector pinout (harness contract, checked by `harness/check.py`) | [`connectors.yaml`](connectors.yaml) |
| Firmware (Teensy 3.2, host-tested) | [`../../firmware/clutch-controller/`](../../firmware/clutch-controller/) |
| CAN frames (0x0A5-0x0A8) | [`../../daq/spec/protocol.md`](../../daq/spec/protocol.md), [`../../daq/spec/dbc_change_requests/clutch.md`](../../daq/spec/dbc_change_requests/clutch.md) |

## What it drives

A 42 mm brushed DC motor (12 V class: kt about 0.025 N m/A, 0.25 Ohm, about 5000 rpm no-load) turns a 1.5:1 spur
stage and a 6 mm-lead ball screw; the screw nut pulls a sheathed cable to the MT-07 clutch release lever on the right
side of the engine, in the clutch cover (18 mm stroke, design cable force 300 N). The lever position, pull direction,
cable force and stroke are assumed and are to be measured on the engine. The actuator lies across the car above the
gearbox. This assumes a solid-mounted engine (an assumption, not confirmed): with rubber engine mounts the engine
moves too far for that position, and the actuator would hang on the engine instead. A linear pot on the nut gives the
position. The clutch's own spring engages it: with the motor unpowered the clutch is always engaged, the same as a
cable clutch with the lever released. Enclosure 96 x 34 x 76 mm on the cockpit face of the firewall (FW-A), left of the 48 V boost module and the harness
grommet, on 6 mm standoffs (2026 mechanical layout, iteration 8; the boost does not feed this unit).

Design currents (2026 sizing): about 9 A while disengaging in 60-80 ms, 6.5 A holding the clutch disengaged, 7 A rms
over a launch-line wait. The firmware's plant model gives 76 ms to 95 % of the stroke at 13 V and 81 ms at 12 V.

## Block diagram

```mermaid
flowchart LR
  B12["B+MAIN via fuse box F17 20 A (FB-E)"] -- "J2.1/2: +12V_PWR, GND (14 AWG)" --> TVS["SMBJ24A + bulk capacitors"]
  TVS --> HB["H-bridge: 4x 40 V automotive N-MOSFETs (< 2 mOhm)<br/>2x half-bridge gate drivers"]
  HB -- "J2.3/4: MOTOR_A/B" --> M["clutch actuator motor"]
  HB --- HS["ACS724-30AB Hall sensor in series with the motor<br/>comparator: 30 A cycle-by-cycle"]
  L12["J1.4 +12 V logic (fuse box F07)"] --> REG["5 V + 3.3 V regulators, gate-driver supply<br/>+5V_SENS (100 mA PTC), +5V_POS (50 mA PTC)"]
  REG --> MCU["Teensy 3.2"]
  MCU -- "PWM A/B 20 kHz, EN" --> HB
  HS --> MCU
  POT["actuator position pot (J3.1-3)"] --> MCU
  PAD["hand-clutch paddle pot (J3.4/5, via XFW1, dash, XSW)"] --> MCU
  MCU -- "J1: CAN1 (MCP2562)" --- CAN["CAN1 backbone, tee T_CCU"]
```

* **Bridge supply 12 V.** The bridge runs straight from the battery side through fuse-box fuse F17 (20 A, FB-E,
  14 AWG), taken before the shutdown circuit, so opening the shutdown circuit does not drop the clutch. The 12->48 V
  boost stays dedicated to the GCU's shift solenoids. Four 40 V automotive MOSFETs (< 2 mOhm class) with an SMBJ24A
  TVS at the input; 20 kHz PWM. The firmware switches the bridge off outside 9-16 V (a cranking dip counts: start
  in neutral).
* **Current sense.** A bidirectional ACS724-30AB-class Hall sensor in series with the motor (isolated, +-30 A, reads
  the sign of the current while the bridge freewheels) on the board's 5 V: 2.5 V + 66 mV/A, through a 12k/20k
  divider to the ADC (1.5625 V + 41.25 mV/A at the pin). The firmware measures the zero at power-up with the bridge
  off. A comparator on the same signal cuts the PWM cycle by cycle at 30 A and latches the driver fault line, so a
  short is limited in hardware before the 1 kHz loop sees it. Firmware: 20 A limit, trip at 25 A for 20 ms, I^2t
  trip above 10 A continuous.
* **Sensor supplies.** The CCU sources the steering-wheel `+5V_SENS` (paddle pot and wheel LED; the GCU used to) and
  a separate `+5V_POS` for the actuator pot, so a short on the actuator lead cannot take the paddle with it. Both
  are measured; the paddle is read ratiometric to `+5V_SENS`.
* **Logic supply** from its own fuse-box fuse (F07, 2 A, FB-E), separate from the bridge supply: the CAN node stays
  alive and reports when F17 is out (`CCU_DIAG.BridgeSupply`, fault bit 6).

## MCU pin table (Teensy 3.2)

Matches [`firmware/clutch-controller/include/pins.h`](../../firmware/clutch-controller/include/pins.h).

| Pin | Function | Notes |
|---|---|---|
| 3 / 4 | CAN TX / RX (FlexCAN0) -> MCP2562 | as every Teensy 3.2 node |
| 12 | MCP2562 STBY | LOW = normal |
| 5 | PWM A (FTM0, 20 kHz) -> gate driver A IN | sign-magnitude: positive duty = disengage |
| 6 | PWM B (FTM0) -> gate driver B IN | |
| 11 | DRV_EN -> both gate drivers' enable | 10k pull-down: bridge off at reset and while parked |
| 7 | DRV_FAULT (input, LOW = fault) | 30 A cycle-by-cycle comparator latch or gate-supply UVLO |
| 14 (A0) | motor current | ACS724-30AB x 0.625: 1.5625 V + 41.25 mV/A (zero measured at power-up) |
| 15 (A1) | CLUTCH_POS (J3.2) | x 0.625 divider (12k/20k) |
| 16 (A2) | CLUTCH_PAD (J3.4) | x 0.625 |
| 17 (A3) | +5V_SENS sense (J3.5) | x 0.625 |
| 18 (A4) | +12V_PWR bridge supply (J2.1) | x 10/57 |
| 19 (A5) | +12 V logic (J1.4) | x 10/57 |
| 20 (A6) | bridge NTC | 10k B3435, 10k pull-up to 3.3 V |
| 13 / 23 | heartbeat / fault LED | |

## Connectors

| Ref | Part | Carries |
|---|---|---|
| J1 | Micro-Fit 3.0 1x4 | CAN1 L/H, GND, +12 V logic (node pinout of TSR Fig.17) |
| J2 | Deutsch DTP04-4P | +12V_PWR (F17 20 A), GND, MOTOR_A, MOTOR_B (14 AWG) |
| J3 | Micro-Fit 3.0 1x6 | +5V_POS, CLUTCH_POS, GND, CLUTCH_PAD, +5V_SENS, GND (paddle screen) |

Pin by pin, with currents: [`connectors.yaml`](connectors.yaml).

*Licence: CERN-OHL-P-2.0 (design files), CC-BY-4.0 (this document).*
