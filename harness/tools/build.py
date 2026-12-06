#!/usr/bin/env python3
"""Generate the WireViz YAML files and the calculation tables of the DI-MORA P2 harness.

  python3 -I harness/tools/build.py        (run from anywhere; writes into harness/)

Outputs
  wireviz/<harness>.yml               WireViz 0.4 input (rendered by tools/build.sh)
  fuse-relay-box/connectors.yaml      fuse/relay box treated as a board (for check.py)
  ecu/haltech-elite-1500.yaml         ECU pins used (from tools/fusebox.py)
  calc/wire-gauge.tsv                 every power-carrying cable: current, fuse, ampacity, drop
  calc/branch-lengths.tsv             every cable: route, Manhattan length, cut length
"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yaml  # noqa: E402

import defs  # noqa: E402
import fusebox  # noqa: E402
from geometry import LOC  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# AWG: (resistance mOhm/m at 20 C, design ampacity A). Ampacity = 2026 design value: about 60 % of the
# single-wire free-air rating of 150 C ETFE wire, for bundles of up to ~15 wires at 60 C ambient.
AWG = {4: (0.82, 100), 6: (1.30, 75), 8: (2.06, 55), 10: (3.28, 40), 12: (5.21, 30), 14: (8.28, 22),
       16: (13.2, 17), 18: (21.0, 13), 20: (33.3, 10), 22: (52.9, 7), 24: (84.2, 4.5), 26: (134.0, 3), 28: (213.0, 1.5)}
TEMP_FACTOR = 1.16  # copper at 60 C vs 20 C
VNOM = 12.0
DROP_LIMIT = 0.03   # 3 % of 12 V for loads
DROP_LIMIT_START = 0.05


class Dumper(yaml.SafeDumper):
    pass


def _str(d, s):
    return d.represent_scalar("tag:yaml.org,2002:str", s, style='"' if re.search(r"[:#\[\]{},&*!|>'\"%@`]|^[-?+ ]|^$", s) else None)


Dumper.add_representer(str, _str)


def awg_of(c):
    m = re.match(r"(\d+) AWG", c["gauge"])
    return int(m.group(1)) if m else None


def fuse_of(circuit):
    if not circuit:
        return None
    m = re.search(r"(\d+(?:\.\d+)?) A", circuit)
    return float(m.group(1)) if m else None


def validate(h):
    errs = []
    for i, cs in enumerate(h.connections):
        names = [list(x.keys())[0] for x in cs]
        for j, n in enumerate(names):
            want_cable = j % 2 == 1
            if want_cable and n not in h.cables:
                errs.append("%s set %d: %s should be a cable" % (h.name, i, n))
            if not want_cable and n not in h.connectors:
                errs.append("%s set %d: %s should be a connector" % (h.name, i, n))
        sizes = [len(list(x.values())[0]) for x in cs]
        if len(set(sizes)) != 1:
            errs.append("%s set %d: pin/wire count mismatch %s" % (h.name, i, cs))
        for x in cs:
            (n, items), = x.items()
            if n in h.connectors:
                for p in items:
                    if p not in h.connectors[n]["pins"]:
                        errs.append("%s set %d: %s has no pin %r" % (h.name, i, n, p))
            elif n in h.cables:
                nw = len(h.cables[n]["colors"])
                for w in items:
                    if w != "s" and not (isinstance(w, int) and 1 <= w <= nw):
                        errs.append("%s set %d: %s has no wire %r" % (h.name, i, n, w))
                    if w == "s" and not h.cables[n].get("shield"):
                        errs.append("%s set %d: %s has no shield" % (h.name, i, n))
    for k, c in h.connectors.items():
        if c["_loc"] not in LOC:
            errs.append("%s: %s location %s unknown" % (h.name, k, c["_loc"]))
    return errs


def html_safe(x):
    """WireViz 0.4 puts notes/types into graphviz HTML labels without escaping."""
    if isinstance(x, str):
        for a, b in (("->", "\u2192"), ("<=", "\u2264"), (">=", "\u2265"), ("<", "\u2264"), (">", "\u2265"), ("&", "+")):
            x = x.replace(a, b)
        return x
    if isinstance(x, list):
        return [html_safe(v) for v in x]
    if isinstance(x, dict):
        return {k: html_safe(v) for k, v in x.items()}
    return x


def emit(h):
    conns, cabs, cmeta, cloc = {}, {}, {}, {}
    for k, c in h.connectors.items():
        d = {kk: vv for kk, vv in c.items() if not kk.startswith("_")}
        if d.get("style") == "simple":
            d.pop("pins", None)
            d["pincount"] = 1
            d["pinlabels"] = c["pinlabels"]
            d.pop("pinlabels")
            d["type"] = "Splice " + c["pinlabels"][0]
        conns[k] = d
        cloc[k] = c["_loc"]
    for k, c in h.cables.items():
        d = {kk: vv for kk, vv in c.items() if not kk.startswith("_")}
        cabs[k] = d
        cmeta[k] = {"route": [r if isinstance(r, str) else list(r) for r in c["_route"]],
                    "route_m": c["_route_m"], "fixed_length": c["_fixed"]}
        if "_current" in c:
            cmeta[k]["current_a"] = c["_current"]
        if "_circuit" in c:
            cmeta[k]["circuit"] = c["_circuit"]
    doc = {
        "metadata": {
            "title": "DI-MORA P2 - %s (2026 reconstruction)" % h.title,
            "pn": "DM-P2-HAR-%s" % h.name.upper(),
            "description": h.description,
            "location_on_car": h.location,
            "status": "2026 RECONSTRUCTION, not built. MT-07 coupler and igniter pin numbers: verify",
            "board_mates": h.mates,
            "can_terminations": [list(t) for t in h.terminations],
            "connector_locations": cloc,
            "cable_meta": cmeta,
        },
        "options": {"fontname": "DejaVu Sans", "bgcolor": "WH", "bgcolor_node": "WH", "bgcolor_connector": "IV",
                    "bgcolor_cable": "IV", "bgcolor_bundle": "IV", "color_mode": "SHORT", "mini_bom_mode": False},
        "connectors": html_safe(conns),
        "cables": html_safe(cabs),
        "connections": h.connections,
    }
    hdr = ("# GENERATED by harness/tools/build.py from tools/defs.py - edit defs.py, not this file.\n"
           "# DI-MORA P2 wiring harness, 2026 RECONSTRUCTION (the 2018 harness drawings are lost).\n"
           "# Render: harness/tools/build.sh (WireViz 0.4.1 + graphviz).\n")
    with open(os.path.join(ROOT, "wireviz", h.name + ".yml"), "w") as f:
        f.write(hdr)
        yaml.dump(doc, f, Dumper=Dumper, sort_keys=False, width=140, allow_unicode=True)


def write_fusebox():
    os.makedirs(os.path.join(ROOT, "fuse-relay-box"), exist_ok=True)
    conns = {}
    for ref, (net, desc) in fusebox.STUDS.items():
        conns[ref] = {"function": desc, "part": "stud", "pins": {1: {"net": net, "signal": desc}}}
    for ref, (part, func, nets, sigs) in fusebox.CONNECTORS.items():
        conns[ref] = {"function": func, "part": "Deutsch " + part + " (box side)",
                      "pins": {i + 1: {"net": n, "signal": s} for i, (n, s) in enumerate(zip(nets, sigs))}}
    doc = {"board": "fuse-relay-box", "status": "2026 RECONSTRUCTION. Box outline from the 2018 CAD ('FuseBoc'); content is a 2026 design",
           "fuses": [{"id": f[0], "rating_a": f[1], "type": f[2], "from": f[3], "feeds": f[4], "design_current_a": f[5],
                      "wire_awg": f[6]} for f in fusebox.FUSES],
           "relays": [{"id": r[0], "part": r[1], "coil": r[2], "contact": r[3], "function": r[4]} for r in fusebox.RELAYS],
           "connectors": conns}
    with open(os.path.join(ROOT, "fuse-relay-box", "connectors.yaml"), "w") as f:
        f.write("# GENERATED by harness/tools/build.py from tools/fusebox.py.\n")
        yaml.dump(doc, f, Dumper=Dumper, sort_keys=False, width=140)
    os.makedirs(os.path.join(ROOT, "ecu"), exist_ok=True)
    doc = {"board": "haltech-elite-1500",
           "status": "Pins from Haltech's Elite 1500 Wiring Diagram (document revision 3, 1 Sep 2015). "
                     "User-definable inputs/outputs marked '2026 choice' must match the I/O assignment in the tune.",
           "connectors": {"ECU": {"function": "Haltech Elite 1500 connectors A (34-pin) + B (26-pin)", "part": "Haltech Elite 1500 harness plugs",
                                  "pins": {p: {"net": n, "signal": s} for p, n, s in fusebox.ECU_FUNCTIONS}}}}
    with open(os.path.join(ROOT, "ecu", "haltech-elite-1500.yaml"), "w") as f:
        f.write("# GENERATED by harness/tools/build.py from tools/fusebox.py.\n")
        yaml.dump(doc, f, Dumper=Dumper, sort_keys=False, width=140)


def calc_tables():
    os.makedirs(os.path.join(ROOT, "calc"), exist_ok=True)
    rows_g = [["harness", "cable", "circuit", "fuse_A", "awg", "mm2", "design_I_A", "ampacity_A", "length_m",
               "R_mohm_per_m_60C", "drop_V_round_trip", "drop_pct", "limit_pct", "result"]]
    rows_l = [["harness", "cable", "type", "wires", "awg", "route", "manhattan_m", "path_3d_m", "cut_length_m", "method"]]
    fails = []
    starter_drop = []
    for hn in defs.ORDER:
        h = defs.H[hn]
        for k, c in h.cables.items():
            g = awg_of(c)
            rows_l.append([hn, k, c["type"], len(c["colors"]), g, " > ".join(r if isinstance(r, str) else str(r) for r in c["_route"]),
                           "" if c["_fixed"] else "%.3f" % c["_route_m"],
                           "" if c["_route3d_m"] is None else "%.3f" % c["_route3d_m"], "%.2f" % c["length"],
                           "fixed" if c["_fixed"] else ("1.10 x 3D path + 0.10, up to 0.05" if c["_route3d_m"] is not None
                                                        else "1.10 x Manhattan + 0.10, up to 0.05")])
            if "_current" not in c:
                continue
            i = c["_current"]
            fuse = fuse_of(c.get("_circuit"))
            r, amp = AWG[g]
            rr = r * TEMP_FACTOR
            drop = i * 2 * c["length"] * rr / 1000.0
            pct = 100 * drop / VNOM
            starter = "starter" in (c.get("_circuit") or "")
            lim = 100 * DROP_LIMIT
            if starter:
                # cranking: < 5 s duty, ampacity not applicable; series path, checked as a total below
                drop = i * c["length"] * rr / 1000.0
                pct = 100 * drop / VNOM
                starter_drop.append(drop)
                ok, lim = True, float("nan")
            else:
                ok = i <= amp and (fuse is None or fuse <= amp) and pct <= lim
            if not ok:
                fails.append((hn, k))
            mm2 = math.pi / 4 * (0.127 * 92 ** ((36 - g) / 39)) ** 2
            rows_g.append([hn, k, c.get("_circuit", ""), "" if fuse is None else fuse, g, "%.2f" % mm2, i, amp,
                           "%.2f" % c["length"], "%.1f" % rr, "%.3f" % drop, "%.2f" % pct, "" if lim != lim else "%.0f" % lim,
                           ("OK" if ok else "FAIL") if not starter else "see path total"])
    tot = sum(starter_drop)
    rows_g.append(["main", "W01+W02+W03+W04", "starter path total (battery + > LVMS > relay > motor, return motor > battery -)",
                   "", 6, "13.30", 150, "n/a (cranking)", "", "", "%.3f" % tot, "%.2f" % (100 * tot / VNOM), "8",
                   "OK" if tot <= 0.08 * VNOM else "FAIL"])
    if tot > 0.08 * VNOM:
        fails.append(("main", "starter path"))
    for name, rows in (("wire-gauge.tsv", rows_g), ("branch-lengths.tsv", rows_l)):
        with open(os.path.join(ROOT, "calc", name), "w") as f:
            for r in rows:
                f.write("\t".join(str(x) for x in r) + "\n")
    return fails


def main():
    os.makedirs(os.path.join(ROOT, "wireviz"), exist_ok=True)
    errs = []
    for hn in defs.ORDER:
        errs += validate(defs.H[hn])
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    for hn in defs.ORDER:
        emit(defs.H[hn])
    write_fusebox()
    fails = calc_tables()
    total = sum(c["length"] * len(c["colors"]) for h in defs.H.values() for c in h.cables.values())
    print("harnesses: %d, cables: %d, wire total: %.1f m, gauge-check failures: %s" % (
        len(defs.H), sum(len(h.cables) for h in defs.H.values()), total, fails or "none"))


if __name__ == "__main__":
    main()
