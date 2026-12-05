# Dashboard firmware (2026 reconstruction)

> **This is not the 2018 dash firmware**, which is lost. It was written in 2026 for the reconstructed board
> in `hardware/dashboard/`.

Target: Teensy 3.5 on CAN1 at 500 kbit/s. The pin map is in `include/pins.h`; it follows
`hardware/dashboard/generator/dashboard.py`.

```
pio run                 # build (PlatformIO, teensy@~6.1.0)
pio run -t upload
make -C test            # host unit tests: g++, -Werror, ASan/UBSan, linked against the generated CAN code
```

CI: `.github/workflows/dashboard-firmware.yml`.

## What it does

| Function | Where |
|---|---|
| **CAN receive:** DASH_DISPLAY 0x400 (rpm, gear, coolant, oil pressure, battery, MCB warning flags), DASH_DISPLAY2 0x401 (speed, lambda, TPS, temps), GEAR_STATUS 0x0A1 (GCU gear + faults), ETC_STATUS 0x0B0 (proposed, hand-decoded) | `lib/dash_core/src/dash_model.*` |
| **CAN transmit:** DASH_INPUTS 0x410 at 20 Hz; GEAR_REQ 0x0A0 at 50 Hz. In MONITOR mode (the default) GearRequest is 0, because the paddles are wired straight to the GCU. OWNER mode is a config option | `dash_tx.*` |
| **Shift lights:** per-gear start and full RPM, limiter flash (blue, 120 ms period), green / yellow / red zones, 8 to 32 LEDs | `shift_lights.*`, thresholds in `dash_config.cpp` |
| **Warning priority:** oil pressure, then coolant, then ETC/BSPD, then ECU lost, gearbox, battery, SDC open, not logging, wheel node, GPS. A higher-priority warning always shows first. Acknowledging hides a warning for 30 s; critical warnings keep the red LED lit | `warnings.*` |
| **Inputs:** 5 ms debounce, short and long press. PB1 / PB2 = page back / forward (wheel R = forward); PB3 or wheel L = acknowledge; PB3 held = brightness mode; wheel L held = log marker; green = launch arm; map switch = wet map | `dash_ui.*` |
| **OLED pages:** Race, Temps, Electrical, Inputs, Diag, plus a full-screen warning | `src/main.cpp` |
| **Brightness:** Auto (TEPT4400, log scale, 1.5 s low-pass), Day or Night. Applies to the NeoPixels, gear digit, 4-digit display and OLED | `dash_ui.*` |

All numbers are 2026 assumptions, aligned with the main control board: shift lights 8000-9800 rpm, limiter
10000 rpm, coolant 105 degC, oil 1 bar above 3000 rpm, battery 12 V.

The ETC/BSPD warning comes from `ETC_STATUS` 0x0B0, decoded with the generated code (added to the DBC from
`daq/spec/dbc_change_requests/dashboard.md` and `etc.md`).
