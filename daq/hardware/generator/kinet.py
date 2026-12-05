"""Minimal reader for KiCad S-expression netlists (kicad-cli sch export netlist --format kicadsexpr)."""
import re

_TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+')


def parse_sexpr(text):
    stack, cur = [], []
    for m in _TOK.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif t.startswith('"'):
            cur.append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(t)
    return cur[0]


def _find(node, key):
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == key]


def _val(node, key, default=None):
    r = _find(node, key)
    return r[0][1] if r and len(r[0]) > 1 else default


def read_netlist(path):
    """Return (components, nets).
    components: ref -> dict(value, footprint, tstamp, fields)
    nets: name -> [(ref, pin, pinfunction)]"""
    with open(path, encoding="utf-8") as f:
        root = parse_sexpr(f.read())
    comps, nets = {}, {}
    for c in _find(_find(root, "components")[0], "comp"):
        ref = _val(c, "ref")
        fields = {}
        for fl in _find(c, "fields"):
            for fd in _find(fl, "field"):
                fields[_val(fd, "name")] = fd[2] if len(fd) > 2 else ""
        comps[ref] = dict(value=_val(c, "value", ""), footprint=_val(c, "footprint", ""),
                          tstamp=_val(c, "tstamps", ""), description=_val(c, "description", ""), fields=fields)
    for n in _find(_find(root, "nets")[0], "net"):
        name = _val(n, "name")
        nets[name] = [(_val(nd, "ref"), _val(nd, "pin"), _val(nd, "pinfunction", "")) for nd in _find(n, "node")]
    return comps, nets


def pin_nets(nets):
    """(ref, pin) -> net name"""
    out = {}
    for name, nodes in nets.items():
        for ref, pin, _ in nodes:
            out[(ref, pin)] = name
    return out
