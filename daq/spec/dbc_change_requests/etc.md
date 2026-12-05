# DBC change request: electronic throttle control (ETC)

Requested by: `firmware/etc` (2026 reconstruction; the 2018 ETC firmware is lost). Status: **merged into `gen_dbc.py` on 2026-12-05** (kept for the rationale).
The firmware implements the frames below by hand in `firmware/etc/lib/etc_core/src/etc_can.{h,cpp}`
(unit-tested in `firmware/etc/host_test`). Once `gen_dbc.py` carries them, switch the firmware to the
cantools-generated functions in `dimora_can`.

Conventions as `protocol.md`: CAN1, 500 kbit/s, 11-bit IDs, Intel byte order, physical = raw x factor + offset.
Notation `Name [start|length, factor, offset, unit]`. Node name `ETC` already exists in `CAN1_NODES`; the
0x0B0-0x0BF range is reserved for it.

## 0. Relation to `gear.md`

The gear-controller request (`gear.md`) already proposes **0x0A2 GEAR_TORQUE_REQ** (GCU -> ETC) and a
4-byte **0x0B0 ETC_STATUS**. This request:

* **accepts 0x0A2 GEAR_TORQUE_REQ unchanged** (the ETC firmware parses exactly that layout and follows its
  rules: 30 ms frame timeout, blip capped at 20 % and 150 ms, plausibility stays active), and
* **extends 0x0B0 ETC_STATUS to 8 bytes**, keeping bytes 0-3 bit-identical to `gear.md` so the GCU parser
  (`m.len >= 4`) keeps working. Please merge the two into one DBC entry.

## 1. New / extended messages

| ID | Name | Sender -> receivers | Rate | DLC |
|---|---|---|---|---|
| 0x0B0 | ETC_STATUS | ETC -> GCU, MCB, DASH | 50 Hz | 8 |
| 0x0B1 | ETC_SENSORS | ETC -> MCB | 50 Hz | 8 |
| 0x0B2 | ETC_DIAG | ETC -> MCB | 10 Hz | 8 |
| 0x0B8 | ETC_CMD | DASH, MCB -> ETC | event (repeat 10 Hz while a button is held) | 4 |

### 0x0B0 ETC_STATUS (ETC -> GCU, MCB, DASH), 50 Hz, DLC 8

| Signal | Bits | Factor / unit | Notes |
|---|---|---|---|
| TorqueIntervention | [0\|2] | 1 | as `gear.md`: 0 none, 1 cut, 2 blip (applied now) |
| BspdOk | [2\|1] | 1 | as `gear.md`; BSPD latch read-back, 1 = not tripped |
| BrakeActive | [3\|1] | 1 | BSE above the "brakes engaged" threshold |
| MotorEnabled | [4\|1] | 1 | MCU enable to the H-bridge (the board also gates it with BspdOk in hardware) |
| SdcClosed | [5\|1] | 1 | ETC shutdown-circuit relay K2 energised |
| ThrottleActual | [8\|8] | 0.5 % | as `gear.md` (mean of TPS1/TPS2, 0-100 %) |
| ThrottleTarget | [16\|8] | 0.5 % | after map, blip/cut |
| Counter | [24\|8] | 1 | as `gear.md` |
| PedalPosition | [32\|8] | 0.5 % | lower of APPS1/APPS2 |
| State | [40\|4] | 1 | 0 init, 1 run, 2 motor off (implausibility), 3 SDC open (latched), 4 calibration, 5 BSPD tripped |
| Map | [44\|4] | 1 | 0 linear, 1 progressive, 2 aggressive, 3 wet |
| FaultFlags | [48\|16] | 1 | see bit table below |

FaultFlags: bit0 APPS1 out of range, bit1 APPS2 out of range, bit2 APPS1/APPS2 differ > 10 pp for > 100 ms,
bit3 TPS1 out of range, bit4 TPS2 out of range, bit5 TPS1/TPS2 differ > 10 pp for > 100 ms, bit6 BSE out of
range, bit7 brake + APPS > 25 % (until APPS < 5 %), bit8 throttle vs target > 10 pp for > 500 ms (SDC opened),
bit9 sensor supply A out of 4.5-5.5 V, bit10 sensor supply B, bit11 battery < 9 V (warning), bit12 motor
over-current, bit13 BSPD tripped, bit14 no valid calibration, bit15 last reset was the watchdog.

### 0x0B1 ETC_SENSORS (ETC -> MCB, logged), 50 Hz, DLC 8

* `Apps1Voltage` [0|12, 0.002, 0, V], `Apps2Voltage` [12|12, 0.002, 0, V]
* `Tps1Voltage` [24|12, 0.002, 0, V], `Tps2Voltage` [36|12, 0.002, 0, V] (sensor-pin volts, 0-5 V)
* `MotorDuty` [48|8 signed, 1, 0, %] (+ opens)
* `Counter` [56|8]

### 0x0B2 ETC_DIAG (ETC -> MCB, logged), 10 Hz, DLC 8

* `BseVoltage` [0|12, 0.002, 0, V]
* `MotorCurrent` [12|12, 0.01, 0, A] (BTS7960 IS, larger of the two halves)
* `SupplyA` [24|8, 0.025, 0, V], `SupplyB` [32|8, 0.025, 0, V] (sensor 5 V rails)
* `BatteryVoltage` [40|8, 0.1, 0, V]
* `CalStep` [48|4]: 0 idle, 1 pedal released stored, 2 pedal full stored, 3-6 throttle sweep (rest, close, open,
  spring return), 7 sweep OK, 8 saved, 15 error
* reserved [52|4]
* `Counter` [56|8]

### 0x0B8 ETC_CMD (DASH or MCB -> ETC), event, DLC 4

* `MapSelect` [0|4]: 0-3 = map, 15 = keep current. Applied only while the pedal is released (< 5 %).
* `CalCommand` [4|4]: 0 none, 1 enter calibration, 2 store pedal released, 3 store pedal full, 4 automatic
  throttle sweep, 5 save to EEPROM, 6 exit, 7 abort.
* `CalKey` [8|16]: must be 0xCA1B for any `CalCommand` != 0 (protects against a stray frame).
* `Counter` [24|8].

Calibration is only entered with the pedal released and never from the SDC-open/BSPD states; run it with the
engine off.

## 2. Value tables to add

* `ETC_STATUS.State`: {0 Init, 1 Run, 2 MotorOff, 3 SdcOpen, 4 Calibration, 5 BspdTripped}
* `ETC_STATUS.Map` / `ETC_CMD.MapSelect`: {0 Linear, 1 Progressive, 2 Aggressive, 3 Wet, 15 Keep}
* `ETC_CMD.CalCommand`: as above; `ETC_DIAG.CalStep`: as above.

## 3. Other suggestions

* `MCB_STATUS.NodesAlive` bit6 (ETC) can now key on 0x0B0.
* `DASH_DISPLAY2.ThrottlePosition` could come from `ETC_STATUS.ThrottleActual` instead of Haltech 0x360
  (same value, one hop less).
* Telemetry schedule: add 0x0B0 at 5 Hz.

## 4. Bus load

0x0B0 50 Hz + 0x0B1 50 Hz + 0x0B2 10 Hz (+ rare 0x0B8) = 110 frames/s, about 14 kbit/s (2.8 % of 500 kbit/s).
0x0B0 at 50 Hz replaces the 4-byte version in `gear.md` (same rate).
