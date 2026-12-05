# DBC change request: gear-shift controller (GCU)

Requested by: `firmware/gear-controller` (2026 reconstruction). Status: **merged into `gen_dbc.py` on 2026-12-05** (kept for the rationale). The firmware implements the
proposed frames by hand in `firmware/gear-controller/lib/gear_core/src/can_proposed.h`; once `gen_dbc.py` carries
them, that header is deleted and the cantools-generated code in `dimora_can` is used instead.

All proposals follow `protocol.md`: CAN1, 500 kbit/s, 11-bit IDs, Intel byte order. Notation
`Name [start|length, factor, offset, unit]`.

## 1. Changes to existing messages

### 0x0A1 GEAR_STATUS

| Signal | Now | Requested | Why |
|---|---|---|---|
| `SupplyVoltage` | [24\|8, 0.1, 0, V], max 25.5 V | **[24\|8, 0.25, 0, V]**, max 63.75 V | The solenoid rail is 48 V (2018: 500 W 12->48 V boost). With 0.1 V/bit it always saturates at 25.5 V. The firmware currently clamps to 25.5 and sends the true value in GCU_DIAG. |
| `FaultFlags` bits 4-7 | undefined | bit4 coil thermal / duty limit, bit5 engine-speed data stale, bit6 coil current with driver off (stuck-on / FET short), bit7 48 V supply outside 36-56 V | Already set by the firmware (`gear_core/shift_controller.h`, namespace `fault`). Bits 0-3 unchanged. |
| `IgnitionCutRequest` comment | "the MCB may forward it to the ECU (not implemented)" | "Mirrors the GCU hard-wired ignition-cut opto (J4 -> Haltech DPI). Informational; the torque request to the ETC is GEAR_TORQUE_REQ." | The cut no longer depends on the MCB. |
| `ClutchPosition` comment | none | "Clutch solenoid PWM duty command (0 when the clutch solenoid is not fitted)." | There is no clutch position sensor. |

### 0x400 DASH_DISPLAY (no change, note only)

The GCU uses `EngineSpeed` from this 20 Hz frame for the downshift over-rev check. 50 ms between samples is
too coarse at ~ 3000 rpm/s during a blip, hence ENGINE_FAST below.

## 2. New messages

| ID | Name | Sender -> receivers | Rate | DLC |
|---|---|---|---|---|
| 0x0A2 | GEAR_TORQUE_REQ | GCU -> ETC, MCB | 100 Hz during a shift, 10 Hz idle | 4 |
| 0x0A3 | GCU_DIAG | GCU -> MCB | 10 Hz | 8 |
| 0x0A4 | ENGINE_FAST | MCB -> GCU, DASH | 100 Hz | 4 |
| 0x0B0 | ETC_STATUS | ETC -> GCU, MCB | 50 Hz | 4 |

### 0x0A2 GEAR_TORQUE_REQ (GCU -> ETC)

Torque intervention request for clutch-less shifts (2018 goal: "clutch-less shifting with ETC blips and cuts").

* `Request` [0|2, 1, 0]: 0 None, 1 Cut (upshift: close the throttle), 2 Blip (downshift: open to `BlipTarget`).
* `IgnCutHw` [2|1]: the hard-wired ignition cut to the Haltech is active.
* `ShiftId` [4|4]: rolling id of the shift, increments per accepted shift.
* `BlipTarget` [8|8, 0.5, 0, %] (0..100 %).
* `BlipDuration` [16|8, 2, 0, ms] (0..510 ms): remaining blip budget; the ETC must end the blip after this
  even if no further frame arrives.
* `Counter` [24|8].

ETC rules (to implement in the ETC firmware):

1. Drop any intervention if no GEAR_TORQUE_REQ arrived for 30 ms (3 frames during a shift).
2. **BSPD:** a blip during hard braking is the normal downshift case. The blip target is capped by the GCU at
   `bspd_throttle_pct - 5` = 20 % (BSPD threshold assumed 25 % TPS) and its length at 150 ms, so the
   non-programmable BSPD on the ETC board (`hardware/etc-bspd`) never sees brake + throttle above its threshold.
   Verify both numbers against the BSPD trim and the FSUK rule in force.
3. Plausibility checks (APPS/TPS) stay active during a blip; a blip never overrides an ETC shutdown.

### 0x0A3 GCU_DIAG (GCU -> MCB, logged)

* `CoilCurrentUp` [0|8, 0.1, 0, A], `CoilCurrentDn` [8|8, 0.1, 0, A]
* `CoilTempUp` [16|8, 1, -40, degC], `CoilTempDn` [24|8, 1, -40, degC] (thermal-model estimates)
* `SupplyVoltage48` [32|8, 0.25, 0, V]
* `LastShiftTime` [40|8, 2, 0, ms]: request to end of cut/blip of the last shift
* `LastReject` [48|4]: 0 none, 1 busy, 2 top gear, 3 bottom gear, 4 over-rev, 5 rpm stale, 6 gear unknown,
  7 thermal, 8 supply, 9 coil fault, 10 already neutral, 11 not allowed
* `CoilsDisabled` [52|4]: bit per coil (0 up, 1 down, 2 clutch, 3 aux)
* `Counter` [56|8]

### 0x0A4 ENGINE_FAST (MCB -> GCU)

Fast copy of Haltech 0x360 for the shift logic. The MCB already receives 0x360 at 50 Hz on CAN0; forward
each one immediately (and at 100 Hz if the Haltech stream is set to 100 Hz).

* `EngineSpeed` [0|16, 1, 0, rpm]
* `ThrottlePosition` [16|8, 0.5, 0, %]
* `Counter` [24|8]

Priority: 0x0A4 sits in the gear range on purpose (higher priority than the 0x100 MCB block). The GCU falls back
to DASH_DISPLAY.EngineSpeed when 0x0A4 is absent.

### 0x0B0 ETC_STATUS (ETC -> GCU, MCB)

First frame of the reserved ETC range.

* `TorqueIntervention` [0|2]: intervention currently applied (0 none, 1 cut, 2 blip)
* `BspdOk` [2|1]: BSPD not tripped
* `ThrottleActual` [8|8, 0.5, 0, %]: measured TPS
* `Counter` [24|8]

The GCU logs it (and could use `TorqueIntervention` to confirm the blip before firing; not done yet).

## 3. Value tables to add

* `GEAR_TORQUE_REQ.Request`, `ETC_STATUS.TorqueIntervention`: {0: None, 1: Cut, 2: Blip}
* `GCU_DIAG.LastReject`: as listed above.

## 4. Bus load

Added worst case: 0x0A2 100 Hz + 0x0A3 10 Hz + 0x0A4 100 Hz + 0x0B0 50 Hz = 260 frames/s, about 26 kbit/s
(5 % of 500 kbit/s). CAN1 goes from ~27 % to ~32 %. In steady state (no shift) 0x0A2 drops to 10 Hz.
