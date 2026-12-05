# Dashboard PCB (2026 reconstruction)

> **This is not the 2018 board.** The schematic, PCB and firmware sources of the DI-MORA P2 dashboard
> (Team SHARK Racing, 2017-18) are lost. What survives is the dash CAD (`cad/mesh/subassemblies/dash.glb`),
> photos, the TSR report (Fig. 13: the dash is a CAN1 node) and the blog. Everything here was rebuilt in 2026
> from those sources. Where a 2018 fact was not available, the value is a 2026 assumption, and the
> provenance table below says which is which. Each schematic symbol also has a `Provenance` field (it is in
> the BOM).

| | |
|---|---|
| Schematic | `dashboard.kicad_sch`, PDF: `exports/dashboard-schematic.pdf`. ERC: **0 errors, 0 warnings** |
| PCB | `dashboard.kicad_pcb`: 2 layers, 181 x 73.6 mm, routed by Freerouting (owner-approved), GND pour on both layers. DRC with schematic parity: **0 violations, 0 unconnected, 0 parity issues** (`exports/dashboard-drc.rpt`) |
| Fabrication | `exports/dashboard-gerbers.zip` (Gerbers + Excellon), `exports/dashboard-pos.csv` (pick-and-place, both sides), `exports/dashboard-bom.csv` |
| Docs | `exports/dashboard-pcb.pdf`, `exports/dashboard.step`, renders `exports/dashboard-render-{top,bottom,iso}.png` |
| Harness | `connectors.yaml` (pinout of J1-J8 for the harness) |
| Firmware | `firmware/dashboard/` (PlatformIO, Teensy 3.5) |

![top (driver side)](exports/dashboard-render-top.png)
![bottom (component side)](exports/dashboard-render-bottom.png)

## Photos and CAD of the 2018 dash

| | |
|---|---|
| ![installed](../../docs/img/architecture/dashboard_installed_photo.jpg) | ![lit](../../docs/img/photos/cockpit-dash-lit.jpg) |
| ![CAD panel](../../docs/img/architecture/dashboard_cad_carbon_panel.jpg) | ![CAD](../../cad/renders/sub_dash.png) |

What the photos and CAD show, and the board keeps: a carbon panel with a 2.42 in OLED on the left, a large
single gear digit in the middle, an Adafruit 0.56 in 4-digit 7-segment backpack on the right, a row of
NeoPixel shift lights along the top, three micro push-buttons under the OLED and a switch panel on the right.

## Block diagram

```mermaid
flowchart LR
  subgraph car[Car harness]
    CAN1[(CAN1 500k + 12 V<br/>J1 Micro-Fit 1x4)]
    WHEEL[Steering wheel<br/>J2 Micro-Fit 2x5]
    GCU[GCU J2<br/>J3 Micro-Fit 1x6]
    SDC[Shutdown circuit<br/>J4 Micro-Fit 1x2]
    PANEL[Panel buttons + switches<br/>J5 JST-PH 7]
  end
  CAN1 -->|12 V| PROT[PTC 2 A, P-FET reverse<br/>polarity, SMBJ20A TVS]
  PROT --> BUCK[LMR33630 buck<br/>12 V to 5 V, 3 A]
  BUCK --> T35
  BUCK --> NEO
  CAN1 <-->|CANH/CANL| XCVR[MCP2562 + NUP2105L<br/>120R via solder jumper]
  XCVR <--> T35[Teensy 3.5]
  WHEEL -->|paddles, neutral, clutch| TAP[passed through 1:1,<br/>tapped via 10k]
  TAP --> GCU
  TAP --> T35
  WHEEL -->|2 buttons, LED| COND[RC + ESD<br/>SP0504] --> T35
  PANEL --> COND
  SDC -->|27k/10k + BAT54S| T35
  T35 -->|74AHCT1G125 + 330R| NEO[8 WS2812B + J6 for 24 more]
  T35 -->|I2C0, 5 V| SEG7[4-digit backpack J8]
  T35 -->|I2C1, 3.3 V| OLED[2.42 in OLED J7]
  T35 -->|ULN2803 + P-FET PWM| GEAR[SA15-11 1.5 in gear digit]
  ALS[TEPT4400 light sensor] --> T35
  T35 --> LEDS[WARN red, CAN green]
```

## Design notes

**Bus.** The dash is on CAN1 only (TSR Fig. 13, PDF p. 25; programming slides, slide 3). The main control
board already bridges the ECU data into `DASH_DISPLAY` 0x400 and `DASH_DISPLAY2` 0x401
(`daq/firmware/main-control-board/src/main.cpp`), so the dash does not need the Haltech CAN0. The Teensy 3.5
has one FlexCAN, which is enough. MCP2562: 5 V bus side, 3.3 V logic (Vio), standby pin under firmware control.
Termination is a solder jumper (JP1, open by default), because the dash sits in the middle of CAN1.

**Steering-wheel inputs.** The 2018 blog says each paddle "presses a micro-switch, which signals the gear
controller", so the paddles stay hard-wired to the GCU. The wheel connector (J2) carries them into the dash and
J3 takes them on to the GCU 1:1 (pinout = `hardware/gear-shift-controller/connectors.yaml`, J2). The dash only
reads them through 10k series resistors, so a dead dash cannot block a shift. The firmware sends `GEAR_REQ`
in MONITOR mode (GearRequest = 0), so the GCU's own inputs stay the only shift source. OWNER mode is a
config switch.

