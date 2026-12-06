"""Post-route clean-up: widen the current-carrying tracks where DRC allows.

* Power nets (class 0.5 mm): the route stage lets Freerouting neck them down to 0.3 mm
  (--router.neck_width_um=300) where 0.5 mm does not fit. Each power segment narrower than 0.5 mm gets 0.5,
  else 0.4 mm.
* Shutdown-circuit nets (class 1.5 mm, 5 A design limit per J6 pin): each segment gets 2.8 mm (IPC-2221, 1 oz,
  10 K rise for 5 A), else 2.4, else 2.0 mm.
Each trial width is kept only if `kicad-cli pcb drc` (errors only) still passes; segments that cannot be widened
keep their routed width and are reported.

usage (inside the kicad/kicad:9.0 image): python3 widen_power.py <board.kicad_pcb>
"""
import os
import subprocess
import sys
import tempfile

import pcbnew

POWER = ("+12V", "+5V", "+3V3", "/+12V_IN", "/12V_F", "/12V_PROT", "/+5V_BSPD", "/+5V_SA", "/+5V_SB", "/VIN_T32",
         "/K1_COIL", "/K2_COIL")
SDC = ("/SDC_IN", "/SDC_MID", "/SDC_OUT")
TARGET = {**{n: (0.5, 0.4) for n in POWER}, **{n: (2.8, 2.4, 2.0) for n in SDC}}   # trial widths, widest first
WORK = tempfile.mkdtemp(prefix="widen_power_")
TMP = os.path.join(WORK, "trial.kicad_pcb")
RPT = os.path.join(WORK, "drc.rpt")


def drc_ok(path, unconnected=True):
    """no DRC errors; with unconnected=True also no unconnected items (the trial boards have no pours, so
    their GND pads are reported unconnected and only the violation count is checked)"""
    subprocess.run(["kicad-cli", "pcb", "drc", "--severity-error", "-o", RPT, path],
                   capture_output=True)
    rpt = open(RPT).read()
    ok = "** Found 0 DRC violations **" in rpt
    return ok and (not unconnected or "** Found 0 unconnected pads **" in rpt)


def apply(path, widths, pours=True):
    """board with the given track widths; pours=False empties the copper pours (trial boards: the pours are
    refilled around the final widths, so they must not block a trial)"""
    b = pcbnew.LoadBoard(path)
    tracks = list(b.GetTracks())
    for i, w in widths.items():
        tracks[i].SetWidth(pcbnew.FromMM(w))
    if not pours:
        for z in b.Zones():
            if not z.GetIsRuleArea():
                z.UnFill()
    return b, tracks


def main(path):
    b = pcbnew.LoadBoard(path)
    tracks = list(b.GetTracks())
    thin = [i for i, t in enumerate(tracks)
            if t.GetClass() == "PCB_TRACK" and t.GetNetname() in TARGET
            and t.GetWidth() < pcbnew.FromMM(TARGET[t.GetNetname()][0]) - 1]
    kept = {}
    for i in thin:
        for w in TARGET[tracks[i].GetNetname()]:
            if pcbnew.FromMM(w) <= tracks[i].GetWidth():
                break
            trial, _ = apply(path, {**kept, i: w}, pours=False)
            trial.Save(TMP)
            if drc_ok(TMP, unconnected=False):
                kept[i] = w
                break
    b, tracks = apply(path, kept)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())      # the GND pours follow the wider tracks
    b.Save(path)
    for grp, nets in (("power", POWER), ("SDC", SDC)):
        idx = [i for i in thin if tracks[i].GetNetname() in nets]
        ok = [i for i in idx if i in kept and kept[i] == TARGET[tracks[i].GetNetname()][0]]
        left = sum(pcbnew.ToMM(tracks[i].GetLength()) for i in idx if i not in ok)
        print(f"widen_power: {grp}: {len(kept.keys() & set(idx))}/{len(idx)} segments widened, {len(ok)} to the "
              f"full target; {left:.1f} mm below target")
    print(f"widen_power: DRC {'clean' if drc_ok(path) else 'FAILED'}")


if __name__ == "__main__":
    main(sys.argv[1])
