# Electronic throttle control (ETC) firmware, 2026 reconstruction

> **Reconstruction, not the original.** The 2018 ETC firmware of DI-MORA P2 (Team SHARK Racing, FSUK 2018) is
> lost; only the design intent survives (FSUK 2018 ETC notice of intent, TSR report, progress slides). This
> firmware was written in 2026 for the revised board in
> [`hardware/etc-bspd/rev-2026/`](../../hardware/etc-bspd/rev-2026/). It has **not** run on the car. Gains, maps,
> thresholds and timings are starting values to be verified on the bench and against the rulebook in force.

Teensy 3.2, PlatformIO. Reads two pedal sensors (APPS) and the Bosch DV-E5's two throttle position sensors (TPS),
checks plausibility, positions the throttle plate with a PID loop driving an external IBT-2 (BTS7960) H-bridge,
applies gear-shift blips/cuts requested by the gear controller, and reports over CAN1.

## Build and test

```
cd firmware/etc
pio run                                              # Teensy 3.2 image: .pio/build/teensy32/firmware.hex
cmake -S host_test -B /tmp/etc-test && cmake --build /tmp/etc-test && ctest --test-dir /tmp/etc-test -V
```

The host tests compile `lib/etc_core` with the system g++ (`-Wall -Wextra -Werror`, ASan/UBSan) and run a
simulated pedal box and throttle body (motor + return spring). The shared DI-MORA P2 libraries come from
`daq/firmware/lib` through `lib_extra_dirs` (`dimora_core`: Butterworth filters; `dimora_can`: the generated
CAN1 codecs, used for GEAR_STATUS). CI: [`.github/workflows/etc-firmware.yml`](../../.github/workflows/etc-firmware.yml).

| Path | What |
|---|---|
| `lib/etc_core/src/etc_config.h` | every threshold, gain and timing, with the rule intent it implements |
| `lib/etc_core/src/etc_core.{h,cpp}` | Arduino-free logic: scaling, plausibility timers, maps, PID + spring feed-forward, shift interventions, state machine, calibration, EEPROM blob |
| `lib/etc_core/src/etc_can.{h,cpp}` | pack/unpack of the proposed ETC frames (pending the DBC change) |
| `src/main.cpp` | Teensy glue: 1 kHz IntervalTimer, ADC + filters, 20 kHz PWM, FlexCAN, EEPROM, watchdog |
| `include/pins.h` | pin map, matches the board schematic (section 3) |
| `host_test/` | unit tests (16 groups, ~540 checks) |

## Safety concept (rule intent, paraphrased)

The FS 2018 rules for a combustion car with ETC require, in short: two independent pedal sensors with a
plausibility check, two throttle-position sensors, detection of open/short sensor wires, an ETC that falls back to
idle when its power is cut, and a non-programmable BSPD that latches until power-cycled. The firmware's share:

| Check | Limit | Action |
|---|---|---|
| APPS1 vs APPS2 | > 10 pp for > 100 ms | motor off (H-bridge disabled; DV-E5 spring returns the plate) |
| any sensor outside 0.25-4.75 V (open/short; the board pulls open wires to a rail) | > 100 ms | motor off |
| TPS1 vs TPS2 | > 10 pp for > 100 ms | motor off |
| sensor supply A/B outside 4.5-5.5 V | > 100 ms | motor off |
| brake engaged and APPS > 25 % | immediate, until APPS < 5 % | motor off (EV-style check; `BRAKE_APPS_CHECK`) |
| actual throttle vs target | > 10 pp for > 500 ms | **shutdown circuit opened** (relay K2), latched until power cycle |
| BSPD latch read-back low | 20 ms | motor off, latched (the BSPD has already opened K1 and gated the bridge in hardware) |
| motor current | > 20 A | motor off, latched; > 7 A for 300 ms folds the duty limit back to 30 % |
| no valid calibration in EEPROM | | motor off until calibrated |

"Motor off" recovers to RUN only after the fault has cleared **and** the pedal has been released (< 5 %) for 1 s.
The hardware backs this up: a Teensy in reset leaves `MCU_EN` and the K2 relay low through pull-downs, the
BSPD gates the H-bridge enable with an AND gate, and a 50 ms watchdog resets a stuck loop.

