"""Tiny KiCad 9 schematic generator (copy of daq/hardware/generator/schgen.py, extended in 2026
for multi-unit symbols (add(..., unit=N)) and a configurable project library name).


Places library symbols, draws a short wire stub on every pin and attaches
either a net label, a power symbol or a no-connect flag.  Writes a
self-contained project (schematic + project symbol library + sym-lib-table).
"""
import json
import math
import os
import re
import uuid as _uuid

LIBDIR = os.environ.get("KICAD_SYMBOL_DIR", "/usr/share/kicad/symbols")
PROJLIB = os.environ.get("SCHGEN_PROJLIB", "ETC_2026")
LIBDESCR = "DI-MORA P2 ETC/BSPD rev 2026 symbols"


# ----------------------------------------------------------------- sexpr
class Q(str):
    """quoted string atom"""


def tokenize(s):
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c in " \t\r\n":
            i += 1
        elif c in "()":
            yield c
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while s[j] != '"':
                if s[j] == "\\":
                    buf.append(s[j:j + 2])
                    j += 2
                else:
                    buf.append(s[j])
                    j += 1
            yield Q("".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()"':
                j += 1
            yield s[i:j]
            i = j


def parse(s):
    stack = [[]]
    for t in tokenize(s):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0][0]


def dump(x, ind=0):
    if isinstance(x, list):
        simple = all(not isinstance(e, list) for e in x)
        if simple:
            return "(" + " ".join(dump(e) for e in x) + ")"
        out = "(" + " ".join(dump(e) for e in x if not isinstance(e, list))
        for e in x:
            if isinstance(e, list):
                out += "\n" + "\t" * (ind + 1) + dump(e, ind + 1)
        return out + "\n" + "\t" * ind + ")"
    if isinstance(x, Q):
        return '"' + x + '"'
    return str(x)


def find(node, key):
    return [e for e in node if isinstance(e, list) and e and e[0] == key]


def find1(node, key):
    r = find(node, key)
    return r[0] if r else None


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


_UID = {"ns": None, "n": 0}


def uid_seed(name):
    """Make UUIDs deterministic per project, so regenerating gives identical files
    and the PCB keeps its schematic links."""
    _UID["ns"] = _uuid.uuid5(_uuid.NAMESPACE_URL, "di-mora-p2/daq/" + name)
    _UID["n"] = 0


def uid():
    if _UID["ns"] is None:
        return str(_uuid.uuid4())
    _UID["n"] += 1
    return str(_uuid.uuid5(_UID["ns"], str(_UID["n"])))


def fmt(v):
    v = round(v, 4)
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


# ------------------------------------------------------------ libraries
_libcache = {}


def load_lib(name):
    if name not in _libcache:
        with open(os.path.join(LIBDIR, name + ".kicad_sym")) as f:
            tree = parse(f.read())
        _libcache[name] = {s[1]: s for s in find(tree, "symbol")}
    return _libcache[name]


def _rename_units(sym, old, new):
    for e in sym:
        if isinstance(e, list) and e and e[0] == "symbol":
            e[1] = Q(e[1].replace(old + "_", new + "_", 1))


def flatten(libname, symname):
    import copy
    lib = load_lib(libname)
    sym = copy.deepcopy(lib[symname])
    ext = find1(sym, "extends")
    if not ext:
        return sym
    parent = flatten(libname, ext[1])
    newsym = [e for e in parent if not (isinstance(e, list) and e[0] == "property")]
    newsym[1] = Q(symname)
    _rename_units(newsym, ext[1], symname)
    props = find(sym, "property")
    # insert child properties where parent's were
    idx = 2
    while idx < len(newsym) and not (isinstance(newsym[idx], list) and newsym[idx][0] in ("symbol", "embedded_fonts")):
        idx += 1
    newsym[idx:idx] = props
    return newsym


def sym_pins(sym, want_unit=1):
    """return list of dict(number,name,type,x,y,ang,hidden) for unit `want_unit` (+ common unit 0), style 1"""
    name = sym[1]
    pins = []
    for sub in find(sym, "symbol"):
        m = re.match(re.escape(name) + r"_(\d+)_(\d+)$", sub[1])
        if not m:
            continue
        unit, style = int(m.group(1)), int(m.group(2))
        if unit not in (0, want_unit) or style not in (0, 1):
            continue
        for p in find(sub, "pin"):
            at = find1(p, "at")
            pins.append(dict(
                type=p[1], number=find1(p, "number")[1], name=find1(p, "name")[1],
                x=float(at[1]), y=float(at[2]), ang=int(float(at[3])) if len(at) > 3 else 0,
                hidden="hide" in p or any(isinstance(e, list) and e[:2] == ["hide", "yes"] for e in p)))
    return pins


