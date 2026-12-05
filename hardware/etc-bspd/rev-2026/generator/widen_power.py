"""Post-route clean-up: widen power tracks that Freerouting necked down.

Freerouting sometimes routes power nets at the 0.15 mm minimum where space is tight.
For each thin segment on the listed nets, try 0.5, 0.4 then 0.3 mm and keep the widest
width that still passes `kicad-cli pcb drc` (errors only). Segments that cannot be widened
without a clearance error stay as they are and are reported.

usage (inside the kicad/kicad:9.0 image): python3 widen_power.py <board.kicad_pcb>
"""
import subprocess
import sys

import pcbnew

NETS = ("+12V", "/+5V_SB", "/+5V_SA", "/+5V_BSPD")
WIDTHS = (0.5, 0.4, 0.3)
TMP = "/tmp/widen_power_trial.kicad_pcb"


def drc_ok(path):
    r = subprocess.run(["kicad-cli", "pcb", "drc", "--severity-error", "--exit-code-violations",
                        "-o", "/tmp/widen_power_drc.rpt", path], capture_output=True)
    return r.returncode == 0


def apply(path, widths):
    b = pcbnew.LoadBoard(path)
    tracks = list(b.GetTracks())
    for i, w in widths.items():
        tracks[i].SetWidth(pcbnew.FromMM(w))
    return b, tracks


def main(path):
    b = pcbnew.LoadBoard(path)
    thin = [i for i, t in enumerate(b.GetTracks())
            if t.GetClass() == "PCB_TRACK" and t.GetNetname() in NETS and t.GetWidth() < pcbnew.FromMM(WIDTHS[-1])]
    kept = {}
    for i in thin:
        for w in WIDTHS:
            trial, _ = apply(path, {**kept, i: w})
            trial.Save(TMP)
            if drc_ok(TMP):
                kept[i] = w
                break
    b, tracks = apply(path, kept)
    b.Save(path)
    left = sum(pcbnew.ToMM(tracks[i].GetLength()) for i in thin if i not in kept)
    print(f"widen_power: {len(kept)}/{len(thin)} thin power segments widened; "
          f"{left:.1f} mm left at minimum width; DRC {'clean' if drc_ok(path) else 'FAILED'}")


if __name__ == "__main__":
    main(sys.argv[1])
