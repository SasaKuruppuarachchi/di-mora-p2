#!/usr/bin/env python3
"""Generate the DI-MORA P2 DBC files from the tables below.

2026 RECONSTRUCTION. The 2018 message set was lost; these tables are the
source of truth for the reconstructed DAQ. Edit here, then run:

    python3 daq/spec/can_dbc/gen_dbc.py          # rewrite the .dbc files
    python3 -m dimora_daq codegen                # regenerate firmware C code

Conventions (see daq/spec/protocol.md):
  * CAN1 (aux, 500 kbit/s): 11-bit IDs, little-endian (Intel) signals.
  * CAN0 (ECU, 1 Mbit/s): Haltech broadcast subset, big-endian (Motorola).
  * Lower ID = higher priority. Per-corner wheel messages use base + corner,
    corner = 0 FL, 1 FR, 2 RL, 3 RR.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORNERS = ["FL", "FR", "RL", "RR"]

# Signal tuple: (name, start_bit, length, signed, factor, offset, min, max, unit, comment)
# start_bit is the DBC start bit (LSB for Intel, MSB in sawtooth numbering for Motorola).


def S(name, start, length, signed=False, factor=1, offset=0, mn=None, mx=None, unit="", comment=""):
    if mn is None or mx is None:
        if signed:
            raw_min, raw_max = -(1 << (length - 1)), (1 << (length - 1)) - 1
        else:
            raw_min, raw_max = 0, (1 << length) - 1
        lo, hi = raw_min * factor + offset, raw_max * factor + offset
        mn = round(lo, 9) if mn is None else mn
        mx = round(hi, 9) if mx is None else mx
    return dict(name=name, start=start, length=length, signed=signed, factor=factor,
                offset=offset, min=mn, max=mx, unit=unit, comment=comment)


def M(frame_id, name, dlc, sender, cycle_ms, signals, comment="", receivers=("MCB",)):
    return dict(id=frame_id, name=name, dlc=dlc, sender=sender, cycle=cycle_ms,
                signals=signals, comment=comment, receivers=list(receivers))


# --------------------------------------------------------------------------- CAN1
CAN1_NODES = ["MCB", "WN_FL", "WN_FR", "WN_RL", "WN_RR", "DASH", "GCU", "ETC", "CCU"]

WHEEL_STATUS_BITS = ("bit0 speed timeout (no Hall edge for >0.5 s), bit1 damper ADC out of range, "
                     "bit2 Grid-EYE not responding, bit3 brake IR sensor not responding, "
                     "bit4 brake IR is MLX90614 (else TMP007), bit5 last reset was not a power-on reset, "
                     "bit6 tyre pixel at/above the Grid-EYE limit (AMG8834: 100 C)")

CAN1 = []
CAN1.append(M(0x0A0, "GEAR_REQ", 4, "DASH", 20, [
    S("GearRequest", 0, 4, mn=0, mx=3, comment="Paddle request. Event-driven plus 50 Hz repeat while held."),
    S("LaunchArm", 4, 1, comment="Launch-control arm switch on the steering wheel (reserved)."),
    S("ClutchPaddle", 8, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Hand-clutch paddle position."),
    S("Counter", 16, 8, comment="Rolling counter, increments every frame."),
], "Steering-wheel paddle and clutch request to the gear control unit. The paddles are wired directly to the GCU; "
   "the dash sends GEAR_REQ at 50 Hz in MONITOR mode (GearRequest = 0, LaunchArm and ClutchPaddle valid). In OWNER "
   "mode (dash config) GearRequest is 1/2/3 for 100 ms per push; the GCU de-duplicates against its hard-wired inputs. "
   "The clutch control unit (CCU, 2026) uses ClutchPaddle as the back-up to its hard-wired paddle input and LaunchArm "
   "to arm the launch sequence.",
   ("GCU", "MCB", "CCU")))

CAN1.append(M(0x0A1, "GEAR_STATUS", 8, "GCU", 50, [
    S("Gear", 0, 4, mn=0, mx=15, comment="0 = neutral, 1..6 = gear, 15 = unknown."),
    S("ShiftState", 4, 4, mn=0, mx=4),
    S("ClutchPosition", 8, 8, factor=0.5, mn=0, mx=100, unit="%",
      comment="Clutch solenoid PWM duty command (0 when the clutch solenoid is not fitted)."),
    S("SolenoidCurrent", 16, 8, factor=0.1, unit="A"),
    S("SupplyVoltage", 24, 8, factor=0.25, unit="V", comment="48 V solenoid rail (12->48 V boost)."),
    S("FaultFlags", 32, 8, comment="bit0 shift timeout, bit1 solenoid open circuit, bit2 over-current, bit3 gear sensor invalid, "
      "bit4 coil thermal/duty limit, bit5 engine-speed data stale, bit6 coil current with driver off (stuck-on/FET short), "
      "bit7 48 V supply outside 36-56 V."),
    S("Counter", 40, 8),
    S("IgnitionCutRequest", 48, 1, comment="Mirrors the GCU hard-wired ignition-cut opto (J4 -> Haltech DPI). Informational; "
      "the torque request to the ETC is GEAR_TORQUE_REQ."),
], "Gear control unit (electromagnetic shift and clutch solenoids) status.", ("MCB", "DASH", "CCU")))

CAN1.append(M(0x0A2, "GEAR_TORQUE_REQ", 4, "GCU", 10, [
    S("Request", 0, 2, mn=0, mx=2, comment="0 none, 1 cut (upshift: close the throttle), 2 blip (downshift: open to BlipTarget)."),
    S("IgnCutHw", 2, 1, comment="The hard-wired ignition cut to the Haltech is active."),
    S("ShiftId", 4, 4, comment="Rolling id of the shift, increments per accepted shift."),
    S("BlipTarget", 8, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Capped by the GCU below the BSPD throttle threshold."),
    S("BlipDuration", 16, 8, factor=2, unit="ms", comment="Remaining blip budget; the ETC ends the blip after this even if no further frame arrives."),
    S("Counter", 24, 8),
], "Torque intervention for clutch-less shifts. 100 Hz during a shift, 10 Hz idle. The ETC drops any intervention "
   "if no frame arrives for 30 ms; plausibility checks stay active during a blip.", ("ETC", "MCB")))

CAN1.append(M(0x0A3, "GCU_DIAG", 8, "GCU", 100, [
    S("CoilCurrentUp", 0, 8, factor=0.1, unit="A"),
    S("CoilCurrentDn", 8, 8, factor=0.1, unit="A"),
    S("CoilTempUp", 16, 8, offset=-40, unit="degC", comment="Thermal-model estimate."),
    S("CoilTempDn", 24, 8, offset=-40, unit="degC", comment="Thermal-model estimate."),
    S("SupplyVoltage48", 32, 8, factor=0.25, unit="V"),
    S("LastShiftTime", 40, 8, factor=2, unit="ms", comment="Request to end of cut/blip of the last shift."),
    S("LastReject", 48, 4, mn=0, mx=11),
    S("CoilsDisabled", 52, 4, comment="Bit per coil: 0 up, 1 down, 2 clutch, 3 aux."),
    S("Counter", 56, 8),
], "Gear control unit diagnostics (logged, 10 Hz).", ("MCB",)))

CAN1.append(M(0x0A4, "ENGINE_FAST", 4, "MCB", 10, [
    S("EngineSpeed", 0, 16, unit="rpm"),
    S("ThrottlePosition", 16, 8, factor=0.5, mn=0, mx=100, unit="%"),
    S("Counter", 24, 8),
], "Fast copy of Haltech 0x360 for the shift logic, forwarded by the MCB as each CAN0 frame arrives. "
   "The GCU falls back to DASH_DISPLAY.EngineSpeed when it is absent.", ("GCU", "DASH", "CCU")))

# Clutch-by-wire (2026 addition, not in the 2018 car): clutch control unit (CCU) driving a DC motor + ball-screw
# actuator on the MT-07 clutch release lever. See firmware/clutch-controller and hardware/clutch-control-unit.
CAN1.append(M(0x0A5, "CLUTCH_REQ", 4, "GCU", 10, [
    S("Request", 0, 2, mn=0, mx=2, comment="0 none, 1 disengage (full), 2 hold at the bite point."),
    S("RequestId", 4, 4, comment="Rolling id, increments per new request."),
    S("HoldTime", 8, 8, factor=2, unit="ms", comment="Remaining budget; the CCU ends the request after this even if no further frame arrives."),
    S("Counter", 24, 8),
], "Clutch request from the gear control unit (neutral seek from 1st, downshift assist). 100 Hz while a request is "
   "active, 10 Hz idle. The CCU applies max(driver paddle, request) and drops the request if no frame arrives for "
   "30 ms or HoldTime runs out.", ("CCU", "MCB")))

CAN1.append(M(0x0A6, "CCU_STATUS", 8, "CCU", 20, [
    S("ClutchPosition", 0, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Measured, 0 = fully engaged (lever released), 100 = fully disengaged."),
    S("ClutchTarget", 8, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Position set-point after arbitration and rate limits."),
    S("State", 16, 4, mn=0, mx=8),
    S("Source", 20, 4, mn=0, mx=6, comment="Input that sets ClutchTarget now."),
    S("MotorCurrent", 24, 8, True, 0.2, unit="A", comment="Motor current (in-line Hall sensor), positive = disengaging."),
    S("FaultFlags", 32, 16, comment="bit0 position sensor out of range, bit1 wired paddle out of range, bit2 wired and CAN "
      "paddle disagree >15 pp >200 ms, bit3 GEAR_REQ timeout (dash), bit4 over-current trip (latched), bit5 position "
      "tracking error >10 pp >300 ms, bit6 bridge supply (12 V, fuse F17) outside 9-16 V, bit7 logic supply <9 V, bit8 bridge over-temperature, "
      "bit9 no valid calibration, bit10 engine speed stale, bit11 CLUTCH_REQ timeout, bit12 watchdog reset, "
      "bit13 paddle supply (+5V_SENS) out of range."),
    S("Counter", 48, 8),
    S("BitePoint", 56, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Calibrated bite point in use."),
], "Clutch control unit status (50 Hz).", ("GCU", "DASH", "MCB")))

CAN1.append(M(0x0A7, "CCU_DIAG", 8, "CCU", 100, [
    S("PositionVoltage", 0, 12, factor=0.002, unit="V", comment="Actuator position sensor at the pin."),
    S("PaddleVoltage", 12, 12, factor=0.002, unit="V", comment="Hand-clutch paddle wiper at the pin."),
    S("SensorSupply", 24, 8, factor=0.025, unit="V", comment="+5V_SENS paddle supply (sourced by the CCU)."),
    S("BridgeSupply", 32, 8, factor=0.1, unit="V", comment="12 V bridge supply at J2 (fuse F17)."),
    S("MotorDuty", 40, 8, True, unit="%", comment="Positive disengages."),
    S("BridgeTemp", 48, 8, offset=-40, unit="degC"),
    S("Counter", 56, 8),
], "Clutch control unit diagnostics (logged, 10 Hz).", ("MCB",)))

CAN1.append(M(0x0A8, "CCU_CMD", 5, "DASH", 0, [
    S("CalCommand", 0, 4, mn=0, mx=7),
    S("LaunchMode", 4, 2, mn=0, mx=2, comment="0 keep, 1 launch control off, 2 launch control on."),
    S("BitePoint", 8, 8, factor=0.5, mn=0, mx=100, unit="%", comment="New bite point for CalCommand SetBite."),
    S("CalKey", 16, 16, comment="Must be 0xC1C7 (49607) for any CalCommand other than 0."),
    S("Counter", 32, 8),
], "Calibration and mode commands to the CCU (event; also from the MCB or a laptop). Calibration only with the "
   "engine stopped (EngineSpeed < 300 rpm or stale) and the paddle released.", ("CCU",)))

CAN1.append(M(0x0B0, "ETC_STATUS", 8, "ETC", 20, [
    S("TorqueIntervention", 0, 2, mn=0, mx=2, comment="Intervention applied now: 0 none, 1 cut, 2 blip."),
    S("BspdOk", 2, 1, comment="BSPD latch read-back, 1 = not tripped."),
    S("BrakeActive", 3, 1, comment="BSE above the brakes-engaged threshold."),
    S("MotorEnabled", 4, 1, comment="MCU enable to the H-bridge (also gated by the BSPD in hardware)."),
    S("SdcClosed", 5, 1, comment="ETC shutdown-circuit relay K2 energised."),
    S("ThrottleActual", 8, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Mean of TPS1/TPS2."),
    S("ThrottleTarget", 16, 8, factor=0.5, mn=0, mx=100, unit="%", comment="After map, blip and cut."),
    S("Counter", 24, 8),
    S("PedalPosition", 32, 8, factor=0.5, mn=0, mx=100, unit="%", comment="Lower of APPS1/APPS2."),
    S("State", 40, 4, mn=0, mx=5),
    S("Map", 44, 4, mn=0, mx=3),
    S("FaultFlags", 48, 16, comment="bit0 APPS1 range, bit1 APPS2 range, bit2 APPS disagree >10 pp >100 ms, bit3 TPS1 range, "
      "bit4 TPS2 range, bit5 TPS disagree >10 pp >100 ms, bit6 BSE range, bit7 brake + APPS >25 % (until APPS <5 %), "
      "bit8 throttle vs target >10 pp >500 ms (SDC opened), bit9 sensor supply A, bit10 sensor supply B, bit11 battery <9 V, "
      "bit12 motor over-current, bit13 BSPD tripped, bit14 no valid calibration, bit15 watchdog reset."),
], "Electronic throttle control status (50 Hz). Bytes 0-3 are the layout the GCU parses.", ("GCU", "MCB", "DASH")))

CAN1.append(M(0x0B1, "ETC_SENSORS", 8, "ETC", 20, [
    S("Apps1Voltage", 0, 12, factor=0.002, unit="V"),
    S("Apps2Voltage", 12, 12, factor=0.002, unit="V"),
    S("Tps1Voltage", 24, 12, factor=0.002, unit="V"),
    S("Tps2Voltage", 36, 12, factor=0.002, unit="V"),
    S("MotorDuty", 48, 8, True, unit="%", comment="Positive opens."),
    S("Counter", 56, 8),
], "ETC raw sensor voltages at the pins (logged, 50 Hz).", ("MCB",)))

CAN1.append(M(0x0B2, "ETC_DIAG", 8, "ETC", 100, [
    S("BseVoltage", 0, 12, factor=0.002, unit="V"),
    S("MotorCurrent", 12, 12, factor=0.01, unit="A", comment="BTS7960 IS, larger of the two halves."),
    S("SupplyA", 24, 8, factor=0.025, unit="V", comment="Sensor 5 V rail A."),
    S("SupplyB", 32, 8, factor=0.025, unit="V", comment="Sensor 5 V rail B."),
    S("BatteryVoltage", 40, 8, factor=0.1, unit="V"),
    S("CalStep", 48, 4),
    S("Counter", 56, 8),
], "ETC diagnostics (logged, 10 Hz).", ("MCB",)))

CAN1.append(M(0x0B8, "ETC_CMD", 4, "DASH", 0, [
    S("MapSelect", 0, 4, comment="0-3 map, 15 keep current. Applied only with the pedal released (<5 %)."),
    S("CalCommand", 4, 4),
    S("CalKey", 8, 16, comment="Must be 0xCA1B (51739) for any CalCommand other than 0."),
    S("Counter", 24, 8),
], "Map and calibration commands to the ETC (event; repeat at 10 Hz while a button is held). Also sent by the MCB "
   "or a laptop. Calibration only with the pedal released, never from the SDC-open or BSPD states, engine off.", ("ETC",)))

CAN1.append(M(0x100, "MCB_STATUS", 8, "MCB", 100, [
    S("Uptime", 0, 32, factor=0.001, unit="s"),
    S("LogState", 32, 2, comment="0 off, 1 logging, 2 SD error, 3 card full."),
    S("EkfStatus", 34, 2, comment="0 not initialised, 1 running, 2 degraded (no GPS > 2 s)."),
    S("TelemetryOn", 36, 1),
    S("GpsFixQuality", 40, 4, comment="NMEA GGA fix quality (0 invalid, 1 GPS, 2 DGPS, 4 RTK fixed, 5 RTK float)."),
    S("NodesAlive", 48, 8, comment="bit0 FL, bit1 FR, bit2 RL, bit3 RR, bit4 DASH, bit5 GCU, bit6 ETC, bit7 ECU (CAN0)."),
    S("Counter", 56, 8),
], "Main control board heartbeat.", ("DASH", "GCU", "ETC")))

CAN1.append(M(0x110, "IMU_ACCEL", 8, "MCB", 10, [
    S("AccelX", 0, 16, True, 0.01, unit="m/s^2", comment="Vehicle frame, x forward. Includes gravity."),
    S("AccelY", 16, 16, True, 0.01, unit="m/s^2", comment="y left."),
    S("AccelZ", 32, 16, True, 0.01, unit="m/s^2", comment="z up."),
    S("Counter", 48, 8),
    S("CalibStatus", 56, 8, comment="BNO055 CALIB_STAT register (sys|gyro|accel|mag, 2 bits each)."),
], "IMU acceleration (BNO055, 100 Hz)."))

CAN1.append(M(0x111, "IMU_GYRO", 8, "MCB", 10, [
    S("GyroX", 0, 16, True, 0.001, unit="rad/s"),
    S("GyroY", 16, 16, True, 0.001, unit="rad/s"),
    S("GyroZ", 32, 16, True, 0.001, unit="rad/s", comment="Yaw rate, positive counter-clockwise seen from above."),
    S("Counter", 48, 8),
], "IMU angular rate (BNO055, 100 Hz)."))

CAN1.append(M(0x112, "IMU_EULER", 6, "MCB", 20, [
    S("Heading", 0, 16, factor=0.01, mn=0, mx=360, unit="deg", comment="BNO055 fused heading, clockwise from magnetic north."),
    S("Roll", 16, 16, True, 0.01, unit="deg"),
    S("Pitch", 32, 16, True, 0.01, unit="deg"),
], "IMU orientation (BNO055 NDOF fusion, 50 Hz)."))

CAN1.append(M(0x120, "GPS_POS", 8, "MCB", 100, [
    S("Latitude", 0, 32, True, 1e-7, mn=-90, mx=90, unit="deg"),
    S("Longitude", 32, 32, True, 1e-7, mn=-180, mx=180, unit="deg"),
], "GPS position from NMEA GGA (10 Hz)."))

CAN1.append(M(0x121, "GPS_VEL", 8, "MCB", 100, [
    S("SpeedOverGround", 0, 16, factor=0.01, unit="m/s"),
    S("CourseOverGround", 16, 16, factor=0.01, mn=0, mx=360, unit="deg", comment="Clockwise from true north."),
    S("FixQuality", 32, 8, mn=0, mx=8),
    S("NumSatellites", 40, 8, mn=0, mx=64),
    S("Hdop", 48, 8, factor=0.1),
    S("Counter", 56, 8),
], "GPS velocity and fix quality from NMEA RMC/GGA (10 Hz)."))

CAN1.append(M(0x122, "GPS_TIME", 8, "MCB", 1000, [
    S("UtcTimeOfDay", 0, 32, factor=0.001, mn=0, mx=86400, unit="s"),
    S("DaysSince2000", 32, 16, unit="day"),
    S("AltitudeMsl", 48, 16, True, 0.1, unit="m"),
], "GPS UTC time (1 Hz). Lets the logger align the SD log with wall-clock time and video."))

CAN1.append(M(0x130, "STATE_POS", 8, "MCB", 20, [
    S("PosX", 0, 32, True, 0.001, unit="m", comment="EKF east position in the local tangent plane."),
    S("PosY", 32, 32, True, 0.001, unit="m", comment="EKF north position."),
], "EKF position (50 Hz). Origin = first valid GPS fix after power-up (see GPS origin in protocol.md)."))

CAN1.append(M(0x131, "STATE_VEL", 8, "MCB", 20, [
    S("Speed", 0, 16, True, 0.01, unit="m/s"),
    S("Yaw", 16, 16, True, 0.0001, mn=-3.1416, mx=3.1416, unit="rad", comment="Counter-clockwise from east."),
    S("YawRate", 32, 16, True, 0.001, unit="rad/s", comment="Gyro z minus estimated bias."),
    S("AccelLong", 48, 16, True, 0.01, unit="m/s^2", comment="IMU x minus estimated bias."),
], "EKF velocity and heading (50 Hz)."))

CAN1.append(M(0x132, "STATE_QUAL", 8, "MCB", 100, [
    S("PosStd", 0, 16, factor=0.001, unit="m", comment="sqrt(max eigenvalue) of the position covariance, approximated by sqrt(max(Pxx, Pyy))."),
    S("YawStd", 16, 16, factor=0.0001, unit="rad"),
    S("GyroBias", 32, 16, True, 0.0001, unit="rad/s"),
    S("AccelBias", 48, 8, True, 0.01, unit="m/s^2"),
    S("EkfStatus", 56, 4),
    S("RejectCount", 60, 4, comment="Measurements rejected by the innovation gate in the last 100 ms (saturates at 15)."),
], "EKF quality (10 Hz)."))

for c, corner in enumerate(CORNERS):
    sender = f"WN_{corner}"
    CAN1.append(M(0x200 + c, f"WHEEL_FAST_{corner}", 8, sender, 10, [
        S("WheelSpeed", 0, 16, factor=0.01, unit="rad/s", comment="From Hall-edge period, averaged over the last 10 ms."),
        S("DamperPos", 16, 16, factor=0.01, unit="mm", comment="Damper position from the linear pot, low-pass filtered. 0 = full droop."),
        S("DamperVel", 32, 16, True, 0.1, unit="mm/s", comment="Derivative of the filtered position (positive = bump)."),
        S("Status", 48, 8, comment=WHEEL_STATUS_BITS),
        S("Counter", 56, 8),
    ], f"{corner} wheel node fast channels (100 Hz)."))
for c, corner in enumerate(CORNERS):
    sender = f"WN_{corner}"
    CAN1.append(M(0x210 + c, f"WHEEL_TYRE_{corner}", 8, sender, 100, [
        S("TyreInner", 0, 16, True, 0.1, unit="degC", comment="Mean of the inboard tread band of the Grid-EYE 8x8 grid."),
        S("TyreMiddle", 16, 16, True, 0.1, unit="degC"),
        S("TyreOuter", 32, 16, True, 0.1, unit="degC"),
        S("TyreMax", 48, 16, True, 0.1, unit="degC", comment="Hottest pixel in the tread rows."),
    ], f"{corner} tyre surface temperature bands (Grid-EYE AMG8834, 10 Hz)."))
for c, corner in enumerate(CORNERS):
    sender = f"WN_{corner}"
    CAN1.append(M(0x220 + c, f"WHEEL_BRAKE_{corner}", 8, sender, 100, [
        S("BrakeDiscTemp", 0, 16, True, 0.1, unit="degC", comment="IR object temperature (TMP007 or MLX90614)."),
        S("BrakeSensorTemp", 16, 16, True, 0.1, unit="degC", comment="IR sensor die/ambient temperature."),
        S("TyreSensorTemp", 32, 16, True, 0.1, unit="degC", comment="Grid-EYE thermistor."),
        S("Status", 48, 8, comment=WHEEL_STATUS_BITS),
        S("Counter", 56, 8),
    ], f"{corner} brake disc temperature and board health (10 Hz)."))

CAN1.append(M(0x300, "POWER_STATUS", 8, "MCB", 50, [
    S("BatteryVoltage", 0, 16, factor=0.001, unit="V"),
    S("AlternatorCurrent", 16, 16, True, 0.01, unit="A", comment="ACS713-30A on the alternator feed."),
    S("TotalCurrent", 32, 16, True, 0.01, unit="A", comment="ACS713-30A on the total circuit feed."),
    S("PowerMode", 48, 4, comment="0 normal, 1 alternator load shed (ALT_CUT high), 2 low battery."),
    S("Counter", 56, 8),
], "Power management (measured on the main board through the power board harness, 20 Hz).", ("DASH",)))

CAN1.append(M(0x400, "DASH_DISPLAY", 8, "MCB", 50, [
    S("EngineSpeed", 0, 16, unit="rpm"),
    S("Gear", 16, 4, mn=0, mx=15, comment="Copy of GEAR_STATUS.Gear."),
    S("ShiftLights", 20, 4, mn=0, mx=15, comment="Number of shift LEDs to light (0..8), 15 = flash all (limiter)."),
    S("CoolantTemp", 24, 8, offset=-40, unit="degC"),
    S("OilPressure", 32, 8, factor=0.05, unit="bar"),
    S("BatteryVoltage", 40, 8, factor=0.1, unit="V"),
    S("WarningFlags", 48, 8, comment="bit0 coolant hot, bit1 oil pressure low, bit2 battery low, bit3 logging off, bit4 wheel node missing, bit5 no GPS fix, bit6 ECU silent, bit7 gear fault."),
    S("Counter", 56, 8),
], "Main board to dashboard: primary driver display (20 Hz).", ("DASH",)))

CAN1.append(M(0x401, "DASH_DISPLAY2", 8, "MCB", 100, [
    S("VehicleSpeed", 0, 16, factor=0.1, unit="km/h", comment="EKF speed."),
    S("Lambda", 16, 8, factor=0.01, unit="lambda"),
    S("ThrottlePosition", 24, 8, factor=0.5, mn=0, mx=100, unit="%"),
    S("AirTemp", 32, 8, offset=-40, unit="degC"),
    S("OilTemp", 40, 8, offset=-40, unit="degC"),
    S("TyreTempMax", 48, 8, offset=-40, unit="degC", comment="Hottest of the four TyreMax values."),
    S("Counter", 56, 8),
], "Main board to dashboard: secondary pages (10 Hz).", ("DASH",)))

CAN1.append(M(0x410, "DASH_INPUTS", 4, "DASH", 50, [
    S("Buttons", 0, 8, comment="1 = pressed/closed, debounced. bit0 wheel button L, bit1 wheel button R, bit2 panel push 1 "
      "(page back), bit3 panel push 2 (page forward), bit4 panel push 3 (acknowledge; hold = brightness), bit5 green "
      "button (launch arm), bit6 wet-map switch, bit7 shutdown circuit closed (dash SDC sense)."),
    S("RotarySwitch", 8, 4, comment="Map index as ETC_STATUS.Map (the 2018 dash has a two-position switch: 0 or 3)."),
    S("DisplayPage", 12, 4),
    S("LogMarkerRequest", 16, 1, comment="Driver 'mark' button: the MCB writes a LOG_MARKER record."),
    S("Counter", 24, 8),
], "Dashboard inputs (20 Hz). Long press of wheel button L sets LogMarkerRequest for one frame."))

CAN1.append(M(0x411, "DASH_STATUS", 4, "DASH", 500, [
    S("ShownWarning", 0, 4, mn=0, mx=10),
    S("BrightnessMode", 4, 2, mn=0, mx=2),
    S("Brightness", 8, 8),
    S("DashSupply", 16, 8, factor=0.1, unit="V"),
    S("Counter", 24, 8),
], "Dashboard heartbeat (2 Hz)."))

CAN1.append(M(0x7F0, "LOG_MARKER", 4, "MCB", 0, [
    S("MarkerCount", 0, 16),
    S("Source", 16, 8, comment="0 driver button, 1 ground station, 2 power-up, 3 GPS time sync."),
], "Event marker. Written to the SD log on pseudo-bus 2 and sent once on CAN1 when created.", ("DASH",)))

CAN1_VALUES = {
    ("GEAR_REQ", "GearRequest"): {0: "None", 1: "Up", 2: "Down", 3: "Neutral"},
    ("GEAR_STATUS", "ShiftState"): {0: "Idle", 1: "Upshift", 2: "Downshift", 3: "NeutralSeek", 4: "Fault"},
    ("CLUTCH_REQ", "Request"): {0: "None", 1: "Disengage", 2: "Bite"},
    ("CCU_STATUS", "State"): {0: "Init", 1: "Ready", 2: "LaunchArmed", 3: "Launch", 4: "Assist", 5: "AntiStall",
                              6: "Calibration", 7: "Degraded", 8: "Disabled"},
    ("CCU_STATUS", "Source"): {0: "None", 1: "Paddle", 2: "PaddleCan", 3: "Gcu", 4: "Launch", 5: "AntiStall",
                               6: "Calibration"},
    ("CCU_CMD", "CalCommand"): {0: "None", 1: "Enter", 2: "StoreEngaged", 3: "StoreDisengaged", 4: "SetBite", 5: "Save",
                                6: "Exit", 7: "Abort"},
    ("CCU_CMD", "LaunchMode"): {0: "Keep", 1: "Off", 2: "On"},
    ("MCB_STATUS", "LogState"): {0: "Off", 1: "Logging", 2: "SdError", 3: "CardFull"},
    ("MCB_STATUS", "EkfStatus"): {0: "NotInit", 1: "Running", 2: "Degraded"},
    ("STATE_QUAL", "EkfStatus"): {0: "NotInit", 1: "Running", 2: "Degraded"},
    ("POWER_STATUS", "PowerMode"): {0: "Normal", 1: "AltLoadShed", 2: "LowBattery"},
    ("LOG_MARKER", "Source"): {0: "Driver", 1: "GroundStation", 2: "PowerUp", 3: "GpsTimeSync"},
    ("GEAR_TORQUE_REQ", "Request"): {0: "None", 1: "Cut", 2: "Blip"},
    ("ETC_STATUS", "TorqueIntervention"): {0: "None", 1: "Cut", 2: "Blip"},
    ("GCU_DIAG", "LastReject"): {0: "None", 1: "Busy", 2: "TopGear", 3: "BottomGear", 4: "OverRev", 5: "RpmStale",
                                 6: "GearUnknown", 7: "Thermal", 8: "Supply", 9: "CoilFault", 10: "AlreadyNeutral",
                                 11: "NotAllowed"},
    ("ETC_STATUS", "State"): {0: "Init", 1: "Run", 2: "MotorOff", 3: "SdcOpen", 4: "Calibration", 5: "BspdTripped"},
    ("ETC_STATUS", "Map"): {0: "Linear", 1: "Progressive", 2: "Aggressive", 3: "Wet"},
    ("ETC_CMD", "MapSelect"): {0: "Linear", 1: "Progressive", 2: "Aggressive", 3: "Wet", 15: "Keep"},
    ("ETC_CMD", "CalCommand"): {0: "None", 1: "Enter", 2: "StoreReleased", 3: "StoreFull", 4: "Sweep", 5: "Save",
                                6: "Exit", 7: "Abort"},
    ("ETC_DIAG", "CalStep"): {0: "Idle", 1: "ReleasedStored", 2: "FullStored", 3: "SweepRest", 4: "SweepClose",
                              5: "SweepOpen", 6: "SpringReturn", 7: "SweepOk", 8: "Saved", 15: "Error"},
    ("DASH_INPUTS", "DisplayPage"): {0: "Race", 1: "Temps", 2: "Electrical", 3: "Inputs", 4: "Diag"},
    ("DASH_STATUS", "ShownWarning"): {0: "None", 1: "Oil", 2: "Coolant", 3: "EtcBspd", 4: "EcuLost", 5: "Gear",
                                      6: "Battery", 7: "SdcOpen", 8: "NotLogging", 9: "WheelNode", 10: "Gps"},
    ("DASH_STATUS", "BrightnessMode"): {0: "Auto", 1: "Day", 2: "Night"},
}

# --------------------------------------------------------------------------- CAN0
# Subset of the public Haltech CAN Broadcast Protocol (Elite/Nexus series).
# Verified in 2026 against "Haltech CAN Broadcast Protocol (V2.35.0)", the
# Haltech document as mirrored by a Haltech dealer:
#   https://www.ptmotorsport.com.au/wp-content/uploads/2022/09/Haltech-CAN-Broadcast-Protocol-V2.35.0-1.pdf
# (Haltech's own copy is the attachment of
#   https://support.haltech.com/portal/en/kb/articles/haltech-can-ecu-broadcast-protocol ,
# which states Elite firmware 3.10+ for full support.) The document gives
# 1 Mbit/s, 11-bit IDs, big-endian (Motorola) data, byte ranges inclusive.
# Every ID, byte range, sign, conversion, unit and rate below matches that
# document; temperatures are converted from its 0.1 K to degC here.
# Cross-checked against two independent open-source implementations that agree:
# rusEFI firmware/controllers/can/can_dash_haltech.cpp (transmitter) and the
# ColoradoStateFSAE/haltech-can DBC + transcribed table (receiver).
# Not stated by the document: the DLC (assumed 8) and the exact transmit period
# (the "Rate (Hz)" column is used as the nominal cycle time).
CAN0_NODES = ["ECU", "MCB"]


def BE(name, byte, length=16, signed=False, factor=1, offset=0, unit="", comment="", mn=None, mx=None):
    start = byte * 8 + 7  # MSB of the first byte in DBC sawtooth numbering
    return S(name, start, length, signed, factor, offset, mn, mx, unit, comment)


CAN0 = [
    M(0x360, "HT_RPM_MAP_TPS", 8, "ECU", 20, [
        BE("EngineSpeed", 0, unit="rpm"),
        BE("ManifoldPressure", 2, factor=0.1, unit="kPa", comment="Absolute."),
        BE("ThrottlePosition", 4, factor=0.1, unit="%", comment="Unsigned per V2.35.0."),
        BE("CoolantPressure", 6, factor=0.1, offset=-101.3, unit="kPa", comment="Gauge (raw is 0.1 kPa abs - 101.3)."),
    ], "Haltech 0x360 (50 Hz)."),
    M(0x361, "HT_PRESSURES", 8, "ECU", 20, [
        BE("FuelPressure", 0, factor=0.1, offset=-101.3, unit="kPa"),
        BE("OilPressure", 2, factor=0.1, offset=-101.3, unit="kPa"),
        BE("EngineDemand", 4, factor=0.1, unit="%"),
        BE("WastegatePressure", 6, factor=0.1, offset=-101.3, unit="kPa"),
    ], "Haltech 0x361 (50 Hz)."),
    M(0x362, "HT_INJ_IGN", 8, "ECU", 20, [
        BE("InjDutyStage1", 0, factor=0.1, unit="%"),
        BE("InjDutyStage2", 2, factor=0.1, unit="%"),
        BE("IgnAngleLeading", 4, signed=True, factor=0.1, unit="deg"),
        # Bytes 6-7 are not defined in V2.35.0 (an older Sport-series table had a
        # trailing ignition angle there); the signal was dropped.
    ], "Haltech 0x362 (50 Hz). Bytes 6-7 undefined in protocol V2.35.0."),
    M(0x368, "HT_WIDEBAND", 8, "ECU", 50, [
        BE("Wideband1", 0, factor=0.001, unit="lambda"),
        BE("Wideband2", 2, factor=0.001, unit="lambda"),
        BE("Wideband3", 4, factor=0.001, unit="lambda"),
        BE("Wideband4", 6, factor=0.001, unit="lambda"),
    ], "Haltech 0x368 (20 Hz)."),
    M(0x370, "HT_SPEED_CAM", 8, "ECU", 50, [
        BE("VehicleSpeed", 0, factor=0.1, unit="km/h"),  # bytes 2-3 undefined
        BE("IntakeCamAngle1", 4, signed=True, factor=0.1, unit="deg"),
        BE("IntakeCamAngle2", 6, signed=True, factor=0.1, unit="deg"),
    ], "Haltech 0x370 (20 Hz)."),
    M(0x372, "HT_BATTERY_BARO", 8, "ECU", 100, [
        BE("BatteryVoltage", 0, factor=0.1, unit="V"),  # bytes 2-3 undefined
        BE("TargetBoost", 4, factor=0.1, unit="kPa"),
        BE("BarometricPressure", 6, factor=0.1, unit="kPa", comment="Absolute."),
    ], "Haltech 0x372 (10 Hz)."),
    M(0x3E0, "HT_TEMPS", 8, "ECU", 200, [
        BE("CoolantTemp", 0, factor=0.1, offset=-273.15, unit="degC", comment="Sent in 0.1 K."),
        BE("AirTemp", 2, factor=0.1, offset=-273.15, unit="degC"),
        BE("FuelTemp", 4, factor=0.1, offset=-273.15, unit="degC"),
        BE("OilTemp", 6, factor=0.1, offset=-273.15, unit="degC"),
    ], "Haltech 0x3E0 (5 Hz)."),
]
for m in CAN0:
    for s in m["signals"]:
        s["byte_order"] = 0  # Motorola


def _num(x):
    if isinstance(x, float):
        r = repr(x)
        if "e" in r:
            r = f"{x:.10f}".rstrip("0").rstrip(".")
        return r
    return str(x)


def render(messages, nodes, values, bus_comment, baudrate):
    out = []
    w = out.append
    w('VERSION "DI-MORA P2 DAQ 2026 reconstruction"')
    w("")
    w("NS_ :")
    for ns in ["CM_", "BA_DEF_", "BA_", "VAL_", "BA_DEF_DEF_"]:
        w(f"\t{ns}")
    w("")
    w("BS_:")
    w("")
    w("BU_: " + " ".join(nodes))
    w("")
    for m in messages:
        w(f"BO_ {m['id']} {m['name']}: {m['dlc']} {m['sender']}")
        for s in m["signals"]:
            bo = s.get("byte_order", 1)
            sign = "-" if s["signed"] else "+"
            rx = ",".join(r for r in m["receivers"] if r != m["sender"]) or "Vector__XXX"
            w(f" SG_ {s['name']} : {s['start']}|{s['length']}@{bo}{sign} "
              f"({_num(s['factor'])},{_num(s['offset'])}) [{_num(s['min'])}|{_num(s['max'])}] "
              f"\"{s['unit']}\" {rx}")
        w("")
    w(f'CM_ "{bus_comment}";')
    for m in messages:
        if m["comment"]:
            w(f'CM_ BO_ {m["id"]} "{m["comment"]}";')
        for s in m["signals"]:
            if s["comment"]:
                w(f'CM_ SG_ {m["id"]} {s["name"]} "{s["comment"]}";')
    w('BA_DEF_ BO_ "GenMsgCycleTime" INT 0 10000;')
    w('BA_DEF_  "BusType" STRING ;')
    w('BA_DEF_  "Baudrate" INT 0 1000000;')
    w('BA_DEF_DEF_ "GenMsgCycleTime" 0;')
    w('BA_DEF_DEF_ "BusType" "CAN";')
    w('BA_DEF_DEF_ "Baudrate" 500000;')
    w('BA_ "BusType" "CAN";')
    w(f'BA_ "Baudrate" {baudrate};')
    for m in messages:
        if m["cycle"]:
            w(f'BA_ "GenMsgCycleTime" BO_ {m["id"]} {m["cycle"]};')
    by_name = {m["name"]: m for m in messages}
    for (mname, sname), table in values.items():
        vals = " ".join(f'{k} "{v}"' for k, v in sorted(table.items(), reverse=True))
        w(f"VAL_ {by_name[mname]['id']} {sname} {vals} ;")
    w("")
    return "\n".join(out)


def build():
    can1 = render(CAN1, CAN1_NODES, CAN1_VALUES,
                  "DI-MORA P2 CAN1 auxiliary/DAQ bus, 500 kbit/s, 11-bit IDs, Intel byte order. "
                  "2026 reconstruction of the 2018 design; generated by gen_dbc.py, do not edit by hand.",
                  500000)
    can0 = render(CAN0, CAN0_NODES, {},
                  "DI-MORA P2 CAN0 ECU bus, 1 Mbit/s. Subset of the public Haltech CAN Broadcast "
                  "Protocol, verified against document V2.35.0 (see gen_dbc.py for sources). "
                  "Generated by gen_dbc.py, do not edit by hand.",
                  1000000)
    return {"di_mora_p2_can1.dbc": can1, "di_mora_p2_can0_haltech.dbc": can0}


def main(argv):
    check = "--check" in argv
    stale = []
    for name, text in build().items():
        p = HERE / name
        if check:
            if not p.exists() or p.read_text() != text:
                stale.append(name)
        else:
            p.write_text(text)
            print(f"wrote {p}")
    if stale:
        print("stale DBC files: " + ", ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
