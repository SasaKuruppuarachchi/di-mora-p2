#!/usr/bin/env python3
"""DI-MORA P2 gear/clutch solenoid: coil calculator (2018 hand calc, copper vs aluminium).

The 2018 first-iteration coil design ("Table 5 Coil properties Calculation" in the
2018 electrical-system report) was a small spreadsheet. Its wire resistance per metre,
R' = 0.0333 ohm/m for 0.812 mm wire, is the value for COPPER AWG 20. The coils that were
actually wound for the car used ALUMINIUM wire. This script:

  1. reproduces the 2018 spreadsheet exactly (copper), and checks it against the
     recorded numbers;
  2. recomputes the same coil (same bobbin, same 0.812 mm wire, same 760 turns) in
     aluminium: resistance, inductance, time constant, current, ampere-turns and an
     estimate of force, at the 43.3 V drive voltage and at the 490 W design power;
  3. lists a few aluminium wire sizes that would recover the copper ampere-turns
     at 43 V, with the bigger coil and the mass saving that results.

How each 2018 quantity is computed (all reproduced to the digits recorded in 2018):

  turns per layer   N/n   = l_coil / d_wire
  layers            n     = N / (N/n)
  outer radius      R2    = R1 + n * d_wire
  wire length       l     = N * 2*pi * (R1 + R2) / 2
  resistance        R     = R' * l
  current           I     = sqrt(P_loss / R)       (P_loss = 490 W was the design input)
  voltage           V     = I * R
  ampere-turns      NI    = N * I
  time constant     tau   = L / R

Two numbers in the table were NOT computed by the spreadsheet and are carried over
as recorded: L = 78.684 mH and F = 299 N. No closed-form air-core formula reproduces
78.684 mH (a Wheeler multilayer estimate gives about 16 mH, so the recorded value
presumably includes the iron plunger and shield, i.e. came from the magnetic model).
Inductance depends on geometry and turns, not on the conductor metal, so the same
L is used for the aluminium coil of the same geometry. Force is scaled with (NI)^2,
which holds for an unsaturated magnetic circuit; near saturation the real loss of
force is smaller than this estimate. Treat the aluminium forces as first-order
estimates, not as Maxwell results.

Usage:
  python3 -I coil_calc.py            # human-readable report
  python3 -I coil_calc.py --json     # machine-readable

Standard library only. MIT licence (see LICENSES/MIT.txt at the repository root).
"""
import argparse
import json
import math

# --- 2018 inputs (Table 5) --------------------------------------------------------
D_WIRE_MM = 0.812        # AWG 20
R_PRIME_CU_2018 = 0.0333  # ohm/m, copper AWG 20 (value used in 2018)
R1_MM = 18.5             # coil inner radius
N_TURNS = 760
L_COIL_MM = 45.0         # coil (bobbin) length
P_LOSS_W = 490.0         # design power during a shift pulse
L_2018_MH = 78.684       # recorded, not derived (see docstring)
F_2018_N = 299.0         # recorded, not derived (see docstring)

# Recorded outputs, used for the reproduction check
RECORDED_2018 = {
    'turns_per_layer': 55.41872, 'layers': 13.71378, 'r2_mm': 29.63559,
    'build_mm': 11.13559, 'wire_length_m': 114.929, 'resistance_ohm': 3.827137,
    'current_a': 11.31517, 'voltage_v': 43.3047, 'ampere_turns': 8599.529,
    'tau_ms': 20.5595,
}

# --- material data at 20 C ------------------------------------------------------
RHO = {'copper': 1.724e-8, 'aluminium': 2.826e-8}   # ohm*m (IACS annealed Cu; EC-grade 1350 Al, 61 % IACS)
DENSITY = {'copper': 8.96, 'aluminium': 2.70}        # g/cm^3
ALPHA = {'copper': 0.00393, 'aluminium': 0.00403}    # 1/K, temperature coefficient of resistance
AWG_MM = {20: 0.812, 19: 0.912, 18: 1.024, 17: 1.150}


def r_prime(material, d_mm):
    """Resistance per metre. Copper AWG 20 uses the 2018 table value so the
    reproduction is exact; everything else is scaled from it by resistivity and area."""
    area_ratio = (D_WIRE_MM / d_mm) ** 2
    return R_PRIME_CU_2018 * (RHO[material] / RHO['copper']) * area_ratio


def wheeler_uh(n_turns, r1_mm, r2_mm, length_mm):
    """Wheeler's multilayer air-core estimate, microhenries (inch form)."""
    a = (r1_mm + r2_mm) / 2 / 25.4
    b = length_mm / 25.4
    c = (r2_mm - r1_mm) / 25.4
    return 0.8 * a * a * n_turns ** 2 / (6 * a + 9 * b + 10 * c)


def geometry(d_mm, n_turns=N_TURNS, r1_mm=R1_MM, l_coil_mm=L_COIL_MM):
    tpl = l_coil_mm / d_mm
    layers = n_turns / tpl
    r2 = r1_mm + layers * d_mm
    wire_m = n_turns * 2 * math.pi * (r1_mm + r2) / 2 / 1000.0
    return {'d_wire_mm': d_mm, 'turns': n_turns, 'turns_per_layer': tpl, 'layers': layers,
            'r1_mm': r1_mm, 'r2_mm': r2, 'build_mm': r2 - r1_mm, 'l_coil_mm': l_coil_mm,
            'wire_length_m': wire_m}


