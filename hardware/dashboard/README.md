# Dashboard PCB (2026 reconstruction)

> **This is not the 2018 board.** The schematic, PCB and firmware sources of the DI-MORA P2 dashboard
> (Team SHARK Racing, 2017-18) are lost. What survives is the dash CAD (`Dash.SLDASM`, kept private),
> photos, the TSR report (Fig. 13: the dash is a CAN1 node) and the blog. Everything here was rebuilt in 2026
> from those sources. Where a 2018 fact was not available, the value is a 2026 assumption, and the
> provenance table below says which is which. Each schematic symbol also has a `Provenance` field (it is in
> the BOM).

| | |
|---|---|
| Schematic | `dashboard.kicad_sch`, PDF: `exports/dashboard-schematic.pdf`. ERC: **0 errors, 0 warnings** |
| PCB | `dashboard.kicad_pcb`: 2 layers, 1 oz, 181 x 73.6 mm, routed by Freerouting (owner-approved), GND pour on both layers. DRC with schematic parity: **0 violations, 0 unconnected, 0 parity issues** (`exports/dashboard-drc.rpt`) |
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
and the shift-light colours never use full white. The J6 output has its own 1.5 A PTC (Littelfuse
1812L150/12DR, 12 V). The input PTC is a Littelfuse 1812L260/16DR (2.6 A hold, 5 A trip, 16 V). Littelfuse lists no 2 A part rated
16 V: the 1812L200 is obsolete and the 1812L200/12 is rated only 12 V, so the next size up is used; the 3 A
harness fuse F08 upstream protects the feed wire. 16 V is above the 14.4 V charging voltage, but a load dump is clamped only after the PTC (SMBJ20A), so the PTC is not
rated for it. The buck inductor is a Bourns SRP7028A-100M: Isat 6.0 A (20 % inductance drop), Irms 3.5 A
(40 K rise), against a 3 A converter limit.

**Gear digit.** SA15-11SRWA (1.5 in, common anode, 2 LED chips in series per segment, 1 for the DP). The
segments run from 12 V through a P-FET anode switch (PWM = brightness), with 560R per segment (680R for DP)
into a ULN2803A. Kingbright datasheet: Vf 3.6 V typ / 4.6 V max per segment and 1.8 V typ / 2.3 V max for the
DP at 10 mA, 30 mA DC maximum. With 0.8 V across the ULN2803A that gives 13.6 mA per segment (13.8 mA DP) at
12 V and 17.9 mA (17.4 mA) at 14.4 V. The earlier 270R/510R values assumed 4 chips (7.4 V) per segment and
would have driven 37 mA at 14.4 V, above the 30 mA rating. Farnell and RS list the SA15-11SRWA as no longer
stocked; any 1.5 in common-anode digit with 2 chips per segment and the same pinout fits.

**5 V I/O.** Teensy 3.5 digital pins are 5 V tolerant. The backpack I2C is pulled up to 5 V, and the
switch pull-ups go to +5V. The OLED runs on its own 3.3 V I2C bus (Wire1). Analog inputs (VBAT, clutch, SDC,
ALS) are divided down or clamped to 3.3 V.

## Current and track widths

1 oz (35 um) outer copper (the Gerber job file says 0.035 mm). Required width = IPC-2221 external layer,
10 K rise, I = 0.048 dT^0.44 A^0.725. Narrowest = narrowest routed track of the net (pcbnew, after
routing; segments shorter than 0.2 mm at pads ignored). GND is a pour on both layers.

| Net | Worst-case current | IPC-2221 width, 10 K | Narrowest track | OK |
|---|---|---|---|---|
| +5V | 2.4 A (32 NeoPixels full white + displays + Teensy) | 1.00 mm | 1.0 mm (7 mm of 494 mm), 1.2 mm elsewhere | yes |
| BUCK_SW | 2.4 A (inductor current) | 1.00 mm | 1.2 mm | yes |
| +5V_EXT (J6) | 1.44 A (24 NeoPixels) | 0.48 mm | 1.0 mm | yes |
| +12V_IN, 12V_F, +12V | 1.6 A at 10 V (1.1 A at 12 V) | 0.57 mm | 1.0 mm | yes |
| +3V3 | 0.1 A | < 0.1 mm | 0.5 mm | yes |
| VIN_T35 | 0.25 A | < 0.1 mm | 0.5 mm | yes |
| GEAR_CA | 8 x 18 mA = 0.15 A | < 0.1 mm | 0.5 mm | yes |

Before this revision +5V was 1.0 mm (exactly the 10 K width for 2.4 A) and Freerouting had necked parts of
+12V and +5V to 0.5-0.6 mm. Now +5V and BUCK_SW are a 1.2 mm class, and the route stage limits necking to
1.0 mm (`--router.neck_width_um=1000`), so no power track is narrower than 1.0 mm.

The route is deterministic: the DSN is put in a canonical order (`generator/dsn_canon.py`, KiCad exports it
in random UUID order), and Freerouting runs single-threaded with a fixed pass count from a pinned image. Two
`build.sh pcb` runs in separate copies gave the same copper (SHA-256 over the sorted track and via list:
`f985919c8f03d7c8e7ddac2f7976346eb396fe61fed63cff71ed7c352e6c8881`, 1922 tracks + vias), which is the
committed board.

