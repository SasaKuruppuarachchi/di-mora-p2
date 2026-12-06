# Gear-shift controller (GCU): 2026 reconstruction

> **This is a reconstruction, not the original.** The 2018 gear control unit of DI-MORA P2 (Team SHARK Racing,
> FSUK 2018) is lost: no schematic file, PCB or firmware survives. What survives is the image of the 2018 solenoid
> driver schematic, the blog post and the 2018 report pages on the solenoids. This folder rebuilds the controller in
> KiCad 9 from those sources. Every decision is marked **2018** (seen in a surviving source) or **2026** (assumed or
> changed in the reconstruction) in the [Provenance](#provenance) table. **Nothing here has been built or tested.**

Original system design: K.A.S. (Sasanka) Kuruppuarachchi, Chief Electrical & Systems Engineer, Team SHARK Racing.
Firmware: [`firmware/gear-controller/`](../../firmware/gear-controller/). Harness pinout:
[`connectors.yaml`](connectors.yaml). CAN additions: [`daq/spec/dbc_change_requests/gear.md`](../../daq/spec/dbc_change_requests/gear.md).

## What it does

DI-MORA P2 has a Yamaha MT-07 engine with a 6-speed sequential gearbox (pattern 1-N-2-3-4-5-6). In 2018 the shift
lever was moved by a custom **double-acting solenoid** (two aluminium coils, 1.1 kg, 215-250 N over +/-15 mm), driven
from **paddles on the steering wheel**, with **clutch-less** shifts: the electronic throttle (ETC) gives the torque
cut on upshifts and the throttle blip on downshifts. The best complete shift recorded in 2018 was **250 ms**.

This board:

* reads the paddles (direct wires, debounced, ESD-protected) and the dash's CAN `GEAR_REQ` as a backup path;
* reads the gear position switch (through a resistor ladder in the harness) and its neutral contact;
* fires the UP or DOWN coil from the 48 V rail with a low-side MOSFET, a gate driver and a fast-decay clamp, and
  measures the coil current with an isolated Hall sensor;
* asks the ETC for a cut or a blip over CAN1, and cuts the ignition through a hard-wired opto to the Haltech as a
  backup;
* has an optional (DNP) clutch channel and a spare channel.

### The 2018 driver

![2018 GCU solenoid driver schematic (Team SHARK Racing)](docs/img/2018_gcu_solenoid_driver_schematic.png)

*2018 solenoid driver, as published on the team blog (image: Team SHARK Racing, CC-BY-4.0). "Shift UP" and
"Shift DN" drive 4N35 opto-isolators through 330R; each 4N35 is an emitter follower from 12 V (1k) into the gate of
an IRFZ44N (2k pull-down). The two coils share the boost module's Out+ (48 V); each coil end is switched to Out- by
its MOSFET, with a diode (D1, D2) across each coil. The 48 V comes from a separate 500 W boost module (12 V to
48 V, 10 A).*

What the 2026 board keeps and what it changes:

| 2018 | 2026 | Why |
|---|---|---|
| IRFZ44N (55 V, 17.5 mOhm at 10 V, not logic level) | IPD50N10S3L-16 (100 V, 16 mOhm, logic level, AEC-Q101, DPAK) | 55 V leaves no margin on a 48 V rail; the drain also sees the clamp voltage at turn-off |
| 4N35 emitter follower from 12 V (gate rise limited by 1k and the 4N35's slow transistor) | UCC27524 dual 5 A low-side driver, 4R7 gate resistor, 10k gate pull-down | Fast, defined gate edges; drivers held off by a hardware enable until the MCU arms them |
| Opto isolation on every channel | Isolation **option**: TLP291-4 + TLP291 footprints (DNP), 0R links fitted by default | The 2018 boost module is non-isolated (Out- = car ground), so the 4N35s did not give real isolation. A fully isolated build is still possible (see [Build options](#build-options)) |
| Diode across each coil (slow decay) | ES3D + SMCJ24A clamp (fast decay, default); 0R link to short the clamp (slow decay, DNP) | Release time about 12 ms instead of about 50 ms |
| No current sense | ACS724 Hall sensor per channel (isolated, 0.5 V + 200 mV/A) | Open-coil, short and stuck-on detection; thermal model input; shift logging |
| Shift UP / DN signals from a controller (not on the image) | Teensy 3.2 + CAN1 on the board | One board for the whole GCU |

## Block diagram

```mermaid
flowchart LR
  subgraph WHEEL["Steering wheel"]
    PUP["UP paddle<br/>micro-switch"]
    PDN["DOWN paddle<br/>micro-switch"]
    NB["Neutral button"]
    CLP["Hand-clutch pot<br/>(clutch option)"]
  end
  subgraph ENG["MT-07 engine"]
    GPS["Gear position switch<br/>(harness resistor ladder)"]
    NSW["Neutral switch"]
    ACT["Gear actuator<br/>UP coil + DOWN coil<br/>(6.27 ohm, 78.7 mH each)"]
    CLU["Clutch solenoid<br/>(option)"]
  end
  BOOST["500 W boost<br/>12 V to 48 V, 10 A<br/>(external, 2018)"]
  subgraph GCU["GCU board (this folder)"]
    IN["J2/J3: pull-up, RC,<br/>clamp, ESD"]
    MCU["Teensy 3.2"]
    CANT["MCP2562<br/>CAN1 500 kbit/s"]
    DRV["UCC27524<br/>gate drivers"]
    Q["4x IPD50N10S3L-16<br/>low-side"]
    HS["4x ACS724<br/>Hall current"]
    CLAMP["ES3D + SMCJ24A<br/>fast-decay clamp"]
    P48["J5: 15 A fuse, 940 uF,<br/>SMCJ51A"]
    OPTO["TLP291 opto"]
  end
  PUP & PDN & NB & CLP --> IN
  GPS & NSW --> IN
  IN --> MCU
  MCU -- "GATE_x, DRV_EN" --> DRV --> Q
  BOOST --> P48 -- "+48V (coil common)" --> ACT & CLU
  ACT -- "COIL_UP / COIL_DN" --> HS --> Q
  Q -. turn-off .-> CLAMP -.-> P48
  HS -- "I_x" --> MCU
  MCU --> OPTO -- "J4 ign cut" --> ECU["Haltech Elite 1500<br/>(DPI input)"]
  MCU <--> CANT <-- "CAN1" --> MCB["Main board<br/>(RPM from CAN0)"]
  CANT <-- "CAN1" --> ETC["ETC unit<br/>(cut / blip)"]
  CANT <-- "CAN1" --> DASH["Dash<br/>(GEAR_REQ backup, gear display)"]
```

## Shift sequences

Default timing (values in `firmware/gear-controller/lib/gear_core/src/gear_config.cpp`; derivations in the
firmware README). The coil numbers are the 2018 hand calculation recomputed for aluminium wire
([`docs/solenoid/`](../../docs/solenoid/)): R = 6.27 ohm, L = 78.7 mH, tau = 12.5 ms, 7.7 A at 48 V.

```mermaid
sequenceDiagram
  autonumber
  participant D as Driver (paddle)
  participant G as GCU
  participant E as ETC (CAN 0x0A2)
  participant H as Haltech (J4 opto)
  participant S as UP coil
  Note over D,S: Upshift (clutch-less)
  D->>G: UP paddle (5 ms debounce)
  G->>G: checks: gear known, not 6th, 48 V in window, coil temp and duty budget
  G->>H: ignition cut ON (opto)
  G->>E: Request = Cut
  Note over G: cut lead 15 ms (dogs unload)
  G->>S: 48 V pulse (>= 25 ms = 2 tau, <= 78 ms)
  S-->>G: gear sensor = target gear -> end pulse
  Note over S: fast-decay release ~12 ms (SMCJ24A clamp)
  G->>H: ignition cut OFF (+10 ms)
  G->>E: Request = None
  Note over G: lockout 100 ms
  Note over D,S: Downshift
  D->>G: DOWN paddle
  G->>G: over-rev check: RPM x ratio(g-1)/ratio(g) < limit (RPM from CAN, max age 150 ms)
  G->>E: Request = Blip, target 20 % (< 25 % BSPD threshold), max 150 ms
  Note over G: blip lead 35 ms
  G->>S: 48 V pulse on the DOWN coil until gear = g-1
  G->>E: Request = None
```

```mermaid
gantt
  title Upshift, default timing (simulated: drum moves after 35 ms of > 3 A)
  dateFormat x
  axisFormat %L ms
  section Torque
  ignition + ETC cut                 :0, 78
  section UP coil
  cut lead (no current)              :0, 15
  current rise, tau 12.5 ms          :15, 44
  hold until gear sensor = target    :44, 56
  fast-decay release                 :56, 68
  section Next shift
  lockout                            :78, 178
```

Simulated request-to-restore time: 77 ms (host test `upshift_success`). The 2018 best complete shift was 250 ms
(blog); the reconstruction has not been measured.

## Board

| | |
|---|---|
| Size | 100 x 80 mm, 2 layers, **2 oz (70 um) outer copper**, 1.6 mm FR-4, 4x M3 |
| Status | ERC 0, DRC 0 errors (see [Checks](#checks)) |
| MCU | Teensy 3.2 on 2x14 sockets (USB at the board edge) |
| Inputs | 12 V logic (J1, with CAN1), 48 V solenoid supply (J5, XT30) |
| Outputs | Gear actuator J6 (UP + DOWN), clutch/aux J7 (option), ignition cut J4 |

![PCB top render](exports/pcb/gear-shift-controller-3d-top.png)

| Top copper | Bottom copper |
|---|---|
| ![Top](exports/pcb/gear-shift-controller-top-copper.svg) | ![Bottom](exports/pcb/gear-shift-controller-bottom-copper.svg) |

Layout: the left 64 mm is the 48 V power area (PGND pours on both layers), the right 36 mm is logic (GND pours).
Top strip: XT30, 58 V MINI blade fuse, 2x 470 uF / 63 V, SMCJ51A. Below the +48 V bus are four channel columns
(clamp TVS, ES3D, DPAK MOSFET, ACS724), and the actuator connectors sit on the bottom edge. The only PGND-GND joint
is R90 (0R, 2512) on the boundary between the two areas, next to the gate drivers.

### High-current paths and trace widths

The 48 V paths were hand-routed (scripted in `generator/layout.py`, locked) before the autorouter ran:
3.0 mm for +48V and COIL_x, 2.5 mm for SW_x (drain), CL_x (clamp) and the COIL_x neck next to the sensor,
1.95 mm leads onto the ACS724 current pins (as wide as the pads are long; the sensor's 1.2 mOhm conductor carries
the current inside the package), and PGND as pours on both layers with stitching vias at every MOSFET source.
Everything else was routed by Freerouting (0.2 mm signals, 0.4 mm logic power, 0.8 mm for the low-current HV
nets such as the bulk-capacitor and divider taps).

IPC-2221 external-layer widths (`python3 -I generator/ipc2221.py`):

| Case | I | 1 oz, dT 20 K | 2 oz, **dT 10 K** | 2 oz, dT 20 K | 2 oz, dT 40 K |
|---|---|---|---|---|---|
| Coil pulse, Al coil cold, 48 V | 7.7 A | 3.29 mm | **2.51 mm** | 1.65 mm | 1.08 mm |
| Coil pulse, Cu coil, 48 V | 12.5 A | 6.43 mm | **4.89 mm** | 3.21 mm | 2.11 mm |
| Fault: coil stuck on until the 15 A fuse | 15 A | 8.26 mm | **6.29 mm** | 4.13 mm | 2.71 mm |
| RMS, continuous hard shifting | 3 A | 0.90 mm | **0.68 mm** | 0.45 mm | 0.29 mm |

The pulses last tens of ms, so the steady-state IPC numbers are conservative. 2 oz copper is needed: in 1 oz the
3 mm tracks would carry the aluminium-coil pulse only at about a 40 K rise. With 2 oz they carry the 7.7 A pulse
within 10 K, a copper coil's 12.5 A pulse within 20 K and a 15 A fault (stuck coil until the fuse) within about
40 K.

Narrowest track per power net on the routed board (pcbnew), against the 10 K width in 2 oz:

| Net | Current (pulse / RMS) | 10 K width, pulse / RMS | Narrowest track | Where | Verdict |
|---|---|---|---|---|---|
| +48V_IN | 7.7 A / 3 A (all channels) | 2.51 / 0.68 mm | 2.5 mm | XT30 -> fuse | OK (at the pulse limit) |
| +48V | 7.7 A / 3 A | 2.51 / 0.68 mm | 3.0 mm bus and coil feed; 2.0 mm to the rail TVS; 1.2 mm to the slow-decay link (DNP); 0.8 mm to caps and the V48 divider | | OK: the narrow branches carry no coil current |
| COIL_x | 7.7 A / 3 A | 2.51 / 0.68 mm | 3.0 mm, 2.5 mm neck, 1.95 mm lead onto the ACS724 (2.1 mm long); 0.6 mm link pad 1 -> pad 2 (1.3 mm, in parallel with the package lead frame) | | OK for RMS; pulse limited to the pad width over 2 mm |
| SW_x | 7.7 A / 3 A | 2.51 / 0.68 mm | 2.5 mm trunk, 1.95 mm lead from the drain tab onto the ACS724 (6.5 mm, about 2.8 mm of it outside the tab); 0.6 mm link pad 4 -> pad 3 | | OK for RMS; pulse limited to the pad width over 3 mm |
| CL_x | 7.7 A for ~12 ms at release | 2.51 mm | 2.5 mm (1.2 mm on the DNP slow-decay link) | | OK |
| PGND | 7.7 A / 3 A return | 2.51 / 0.68 mm | pours on both layers; 1.4 / 1.0 mm source stubs with stitching vias; 0.6 mm only on the U9 driver decoupling link | | OK (pours) |
| +12V, +12V_IN, VDRV | < 0.5 A (drivers, logic) | 0.06 mm | 0.4 mm | | OK |
| +5V, +5V_SENS, +3V3, VIN_T32 | < 0.3 A | < 0.05 mm | 0.4 mm | | OK |
| DRV_OUT_x, G_x | gate pulses (5 A peak for < 1 us) | n/a | 0.4 mm | | OK |

In the earlier revision the drain lead onto the ACS724 was a 0.8 mm stub 5.9 mm long (7.7 A pulse in 0.8 mm 2 oz:
about 45 K steady-state) and the coil lead 0.8 mm; both are now 1.95 mm, and the 2.0 mm COIL neck is 2.5 mm.

Clearances: 0.5 mm between the 48-80 V nets and anything else (IPC-2221B A6, external uncoated component
terminations, 51-100 V); 0.2 mm elsewhere.

### Power stage numbers

| Quantity | Value |
|---|---|
| Coil current, 48 V, cold aluminium coil | 7.7 A (copper coil of the same geometry: 12.5 A) |
| Drain peak at turn-off | 48 V + V_clamp (about 30 V at 8 A for SMCJ24A) + 1 V = about 80 V, MOSFET rated 100 V |
| Release time (coil current to zero) | fast decay tau ln(1 + I0 R / Vz) = 12.5 ms x ln(1 + 48/30) = **12 ms**; diode only about 50 ms |
| Energy per release | 1/2 L I^2 = 2.3 J, about half of it in the SMCJ24A (1500 W, SMC); the firmware duty budget limits repetition |
| Gate drive | 12 V (VDRV), UCC27524 5 A peak, 4R7: edges well under 1 us; switching loss negligible at shift rates. Clutch PWM option: up to a few kHz |
| Current sense | ACS724LLCTR-20AU at 5 V: 0.5 V + 200 mV/A, 10k/20k to the ADC (x 2/3, 20 A = 3.0 V), 2.4 kHz RC |
| 48 V bulk | 2x 470 uF / 63 V low-ESR + 2x 2.2 uF / 100 V; SMCJ51A rail clamp; 15 A 58 V MINI blade fuse |

## Inputs and assumptions

**Paddles: direct wires (decision).** The 2018 blog says "each one presses a micro-switch, which signals the gear
controller", and the 2018 driver schematic takes "Shift UP" and "Shift DN" as inputs. The CAD (`shifter.SLDASM`)
has one micro-switch per paddle. So the paddles are wired straight to J2 through the steering-wheel connector. The
2026 DBC also defines `GEAR_REQ` (0x0A0) from the dash; the firmware accepts it as a second path, so a broken paddle
wire can be bypassed by a dash button. Each switch input has a 2.2k wetting pull-up to +5V_SENS, a 10k/20k divider
to 3.3 V, 100 nF (0.67 ms RC), a BAT54S clamp and an SP0504 ESD array at the connector.

**Gear position: OEM switch + harness resistor ladder.** The MT-07 gear position switch is a 7-position switch
with one wire per position, each grounded through the switch body in its position (Yamaha MT07A 2014 service
manual, p. 8-141: Sb neutral, P 1st, W 2nd, Gy 3rd, O 4th, W/R 5th, Y/W 6th). The neutral wire goes straight to
NSW (J3.4). The six gear wires go through an inline resistor ladder in the harness (`GPLAD`: 649R, 1k54, 2k87,
4k99, 9k09, 19k6, 1 %) to GEAR_POS (J3.2). The 4.7k pull-up to +5V_SENS is fitted for this; with the 12k/20k
input divider the ratios are 0.119-0.721 in gears 1-6 and 0.872 with the ladder open (neutral, or between gears).
The firmware decodes ratiometrically against +5V_SENS (`gear_config.cpp`). J3.1 (+5V_SENS) is left unwired.

**Ignition cut.** J4 is the collector and emitter of a TLP291 opto. Wire them to a Haltech DPI input configured as
a flat-shift / gear-cut input (active low, ECU pull-up). It is a backup to the CAN cut request to the ETC: the cut
still happens if CAN1 or the ETC is down.

**RPM.** The GCU is on CAN1; the ECU is on CAN0. It reads `DASH_DISPLAY.EngineSpeed` (20 Hz, forwarded by the main
board) today. The change request asks for a 100 Hz `ENGINE_FAST` frame. Without fresh RPM the firmware blocks
downshifts (over-rev protection) and reports a fault.

## Build options

| Option | Fit | Remove | Notes |
|---|---|---|---|
| **Default** (gear only, common ground, fast decay) | everything not marked DNP | | As in the BOM |
| Clutch / aux channels | U9, Q3, Q4, U12, U13, D19-D22, R58-R59, R63-R64, C24-C25, C33-C34, C36-C37, J7 | | Clutch PWM from the hand-clutch pot (J2.4) or CAN `ClutchPaddle`; firmware flag `clutch_fitted` |
| Slow decay (2018 behaviour) | R52, R57 (R62, R67) | | Shorts the SMCJ24A; set `fast_decay_fitted = false` |
| Isolated gate drive | U6, U7, PS1, R34, R37, R40, R43, R46 | R1, R33, R36, R39, R42, R45, R90, R3 | Only meaningful with an isolated 48 V supply. Current sense stays valid (Hall). V48 monitor is lost (R3 removed) |

## Checks

| Check | Result | Report |
|---|---|---|
| ERC (KiCad 9) | 0 errors, 0 warnings | `exports/schematic/gear-shift-controller-erc.rpt` |
| DRC (KiCad 9, with schematic parity) | 0 violations, 0 unconnected, 0 parity issues (all severities) | `exports/pcb/gear-shift-controller-drc.rpt` |
| Firmware build (`pio run`, Teensy 3.2) | OK | CI `gear-firmware` |
| Firmware host tests | 27 tests pass | `make -C firmware/gear-controller/test` |

## Files

| Path | What |
|---|---|
| `connectors.yaml` | Connector pinout, signal and current per pin (harness contract) |
| `kicad/` | KiCad 9 project: `gear-shift-controller.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, project symbol library and the Teensy 3.2 footprint |
| `exports/schematic/` | Schematic PDF and PNG, ERC report |
| `exports/pcb/` | DRC report, layer PDF, copper SVGs, 3D renders |
| `exports/fab/` | Gerbers + drill (`gear-shift-controller-gerbers.zip`), pick-and-place CSV (DNP excluded) |
| `exports/bom/` | BOM grouped by value, footprint and DNP |
| `generator/` | Python sources of everything above: `gcu_sch.py` (schematic), `layout.py` (placement, hand routes, net classes, pours), `pcb_build.py` (pcbnew stages), `ipc2221.py`, `build.sh` |
| `docs/img/` | The 2018 driver schematic image |

Regenerate:

```
hardware/gear-shift-controller/generator/build.sh        # everything (re-routes the board)
hardware/gear-shift-controller/generator/build.sh fab    # schematic + exports only, keeps the committed board
```

The schematic generator reads the stock KiCad 9 symbols: from `KICAD_SYMBOL_DIR` if set, else
`/usr/share/kicad/symbols`, else a copy taken once from the `kicad/kicad:9.0` image into `~/.cache/di-mora-p2/`.
The 2 oz copper is written into the board's stackup (`write_stackup` in `pcb_build.py`), so the Gerber job file
carries it (0.07 mm per layer); still state it in the order notes.

`build.sh` runs the schematic generator, ERC, netlist, placement, the scripted hand routes, Specctra DSN export,
Freerouting (headless) and SES import, pours, DRC and the fab outputs, all in the `kicad/kicad:9.0` container.
Set `SCRATCH` to keep the DSN, SES and router log (default: a temporary directory).

**The route is deterministic.** Two things made earlier re-routes differ, and both are fixed:

1. KiCad writes footprints and tracks in the order of their UUIDs, which are new on every build, so the DSN
   listed components, net pins and the hand-routed wires in a different order each time; Freerouting routes in
   input order. `generator/dsn_canon.py` now sorts the DSN (components, images and their `::n` variants,
   padstacks, net pins, wires split into two-point paths) before routing.
2. Freerouting ran with one thread per core. It now runs with `--router.max_threads=1
   --router.optimizer.max_threads=1`, a fixed pass limit (`-mp 40`), from an image pinned by digest
   (Freerouting 2.6.0, `FR_IMAGE` in `build.sh`).

After routing, `build.sh` prints a `track hash`: SHA-256 over the sorted list of tracks and vias (net, layer,
width, end points; UUIDs left out). Proof: two builds from scratch (`build.sh route`, separate copies, run at the
same time) gave identical SES files and the same hash, `eb49737176c6d1a777866f07c28a3027a083b1492ab3a6549816a208a915d83e` (1922 tracks + vias), which is also the hash of the committed
board. A different Freerouting version gives a different (also DRC-clean) route.

## Provenance

| Decision | Status | Source / reason |
|---|---|---|
| Double-acting gear solenoid, two coils with a common 48 V end, each coil switched to ground | 2018 | 2018 driver schematic image (T1 "Solenoid", centre to Out+); blog post |
| 48 V from an external 500 W 12->48 V boost module (10 A) | 2018 | 2018 driver schematic image; blog |
| n-MOSFET low-side switching, flyback diode per coil | 2018 | 2018 driver schematic image (IRFZ44N, D1/D2) |
| Opto-isolated gate command, 330R LED resistor | 2018, optional | 2018 image (4N35, 330R). 2026: opto footprints DNP, direct drive default (boost is non-isolated) |
| MOSFET IPD50N10S3L-16, UCC27524 gate driver | 2026 | 100 V rating for the clamp voltage; logic-level; defined gate drive |
| Fast-decay clamp (SMCJ24A) with slow-decay link | 2026 | Release time 12 ms vs 50 ms |
| ACS724 Hall current sense per channel | 2026 | Fault detection and isolation-compatible |
| Paddles wired directly to the GCU, micro-switch per paddle | 2018 | Blog ("signals the gear controller"); `shifter.SLDASM` (two micro-switches) |
| CAN `GEAR_REQ` from the dash as a second request path | 2026 | DBC `0x0A0` (2026 reconstruction) |
| Gear control unit on CAN1 | 2018 | Progress-review slides (system layout); `docs/architecture.md` |
| Teensy 3.2 MCU | 2026 (family 2018) | The 2018 GCU controller is not recorded; Teensy 3.2 is the 2018 choice for the ETC and wheel nodes |
| MCP2562 transceiver, CAN harness pinout 1 CANL 2 CANH 3 GND 4 +12V | 2026 / 2018 | As the reconstructed DAQ nodes; pinout from TSR Fig.17 |
| Gear position switch (one wire per position) read through a harness resistor ladder; neutral wire to NSW | OEM part / 2026 ladder | Yamaha MT07A 2014 service manual p. 8-141 |
| Ignition-cut opto to a Haltech DPI | 2026 | Backup to the ETC cut; 2018 goal was clutch-less shifting with ETC blips and cuts |
| Clutch solenoid channel (DNP) | 2018 design, 2026 option | TSR p.42: "linear control of the clutch inbuilt"; clutch solenoid 1258 g (progress review). Whether it ran on the car is not recorded |
| Coil 6.27 ohm / 78.7 mH / tau 12.5 ms | 2018 calc, 2026 recomputed | `docs/solenoid/coil_calc.py` (aluminium) |
| Best shift 250 ms | 2018 | Blog only (not in the report; not cross-checked) |
| Connectors (Micro-Fit 3.0, Mini-Fit Jr, XT30), 2 oz copper, board size | 2026 | |

*Figures: Team SHARK Racing, University of Moratuwa (2018), CC-BY-4.0. Hardware design files: see the repository
licence.*