def coil(material, d_mm, *, voltage=None, power=None, n_turns=N_TURNS):
    """Electrical figures for a coil driven at a given voltage OR at a given power."""
    g = geometry(d_mm, n_turns)
    rp = r_prime(material, d_mm)
    r = rp * g['wire_length_m']
    if power is not None:
        i = math.sqrt(power / r)
        v = i * r
    else:
        v = voltage
        i = v / r
    ni = n_turns * i
    # Inductance: the 2018 value for the 2018 geometry; other geometries are scaled
    # by the ratio of Wheeler estimates (conductor metal does not change L).
    g0 = geometry(D_WIRE_MM)
    l_mh = L_2018_MH * wheeler_uh(n_turns, g['r1_mm'], g['r2_mm'], g['l_coil_mm']) / \
        wheeler_uh(N_TURNS, g0['r1_mm'], g0['r2_mm'], g0['l_coil_mm'])
    area_cm2 = math.pi * (d_mm / 20.0) ** 2
    mass_g = area_cm2 * g['wire_length_m'] * 100.0 * DENSITY[material]
    out = dict(g)
    out.update({
        'material': material, 'r_prime_ohm_per_m': rp, 'resistance_ohm': r,
        'resistance_hot_100c_ohm': r * (1 + ALPHA[material] * 80),
        'voltage_v': v, 'current_a': i, 'power_w': v * i, 'ampere_turns': ni,
        'inductance_mh': l_mh, 'tau_ms': l_mh / r,
        'force_est_n': F_2018_N * (ni / RECORDED_2018['ampere_turns']) ** 2,
        'wire_mass_g': mass_g,
    })
    return out


def check_reproduction(c):
    """Each computed value must round to the 2018 value at the precision it was recorded."""
    ok = True
    lines = []
    for k, ref in RECORDED_2018.items():
        val = c[k]
        decimals = len(repr(ref).split('.')[1]) if '.' in repr(ref) else 0
        good = abs(val - ref) <= 0.5 * 10 ** -decimals + 1e-12
        ok &= good
        lines.append(f'  {k:16s} computed {val:12.6f}   2018 {ref:12.6f}   {"ok" if good else "DIFFERS"}')
    return ok, lines


def report():
    cases = []
    cu = coil('copper', D_WIRE_MM, power=P_LOSS_W)
    cases.append(('2018 hand calc (copper AWG 20, 490 W design point)', cu))
    v0 = cu['voltage_v']
    cases.append(('Same coil in aluminium, same 43.3 V drive', coil('aluminium', D_WIRE_MM, voltage=v0)))
    cases.append(('Same coil in aluminium, same 490 W', coil('aluminium', D_WIRE_MM, power=P_LOSS_W)))
    for awg in (19, 18, 17):
        cases.append((f'Aluminium AWG {awg} ({AWG_MM[awg]} mm), 760 turns, 43.3 V, same bobbin length',
                      coil('aluminium', AWG_MM[awg], voltage=v0)))
    return cu, cases


def fmt(c):
    return (f"    wire {c['d_wire_mm']:.3f} mm {c['material']}, {c['turns']} turns, "
            f"{c['layers']:.2f} layers, R2 {c['r2_mm']:.2f} mm, wire {c['wire_length_m']:.1f} m, "
            f"bare-wire mass {c['wire_mass_g']:.0f} g\n"
            f"    R {c['resistance_ohm']:.3f} ohm (about {c['resistance_hot_100c_ohm']:.2f} ohm at 100 C), "
            f"L {c['inductance_mh']:.1f} mH, tau = L/R {c['tau_ms']:.1f} ms\n"
            f"    {c['voltage_v']:.1f} V, {c['current_a']:.2f} A, {c['power_w']:.0f} W, "
            f"{c['ampere_turns']:.0f} ampere-turns, force about {c['force_est_n']:.0f} N")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--json', action='store_true', help='print JSON instead of text')
    args = ap.parse_args()
    cu, cases = report()
    ok, lines = check_reproduction(cu)
    if args.json:
        print(json.dumps({'reproduces_2018_table': ok, 'cases': [{'case': n, **c} for n, c in cases]}, indent=2))
        return
    print('Reproduction of the 2018 table (copper):')
    print('\n'.join(lines))
    print(f"  L = {L_2018_MH} mH and F = {F_2018_N} N are carried over as recorded in 2018.")
    print('  RESULT:', 'matches the 2018 table' if ok else 'DOES NOT match the 2018 table')
    print()
    for name, c in cases:
        print(name)
        print(fmt(c))
        print()
    print('Notes: forces for aluminium are (NI)^2-scaled from the 2018 299 N figure (linear magnetic\n'
          'circuit); L for other geometries is scaled by Wheeler air-core ratios. Masses are bare\n'
          'conductor only (no enamel, bobbin or housing).')


if __name__ == '__main__':
    main()