**Power.** Worst case is 32 WS2812B at full white (8 on the board plus 3 more sticks of 8 on J6, as in the
CAD): 32 x 60 mA = 1.92 A. Add the gear digit (8 x 23 mA), backpack, OLED and Teensy (about 0.45 A), for
about 2.4 A at 5 V. That is under 1.1 A at 12 V. The LMR33630 is rated 3 A. The firmware caps brightness,
and the shift-light colours never use full white. The J6 output has its own 1.5 A PTC.

**Gear digit.** SA15-11SRWA (1.5 in, common anode, 2 LEDs in series per segment). The segments run from
12 V through a P-FET anode switch (PWM = brightness), with 270R per segment (510R for DP) into a ULN2803A.
Segment Vf is assumed; verify it on the part fitted.

**5 V I/O.** Teensy 3.5 digital pins are 5 V tolerant. The backpack I2C is pulled up to 5 V, and the
switch pull-ups go to +5V. The OLED runs on its own 3.3 V I2C bus (Wire1). Analog inputs (VBAT, clutch, SDC,
ALS) are divided down or clamped to 3.3 V.

## Board outline and mounting

Source: `cad/mesh/subassemblies/dash.glb` (Dash.SLDASM, Jan 2018). Its meshes were read with a small GLB
parser (2026, numpy). The panel is a shallow V, about 4 degrees per half. The board uses panel coordinates
(u, v) in its mean plane (normal (0, -0.28, 0.96) in CAD axes):

* u runs across the panel, 0 at the centre crease, positive to the driver's right;
* v runs up the panel face.

| Item | From CAD | On the board |
|---|---|---|
| TopPlate1 top edge | v_top = 162.1 - 0.097\|u\| (\|u\| <= 57.5), 156.5 - 0.236(\|u\| - 57.5) beyond | board top = v_top - 4.5 (3 mm Outer wall + 1.5 mm) |
| OLED envelope | u -119.8..-46.8, v 87.7..129.9 | J7 placed 5.3 mm higher, to clear the micro push-buttons (u -108..-57, v 72..90.6) |
| Gear digit envelope | u -28.2..-2.5, v 110.9..146 (1 in class part) | U4 is a 1.5 in digit centred at u -23 |
| 4-digit backpack | u 1.4..52.2, v 121.1..140.4 | J8 in the same place |
| Switch panel | u >= 67.9 | board ends at u = 56 |
| Panel envelope | 400 x 152 mm | board 181 x 73.6 mm, notched to v = 91 left of u = -52 for the push-buttons |

The displays in the CAD sit about 16 mm behind the TopPlate front face. The board therefore replaces the
centre of the 2018 BasePlate and hangs on M3 standoffs from the TopPlate back face. Standoff length is
about 14.3 + 0.07|u| mm:

| Hole | (u, v) | Standoff |
|---|---|---|
| H1, H2 | (-121.5, 97), (-121.5, 127) | about 22.8 mm |
| H3 | (-45.5, 88.5) | about 17.5 mm |
| H4, H5 | (52.5, 88), (52.5, 148.5) | about 18 mm |

Check the lengths against the real panel before ordering; these come from a mesh, not from drawings.

## Provenance

| Item | 2018 source | 2026 assumption |
|---|---|---|
| CAN1 node, 500 kbit/s, data from the MCB | TSR Fig. 13, PROG slide 3, blog | Message set = existing DBC (`DASH_DISPLAY`, `DASH_DISPLAY2`, `DASH_INPUTS`, `GEAR_REQ`) |
| MCU | Teensy family used across the 2018 car | Teensy 3.5 (one FlexCAN, 5 V tolerant pins) |
| OLED, 4-digit backpack, gear digit, NeoPixel row | CAD parts `DisplayOLED`, `AdafruitRdig7Seg`, gear digit, NeoPixel sticks; photos | 2.42 in SSD1309 I2C module, Adafruit PID 878, SA15-11SRWA, 32 LEDs total |
| Panel buttons and switches | CAD (3 micro push-buttons, switch panel), photos | button functions, green = launch arm, map switch = wet map |
| Paddles to GCU | blog ("micro-switch ... signals the gear controller") | pass-through J2 -> J3, dash taps at high impedance |
| Outline, display positions | dash.glb | board shape, standoffs, 1.5 mm clearances |
| Power, protection, transceiver, ESD, ALS, SDC sense | none | all parts and values |
| Shift-light RPMs, warning thresholds | none (MCB 2026 uses 8000-9800 / 10000 rpm, 105 degC, 1 bar, 12 V) | same, per gear, in `firmware/dashboard/lib/dash_core/src/dash_config.cpp` |
| Connector pinouts | none | `connectors.yaml` |

## To verify before building

* OLED module pin order (J7) and backpack pin order (J8): the module footprints say "VERIFY PINOUT".
* SA15-11 forward voltage and the segment resistors.
* Standoff lengths, measured on the real panel.
* ETC/BSPD status on CAN: `ETC_STATUS` 0x0B0 is only proposed (`daq/spec/dbc_change_requests/dashboard.md`).

## Regenerating

```
KICAD_SYMBOL_DIR=<KiCad 9 symbols> generator/build.sh       # sch + pcb (place, Freerouting, pour) + exports
generator/build.sh exports                                   # exports and DRC only
```

You need python3 and Docker with the `kicad/kicad:9.0` and `ghcr.io/freerouting/freerouting:latest` images.
A local kicad-cli 9 or `FREEROUTING_JAR` is used instead if present. The source files are:

* `generator/dashboard.py`: the schematic;
* `generator/layout.py`: placement in panel coordinates and the outline;
* `generator/pcb_build.py`: the place, DSN and SES steps.

Freerouting result: 0 unrouted, 0 violations. The board has 155 vias.
