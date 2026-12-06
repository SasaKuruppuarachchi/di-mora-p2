# Gear-shift controller firmware (GCU), 2026 reconstruction

> **Reconstruction, not the original.** The 2018 gear-control firmware is lost. This firmware was written in 2026
> for the reconstructed board in [`hardware/gear-shift-controller/`](../../hardware/gear-shift-controller/). It has
> not run on the car. All timing numbers come from the coil calculation and assumptions listed below.

Teensy 3.2, PlatformIO. Semi-automatic, clutch-less shifting of the Yamaha MT-07 sequential gearbox with the
custom double-acting solenoid: paddle request -> ignition/ETC cut or ETC blip -> 48 V solenoid pulse ->
restore.

## Build and test

```
cd firmware/gear-controller
pio run                      # Teensy 3.2 image (.pio/build/teensy32/firmware.hex)
make -C test                 # host unit tests: g++ -Wall -Wextra -Werror, ASan/UBSan
```

The shared CAN code comes from `daq/firmware/lib/dimora_can` (cantools output of `daq/spec/can_dbc`) through
`lib_extra_dirs`. CI: [`.github/workflows/gear-firmware.yml`](../../.github/workflows/gear-firmware.yml).

| Path | What |
|---|---|
| `lib/gear_core/` | Arduino-free logic: `shift_controller` (state machine), `coil_model.h` (thermal model, on-time budget), `gear_inputs` (gear decoder, debouncer, paddle/CAN arbiter), `gear_config` (all parameters), `can_proposed.h` (frames pending the DBC change) |
| `src/main.cpp` | Teensy glue: 1 kHz tick, ADC scaling, FlexCAN, PWM gates, watchdog |
| `include/pins.h` | Pin map, matches the board schematic |
| `test/` | Host tests with a simulated coil and shift drum |

## Sequences

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> UpCut: Up (checks OK)
  UpCut --> UpFire: cut_lead 15 ms
  UpFire --> UpRelease: gear = target and on >= min_pulse, or on = max_pulse, or fault
  UpRelease --> Lockout: release + post_cut (cut off)
  Idle --> DnBlip: Down (rev check OK)
  Idle --> DnFire: Down from N (no blip)
  DnBlip --> DnFire: blip_lead 35 ms
  DnFire --> DnRelease: gear = target and on >= min_pulse, or max_pulse, or fault
  DnRelease --> Lockout: release (blip off)
  Idle --> NFire: Neutral from 1 (UP coil) or 2 (DN coil), 50 % PWM
  NFire --> NRelease: neutral switch, or pulse time
  NRelease --> NFire: not in N, retry with +4 ms (max 3)
  NRelease --> Lockout: N found / retries used
  Lockout --> Idle: 100 ms
  Idle --> Fault: coil current with driver off
```

Upshift timing (default configuration, simulated drum that moves after 35 ms of > 3 A):

```mermaid
gantt
  dateFormat x
  axisFormat %L ms
  section Request
  paddle edge (debounce 5 ms)      :milestone, 0, 0
  section Ignition / ETC cut
  cut (opto + CAN Cut)             :0, 78
  section UP coil
  lead (dogs unload)               :0, 15
  48 V pulse (ends on gear change) :15, 56
  current decay (fast)             :56, 68
  section Lockout
  next shift allowed               :78, 178