States (`ETC_STATUS.State`): 0 init (200 ms, motor off, SDC open), 1 run, 2 motor off, 3 SDC open (latched),
4 calibration, 5 BSPD tripped (latched).

## Control

* **Pedal** = the lower of APPS1/APPS2 in percent (two-point calibration each; any slope).
* **Maps** (2018 goal: per driver and per weather): 0 linear, 1 progressive, 2 aggressive, 3 wet (capped at
  70 %). Selected with `ETC_CMD.MapSelect`; a change is applied only with the pedal released.
* **Position loop** at 1 kHz on the mean of TPS1/TPS2: PID (derivative on measurement, integral only within 5 % of
  the target, conditional anti-windup) plus a **return-spring feed-forward**
  `duty = preload * sign(target - limp) + gain * (target - limp)`. The DV-E5 spring pulls towards the limp-home
  position from both sides, so closing below it needs negative duty. PWM 20 kHz, `RPWM` opens, `LPWM` closes
  (`MOTOR_INVERT` in `main.cpp` if the harness is reversed).

## Gear-shift interventions (CAN1 0x0A2 GEAR_TORQUE_REQ from the GCU)

Frame layout and rules owned by the gear controller ([`daq/spec/dbc_change_requests/gear.md`](../../daq/spec/dbc_change_requests/gear.md)):
`Request` 1 = cut (upshift: target 0 %), 2 = blip (downshift: target = max(map, BlipTarget)). The ETC caps a blip
at 20 % and 150 ms from its start (well inside the BSPD's 0.3 s timer, because downshift blips happen under hard
braking), caps a cut at 150 ms, drops any intervention when frames stop for 30 ms, ignores repeated counters,
enforces 300 ms between blips (the BSPD timer capacitor discharges) and never applies an intervention outside
the RUN state. All plausibility checks stay active during an intervention.

## Calibration

Enter by holding the **CAL** button at power-up, or with `ETC_CMD` (`CalCommand` 1, `CalKey` 0xCA1B, pedal
released). Engine off, IBT-2 powered. Then press CAL (or send the command) for each step:

1. pedal released -> stores APPS1/APPS2 0 %
2. pedal fully pressed -> stores 100 % (spans checked)
3. automatic throttle sweep: motor off (spring rest = limp position), drive closed against the idle stop, drive
   open to the WOT stop, then motor off and **time the spring return**; > 500 ms fails the calibration
4. save (EEPROM, 48-byte blob with CRC-16) -> 5. exit

`ETC_DIAG.CalStep` reports progress (15 = error).

## CAN1

| ID | Frame | Dir | Rate |
|---|---|---|---|
| 0x0A2 | GEAR_TORQUE_REQ | GCU -> ETC | 100 Hz in a shift |
| 0x0A1 | GEAR_STATUS (existing DBC, via `dimora_can`) | GCU -> ETC | 20 Hz |
| 0x0B0 | ETC_STATUS (bytes 0-3 as `gear.md`, extended to 8) | ETC -> all | 50 Hz |
| 0x0B1 | ETC_SENSORS | ETC -> MCB | 50 Hz |
| 0x0B2 | ETC_DIAG | ETC -> MCB | 10 Hz |
| 0x0B8 | ETC_CMD | DASH/MCB -> ETC | event |

These frames are in the DBC (merged from
[`daq/spec/dbc_change_requests/etc.md`](../../daq/spec/dbc_change_requests/etc.md)). The firmware packs/unpacks
them with the generated `dimora_can` code (`daq/firmware/lib/dimora_can`, also linked by the host tests);
`etc_can.cpp` only maps its app structs to the raw signals (rounding and saturation), and
`firmware/can_conformance` round-trips that mapping in CI.

## Open points

* Tune PID/feed-forward gains, spring constants and the BSE "brakes engaged" voltage on the real DV-E5 and pedal box.
* Check the DV-E5 connector pinout and the APPS part number (0 280 120 407 vs 0 280 122 001 in the 2018 papers).
* Check the brake/APPS check and all thresholds against the rulebook of the event entered.
