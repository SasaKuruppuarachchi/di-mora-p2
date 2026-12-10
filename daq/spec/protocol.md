# DI-MORA P2 DAQ protocol (2026 reconstruction)

> **This is a reconstruction.** The 2018 CAN message set, radio framing and log format were lost with the
> original code. What survives from 2018 is the architecture: two CAN buses, the node list, the sensors and the
> 900 MHz XTend link (see [`../README.md`](../README.md#provenance)). Every ID, rate, scaling and byte layout in
> this document was defined in 2026 to fit that architecture.

Machine-readable sources of truth:

| What | File |
|---|---|
| CAN1 (DAQ / auxiliary bus) messages | [`can_dbc/di_mora_p2_can1.dbc`](can_dbc/di_mora_p2_can1.dbc) |
| CAN0 (ECU bus) subset that the main board decodes | [`can_dbc/di_mora_p2_can0_haltech.dbc`](can_dbc/di_mora_p2_can0_haltech.dbc) |
| Generator for both DBCs (edit here) | [`can_dbc/gen_dbc.py`](can_dbc/gen_dbc.py) |
| Pins, bit rates, connector pinout (owned by the hardware design) | [`pinmap.yaml`](pinmap.yaml) |
| Telemetry framing, log format, telemetry schedule (C++) | [`../firmware/lib/dimora_core/src/dimora_proto.h`](../firmware/lib/dimora_core/src/dimora_proto.h) |
| The same, Python | [`../software/src/dimora_daq/protocol.py`](../software/src/dimora_daq/protocol.py) |

Workflow after changing a message: `python3 daq/spec/can_dbc/gen_dbc.py`, then `python -m dimora_daq codegen`
(regenerates `firmware/lib/dimora_can/src/*.c,h` with cantools), then rebuild the firmware. CI fails if either
generated output is stale.

## 1. Buses

| Bus | Bit rate | Nodes | Byte order of our frames | Notes |
|---|---|---|---|---|
| CAN0 | 1 Mbit/s | Haltech Elite 1500 ECU, main control board | Motorola (Haltech) | Critical bus. The main board only listens and ACKs; it never transmits here, so a DAQ fault cannot load the ECU bus. |
| CAN1 | 500 kbit/s | main control board, dashboard, gear control unit, ETC, wheel nodes FL/FR/RL/RR, clutch control unit (CCU, 2026 addition) | Intel (little-endian) | All DAQ traffic. 120 R termination at the main board and the far-end node. |

All identifiers are 11-bit standard IDs. Lower ID = higher arbitration priority, so driver commands (gear) sit
lowest, then the main board's state, then the wheel nodes, power, dash, and diagnostics.

| Range (CAN1) | Use |
|---|---|
| 0x0A0-0x0AF | Gear and clutch control (paddle request, GCU status, torque request, GCU diagnostics, fast engine speed; clutch request, CCU status, diagnostics and commands) |
| 0x0B0-0x0BF | ETC controller (status, sensors, diagnostics, commands) |
| 0x100-0x13F | Main board: heartbeat, IMU, GPS, EKF state |
| 0x200-0x22F | Wheel nodes, base + corner (0 FL, 1 FR, 2 RL, 3 RR) |
| 0x300-0x30F | Power management |
| 0x400-0x41F | Dashboard (main board -> dash, dash inputs, dash heartbeat) |
| 0x7F0-0x7FF | Diagnostics / log markers |

**Estimated bus load** (from the DBC cycle times, 8-byte worst-case bit stuffing): CAN1 about 1490 frames/s,
186 kbit/s = **37 %** of 500 kbit/s (GEAR_TORQUE_REQ and CLUTCH_REQ counted at their 100 Hz active rates; both drop
to 10 Hz when idle). The clutch control unit adds about 160 frames/s and 18 kbit/s of that. CAN0 (the Haltech subset below) about 205 frames/s, 2.8 % of 1 Mbit/s; the
real ECU stream will be larger if more Haltech frames are enabled.

## 2. CAN1 messages

Signals are little-endian; "s" after the length means signed. Physical = raw x factor + offset. Every wheel-node
message has the same layout for all four corners (the firmware uses the FL pack/unpack functions and adds the
corner to the ID). Unless a signal says otherwise, `Counter` is a rolling 8-bit counter, incremented once per
frame, so receivers can detect drops.

| ID | Message | Sender | Rate | DLC | Signals: name [start bit\|length, factor, offset, unit] |
|---|---|---|---|---|---|
| 0x0A0 | GEAR_REQ | DASH | 50 Hz | 4 | GearRequest [0\|4, 1, 0]<br>LaunchArm [4\|1, 1, 0]<br>ClutchPaddle [8\|8, 0.5, 0, %]<br>Counter [16\|8, 1, 0] |
| 0x0A1 | GEAR_STATUS | GCU | 20 Hz | 8 | Gear [0\|4, 1, 0]<br>ShiftState [4\|4, 1, 0]<br>ClutchPosition [8\|8, 0.5, 0, %]<br>SolenoidCurrent [16\|8, 0.1, 0, A]<br>SupplyVoltage [24\|8, 0.25, 0, V]<br>FaultFlags [32\|8, 1, 0]<br>Counter [40\|8, 1, 0]<br>IgnitionCutRequest [48\|1, 1, 0] |
| 0x0A2 | GEAR_TORQUE_REQ | GCU | 100 Hz | 4 | Request [0\|2, 1, 0]<br>IgnCutHw [2\|1, 1, 0]<br>ShiftId [4\|4, 1, 0]<br>BlipTarget [8\|8, 0.5, 0, %]<br>BlipDuration [16\|8, 2, 0, ms]<br>Counter [24\|8, 1, 0] |
| 0x0A3 | GCU_DIAG | GCU | 10 Hz | 8 | CoilCurrentUp [0\|8, 0.1, 0, A]<br>CoilCurrentDn [8\|8, 0.1, 0, A]<br>CoilTempUp [16\|8, 1, -40, degC]<br>CoilTempDn [24\|8, 1, -40, degC]<br>SupplyVoltage48 [32\|8, 0.25, 0, V]<br>LastShiftTime [40\|8, 2, 0, ms]<br>LastReject [48\|4, 1, 0]<br>CoilsDisabled [52\|4, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x0A4 | ENGINE_FAST | MCB | 100 Hz | 4 | EngineSpeed [0\|16, 1, 0, rpm]<br>ThrottlePosition [16\|8, 0.5, 0, %]<br>Counter [24\|8, 1, 0] |
| 0x0A5 | CLUTCH_REQ | GCU | 100 Hz | 4 | Request [0\|2, 1, 0]<br>RequestId [4\|4, 1, 0]<br>HoldTime [8\|8, 2, 0, ms]<br>Counter [24\|8, 1, 0] |
| 0x0A6 | CCU_STATUS | CCU | 50 Hz | 8 | ClutchPosition [0\|8, 0.5, 0, %]<br>ClutchTarget [8\|8, 0.5, 0, %]<br>State [16\|4, 1, 0]<br>Source [20\|4, 1, 0]<br>MotorCurrent [24\|8s, 0.2, 0, A]<br>FaultFlags [32\|16, 1, 0]<br>Counter [48\|8, 1, 0]<br>BitePoint [56\|8, 0.5, 0, %] |
| 0x0A7 | CCU_DIAG | CCU | 10 Hz | 8 | PositionVoltage [0\|12, 0.002, 0, V]<br>PaddleVoltage [12\|12, 0.002, 0, V]<br>SensorSupply [24\|8, 0.025, 0, V]<br>BridgeSupply [32\|8, 0.1, 0, V]<br>MotorDuty [40\|8s, 1, 0, %]<br>BridgeTemp [48\|8, 1, -40, degC]<br>Counter [56\|8, 1, 0] |
| 0x0A8 | CCU_CMD | DASH | event | 5 | CalCommand [0\|4, 1, 0]<br>LaunchMode [4\|2, 1, 0]<br>BitePoint [8\|8, 0.5, 0, %]<br>CalKey [16\|16, 1, 0]<br>Counter [32\|8, 1, 0] |
| 0x0B0 | ETC_STATUS | ETC | 50 Hz | 8 | TorqueIntervention [0\|2, 1, 0]<br>BspdOk [2\|1, 1, 0]<br>BrakeActive [3\|1, 1, 0]<br>MotorEnabled [4\|1, 1, 0]<br>SdcClosed [5\|1, 1, 0]<br>ThrottleActual [8\|8, 0.5, 0, %]<br>ThrottleTarget [16\|8, 0.5, 0, %]<br>Counter [24\|8, 1, 0]<br>PedalPosition [32\|8, 0.5, 0, %]<br>State [40\|4, 1, 0]<br>Map [44\|4, 1, 0]<br>FaultFlags [48\|16, 1, 0] |
| 0x0B1 | ETC_SENSORS | ETC | 50 Hz | 8 | Apps1Voltage [0\|12, 0.002, 0, V]<br>Apps2Voltage [12\|12, 0.002, 0, V]<br>Tps1Voltage [24\|12, 0.002, 0, V]<br>Tps2Voltage [36\|12, 0.002, 0, V]<br>MotorDuty [48\|8s, 1, 0, %]<br>Counter [56\|8, 1, 0] |
| 0x0B2 | ETC_DIAG | ETC | 10 Hz | 8 | BseVoltage [0\|12, 0.002, 0, V]<br>MotorCurrent [12\|12, 0.01, 0, A]<br>SupplyA [24\|8, 0.025, 0, V]<br>SupplyB [32\|8, 0.025, 0, V]<br>BatteryVoltage [40\|8, 0.1, 0, V]<br>CalStep [48\|4, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x0B8 | ETC_CMD | DASH | event | 4 | MapSelect [0\|4, 1, 0]<br>CalCommand [4\|4, 1, 0]<br>CalKey [8\|16, 1, 0]<br>Counter [24\|8, 1, 0] |
| 0x100 | MCB_STATUS | MCB | 10 Hz | 8 | Uptime [0\|32, 0.001, 0, s]<br>LogState [32\|2, 1, 0]<br>EkfStatus [34\|2, 1, 0]<br>TelemetryOn [36\|1, 1, 0]<br>GpsFixQuality [40\|4, 1, 0]<br>NodesAlive [48\|8, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x110 | IMU_ACCEL | MCB | 100 Hz | 8 | AccelX [0\|16s, 0.01, 0, m/s^2]<br>AccelY [16\|16s, 0.01, 0, m/s^2]<br>AccelZ [32\|16s, 0.01, 0, m/s^2]<br>Counter [48\|8, 1, 0]<br>CalibStatus [56\|8, 1, 0] |
| 0x111 | IMU_GYRO | MCB | 100 Hz | 8 | GyroX [0\|16s, 0.001, 0, rad/s]<br>GyroY [16\|16s, 0.001, 0, rad/s]<br>GyroZ [32\|16s, 0.001, 0, rad/s]<br>Counter [48\|8, 1, 0] |
| 0x112 | IMU_EULER | MCB | 50 Hz | 6 | Heading [0\|16, 0.01, 0, deg]<br>Roll [16\|16s, 0.01, 0, deg]<br>Pitch [32\|16s, 0.01, 0, deg] |
| 0x120 | GPS_POS | MCB | 10 Hz | 8 | Latitude [0\|32s, 1e-07, 0, deg]<br>Longitude [32\|32s, 1e-07, 0, deg] |
| 0x121 | GPS_VEL | MCB | 10 Hz | 8 | SpeedOverGround [0\|16, 0.01, 0, m/s]<br>CourseOverGround [16\|16, 0.01, 0, deg]<br>FixQuality [32\|8, 1, 0]<br>NumSatellites [40\|8, 1, 0]<br>Hdop [48\|8, 0.1, 0]<br>Counter [56\|8, 1, 0] |
| 0x122 | GPS_TIME | MCB | 1 Hz | 8 | UtcTimeOfDay [0\|32, 0.001, 0, s]<br>DaysSince2000 [32\|16, 1, 0, day]<br>AltitudeMsl [48\|16s, 0.1, 0, m] |
| 0x130 | STATE_POS | MCB | 50 Hz | 8 | PosX [0\|32s, 0.001, 0, m]<br>PosY [32\|32s, 0.001, 0, m] |
| 0x131 | STATE_VEL | MCB | 50 Hz | 8 | Speed [0\|16s, 0.01, 0, m/s]<br>Yaw [16\|16s, 0.0001, 0, rad]<br>YawRate [32\|16s, 0.001, 0, rad/s]<br>AccelLong [48\|16s, 0.01, 0, m/s^2] |
| 0x132 | STATE_QUAL | MCB | 10 Hz | 8 | PosStd [0\|16, 0.001, 0, m]<br>YawStd [16\|16, 0.0001, 0, rad]<br>GyroBias [32\|16s, 0.0001, 0, rad/s]<br>AccelBias [48\|8s, 0.01, 0, m/s^2]<br>EkfStatus [56\|4, 1, 0]<br>RejectCount [60\|4, 1, 0] |
| 0x200-0x203 | WHEEL_FAST_{FL,FR,RL,RR} | WN_xx | 100 Hz | 8 | WheelSpeed [0\|16, 0.01, 0, rad/s]<br>DamperPos [16\|16, 0.01, 0, mm]<br>DamperVel [32\|16s, 0.1, 0, mm/s]<br>Status [48\|8, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x210-0x213 | WHEEL_TYRE_{FL,FR,RL,RR} | WN_xx | 10 Hz | 8 | TyreInner [0\|16s, 0.1, 0, degC]<br>TyreMiddle [16\|16s, 0.1, 0, degC]<br>TyreOuter [32\|16s, 0.1, 0, degC]<br>TyreMax [48\|16s, 0.1, 0, degC] |
| 0x220-0x223 | WHEEL_BRAKE_{FL,FR,RL,RR} | WN_xx | 10 Hz | 8 | BrakeDiscTemp [0\|16s, 0.1, 0, degC]<br>BrakeSensorTemp [16\|16s, 0.1, 0, degC]<br>TyreSensorTemp [32\|16s, 0.1, 0, degC]<br>Status [48\|8, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x300 | POWER_STATUS | MCB | 20 Hz | 8 | BatteryVoltage [0\|16, 0.001, 0, V]<br>AlternatorCurrent [16\|16s, 0.01, 0, A]<br>TotalCurrent [32\|16s, 0.01, 0, A]<br>PowerMode [48\|4, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x400 | DASH_DISPLAY | MCB | 20 Hz | 8 | EngineSpeed [0\|16, 1, 0, rpm]<br>Gear [16\|4, 1, 0]<br>ShiftLights [20\|4, 1, 0]<br>CoolantTemp [24\|8, 1, -40, degC]<br>OilPressure [32\|8, 0.05, 0, bar]<br>BatteryVoltage [40\|8, 0.1, 0, V]<br>WarningFlags [48\|8, 1, 0]<br>Counter [56\|8, 1, 0] |
| 0x401 | DASH_DISPLAY2 | MCB | 10 Hz | 8 | VehicleSpeed [0\|16, 0.1, 0, km/h]<br>Lambda [16\|8, 0.01, 0, lambda]<br>ThrottlePosition [24\|8, 0.5, 0, %]<br>AirTemp [32\|8, 1, -40, degC]<br>OilTemp [40\|8, 1, -40, degC]<br>TyreTempMax [48\|8, 1, -40, degC]<br>Counter [56\|8, 1, 0] |
| 0x410 | DASH_INPUTS | DASH | 20 Hz | 4 | Buttons [0\|8, 1, 0]<br>RotarySwitch [8\|4, 1, 0]<br>DisplayPage [12\|4, 1, 0]<br>LogMarkerRequest [16\|1, 1, 0]<br>Counter [24\|8, 1, 0] |
| 0x411 | DASH_STATUS | DASH | 2 Hz | 4 | ShownWarning [0\|4, 1, 0]<br>BrightnessMode [4\|2, 1, 0]<br>Brightness [8\|8, 1, 0]<br>DashSupply [16\|8, 0.1, 0, V]<br>Counter [24\|8, 1, 0] |
| 0x7F0 | LOG_MARKER | MCB | event | 4 | MarkerCount [0\|16, 1, 0]<br>Source [16\|8, 1, 0] |

Bitfields and enumerations (also in the DBC as `VAL_` tables and comments):

* `GEAR_REQ.GearRequest`: 0 none, 1 up, 2 down, 3 neutral. `GEAR_STATUS.Gear`: 0 neutral, 1-6, 15 unknown.
  `ShiftState`: 0 idle, 1 upshift, 2 downshift, 3 neutral seek, 4 fault.
* `MCB_STATUS.LogState`: 0 off, 1 logging, 2 SD error, 3 card full. `EkfStatus`: 0 not initialised, 1 running,
  2 degraded (no GPS for > 2 s). `NodesAlive`: bit0 FL, bit1 FR, bit2 RL, bit3 RR, bit4 dash, bit5 GCU,
  bit6 ETC, bit7 ECU (seen on CAN0), each meaning "a frame within the last 500 ms".
* Wheel `Status`: bit0 no Hall edge for > 0.5 s, bit1 damper ADC out of range (open/short pot), bit2 Grid-EYE not
  responding, bit3 brake IR sensor not responding, bit4 brake IR is an MLX90614 (else TMP007), bit5 last reset was
  not a power-on reset, bit6 a tyre pixel is at or above the Grid-EYE limit (AMG8834: 100 C; 2018 AMG8833: 80 C).
* `POWER_STATUS.PowerMode`: 0 normal, 1 alternator load shed (`ALT_CUT` high), 2 low battery.
* `DASH_DISPLAY.ShiftLights`: number of LEDs to light (0-8), 15 = flash all (limiter).
  `WarningFlags`: bit0 coolant hot, bit1 oil pressure low, bit2 battery low, bit3 not logging, bit4 a wheel node is
  missing, bit5 no GPS fix, bit6 ECU silent, bit7 gear fault.
* `LOG_MARKER.Source`: 0 driver button, 1 ground station, 2 power-up, 3 GPS time sync (reserved).
* `GEAR_STATUS.FaultFlags` bits 4-7: coil thermal/duty limit, engine-speed data stale, coil current with the
  driver off, 48 V supply outside 36-56 V. `GEAR_TORQUE_REQ.Request` and `ETC_STATUS.TorqueIntervention`: 0 none,
  1 cut, 2 blip. `GCU_DIAG.LastReject`: see the DBC value table.
* `ETC_STATUS.State`: 0 init, 1 run, 2 motor off, 3 SDC open (latched), 4 calibration, 5 BSPD tripped. `Map`: 0 linear,
  1 progressive, 2 aggressive, 3 wet. `FaultFlags` (16 bits): see the DBC comment.
* `DASH_INPUTS.Buttons`: bit0 wheel L, bit1 wheel R, bit2-4 panel pushes 1-3, bit5 green button, bit6 wet-map
  switch, bit7 shutdown circuit closed.
* Clutch control unit (2026 addition, clutch-by-wire; `firmware/clutch-controller`): clutch position is 0 % fully
  engaged, 100 % fully disengaged. `CLUTCH_REQ.Request`: 0 none, 1 disengage, 2 hold at the bite point; the CCU
  applies max(driver paddle, request) and drops a request after 30 ms without a frame or when `HoldTime` runs out
  (the GCU firmware does not send it yet). `CCU_STATUS.State`: 0 init, 1 ready, 2 launch armed, 3 launch, 4 GCU
  assist, 5 anti-stall, 6 calibration, 7 degraded (no valid paddle: engaging at a limited rate), 8 disabled (bridge
  off). `Source`: 0 none, 1 wired paddle, 2 CAN paddle (GEAR_REQ.ClutchPaddle), 3 GCU, 4 launch, 5 anti-stall,
  6 calibration. `MotorCurrent` positive = disengaging; `CCU_DIAG.BridgeSupply` is the CCU's own 12 V bridge supply
  (fuse F17; the 48 V boost feeds only the GCU), `FaultFlags` bit6 = bridge supply outside 9-16 V. `FaultFlags`
  (16 bits) and the `CCU_CMD.CalCommand` / `LaunchMode` values: see the DBC.
  `CCU_CMD.CalKey` must be 0xC1C7 for any calibration command. `MCB_STATUS.NodesAlive` has no bit for the CCU
  (all 8 bits are used); the main board logs its frames like any other.
* The ETC, GCU and dashboard messages (0x0A2-0x0A4, 0x0B0-0x0B8, 0x411) came from the change requests in
  `dbc_change_requests/`, merged on 2026-12-05; the clutch control unit's (0x0A5-0x0A8) from `clutch.md`, merged on
  2026-12-09. `firmware/can_conformance` checks the firmware's hand-written codecs
  for them against the code generated from the DBC.

### Coordinate frames

* **Vehicle frame** (IMU signals): x forward, y left, z up. Yaw rate is positive counter-clockwise seen from above.
* **Local frame** (`STATE_POS`, EKF): x east, y north in metres, an equirectangular projection about the
  **first valid GPS fix after power-up**. Yaw is counter-clockwise from east, wrapped to (-pi, pi].
  GPS course and BNO055 heading are clockwise from north; yaw = pi/2 - course.
* Wheel speed is the wheel's angular speed. Ground speed = WheelSpeed x rolling radius (0.2286 m assumed).

## 3. CAN0: Haltech broadcast subset

The ECU is a Haltech Elite 1500 (2018 fact). Haltech publishes a "CAN Broadcast Protocol" for the Elite series.
The frames below were first written from memory in 2026 and then **checked against "Haltech CAN Broadcast
Protocol (V2.35.0)"** (Haltech's document, public copy at
<https://www.ptmotorsport.com.au/wp-content/uploads/2022/09/Haltech-CAN-Broadcast-Protocol-V2.35.0-1.pdf>;
Haltech's own copy is attached to <https://support.haltech.com/portal/en/kb/articles/haltech-can-ecu-broadcast-protocol>,
which asks for Elite firmware 3.10 or later for full support). IDs, byte ranges, signedness, conversions, units
and rates all match that document. Two independent open-source implementations agree with it as well:
rusEFI's Haltech dash emulation (`firmware/controllers/can/can_dash_haltech.cpp`) and the ColoradoStateFSAE
`haltech-can` DBC. The check changed two things: `ThrottlePosition` is **unsigned** (it had been entered as
signed), and `IgnAngleTrailing` (0x362 bytes 6-7) was **removed** because V2.35.0 does not define those bytes.
The document gives neither the DLC (8 assumed) nor exact transmit periods (its Hz column is used). Haltech's
"Haltech CAN Protocol Specification" knowledge-base article (https://support.haltech.com/portal/en/kb/articles/haltech-can-protocol-specification,
checked Dec 2026) confirms 1 Mbit/s, 11-bit IDs, big-endian data and inclusive byte ranges, but also gives no DLC.
The data is big-endian (Motorola), so the DBC start bit is the MSB in sawtooth numbering. Pressures with offset
-101.3 are gauge; `ManifoldPressure` and `BarometricPressure` are absolute; temperatures are sent in 0.1 K. The main board uses only `EngineSpeed`, `ThrottlePosition`,
`OilPressure`, `Wideband1`, `BatteryVoltage` and the temperatures; everything on CAN0 is logged raw regardless,
so a corrected DBC can be applied to old logs afterwards.

| ID | Message | Sender | Rate | DLC | Signals: name [start bit\|length, factor, offset, unit] |
|---|---|---|---|---|---|
| 0x360 | HT_RPM_MAP_TPS | ECU | 50 Hz | 8 | EngineSpeed [7\|16, 1, 0, rpm]<br>ManifoldPressure [23\|16, 0.1, 0, kPa]<br>ThrottlePosition [39\|16, 0.1, 0, %]<br>CoolantPressure [55\|16, 0.1, -101.3, kPa] |
| 0x361 | HT_PRESSURES | ECU | 50 Hz | 8 | FuelPressure [7\|16, 0.1, -101.3, kPa]<br>OilPressure [23\|16, 0.1, -101.3, kPa]<br>EngineDemand [39\|16, 0.1, 0, %]<br>WastegatePressure [55\|16, 0.1, -101.3, kPa] |
| 0x362 | HT_INJ_IGN | ECU | 50 Hz | 8 | InjDutyStage1 [7\|16, 0.1, 0, %]<br>InjDutyStage2 [23\|16, 0.1, 0, %]<br>IgnAngleLeading [39\|16s, 0.1, 0, deg] |
| 0x368 | HT_WIDEBAND | ECU | 20 Hz | 8 | Wideband1 [7\|16, 0.001, 0, lambda]<br>Wideband2 [23\|16, 0.001, 0, lambda]<br>Wideband3 [39\|16, 0.001, 0, lambda]<br>Wideband4 [55\|16, 0.001, 0, lambda] |
| 0x370 | HT_SPEED_CAM | ECU | 20 Hz | 8 | VehicleSpeed [7\|16, 0.1, 0, km/h]<br>IntakeCamAngle1 [39\|16s, 0.1, 0, deg]<br>IntakeCamAngle2 [55\|16s, 0.1, 0, deg] |
| 0x372 | HT_BATTERY_BARO | ECU | 10 Hz | 8 | BatteryVoltage [7\|16, 0.1, 0, V]<br>TargetBoost [39\|16, 0.1, 0, kPa]<br>BarometricPressure [55\|16, 0.1, 0, kPa] |
| 0x3E0 | HT_TEMPS | ECU | 5 Hz | 8 | CoolantTemp [7\|16, 0.1, -273.15, degC]<br>AirTemp [23\|16, 0.1, -273.15, degC]<br>FuelTemp [39\|16, 0.1, -273.15, degC]<br>OilTemp [55\|16, 0.1, -273.15, degC] |

## 4. Telemetry radio (Digi XTend 900 MHz)

The main board forwards a decimated subset of the CAN traffic to the pits over the XTend on `Serial1`. The link is
one-way (car -> pits). The XTend's factory interface rate is 9600 baud (8N1, 960 bytes/s), so the schedule below
was sized for about **740 bytes/s** including framing, roughly 77 % of the link. If the radios are reconfigured
(`ATBD`/`ATBR`) the schedule can be made denser.

### Frame

```
+------+------+------+-----+-----+-----------------+---------+
| 0xA5 | 0x5A | type | seq | len | payload[len]    | crc16   |
+------+------+------+-----+-----+-----------------+---------+
   sync (2)     1      1     1     0..240 bytes      2 (LE)
```

* `type`: 0x01 = CAN batch, 0x02 = UTF-8 text (boot banner, diagnostics).
* `seq`: increments by 1 per frame (mod 256); the receiver counts gaps as lost frames.
* `crc16`: **CRC-16/CCITT-FALSE** (poly 0x1021, init 0xFFFF, no reflection, no final XOR) over
  `type, seq, len, payload`, sent little-endian. Check value: `CRC("123456789") = 0x29B1`.
* Maximum frame size: 247 bytes. Receivers resynchronise by scanning for `A5 5A` and validating the CRC; on a CRC
  failure they drop one byte and scan again.

### CAN batch payload (type 0x01)

```
u32 t_ms                       main-board millis() when the batch was built (LE)
repeat:
  u16 id_bus                   bits 0-10 CAN ID, bits 11-12 bus (0 CAN0, 1 CAN1, 2 internal), bits 13-15 zero
  u8  dlc                      0..8
  u8  data[dlc]
```

A batch is built every 100 ms from the latest copy of each scheduled frame that has been refreshed since it was
last sent and whose period has elapsed. If the UART transmit buffer cannot take a whole frame the batch is
dropped rather than blocking the loop.

### Schedule

| Period | Frames |
|---|---|
| 200 ms (5 Hz) | STATE_POS 0x130, STATE_VEL 0x131, WHEEL_FAST 0x200-0x203, Haltech 0x360 |
| 500 ms (2 Hz) | IMU_EULER 0x112, GPS_VEL 0x121, POWER_STATUS 0x300, GEAR_STATUS 0x0A1, Haltech 0x368 |
| 1000 ms (1 Hz) | STATE_QUAL 0x132, WHEEL_TYRE 0x210-0x213, WHEEL_BRAKE 0x220-0x223, GPS_POS 0x120, MCB_STATUS 0x100, Haltech 0x3E0 |

That is 57 records/s; each record is 11 bytes for an 8-byte frame. The schedule is defined once in C++
(`TELEMETRY_SCHEDULE` in `dimora_proto.h`) and mirrored in Python (`protocol.TELEMETRY_SCHEDULE`).

## 5. SD log format (`LOGnnnnn.DPL`)

The main board logs **every frame seen on CAN0 and CAN1, plus every frame it transmits itself**, to the
Teensy 3.6's built-in microSD card (SDIO). A new file `LOG00001.DPL`, `LOG00002.DPL`, ... is opened at each
power-up. All fields are little-endian.

Header, 64 bytes:

| Offset | Type | Field |
|---|---|---|
| 0 | char[8] | magic `"DMP2LOG\0"` |
| 8 | u16 | format version (1) |
| 10 | u16 | header size (64) |
| 12 | u16 | record size (16) |
| 14 | u16 | file index (the `nnnnn` in the name) |
| 16 | u32 | `millis()` when the file was opened |
| 20 | char[16] | firmware version, NUL-padded |
| 36 | u8[28] | reserved, zero |

Records, 16 bytes each (32 per 512-byte SD sector):

| Offset | Type | Field |
|---|---|---|
| 0 | u32 | timestamp, microseconds since boot, bits 0-31 |
| 4 | u8 | timestamp bits 32-39 (40-bit total: wraps after 12.7 days) |
| 5 | u8 | `bus << 4 \| dlc`. Bus 0 = CAN0, 1 = CAN1, 2 = main-board internal pseudo-bus (log markers). Readers skip bus > 2 or dlc > 8. |
| 6 | u16 | 11-bit CAN ID (bits 11-15 zero) |
| 8 | u8[8] | data, zero-padded |

Write strategy: frames are queued in a 4096-record (64 KiB) RAM ring and written in whole 512-byte sectors, so an
SD-card stall of up to about 4 s at 1 kHz frame rate loses nothing. The file is flushed once a second; a power cut
loses at most about 1 s plus one partial sector, and a truncated final record is ignored by the reader.

Timestamps are taken when the main loop dispatches the frame (FlexCAN_T4 `events()`), not at the CAN controller,
so they carry the loop's latency (typically well under 1 ms, longer during an SD write). Frames are stored in
dispatch order.

Convert with `dimora-daq log2csv LOG00001.DPL out/` (one CSV per message) or
`--layout long --format parquet` (one table of `t, bus, message, signal, value`).

## 6. Rates and timing on the nodes

| Node | Task | Rate |
|---|---|---|
| Wheel node | damper ADC sample + 25 Hz Butterworth low-pass + 15 Hz velocity filter | 1 kHz (IntervalTimer) |
| Wheel node | Hall edges time-stamped in an interrupt; speed = (2 pi / 12 teeth) x edges / time over the last 20 ms, capped at "one tooth since the last edge" while slowing, 0 after 0.5 s without an edge | per edge, reported at 100 Hz |
| Wheel node | Grid-EYE (AMG8834) frame -> inner/middle/outer bands; brake IR read | 10 Hz |
| Main board | IMU read, EKF predict, front-wheel-speed update | 100 Hz |
| Main board | GPS (MTK3339 switched to 115200 baud, 10 Hz, GGA+RMC); EKF GPS update once GGA and RMC of the same epoch arrive | 10 Hz |
| Main board | state 50 Hz, quality 10 Hz, status 10 Hz, power 20 Hz, dash 20/10 Hz, GPS time 1 Hz | |
