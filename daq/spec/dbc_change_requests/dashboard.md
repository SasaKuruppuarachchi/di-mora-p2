# DBC change request: dashboard (DASH)

Requested by: `firmware/dashboard` (2026 reconstruction; the 2018 dash firmware is lost). Status: **merged into `gen_dbc.py` on 2026-12-05** (kept for the rationale).
Conventions as `protocol.md`: CAN1, 500 kbit/s, 11-bit IDs, Intel byte order. Notation
`Name [start|length, factor, offset, unit]`.

The dash is a CAN1-only node (TSR Fig. 13; the main control board bridges the Haltech data into
DASH_DISPLAY 0x400 / DASH_DISPLAY2 0x401). Everything it needs to show already exists **except a source
for the ETC/BSPD fault**, which is one of the three top-priority warnings.

## 1. Receive ETC_STATUS 0x0B0 (no new message)

Please add `DASH` as a receiver of **0x0B0 ETC_STATUS** exactly as proposed in `etc.md` (8-byte form, bytes
0-3 as in `gear.md`). The dash firmware decodes it by hand until `gen_dbc.py` carries it
(`firmware/dashboard/lib/dash_core/src/dash_model.cpp`, `ETC_STATUS_ID`):

* ETC/BSPD warning = `BspdOk == 0`, or `State` in {2 MotorOff, 3 SdcOpen, 5 BspdTripped}, or any
  `FaultFlags` bit except bit11 (battery), bit14 (no calibration) and bit15 (watchdog reset);
* also raised if 0x0B0 has been seen and then stops for 500 ms, or never arrives while the engine runs.

Alternative if 0x0B0 is not adopted: add `DASH_DISPLAY.WarningFlags2` or define a bit for "ETC/BSPD fault"
in the MCB. All eight `WarningFlags` bits are in use, so that needs a new byte (DASH_DISPLAY is full).

## 2. Document existing DASH_INPUTS 0x410 signals (comments / value tables only)

The DBC leaves the bit meanings open. The 2026 dash sends:

* `Buttons` [0|8]: bit0 wheel button L, bit1 wheel button R, bit2 panel push 1 (page back), bit3 panel push 2
  (page forward), bit4 panel push 3 (acknowledge; hold = brightness mode), bit5 green button (launch arm),
  bit6 wet-map switch, **bit7 shutdown circuit closed** (dash SDC sense input, J4). 1 = pressed / closed,
  debounced.
* `RotarySwitch` [8|4]: map index as `ETC_STATUS.Map` / `ETC_CMD.MapSelect` (0 dry/linear, 3 wet). The 2018
  dash has a two-position map switch, so only 0 and 3 are sent.
* `DisplayPage` [12|4]: 0 Race, 1 Temps, 2 Electrical, 3 Inputs, 4 Diag.
* `LogMarkerRequest`: set for one frame on a long press of wheel button L (the MCB answers with LOG_MARKER).

## 3. GEAR_REQ 0x0A0 (comment only)

The paddles are wired directly to the GCU (2018 blog); the dash taps them at high impedance. Please add
to the comment: "The dash sends GEAR_REQ at 50 Hz in MONITOR mode (GearRequest = 0, LaunchArm and
ClutchPaddle valid). In OWNER mode (dash config) GearRequest is 1/2/3 for 100 ms per push; the GCU
de-duplicates against its hard-wired inputs."

## 4. Optional: DASH_STATUS heartbeat

Not required by the firmware; useful for `MCB_STATUS.NodesAlive`. Suggested **0x411 DASH_STATUS**, DASH ->
MCB, 2 Hz, DLC 4: `ShownWarning` [0|4] (0 none, 1 oil, 2 coolant, 3 ETC/BSPD, 4 ECU lost, 5 gear, 6 battery,
7 SDC open, 8 not logging, 9 wheel node, 10 GPS), `BrightnessMode` [4|2] (0 auto, 1 day, 2 night),
`Brightness` [8|8], `DashSupply` [16|8, 0.1, 0, V], `Counter` [24|8]. Until then the MCB can key on 0x410.

## 5. Bus load

Unchanged: the dash already sends 0x410 (20 Hz) and 0x0A0 (50 Hz) as the DBC defines.
