"""IPC-2221 external-layer trace width for the GCU high-current nets.

    I = k * dT^0.44 * A^0.725      (A in mil^2, k = 0.048 for external layers)

Prints the minimum width for the currents that matter on this board, in 1 oz and 2 oz copper, for a 10 K, 20 K
and 40 K temperature rise.
The solenoid current is a pulse (tens of ms), so the steady-state formula is conservative; the
rows marked 'fault' size the 48 V path for a coil left on until the 15 A fuse or the firmware
thermal model stops it.  usage: python3 -I ipc2221.py
"""
K_EXT = 0.048
MIL = 0.0254            # mm per mil
OZ_MIL = 1.378          # 1 oz/ft^2 copper thickness in mil (35 um)


def width_mm(i_a, dt_k=20.0, oz=2.0):
    area_mil2 = (i_a / (K_EXT * dt_k ** 0.44)) ** (1 / 0.725)
    return area_mil2 / (OZ_MIL * oz) * MIL


CASES = [
    ("coil pulse, Al coil cold, 48 V (7.7 A)", 7.7),
    ("coil pulse, Cu coil, 48 V (12.5 A)", 12.5),
    ("fault: stuck-on until the 15 A fuse", 15.0),
    ("48 V input, clutch PWM + gear pulse (12 A)", 12.0),
    ("RMS, hard shifting, 3 A", 3.0),
]

if __name__ == "__main__":
    print(f"{'case':46s} {'I (A)':>6s} {'1 oz, 20 K':>11s} {'2 oz, 10 K':>11s} {'2 oz, 20 K':>11s} {'2 oz, 40 K':>11s}")
    for name, i in CASES:
        print(f"{name:46s} {i:6.1f} {width_mm(i, 20, 1):9.2f}mm {width_mm(i, 10, 2):9.2f}mm "
              f"{width_mm(i, 20, 2):9.2f}mm {width_mm(i, 40, 2):9.2f}mm")
    print("\nBoard: 2 oz outer copper; 3.0 mm tracks for +48V/COIL_x, 2.5 mm for SW_x/CL_x and the COIL_x neck,"
          " 1.95 mm leads onto the ACS724 pads, plus PGND pours on both layers.")