## Board outline and mounting

Source: the dash mesh recovered from the 2018 CAD (Dash.SLDASM, Jan 2018; the CAD is kept private and is not in
the repository, render in [`../../cad/renders/sub_dash.png`](../../cad/renders/sub_dash.png)). Its meshes were read with a small GLB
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
| OLED, 4-digit backpack, gear digit, NeoPixel row | CAD parts `DisplayOLED`, `AdafruitRdig7Seg`, gear digit, NeoPixel sticks; photos | 2.42 in SSD1309 I2C module (generic, unverified), Adafruit PID 878 (checked, see Sources), SA15-11SRWA (checked), 32 LEDs total |
| Panel buttons and switches | CAD (3 micro push-buttons, switch panel), photos | button functions, green = launch arm, map switch = wet map |
| Paddles to GCU | blog ("micro-switch ... signals the gear controller") | pass-through J2 -> J3, dash taps at high impedance |
| Outline, display positions | dash.glb | board shape, standoffs, 1.5 mm clearances |
| Power, protection, transceiver, ESD, ALS, SDC sense | none | all parts and values |
| Shift-light RPMs, warning thresholds | none (MCB 2026 uses 8000-9800 / 10000 rpm, 105 degC, 1 bar, 12 V) | same, per gear, in `firmware/dashboard/lib/dash_core/src/dash_config.cpp` |
| Connector pinouts | none | `connectors.yaml` |

## Sources for the module parts

Checked on 2026-12-06 against public manufacturer pages and datasheets.

| Part | What was checked | Result | Source |
|---|---|---|---|
| F1 input PTC | 1812L ratings, part number, status | 1812L200/24MR and 1812L200/16 do not exist; 1812L200 (8 V) is obsolete and 1812L200/12 is rated 12 V, below the 14.4 V charging voltage. Now 1812L260/16DR: Active, 2.6 A hold, 5 A trip, 16 V, 100 A, R1max 0.05 ohm (checked on littelfuse.com, Dec 2026) | https://www.littelfuse.com/products/fuses-overcurrent-protection/polyswitch-resettable-pptc-devices/surface-mount-polyswitch-resettable-pptc-devices/1812l/1812l260-16 ; Littelfuse 1812L datasheet https://www.littelfuse.com/assetdocs/resettable-ptcs-1812l-datasheet?assetguid=CA5C80CB-504E-4A8A-8E74-0107520A1717 |
| F2 J6 output PTC | part number, status | 1812L150/12**DR** (the earlier "GR" suffix does not exist): Active, 1.5 A hold, 3.0 A trip, 12 V, 100 A (12 V is enough on the 5 V rail) | same datasheet; https://www.digikey.com/en/products/result?keywords=1812L150 |
| L1 buck inductor | Isat, Irms, DCR | SRP7028A-100M: 10 uH, Isat 6.0 A (-20 % L), Irms 3.5 A (+40 K), DCR 75 mOhm typ / 85 mOhm max. Value field "10uH 6A" | https://www.bourns.com/docs/Product-Datasheets/SRP7028A.pdf |
| U4 gear digit | Vf, chips per segment, max current | 2 chips per segment, Vf 3.6 V typ / 4.6 V max; DP 1 chip, 1.8 / 2.3 V (at 10 mA); 30 mA DC. Resistors changed 270R/510R -> 560R/680R | https://www.kingbrightusa.com/images/catalog/SPEC/SA15-11SRWA.pdf |
| J8 Adafruit PID 878 backpack | pins, outline, header position | 4 pins (+ - D C; no IO pin, unlike the 1.2 in backpack), unchanged on the 2022 STEMMA QT revision. Board 50.04 x 26.67 mm, header 1.905 mm below the top edge, 0.254 mm off centre, 4 holes (2.0 mm) 3.18 mm / 1.905 mm from the edges. The footprint was 5 pins with a guessed outline; now from the Eagle file, mirrored to the display side | https://www.adafruit.com/product/878 ; https://learn.adafruit.com/adafruit-led-backpack/0-dot-56-seven-segment-backpack-assembly ; https://github.com/adafruit/Adafruit-LED-Backpacks (`Adafruit 0.56 7-Segment QT.brd`) |
| J7 2.42 in OLED module | pins, outline | **Still VERIFY.** The generic 7-pin SSD1309 modules have no manufacturer datasheet or drawing; listings disagree on the size (71 x 43.5 and 63 x 42.4 mm). The one documented module, Waveshare 2.42inch OLED Module (SKU 25742), does not match this footprint: VCC GND DIN CLK CS DC RES on a right-angle header at a short edge, PCB 61.5 x 39.5 mm, 4x M2.5 at 55.5 x 32.5 mm; I2C by moving two 0R links, DC low = 0x3C. Using it needs a cable or a new footprint | https://www.waveshare.net/wiki/2.42inch_OLED_Module ; drawing https://www.waveshare.net/w/upload/e/e8/2_42inch_oled_module-sku25742.pdf |

## To verify before building

* OLED module (J7): pin order, outline and header position of the module you buy (no public drawing exists
  for the generic modules; see the table above). The footprint's F.Fab layer says "VERIFY PINOUT".
* Standoff lengths, measured on the real panel.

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