# --------------------------------------------------------- custom symbols
def make_box_symbol(name, left, right, top=(), bottom=(), width=20.32, ref="U",
                    value=None, footprint="", descr="", datasheet="~", pin_len=2.54,
                    top_gap=2.54):
    """left/right/top/bottom: lists of (number, name, type) or None for a gap."""
    rows = max(len(left), len(right), 1)
    h = (rows + 1) * 2.54
    w = width
    y0 = h / 2  # top edge (symbol coords, y up)
    # snap box so that pins land on 2.54 grid
    ytop = math.ceil(y0 / 2.54) * 2.54
    xl, xr = -w / 2, w / 2
    xl = -math.ceil(w / 2 / 2.54) * 2.54
    xr = -xl
    ybot = ytop - (rows + 1) * 2.54
    if top:
        ytop += 0
    body = [
        "rectangle", ["start", fmt(xl), fmt(ytop)], ["end", fmt(xr), fmt(ybot)],
        ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]
    pins = []

    def pin(num, pname, ptype, x, y, ang):
        pins.append(["pin", ptype, "line", ["at", fmt(x), fmt(y), str(ang)], ["length", fmt(pin_len)],
                     ["name", Q(pname), ["effects", ["font", ["size", "1.27", "1.27"]]]],
                     ["number", Q(str(num)), ["effects", ["font", ["size", "1.27", "1.27"]]]]])

    for i, p in enumerate(left):
        if p:
            pin(p[0], p[1], p[2], xl - pin_len, ytop - (i + 1) * 2.54, 0)
    for i, p in enumerate(right):
        if p:
            pin(p[0], p[1], p[2], xr + pin_len, ytop - (i + 1) * 2.54, 180)
    for i, p in enumerate(top):
        if p:
            pin(p[0], p[1], p[2], xl + (i + 2) * 2.54, ytop + pin_len, 270)
    for i, p in enumerate(bottom):
        if p:
            pin(p[0], p[1], p[2], xl + (i + 2) * 2.54, ybot - pin_len, 90)

    def prop(k, v, y=0, hide=False):
        e = ["property", Q(k), Q(v), ["at", "0", fmt(y), "0"],
             ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])]
        return e
    sym = ["symbol", Q(name), ["pin_names", ["offset", "1.016"]], ["exclude_from_sim", "no"],
           ["in_bom", "yes"], ["on_board", "yes"],
           prop("Reference", ref, ytop + 1.27 + (pin_len if top else 0)),
           prop("Value", value or name, ybot - 1.27 - (pin_len if bottom else 0)),
           prop("Footprint", footprint, hide=True), prop("Datasheet", datasheet, hide=True),
           prop("Description", descr, hide=True),
           ["symbol", Q(name + "_0_1"), body],
           ["symbol", Q(name + "_1_1")] + pins,
           ["embedded_fonts", "no"]]
    return sym


# --------------------------------------------------------------- sheet
POWER = {"GND": "GND", "+3V3": "+3V3", "+5V": "+5V", "+12V": "+12V", "+5VA": "+5VA",
         "+3.3VA": "+3.3VA", "+BATT": "+BATT"}
GND_LIKE = {"GND"}


def rot(vx, vy, r):
    t = math.radians(r)
    c, s = round(math.cos(t)), round(math.sin(t))
    return vx * c + vy * s, -vx * s + vy * c


DIRV = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}   # stub direction (screen) per pin angle


