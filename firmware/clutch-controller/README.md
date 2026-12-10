# Clutch control unit firmware (CCU), 2026 addition

> **2026 addition, not built into a car and not tested on hardware.** The 2018 DI-MORA P2 had no clutch-by-wire:
> the driver worked the clutch by hand. The 2018 design did include a solenoid clutch actuator, driven from the gear
> control unit's clutch channel (TSR p.42, GCU J7, not fitted); whether it ever ran on the car is not recorded. The
> 2026 reconstruction replaces that idea with a 12 V DC-motor + ball-screw clutch actuator and this unit
> ([`hardware/clutch-control-unit/`](../../hardware/clutch-control-unit/), interface only, no PCB yet). GCU J7 stays
> not fitted. All numbers below are 2026 design values or estimates, checked only against the plant model in the
> host tests.

Teensy 3.2, PlatformIO. The driver's hand-clutch paddle sets the clutch position through a closed position loop;
on top of that come a launch sequence, anti-stall, a CAN request path for the gear control unit, and fail-safes that
always end in the same place: motor unpowered, clutch engaged by its spring.

**Why a Teensy 3.2:** the same MCU as the GCU, the ETC and the four wheel nodes. One toolchain and PlatformIO
platform, the same FlexCAN driver and watchdog code, the shared generated CAN1 codec (`dimora_can`), and a spare
Teensy fits any of those boards. The MK20's FTM0 gives the 20 kHz bridge PWM and its 12-bit ADC is enough for a
0.1 % position resolution.

## Build and test

```
cd firmware/clutch-controller
pio run                      # Teensy 3.2 image (.pio/build/teensy32/firmware.hex)
make -C test                 # host unit tests: g++ -Wall -Wextra -Werror, ASan/UBSan
```

The shared CAN code comes from `daq/firmware/lib/dimora_can` (cantools output of `daq/spec/can_dbc`) through
`lib_extra_dirs`. CI: [`.github/workflows/clutch-firmware.yml`](../../.github/workflows/clutch-firmware.yml);
[`firmware/can_conformance`](../can_conformance/) round-trips the CCU frames against the generated code.

| Path | What |
|---|---|
| `lib/clutch_core/` | Arduino-free logic: `clutch_supervisor` (states, arbitration, launch, anti-stall, calibration, fail-safes), `position_controller` (position loop, current limiter, rate limiter), `clutch_inputs` (paddle and position-sensor conditioning, paddle map), `clutch_config` (all parameters, calibration record, spring feed-forward), `ccu_can.h` (CAN1 frame mapping) |
| `src/main.cpp` | Teensy glue: 1 kHz tick, ADC scaling, FlexCAN, 20 kHz sign-magnitude PWM, gate-driver enable/fault, EEPROM calibration, watchdog |
| `include/pins.h` | Pin map, as in the hardware README |
| `test/` | Host tests with a simulated 12 V motor (R, L, kt), 1.5:1 gear, 6 mm ball screw (losses as a friction band), cable slack and clutch spring |

## Control

```
paddle pot ──ratio to +5V_SENS──> paddle % ──map──┐
GEAR_REQ.ClutchPaddle (dash) ── back-up ──────────┤
CLUTCH_REQ (GCU) ─────────────────────────────────┼─ max ─> rate limit ─> PID + spring feed-forward ─> current cap ─> H-bridge
launch profile / anti-stall ──────────────────────┘           (4000 %/s up,          (1 kHz)           (20 A)
                                                                600 %/s down)
```

* **Paddle map:** the calibrated paddle travel (3 % deadband at both ends) maps onto the clutch in three straight
  pieces. Paddle 20-80 % covers only the friction zone (bite point +- 10 %), so the driver has three times the
  resolution where the clutch transmits torque.
* **Actuator (2026 design values):** 42 mm brushed DC motor, 12 V class (kt 0.025 N m/A, 0.25 Ohm), 1.5:1 spur
  stage, 6 mm-lead ball screw, 18 mm release-lever stroke, release force assumed 200 N rising to 300 N (the design
  cable force). Bridge supply 12 V from fuse F17 (not the 48 V boost, which stays with the gear solenoids).
