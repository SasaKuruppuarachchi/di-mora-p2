# DBC change request: clutch control unit (CCU)

Requested by: `firmware/clutch-controller` (2026 addition: clutch-by-wire, not part of the 2018 car). Status:
**merged into `gen_dbc.py` on 2026-12-09** (kept for the rationale). The firmware packs and unpacks the frames with
the cantools-generated code in `dimora_can`; `firmware/clutch-controller/lib/clutch_core/src/ccu_can.h` only maps
its app structs to the raw signals, and `firmware/can_conformance` round-trips that mapping in CI.

All frames follow `protocol.md`: CAN1, 500 kbit/s, 11-bit IDs, Intel byte order. Notation
`Name [start|length, factor, offset, unit]`. Clutch position: 0 % = fully engaged (release lever at rest),
100 % = fully disengaged.

**Revision 2026-12-09 (bridge on 12 V):** the lead engineer moved the CCU bridge from the 48 V boost to the 12 V
system (4x 40 V MOSFETs, fuse F17 20 A, ACS724 Hall current sense; the boost stays with the GCU shift solenoids).
`CCU_STATUS.MotorCurrent` went from 0.1 A to 0.2 A per bit (+-25.4 A), `CCU_DIAG.SupplyVoltage48` [0.25 V] became
`BridgeSupply` [0.1 V] at the same position, and `FaultFlags` bit6 now means bridge supply outside 9-16 V. Frame IDs,
lengths and every other signal are unchanged. History: the 2018 design had a solenoid clutch on GCU channel J7 (not
fitted); J7 stays not fitted and the CCU replaces it.
## 1. Changes to existing messages

| Message | Change | Why |
|---|---|---|
| `CAN1_NODES` | add `CCU` | new node on the backbone (tee T_CCU in the rear harness, stub <= 0.3 m) |
| 0x0A0 GEAR_REQ | receiver `CCU`; comment: the CCU uses `ClutchPaddle` as the back-up to its wired paddle input and `LaunchArm` to arm the launch | the hand-clutch pot is now wired to the CCU (it sources `+5V_SENS`); the dash still reads the wiper and sends it on CAN |
| 0x0A1 GEAR_STATUS | receiver `CCU` | launch (1st gear only) and anti-stall (in gear) need the gear |
| 0x0A4 ENGINE_FAST | receiver `CCU` | launch engagement and anti-stall need a fast engine speed |

No signal layout changes: the GCU, ETC and dash firmware are unaffected.

## 2. New messages

| ID | Name | Sender -> receivers | Rate | DLC |
|---|---|---|---|---|
| 0x0A5 | CLUTCH_REQ | GCU -> CCU, MCB | 100 Hz while a request is active, 10 Hz idle | 4 |
| 0x0A6 | CCU_STATUS | CCU -> GCU, DASH, MCB | 50 Hz | 8 |
| 0x0A7 | CCU_DIAG | CCU -> MCB | 10 Hz | 8 |
| 0x0A8 | CCU_CMD | DASH (or MCB / laptop) -> CCU | event | 5 |

The IDs sit in the gear-control range 0x0A0-0x0AF, just after the GCU's: clutch traffic has the same priority
class as shifting.

### 0x0A5 CLUTCH_REQ (GCU -> CCU)

* `Request` [0|2]: 0 None, 1 Disengage (full), 2 Bite (hold at the calibrated bite point).
* `RequestId` [4|4]: rolling id, increments per new request.
* `HoldTime` [8|8, 2, 0, ms] (0..510 ms): remaining budget; the CCU ends the request after this even if no further
  frame arrives.
* `Counter` [24|8].

CCU rules: target = max(driver paddle, request), so the driver can always ask for more clutch, never less. A
request is dropped 30 ms after its last frame (fault bit 11) or when `HoldTime` runs out. Not acted on during a
launch, in Degraded or with the bridge disabled.