class Sheet:
    def __init__(self, project, title, paper="A3", rev="R1", comments=()):
        self.project = project
        self.title = title
        self.paper = paper
        self.rev = rev
        self.comments = list(comments)
        uid_seed(project)
        self.root = uid()
        self.libsyms = {}     # name -> flattened tree
        self.items = []       # strings
        self.parts = []       # (ref, value, footprint, libname, fields)
        self.pwr_n = 0
        self.nets = {}        # net -> [(ref,pin)]
        self.segs = []        # stub wires (x1, y1, x2, y2, net, ref) for the overlap check
        self.pinpts = []      # every pin end point (x, y, ref, pin)

    # library ------------------------------------------------------
    def use(self, libname, symname):
        if symname not in self.libsyms:
            self.libsyms[symname] = flatten(libname, symname)
        return self.libsyms[symname]

    def add_custom(self, sym):
        self.libsyms[sym[1]] = sym

    # primitives --------------------------------------------------
    def wire(self, x1, y1, x2, y2):
        self.items.append(f'\t(wire\n\t\t(pts\n\t\t\t(xy {fmt(x1)} {fmt(y1)}) (xy {fmt(x2)} {fmt(y2)})\n\t\t)\n'
                          f'\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "{uid()}")\n\t)')

    def label(self, net, x, y, d):
        ang, just = {(-1, 0): (180, "right bottom"), (1, 0): (0, "left bottom"),
                     (0, -1): (90, "left bottom"), (0, 1): (270, "right bottom")}[d]
        self.items.append(f'\t(label "{esc(net)}"\n\t\t(at {fmt(x)} {fmt(y)} {ang})\n\t\t(fields_autoplaced yes)\n'
                          f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {just})\n\t\t)\n'
                          f'\t\t(uuid "{uid()}")\n\t)')

    def nc(self, x, y):
        self.items.append(f'\t(no_connect\n\t\t(at {fmt(x)} {fmt(y)})\n\t\t(uuid "{uid()}")\n\t)')

    def text(self, s, x, y, size=1.27, bold=False):
        b = "\n\t\t\t\t(bold yes)" if bold else ""
        self.items.append(f'\t(text "{esc(s)}"\n\t\t(exclude_from_sim no)\n\t\t(at {fmt(x)} {fmt(y)} 0)\n'
                          f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size}){b}\n\t\t\t)\n\t\t\t(justify left top)\n\t\t)\n'
                          f'\t\t(uuid "{uid()}")\n\t)')

    def box(self, x1, y1, x2, y2, title=None):
        self.items.append(f'\t(rectangle\n\t\t(start {fmt(x1)} {fmt(y1)})\n\t\t(end {fmt(x2)} {fmt(y2)})\n'
                          f'\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type dash)\n\t\t)\n\t\t(fill\n\t\t\t(type none)\n\t\t)\n'
                          f'\t\t(uuid "{uid()}")\n\t)')
        if title:
            self.text(title, x1 + 1.27, y1 + 1.27, size=1.8, bold=True)

    def _symbol_inst(self, lib_id, ref, value, x, y, r, fields, pins, hide_ref=False, hide_val=False,
                     refpos=None, valpos=None, in_bom=True, unit=1):
        out = [f'\t(symbol\n\t\t(lib_id "{esc(lib_id)}")\n\t\t(at {fmt(x)} {fmt(y)} {r})\n\t\t(unit {unit})\n'
               f'\t\t(exclude_from_sim no)\n\t\t(in_bom {"yes" if in_bom else "no"})\n\t\t(on_board yes)\n\t\t(dnp no)\n'
               f'\t\t(uuid "{uid()}")']
        allf = [("Reference", ref, refpos, hide_ref), ("Value", value, valpos, hide_val)]
        for k, v in fields:
            allf.append((k, v, None, True))
        for k, v, pos, hide in allf:
            px, py, just = pos if pos else (x, y, None)
            h = "\n\t\t\t(hide yes)" if hide else ""
            j = f"\n\t\t\t(justify {just})" if just else ""
            out.append(f'\t\t(property "{esc(k)}" "{esc(v)}"\n\t\t\t(at {fmt(px)} {fmt(py)} {r % 180})\n'
                       f'\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){j}{h}\n\t\t\t)\n\t\t)')
        for p in pins:
            out.append(f'\t\t(pin "{esc(p)}"\n\t\t\t(uuid "{uid()}")\n\t\t)')
        out.append(f'\t\t(instances\n\t\t\t(project "{esc(self.project)}"\n\t\t\t\t(path "/{self.root}"\n'
                   f'\t\t\t\t\t(reference "{esc(ref)}")\n\t\t\t\t\t(unit {unit})\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
        self.items.append("\n".join(out))

    def power(self, net, x, y, d):
        """power symbol at (x,y); d is the outward direction of the stub"""
        name = POWER[net]
        self.use("power", name)
        self.pwr_n += 1
        if net in GND_LIKE:
            r = {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}[d]
        else:
            r = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[d]
        self._symbol_inst(f"{PROJLIB}:{name}", f"#PWR{self.pwr_n:03d}", net, x, y, r,
                          [("Footprint", ""), ("Datasheet", ""), ("Description", "")], ["1"],
                          hide_ref=True, hide_val=(net in GND_LIKE and d[0] != 0),
                          valpos=((x + d[0] * (3.0 + 0.62 * len(net)), y - 0.6, None) if d[0] else
                                  (x, y + d[1] * 3.8, None)), in_bom=False)

    def pwr_flag(self, net, x, y):
        self.use("power", "PWR_FLAG")
        self.pwr_n += 1
        self._symbol_inst(f"{PROJLIB}:PWR_FLAG", f"#FLG{self.pwr_n:03d}", "PWR_FLAG", x, y, 0,
                          [("Footprint", ""), ("Datasheet", "~"), ("Description", "")], ["1"],
                          hide_ref=True, hide_val=True, in_bom=False)
        self.wire(x, y, x, y + 2.54)
        if net in POWER:
            self.power(net, x, y + 2.54, (0, 1) if net in GND_LIKE else (1, 0))
        else:
            self.label(net, x, y + 2.54, (1, 0))

    # parts ---------------------------------------------------------
    def add(self, lib, ref, value, x, y, nets, r=0, fp=None, fields=(), stub=2.54, custom=False,
            mpn="", note="", src="", unit=1):
        """lib: 'Lib:Sym' or custom symbol name (custom=True)."""
        if custom:
            symname = lib
            sym = self.libsyms[symname]
        else:
            libname, symname = lib.split(":")
            sym = self.use(libname, symname)
        pins = sym_pins(sym, unit)
        # property defaults
        props = {e[1]: e[2] for e in find(sym, "property")}
        footprint = fp if fp is not None else props.get("Footprint", "")
        used = set()
        pinlist = []
        xs, ys = [], []
        resolved = {}
        for k, net in nets.items():
            cand = [p for p in pins if p["number"] == str(k)] or [p for p in pins if p["name"] == str(k)]
            if not cand:
                raise KeyError(f"{ref}: no pin {k} in {symname}")
            for p in cand:
                resolved[p["number"]] = net
        for p in pins:
            if p["number"] in used:
                continue
            used.add(p["number"])
            pinlist.append(p["number"])
            px, py = rot(p["x"], -p["y"], r)
            ex, ey = x + px, y + py
            d = rot(*DIRV[p["ang"]], r)
            d = (int(round(d[0])), int(round(d[1])))
            xs.append(ex)
            ys.append(ey)
            self.pinpts.append((ex, ey, ref, p["number"]))
            if p["number"] not in resolved:
                if p["type"] == "no_connect":
                    continue
                raise KeyError(f"{ref}: pin {p['number']} ({p['name']}) of {symname} unassigned")
            net = resolved[p["number"]]
            if net is None:
                if p["type"] != "no_connect":
                    self.nc(ex, ey)
                continue
            self.nets.setdefault(net, []).append((ref, p["number"]))
            sx, sy = ex + d[0] * stub, ey + d[1] * stub
            self.wire(ex, ey, sx, sy)
            self.segs.append((ex, ey, sx, sy, net, ref))
            if net.startswith("~"):
                pass  # stub only: joins another stub ending at the same point
            elif net in POWER:
                self.power(net, sx, sy, d)
            else:
                self.label(net, sx, sy, d)
        flds = [("Footprint", footprint), ("Datasheet", props.get("Datasheet", "")),
                ("Description", props.get("Description", ""))]
        if mpn:
            flds.append(("MPN", mpn))
        if src:
            flds.append(("Provenance", src))
        for kv in fields:
            flds.append(kv)
        # field placement: above / below bounding box of pin ends
        if not xs:
            xs, ys = [x], [y]
        minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
        if r in (90, 270) and len(pins) == 2:
            refpos = (x, y - 2.0, None)
            valpos = (x, y + 3.2, None)
        elif len(pins) == 2 and maxx - minx < 1:   # vertical 2-pin
            refpos = (x + 2.54, y - 1.0, "left")
            valpos = (x + 2.54, y + 1.5, "left")
        else:
            refpos = (x, miny - 3.5 if miny < y else y - 3.0, None)
            valpos = (x, maxy + 4.5 if maxy > y else y + 4.0, None)
            # custom box symbols carry their own field offsets
            rp = [e for e in find(sym, "property") if e[1] in ("Reference", "Value")]
            rect = None
            for sub in find(sym, "symbol"):
                for rr in find(sub, "rectangle"):
                    st, en = find1(rr, "start"), find1(rr, "end")
                    rect = (min(float(st[1]), float(en[1])), max(float(st[1]), float(en[1])),
                            min(-float(st[2]), -float(en[2])), max(-float(st[2]), -float(en[2])))
            vert = any(p["ang"] in (90, 270) for p in pins)
            if not custom and r == 0 and rect and vert:
                bl, br, bt, bb = rect
                refpos = (x + bl - 0.6, y + bt - 1.0, "right")
                valpos = (x + bl - 0.6, y + bb + 2.3, "right")
                rp = []
            for e in rp:
                at = find1(e, "at")
                if e[1] == "Reference":
                    refpos = (x + float(at[1]), y - float(at[2]) - (2.54 if any(p["ang"] == 270 for p in pins) else 0), None)
                else:
                    valpos = (x + float(at[1]), y - float(at[2]) + (2.54 if any(p["ang"] == 90 for p in pins) else 0), None)
        ib = find1(sym, "in_bom")
        self._symbol_inst(f"{PROJLIB}:{symname}", ref, value, x, y, r, flds, pinlist,
                          refpos=refpos, valpos=valpos, in_bom=not (ib and ib[1] == "no"), unit=unit)
        if unit != 1:
            return
        self.parts.append(dict(ref=ref, value=value, footprint=footprint, sym=symname, mpn=mpn,
                               note=note, src=src))

    def check_overlaps(self):
        """Fail if a stub of one net touches a stub or pin of another net (accidental short)."""
        def on(px, py, s):
            x1, y1, x2, y2 = s[:4]
            if abs(x1 - x2) < 1e-6:
                return abs(px - x1) < 1e-6 and min(y1, y2) - 1e-6 <= py <= max(y1, y2) + 1e-6
            return abs(py - y1) < 1e-6 and min(x1, x2) - 1e-6 <= px <= max(x1, x2) + 1e-6
        bad = []
        for i, a in enumerate(self.segs):
            for b_ in self.segs[i + 1:]:
                if a[4] == b_[4] and not a[4].startswith("~"):
                    continue
                if a[4] == b_[4]:
                    continue
                for (px, py) in ((b_[0], b_[1]), (b_[2], b_[3])):
                    if on(px, py, a):
                        bad.append((a[5], a[4], b_[5], b_[4], px, py))
                for (px, py) in ((a[0], a[1]), (a[2], a[3])):
                    if on(px, py, b_):
                        bad.append((a[5], a[4], b_[5], b_[4], px, py))
        for s_ in self.segs:
            for (px, py, ref, pin) in self.pinpts:
                if ref == s_[5]:
                    continue
                if on(px, py, s_):
                    bad.append((s_[5], s_[4], ref, "pin " + pin, px, py))
        if bad:
            for x in bad[:40]:
                print("OVERLAP", x)
            raise SystemExit("schematic stub overlaps: %d" % len(bad))

    # output ----------------------------------------------------------
    def write(self, outdir, date="2026-12-04"):
        self.check_overlaps()
        os.makedirs(outdir, exist_ok=True)
        libtxt = '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "etc_schgen")\n\t(generator_version "9.0")\n'
        for name in sorted(self.libsyms):
            libtxt += "\t" + dump(self.libsyms[name], 1) + "\n"
        libtxt += ")\n"
        with open(os.path.join(outdir, PROJLIB + ".kicad_sym"), "w") as f:
            f.write(libtxt)
        with open(os.path.join(outdir, "sym-lib-table"), "w") as f:
            f.write('(sym_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")'
                    '(options "")(descr "%s"))\n)\n' % (PROJLIB, PROJLIB, LIBDESCR))
        embedded = ""
        for name in sorted(self.libsyms):
            s = [e for e in self.libsyms[name]]
            s = list(s)
            s[1] = Q(f"{PROJLIB}:{name}")
            embedded += "\t\t" + dump(s, 2) + "\n"
        tb = [f'\t\t(title "{esc(self.title)}")', f'\t\t(date "{date}")', f'\t\t(rev "{esc(self.rev)}")',
              '\t\t(company "Team SHARK Racing - DI-MORA P2 (FSUK 2018)")']
        for i, c in enumerate(self.comments, 1):
            tb.append(f'\t\t(comment {i} "{esc(c)}")')
        sch = (f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "9.0")\n'
               f'\t(uuid "{self.root}")\n\t(paper "{self.paper}")\n\t(title_block\n' + "\n".join(tb) + "\n\t)\n"
               f'\t(lib_symbols\n{embedded}\t)\n' + "\n".join(self.items) +
               f'\n\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
        with open(os.path.join(outdir, self.project + ".kicad_sch"), "w") as f:
            f.write(sch)
        pro = {"meta": {"filename": self.project + ".kicad_pro", "version": 3},
               "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
               "sheets": [[self.root, "Root"]],
               "text_variables": {}}
        p = os.path.join(outdir, self.project + ".kicad_pro")
        if not os.path.exists(p):
            with open(p, "w") as f:
                json.dump(pro, f, indent=2)
        return self.nets