* **Position loop:** P 0.10/%, I 3/(% s) only within 4 % of the target (integral separation, no wind-up on long
  moves), D 0.0002/(%/s) on the measured velocity, plus the duty that holds the clutch spring at the present
  position (from the motor and spring model, middle of the friction band between holding and pulling).
* **Plant-model results** (test `disengage_time`, `position_step_response`):

  | Move | Result |
  |---|---|
  | 0 -> 100 % at 13 V (engine running) | 90 % in 73 ms, 95 % in 76 ms; mean 10.2 A, peak 17.9 A, overshoot 1.4 % |
  | 0 -> 100 % at 12 V (battery only) | 90 % in 77 ms, 95 % in 81 ms |
  | holding fully disengaged | 6.3 A |
  | 0 -> 35 % (bite) | within 2 % after 36 ms, overshoot 1.8 % |
  | clutch 40 % stiffer than the model | still held within 0.6 % |

  The motor runs at full duty for most of the stroke, so this is close to the motor's limit: the < 80 ms target
  holds with the engine running, with no margin on a 12 V battery alone.
* **Park:** a target at the engaged end (< 1 %) with the actuator within 3 % gives zero duty and the gate driver
  disabled. The motor never pushes the lever into its stop, so there is no residual pull on the clutch (no slip).
* **Current** (ACS724 Hall sensor in series with the motor, zero measured at power-up with the bridge off): the
  duty is kept inside the window (kt w +- 20 A x R) / V from the measured speed, so a start from standstill draws
  about 18 A instead of the 50 A stall current; an adaptive cap (2 %/ms per ampere above 20 A) covers model errors.
  The board cuts each PWM cycle at 30 A in hardware. A seized actuator is held at 20.0 A.

## States

`CCU_STATUS.State` / `Source` use these values (DBC value tables).

| State | Entered when | Clutch target |
|---|---|---|
| 0 Init | power-up, 50 ms | motor off |
| 1 Ready | normal | driver paddle (wired, else CAN copy) |
| 2 LaunchArmed | launch on, `GEAR_REQ.LaunchArm`, 1st gear, < 2 km/h, fresh engine speed and gear, valid calibration, paddle >= 90 % | paddle (fully free) |
| 3 Launch | armed and the paddle drops below 50 % | bite + 5 % for 60 ms, then a ramp to engaged over 400 ms; the ramp slows linearly below 5000 rpm and stops at 3500 rpm (bog); after 1.5 s the nominal ramp is forced. Pulling the paddle past 60 % aborts |
| 4 Assist | fresh `CLUTCH_REQ` (GCU) asks for more than the paddle | 100 % (disengage) or the bite point |
| 5 AntiStall | in gear, engine running, < 1700 rpm, or < 2000 rpm and falling | 100 %; released after 200 ms above 3000 rpm (or neutral), then engaging at 100 %/s |
| 6 Calibration | `CCU_CMD` Enter with key 0xC1C7, engine stopped, paddle released | open loop: duty = paddle x 35 % |
| 7 Degraded | no usable paddle (wired faulty and CAN copy missing) | ramps to engaged at 25 %/s (4 s from free) |
| 8 Disabled | a hard fault (below) | motor off: the spring engages the clutch |

Launch and anti-stall run only with fresh CAN data (engine speed <= 100 ms, gear <= 200 ms, vehicle speed <= 300 ms
for the launch) and a real calibration from EEPROM. Arbitration is always max(paddle, request, launch, anti-stall):
an automatic function can add clutch, never take it away from the driver.

## Fail-safes