**Pending:** the GCU firmware (`firmware/gear-controller`) does not send CLUTCH_REQ yet. Intended uses: neutral
find from 1st at standstill, and a clutch-assisted downshift if a clutch-less one is refused. Until then the frame is
defined, decoded by the CCU and covered by the conformance test, but never on the bus.

### 0x0A6 CCU_STATUS (CCU -> GCU, DASH, MCB)

* `ClutchPosition` [0|8, 0.5, 0, %] measured; `ClutchTarget` [8|8, 0.5, 0, %] after arbitration and rate limits.
* `State` [16|4]: 0 Init, 1 Ready, 2 LaunchArmed, 3 Launch, 4 Assist, 5 AntiStall, 6 Calibration, 7 Degraded,
  8 Disabled.
* `Source` [20|4]: 0 None, 1 Paddle (wired), 2 PaddleCan, 3 Gcu, 4 Launch, 5 AntiStall, 6 Calibration.
* `MotorCurrent` [24|8s, 0.2, 0, A] (-25.6..25.4 A): positive = disengaging; in-line Hall sensor (ACS724-30AB class).
  The range covers the 20 A software limit and the 25 A trip; the 30 A hardware chop reads as the saturated value.
* `FaultFlags` [32|16]: bit0 position sensor out of range, bit1 wired paddle out of range, bit2 wired and CAN paddle
  disagree > 15 pp for > 200 ms, bit3 GEAR_REQ timeout, bit4 over-current trip (latched), bit5 position tracking
  error > 10 pp for > 300 ms, bit6 bridge supply (12 V, fuse F17) outside 9-16 V, bit7 logic supply < 9 V, bit8 bridge over-temperature,
  bit9 no valid calibration, bit10 engine speed stale, bit11 CLUTCH_REQ timeout, bit12 watchdog reset, bit13 paddle
  supply (+5V_SENS) out of range.
* `Counter` [48|8]; `BitePoint` [56|8, 0.5, 0, %] in use.

The dash can show the clutch position and warn on bits 0, 4, 6, 8 (clutch actuator inoperative: the clutch is held
engaged by its spring). The GCU can use `ClutchPosition` to know that a clutch-assisted shift is possible.

### 0x0A7 CCU_DIAG (CCU -> MCB, logged)

* `PositionVoltage` [0|12, 0.002, 0, V], `PaddleVoltage` [12|12, 0.002, 0, V]: at the pins.
* `SensorSupply` [24|8, 0.025, 0, V]: +5V_SENS (sourced by the CCU).
* `BridgeSupply` [32|8, 0.1, 0, V] (0..25.5 V): the 12 V bridge supply at J2.1 (fuse F17).
* `MotorDuty` [40|8s, 1, 0, %]: positive disengages.
* `BridgeTemp` [48|8, 1, -40, degC]; `Counter` [56|8].

### 0x0A8 CCU_CMD (DASH / MCB / laptop -> CCU)

* `CalCommand` [0|4]: 0 None, 1 Enter, 2 StoreEngaged, 3 StoreDisengaged, 4 SetBite, 5 Save, 6 Exit, 7 Abort.
* `LaunchMode` [4|2]: 0 Keep, 1 Off, 2 On (no key needed).
* `BitePoint` [8|8, 0.5, 0, %]: for SetBite.
* `CalKey` [16|16]: must be 0xC1C7 (49607) for any CalCommand other than 0.
* `Counter` [32|8].

Calibration is accepted only with the engine stopped (engine speed < 300 rpm or stale) and the paddle released;
starting the engine aborts it. In calibration the actuator runs open loop from the paddle (at most 25 % duty,
current-limited): StoreEngaged stores the position sensor and paddle voltages with the paddle released and the motor
off; StoreDisengaged stores them with the paddle pulled and the clutch just free; Save writes EEPROM only if the
record passes the checks (sensor span >= 1 V, paddle span >= 0.3 of the supply, bite point 10-80 %).

## 3. Bus load

+160 frames/s, +18 kbit/s (CLUTCH_REQ counted at 100 Hz): CAN1 about 37 % of 500 kbit/s.
