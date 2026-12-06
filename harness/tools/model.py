"""Small data model for the DI-MORA P2 harness reconstruction.

A Harness holds connectors, cables and connection sets. build.py turns each Harness into a
WireViz 0.4 YAML file. Cable lengths are not typed in: each cable carries a route (a list of
location keys from geometry.LOC) and its length is computed from the CAD positions, see
length_m() below and the README section "Length estimate".
"""
import math


def _p(x):
    """WireViz turns numeric strings in connection lists into ints, so do the same for pin IDs."""
    return int(x) if isinstance(x, str) and x.isdigit() else x

import json
import os

from geometry import LOC

# cable paths routed along the frame tubes in 3D (tools/route3d.py); used for the cut length when
# the cable's ends match, else the Manhattan estimate below
_R3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "geometry", "routes3d.json")
ROUTES3D = json.load(open(_R3))["cables"] if os.path.exists(_R3) else {}

SLACK = 1.10        # +10 % for bends, clips and service loops along the route
END_ALLOW = 0.10    # m, 50 mm breakout/termination allowance at each end
STEP = 0.05         # m, cut lengths rounded up to 50 mm


def manhattan(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / 1000.0


def route_m(route):
    pts = [LOC[k][0] if isinstance(k, str) else k for k in route]
    return sum(manhattan(p, q) for p, q in zip(pts, pts[1:]))


def routed3d_m(key, route):
    """3D path length (m) of cable `key` ('harness/designator') routed along the tubes, or None."""
    r = ROUTES3D.get(key)
    if r and r["from"] == route[0] and r["to"] == route[-1]:
        return r["length_mm"] / 1000.0
    return None


def length_m(route, fixed=None, key=None):
    """Harness cut length (m) for a route through location keys.

    L = ceil_50mm( 1.10 * path + 0.10 m ), path = the cable's 3D path along the frame tubes
    (harness/geometry/routes3d.json) where it has one, else sum(|dx|+|dy|+|dz|) over the route
    segments (Manhattan, because the harness follows the orthogonal-ish frame tubes).
    `fixed` overrides the estimate (short PCB jumpers, coiled cable).
    """
    if fixed is not None:
        return fixed
    l3 = routed3d_m(key, route) if key else None
    raw = SLACK * (l3 if l3 is not None else route_m(route)) + END_ALLOW
    return math.ceil(raw / STEP - 1e-9) * STEP


class Harness:
    def __init__(self, name, title, description, location):
        self.name, self.title, self.description, self.location = name, title, description, location
        self.connectors, self.cables, self.connections = {}, {}, []
        self.mates = {}        # designator -> {board, ref}
        self.terminations = []  # (bus, where)

    def conn(self, des, type, pins, labels, loc, subtype=None, mpn=None, manufacturer=None, notes=None,
             board=None, ref=None, style=None, color=None, pinref=None):
        c = {"type": type, "pins": [_p(x) for x in pins], "pinlabels": list(labels), "_loc": loc}
        if subtype:
            c["subtype"] = subtype
        if mpn:
            c["mpn"] = mpn
        if manufacturer:
            c["manufacturer"] = manufacturer
        if notes:
            c["notes"] = notes
        if style:
            c["style"] = style
        if color:
            c["color"] = color
        assert len(c["pins"]) == len(c["pinlabels"]), des
        self.connectors[des] = c
        if board:
            self.mates[des] = {"board": board, "ref": ref}
        return des

    def splice(self, des, label, loc, notes=None):
        return self.conn(des, "Splice", [1], [label], loc, subtype="ultrasonic splice + adhesive heat-shrink",
                         style="simple", notes=notes)

    def cable(self, des, gauge, colors, route, type=None, labels=None, shield=False, notes=None, fixed=None,
              current=None, circuit=None, twisted=False):
        key = "%s/%s" % (self.name, des)
        l3 = routed3d_m(key, route) if fixed is None else None
        c = {"gauge": "%s AWG" % gauge if isinstance(gauge, int) else gauge, "show_equiv": True,
             "length": round(length_m(route, fixed, key), 2), "colors": list(colors), "_route": route,
             "_route_m": round(route_m(route), 3) if fixed is None else None, "_fixed": fixed is not None,
             "_route3d_m": round(l3, 3) if l3 is not None else None}
        t = type or ("twisted pair" if twisted else ("single wire" if len(colors) == 1 else "%d wires" % len(colors)))
        c["type"] = t
        if labels:
            c["wirelabels"] = list(labels)
        if shield:
            c["shield"] = True
        if notes:
            c["notes"] = notes
        if current is not None:
            c["_current"] = current
        if circuit:
            c["_circuit"] = circuit
        self.cables[des] = c
        return des

    def connect(self, *items):
        """items alternate (connector, pins) / (cable, wires) / (connector, pins)."""
        self.connections.append([{d: [_p(x) for x in p]} for d, p in items])

    def wire(self, a, apins, cable, b, bpins, wires=None):
        n = len(apins)
        w = wires or list(range(1, n + 1))
        self.connect((a, apins), (cable, w), (b, bpins))
