# Aero and cooling: 2026 reconstruction (CFD only)

*The 2018 car raced at FSUK 2018 without wings. Everything on this page is a 2026 design, tested in simulation
only. All figures are at 60 km/h.*

![Air speed on the centreline, final car, 60 km/h (CFD)](img/2026/cfd/centreline-speed.png)

*Air speed on the centreline, final car, 60 km/h (CFD).*

## What was modelled

Two-element front and rear wings, a full-length undertray at least 54.5 mm above the ground (the 3 mm higher front
ride height raises only its front end) with a 10 degree diffuser, an engine cover with a low roof, and two radiators
in the sidepods with shrouds and puller fans.

Rule for every aero part: it stays only if full-car CFD shows a real gain.

## Method

| | |
|---|---|
| Solver | OpenFOAM, simpleFoam, steady RANS, k-omega SST |
| Domain | whole car, no symmetry plane (radiators and exhaust are not symmetric); moving ground, rotating wheels |
| Radiators | porous zones; fans as a momentum source (fans on) |
| Mesh | 30.8 M cells (final level) and 21.4 M cells (one level coarser) for the mesh check; wing surfaces resolved to y+ about 1-2 |
| Averaging | the steady solver swings slowly; every figure is a mean over whole swings of the front share |
| Not tested | turbulence model and wall treatment (one each); no wind tunnel, no track data |

Before the final runs, the CFD surface was compared with the CAD. That check found the nose underside closed up to
42 mm too low, missing firewall plates, hoses and hoop bends, louvre slots closed by the skin thickening, and
250-485 cm² per side open around each radiator. All earlier absolute numbers were withdrawn, and the final runs use
one complete geometry.

## Final numbers

| 60 km/h, final mesh | Before trim (front flaps -3 deg) | Final (front flaps at the CAD design angle, rear flap +3 deg) |
|---|---|---|
| Downforce | 264.5 N | 273 ± 6 N |
| Drag | 197 N | 200 ± 3 N |
| L/D | 1.34 | 1.36 |
| Front-axle share | 45.1 % | 48.5 ± 0.9 % |

The mesh range of the balance is 1.2-1.7 points, so a balance change smaller than that is not significant. ± is half
the peak-to-peak swing, not a 95 % range. The final front flap angle is 0 deg from as-built, the CAD design angle
(chord 26.27 deg); the rear flap is +3 deg from as-built. Downforce at 120 km/h, scaled with speed squared: about
1090 N.

## Diffuser: kept

Same car twice on the same (coarser) mesh: with the ramp, strakes and endplates, and with the undertray ending flat
at the ramp start. Pass rule, fixed before the runs: gain minus both uncertainties at least 20 N, and L/D not lower.

| 60 km/h, same mesh | With diffuser | Flat floor |
|---|---|---|
| Downforce | 268.4 N | 231.7 N |
| Drag | 198.5 N | 195.8 N |
| L/D | 1.35 | 1.18 |
| Front-axle share | 46.3 % | 51.9 % |

- Gain +36.9 N for +2.8 N of drag. Minus 5.0 N averaging and 3.9 N mesh allowance: 27.9 N, a pass. The later part of
  both runs gives 25.1 N, also a pass.
- The diffuser moves the balance 5.5 points rearward. It weighs 3.15 kg: at 60 km/h its gain after uncertainties
  (27.9 N) is about equal to its own weight (31 N). The case for it is L/D and speed, since downforce grows with speed
  squared and mass does not.
- A small notch in the endplates for the wishbone legs is not in the CFD; it could lower the gain by at most 1.5 N.
- An earlier comparison gave +50.9 N, but its two sides had different floors (a 21 mm blunt edge against an old floor
  box). It is replaced by this one.

![Pressure under the car, 60 km/h. Top: with the diffuser. Bottom: flat floor](img/2026/cfd/underside-diffuser-ab.png)

*Pressure under the car, 60 km/h (CFD). Top: with the diffuser. Bottom: flat floor. Same colour scale; blue is
suction.*

## Balance trim

Target 48 ± 1 % front. 45.1 % misses it by more than the mesh range, so the front flaps were run at 0 deg against
-3 deg on the final mesh. Rule, fixed before the result: inside 47-49 %, that angle is final; otherwise interpolate
between -3 and 0 deg. The run gave 48.5 %, inside the band, so the front flaps stay at the CAD design angle (0 deg
from as-built, chord 26.27 deg). Slope: about 1.2 points of front share per degree of flap. No fans-off run was made;
the balance and cooling rest on the fans-on run.

![Pressure under the final car, 60 km/h (CFD; blue is suction)](img/2026/cfd/floor-pressure.png)

*Pressure under the final car, 60 km/h (CFD; blue is suction).*

## Lessons

- **The front wing mesh decides the balance.** A coarse mesh at the flap gap hid the flow separation; the resolved
  mesh showed it and changed the balance. Two earlier trims had been tuned against the coarse result. Found on an
  earlier, incomplete geometry, two meshes of the same car.
- **Compare the CFD surface with the CAD before spending solver time.**
- **An A/B is only as fair as its two sides** (diffuser, above).
- **Fix the pass rule before the run.**

## Cooling

The 2018 car had one radiator, in the right pod. The 2026 design has two identical cores in parallel, with shrouds,
225 mm puller fans and chopped pod tails. Design heat to the coolant: about 12 kW at endurance pace.

| 54 km/h, 35 C air | Heat rejected |
|---|---|
| Coolant 100 C | about 10.7 kW (about 25 % more core air needed for 12 kW) |
| Coolant 110 C, 1.3 bar cap | 12.4 kW |

- **Specification: 1.3 bar cap.** 12 kW then holds up to about 37 C air; a 10 % reserve (13.2 kW) up to about 31 C.
- The diffuser does not change the core flow.
- **Next step for hot events, not built:** turning vanes ahead of the cores and behind the fans (hand estimate
  +5-8 % flow, about 0.25 kg), or fan changes. Not yet shown in CFD.
- All cooling figures are from the fans-on run; no fans-off run was made.

## Limits

Absolute forces depend on the turbulence model and wall treatment, which were not varied. Differences between runs on
the same mesh are more reliable than absolute values. One pitch point was run: with the front axle 30 mm lower (about
1 deg nose down) the front axle gains about 29 N, the rear loses about 12 N, and the front share rises to about 56 %.
There is no heave or yaw sweep. No lap simulation shows the net value of the aero at FSUK speeds.