| Fault (`FaultFlags` bit) | Detection | Action |
|---|---|---|
| Position sensor (0) | outside 0.25-4.75 V for 10 ms | Disabled; back to Ready when the reading returns |
| Wired paddle (1), paddle supply (13) | ratio outside 0.03-0.97 or +5V_SENS outside 4.5-5.5 V for 20 ms | CAN paddle (`GEAR_REQ.ClutchPaddle`); the last target is held during the 20 ms debounce |
| Wired / CAN paddle disagree (2) | > 15 pp for 200 ms | flag only (wired paddle stays in charge) |
| CAN loss (3, 10, 11) | GEAR_REQ > 200 ms, ENGINE_FAST > 100 ms, CLUTCH_REQ > 30 ms during a request | wired paddle keeps working; no CAN paddle, launch, anti-stall or GCU assist |
| Both paddles lost | wired fault and no fresh CAN copy | Degraded: engage at 25 %/s, never a step |
| Over-current (4) | > 25 A for 20 ms, I^2 filter (2 s) above 10 A rms (design 7 A rms), or the gate-driver fault line (30 A cycle-by-cycle latch, gate-supply UVLO) for 5 ms | latched, Disabled. Re-armed only with the paddle released, 500 ms after the trip and with the current gone; 3 re-arms per power cycle |
| Tracking (5) | target and position > 10 pp apart for 300 ms | flag; after 2 s latched like an over-current |
| Bridge supply (6) | 12 V bridge supply (J2.1, fuse F17) outside 9-16 V for 50 ms | Disabled until back inside 9.5-15.5 V |
| Logic supply (7) | 12 V < 9 V for 100 ms | flag only |
| Bridge temperature (8) | > 110 C (NTC open/short reads hot) | Disabled until < 90 C |
| No calibration (9) | no valid EEPROM record (nominal values in use) | no launch or anti-stall (paddle and GCU assist work) |
| Watchdog (12) | MK20 watchdog (100 ms) caused the last reset | flag only |

The bridge supply is taken before the shutdown circuit, so opening the shutdown circuit does not drop the clutch.
A cranking dip below 9 V for more than 50 ms does: start the engine in neutral.

Every hard fault ends with the bridge off. If the paddle was pulled at that moment, the clutch engages under its
spring at whatever speed the back-driven screw allows (as if a cable broke): the driver sees the fault on the dash
(`CCU_STATUS`) and drives on with a clutch that stays engaged; the GCU's clutch-less shifts still work.

## Calibration (engine stopped)

`CCU_CMD` from the dash or a laptop, key 0xC1C7 on every command: Enter (paddle released) -> StoreEngaged (motor
off, the spring has returned the actuator; also stores the paddle's released ratio) -> pull the paddle until the
clutch is just free -> StoreDisengaged (also the paddle's pulled ratio) -> SetBite (bite point in %, found by
creeping in 1st on a stand) -> Save (EEPROM, only if the sensor span is >= 1 V, the paddle span >= 0.3 of the supply
and the bite point 10-80 %) -> Exit. Starting the engine aborts calibration.

## CAN

* Rx: `GEAR_REQ` 0x0A0 (CAN paddle, launch arm), `GEAR_STATUS` 0x0A1 (gear), `ENGINE_FAST` 0x0A4 (engine speed;
  `DASH_DISPLAY` 0x400 as a 20 Hz fallback), `DASH_DISPLAY2` 0x401 (vehicle speed), `CLUTCH_REQ` 0x0A5,
  `CCU_CMD` 0x0A8.
* Tx: `CCU_STATUS` 0x0A6 (50 Hz), `CCU_DIAG` 0x0A7 (10 Hz).
* The GCU firmware does not send `CLUTCH_REQ` yet (see
  [`daq/spec/dbc_change_requests/clutch.md`](../../daq/spec/dbc_change_requests/clutch.md)).

## Configuration knobs

Everything is in `default_config()` (`lib/clutch_core/src/clutch_config.cpp`): the actuator model (motor R and kt,
gear ratio, screw lead, stroke, clutch release force at 0 and 100 % travel: **measure the MT-07 release force before
tuning**), supply windows, paddle thresholds and map, loop gains, current limit and trips, CAN timeouts, launch and
anti-stall thresholds. The car-specific calibration (sensor end points, paddle end points, bite point) is in EEPROM.

Code: MIT.