```

| Quantity | Value | Basis |
|---|---|---|
| Coil (aluminium, cold) | 6.27 ohm, 78.7 mH, tau = 12.5 ms, 7.66 A at 48 V | 2018 hand calc recomputed for Al (`docs/solenoid/coil_calc.py`) |
| Rise to 90 % | 28.9 ms | tau ln 10 |
| `min_pulse_ms` | 25 | 2 tau (86 % current); never release earlier |
| `max_pulse_ms` | 78 | 3 tau + 40 ms drum travel (2026 estimate); also the timed-mode pulse |
| `release_ms` fast decay | 12 | tau ln(1 + I0 R / Vz), Vz = 30 V (SMCJ24A + diode) |
| release, diode only | 50 | same with Vz = 0.9 V (if the slow-decay link is fitted) |
| `cut_lead_ms` / `post_cut_ms` / `cut_max_ms` | 15 / 10 / 150 | 2026 |
| `blip_lead_ms` / blip target / `blip_max_ms` | 35 ms / 20 % / 150 ms | 2026; 20 % = BSPD threshold 25 % minus margin |
| `lockout_ms` | 100 | 2026 |
| Simulated upshift | 77 ms request to cut restore | test `upshift_success`; 2018 best complete shift was 250 ms (blog) |

## Interlocks and faults

* **Over-rev:** a downshift from gear g is refused if `rpm x ratio[g-1] / ratio[g] > 9500 rpm` (MT-07 ratios
  2.846 / 2.125 / 1.632 / 1.300 / 1.091 / 0.964, from the Yamaha MT07A 2014 service manual's engine specifications). Unknown gear: worst step 1.34 is assumed.
* **Engine speed stale** (> 250 ms): downshifts refused (`allow_downshift_without_rpm = false`); upshifts still
  allowed (the hard-wired cut does not need CAN). N -> 1 is always allowed below 15 km/h (if speed is known).
* **Coil thermal model:** `C dT/dt = I^2 R(T) - (T - T_amb)/R_th`, R(T) with alpha_Al = 0.00403/K, C = 150 J/K,
  R_th = 4 K/W, T_amb = 60 C (all 2026 estimates). Inhibit at 140 C, clear at 120 C. A stuck-on coil reaches
  140 C in ~45 s; one shift adds ~0.2 K.
* **On-time budget:** 600 ms leaky bucket draining at 10 % duty; a pulse needs room for `max_pulse_ms`.
* **48 V window** 36-56 V; **open circuit** (< 1 A x duty after 5 ms) disables that coil; **over-current**
  (> 15 A) aborts, three strikes disables the coil; **stuck-on** (> 1.5 A for 20 ms with the driver off)
  latches the Fault state; **shift timeout** (gear did not change within `max_pulse_ms`) is flagged and cleared
  by the next good shift; **gear sensor** outside every band for 200 ms -> unknown (shifts then run timed;
  downshift only if the worst-case step is safe).
* DRV_EN (gate-driver enable) is high only while a coil is commanded, so a stuck gate GPIO alone cannot fire a
  coil. MK20 watchdog: 100 ms.

`GEAR_STATUS.FaultFlags`: bit0 timeout, bit1 open circuit, bit2 over-current, bit3 gear sensor (DBC); bit4
thermal, bit5 rpm stale, bit6 stuck-on, bit7 supply (added from
[`daq/spec/dbc_change_requests/gear.md`](../../daq/spec/dbc_change_requests/gear.md); `SupplyVoltage` is now
0.25 V/bit, so the 48 V rail is reported in full). The GCU's own frames (0x0A2-0x0A4) and ETC_STATUS are packed/unpacked with
the generated `dimora_can` code; `can_proposed.h` only maps its app structs to the raw signals (rounding and
saturation, e.g. 48 V clamps at 63.75 V), and `firmware/can_conformance` round-trips that mapping in CI.

## Inputs and CAN

* Paddles are hard-wired to the GCU (primary, as in 2018) and also accepted from the dash as
  `GEAR_REQ.GearRequest` (edge on a fresh `Counter`, < 100 ms old; a CAN copy of a hard-wired push within 150 ms
  is ignored). Both paddles together do nothing; the neutral button requests neutral-find.
* Gear position: the MT-07 switch has one wire per position, grounded in that position (Yamaha MT07A 2014
  service manual p. 8-141). An inline resistor ladder in the harness turns gears 1-6 into GEAR_POS/+5V_SENS
  ratios 0.119 / 0.238 / 0.359 / 0.479 / 0.601 / 0.721 (+/-0.04 bands; 1 % parts give +/-0.005), and the open ladder
  (0.872) is N when the neutral switch is closed and a transition when it is open. An open ladder for 200 ms
  without the neutral switch (broken wire) makes the reading invalid.
* Rx: `GEAR_REQ` 0x0A0, `DASH_DISPLAY` 0x400 (RPM, 20 Hz), `DASH_DISPLAY2` 0x401 (speed); proposed
  `ENGINE_FAST` 0x0A4 and `ETC_STATUS` 0x0B0.
* Tx: `GEAR_STATUS` 0x0A1 at 20 Hz and on change; proposed `GEAR_TORQUE_REQ` 0x0A2 (100 Hz in a shift, 10 Hz
  idle) and `GCU_DIAG` 0x0A3 (10 Hz). `GEAR_STATUS.SupplyVoltage` saturates at 25.5 V until the DBC change.

## Configuration knobs

Everything is in `default_config()` (`lib/gear_core/src/gear_config.cpp`): coil R/L/thermal values,
`fast_decay_fitted` (must match the board's decay option), pulse and lead times, blip target, rev limit,
gear ratios, gear-sensor plateaus, fault thresholds, and `clutch_fitted` (optional clutch solenoid on
channel 3: current control at 2 kHz PWM following the hand-clutch paddle, local pot on J2 or
`GEAR_REQ.ClutchPaddle`).

## Provenance

| Item | 2018 source | 2026 |
|---|---|---|
| Solenoids, 48 V boost, low-side n-MOSFET switching, flyback diodes | driver schematic image, blog post | kept; gate driver, current sense and fast-decay clamp added on the board |
| Coil numbers | TSR Table 5 (copper) | recomputed for aluminium |
| Clutch-less shifting with ETC cuts and blips | TSR p.31/43, blog | sequence, timings and CAN frames are new |
| Paddle micro-switches signalling the gear controller | blog, `shifter.SLDASM` | debounce, CAN fallback |
| Best shift 250 ms | blog (not cross-checked) | - |
| State machine, interlocks, thermal model, fault handling | none | all new |

Code: MIT. Team SHARK Racing figures referenced from the board README: CC-BY-4.0.
