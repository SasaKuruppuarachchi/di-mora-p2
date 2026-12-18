# Mechanical reconstruction: 2026 (CAD and FEA only)

*Nothing on this page has been built or tested. All 2026 numbers are calculated. The 2026 mechanical CAD is not
published; renders only.*

![DI-MORA P2, 2026 reconstruction (render)](img/2026/renders/hero-front34-low.jpg)

## What survived and what is new

| | 2018 original | 2026 reconstruction |
|---|---|---|
| Frame | 4130 tube space frame, exact CAD | bolted and bonded 2 mm aluminium floor shear panels on welded tabs, five tubes with thicker walls, new pickup brackets, rocker joints, damper bridges |
| Engine, drivetrain, pedal box, seat, rack, dash | exact CAD | unchanged |
| Suspension | pushrod front and rear (photos); pickup file lost | all pickups, links, rockers, kinematics, loads |
| Uprights, hubs, brakes | machined aluminium uprights, OZ magnesium wheels (photos); no CAD | uprights, hubs, disc carriers, discs, 7010 bearings; Wilwood GP200 calipers identified from a photo |

Rule: the 2018 parts that passed scrutineering stay as they are. Nothing is welded to or drilled through the main
hoop, the front hoop or their braces. Weak spots found in original parts are recorded, not redesigned.

## Method and pass rules

- Frame: 3D beam model of the 85 tubes of the 2018 frame. Joints, uprights, hubs and carriers: solid models.
- Loads: bump, cornering, braking, acceleration, and abuse cases such as a 25 mm kerb strike at the grip limit.
- Fatigue: severe load mix, 1500 km per season (30 000 corners at 1.6 g, plus stops, bumps and 100 abuse hits),
  full stress reversal at welds. Loads from simulation, not measured.
- Material: 4130 at 360 MPa as welded, from the team's 2018 report. **No certificate.** Plain rule steel would lower
  every factor.

| Check, fixed before the runs | Target |
|---|---|
| Service, yield safety factor | 1.5 |
| Abuse, yield safety factor | 1.25 |
| Fatigue life, new welds | 2 seasons |
| Old 2018 welds next to a new part | not worse than today |
| Every run | reactions balance within 0.5 %, two meshes, all weld toes read, 3 mm from hoops and braces |

## Frame

| Calculated | 2018 frame | 2026 frame |
|---|---|---|
| Torsional stiffness at the wheels | about 940 Nm/deg | about 1100 Nm/deg |
| Lowest tube safety factor, service | 1.84 | 1.99 |
| Lowest tube safety factor, abuse | 2.24 | 2.18 (1.86 with rigid joints); both far above the 1.25 abuse target |

The joints are weaker than the tubes and set the limit. Where plain tabs failed the FEA check, the new joints use
sleeves:

| Lowest value in any joint | Service (1.5) | Abuse (1.25) | Life, seasons (2) |
|---|---|---|---|
| New welds | 1.64 | 1.65 | 2.43 |
| Old 2018 welds | 1.35 | 1.46 | 1.65 |

The old welds below target are no worse than today. The new joints add about 4.2 kg. Not checked on a torsion rig.

## Final-mass re-check

The joint and corner work made the car heavier (316.8 kg with driver, against 303.6 kg when the checks were first
run). Every check was run again at the final mass and with the final springs. All safety factors on this page are
the final-mass values. Three changes came out of it:

- one front pickup bracket reshaped, with its feet turned round the tube (service factor 1.52 to 1.78);
- a 4 mm weld leg instead of 3 mm on the end welds of one rear sleeve (fatigue life 1.97 to 2.77 seasons);
- hubs and front disc carriers swapped every 400 km instead of 500 km.

## Springs and ride height

300 lb/in front and rear at the dampers, with the front ride height raised 3 mm through the pushrod length. They are
chosen for front-wing clearance under hard braking and over bumps. In the worst aero case checked: about 23 mm left
in a full stop at the grip limit (target 10 mm), about 7 mm when braking and cornering together over a 10 mm bump
(target 5 mm). Ride frequencies 4.05 Hz front, 3.86 Hz rear. Calculated.

## Suspension corner

| Part | 2026 design | Result |
|---|---|---|
| Uprights | machined 7075-T6 | service 1.96 / abuse 1.36 front, 1.75 / 2.37 rear |
| Bearings | SKF 7010 pairs (replace the 71910 first drawn) | static factor 3.15-3.45 in a 1.6 g corner (71910: 1.4-1.6; guideline 2) |
| Hubs | 7075, shape D (waist behind a short centring collar); several earlier shapes failed the fatigue check | released with a 400 km life |
| Disc carriers | 6 mm flange, 181 g front, 169 g rear | rear two seasons; front with a 400 km life |
| Wheel sensor boards | on an aluminium adapter plate on each upright | packaged in CAD only |
| Surface | conversion coat and paint; hubs bare | no anodising: hard anodising costs 7075-T6 about 35-40 % of its fatigue strength |

## Life limits and dye checks

| Part | Release | Inspection |
|---|---|---|
| Hubs, front and rear | replace after 400 km of hard track use | dye check at 300 km, bearings off |
| Front disc carriers | replace with the hubs every 400 km | dye check at 300 km, with the hub face under them |
| Rear disc carriers | two seasons | dye check with the hubs at 300 km |

- The hub and front-carrier limits come from fretting on the clamped faces. The fretting factor (2.12, from a
  published 7075-T6 study that could be read only as an abstract) is applied to the local edge stress, which probably
  counts the edge twice. Without the factor the front carrier is far inside its limit; with it, it reaches the limit
  at about 430-460 km. The true value lies in between. The strict value is used and sets the 400 km interval. A
  1500 km season needs four sets.
- Conditions: the hub-to-carrier and hub-to-wheel faces are bare, clean and dry. If a brake test shows the front
  carrier above 130 C, its release is void. Temperature strips go on both front carriers for the first long run.

## Head restraint

The 2026 head restraint has a small notch at each lower outer corner of the pad and chamfered corners on its support
plate, so by calculation the shoulder straps clear it at 230 mm spacing, the widest the rule allows (T 4.5.4). It
still meets the size rule for the head restraint (T 4.7.2), also by calculation, and it is 6 g lighter.

## Mass

CAD estimate, not a weighing: 241.8 kg without driver, with full fuel (4.87 L), oil and coolant; 316.8 kg with a
75 kg driver (209 kg measured at the 2018 scrutineering). The 2026 car adds wings, undertray, diffuser, a second
radiator and an engine cover; the CAD also gained about 3.7 kg of parts the old CAD left out, about 4.4 kg of new
corner parts and about 4.2 kg of new joints. CAD volume times density. Weld metal and brake fluid (together under
1 kg) are not in it.

## Calculated vs tested

| Item | Status |
|---|---|
| 2018 frame, engine, drivetrain, 209 kg, FSUK 2018 results | original, raced |
| All 2026 frame and corner numbers | calculated |
| Impact attenuator foam | shape from a photo; no test data, no crash claim |
| Whole-car fit | not clash-free: the dry-sump pump housing overlaps three frame tubes, already in the 2018 CAD; how the real pump was fitted is unknown |
| Rules check (FS 2018) | against the driver models used for the check, the reconstructed CAD misses three checks by calculation: helmet clearance (T 3.3.1(a)), a template dimension (T 3.3.4(c)) and the shoulder-strap angle to the 2018 harness bar (T 4.5.5: about 21-22° below horizontal, 20° allowed). The real car passed scrutineering in 2018, so its seat padding and driver position differed from those models. The 2018 seat, hoops and harness bar are unchanged |

Not certified for use on a vehicle. The CAD is a design study, not a drawing set to build from.

## Safety note

The 2018 car should not be driven again before its old welds have been dye checked. With 2018 loads and bare welds,
three original wishbone nodes (rear lower rear, front lower front, rear upper front) may already have used up their
fatigue life in the car's 300 km: estimated 190-790 km on the average curve, 75-315 km on the lower bound. A crack is
possible, not proven. Check both sides, measure the weld legs, confirm the steel, and have the 2018 wheels checked by
their maker before the car runs.

One more original weld joins the dye checks: the front-hoop foot weld next to the new front lower rear pickup
bracket. Its calculated life is just over two seasons with a 2.5 mm weld leg and short of that with a 2.0 mm leg, so
its leg is measured before the bracket goes on, and it is included in the hubs' 300 km dye check.
