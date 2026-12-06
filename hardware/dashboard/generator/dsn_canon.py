"""Put a KiCad Specctra DSN export into a canonical order, so that Freerouting sees the same input every time.

KiCad writes footprints and tracks in the order of their (random) UUIDs, so two exports of the same placement
list the components, net pins and pre-routed wires in a different order. Freerouting routes items in input
order, so a different order gives a different route. This script sorts, by their text:
  structure: the keepouts (rule areas)
  placement: the component groups and the place lines inside each group
  library:   images and padstacks
  network:   the pins of each net and the nets of each class
  wiring:    the pre-routed wires (split into two-point paths) and vias
renames the footprint variants (<fp>::1, ...) in the order of their content, and replaces the absolute path in
the (pcb ...) header with the file name.
Everything else is kept as it is. usage: python3 -I dsn_canon.py <file.dsn>   (rewrites the file)
"""
import os
import sys


def tokenize(s):
    i, n, prev = 0, len(s), None
    while i < n:
        c = s[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == '"' and prev == "string_quote":     # (string_quote ") in the parser header: a lone quote
            tok, i = c, i + 1
        elif c in "()":
            tok, i = c, i + 1
        elif c == '"':
            j = s.index('"', i + 1)
            tok, i = s[i:j + 1], j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t\r\n()"':
                j += 1
            tok, i = s[i:j], j
        prev = tok
        yield tok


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
    if not isinstance(x, list):
        return x
    if all(not isinstance(e, list) for e in x):
        return "(" + " ".join(x) + ")"
    pad = "  " * (ind + 1)
    head = [e for e in x if not isinstance(e, list)]
    out = "(" + " ".join(head)
    for e in x:
        if isinstance(e, list):
            out += "\n" + pad + dump(e, ind + 1)
    return out + ")"


def key(x):
    return dump(x)


def unq(t):
    return t[1:-1] if t.startswith('"') else t


def requote(t, like):
    return '"' + t + '"' if like.startswith('"') or " " in t else t


def rename_images(tree):
    """KiCad names footprint variants <fp>, <fp>::1, <fp>::2 in export order. Rename them in the order of
    their content instead, and update the placement to match."""
    lib = next(e for e in tree if isinstance(e, list) and e[0] == "library")
    groups = {}
    for im in lib[1:]:
        if isinstance(im, list) and im[0] == "image":
            groups.setdefault(unq(im[1]).split("::")[0], []).append(im)
    ren = {}
    for base, ims in groups.items():
        for k, im in enumerate(sorted(ims, key=lambda m: dump(m[2:]) if len(m) > 2 else "")):
            new = base if k == 0 else f"{base}::{k}"
            ren[unq(im[1])] = new
            im[1] = requote(new, im[1])
    pl = next(e for e in tree if isinstance(e, list) and e[0] == "placement")
    for comp in pl[1:]:
        if isinstance(comp, list) and comp[0] == "component":
            comp[1] = requote(ren.get(unq(comp[1]), unq(comp[1])), comp[1])


def split_wires(items):
    """KiCad joins consecutive collinear tracks into one multi-point path depending on their order. Split every
    wire into two-point paths with the end points in a fixed order, and drop duplicates."""
    out, seen = [], set()
    for w in items:
        path = next((e for e in w if isinstance(e, list) and e[0] == "path"), None) if isinstance(w, list) else None
        if w[0] != "wire" or path is None or len(path) < 7:
            out.append(w)
            continue
        layer, width, xy = path[1], path[2], path[3:]
        pts = [(xy[k], xy[k + 1]) for k in range(0, len(xy), 2)]
        for a, b in zip(pts, pts[1:]):
            a, b = sorted([a, b], key=lambda p: (float(p[0]), float(p[1])))
            seg = ["path", layer, width, a[0], a[1], b[0], b[1]]
            nw = [seg if e is path else e for e in w]
            if dump(nw) not in seen:
                seen.add(dump(nw))
                out.append(nw)
    return out


def canon(tree, name):
    tree[1] = '"' + name + '"' if tree[1].startswith('"') else name
    rename_images(tree)
    for sec in tree[2:]:
        if not isinstance(sec, list):
            continue
        if sec[0] == "structure":       # keepouts (rule areas) in sorted order; layers and rules stay in place
            slots = [k for k, e in enumerate(sec) if isinstance(e, list) and e[0] == "keepout"]
            for k, e in zip(slots, sorted([sec[k] for k in slots], key=key)):
                sec[k] = e
        elif sec[0] == "placement":
            for comp in sec[1:]:
                if isinstance(comp, list) and comp[0] == "component":
                    comp[2:] = sorted(comp[2:], key=key)
            sec[1:] = sorted(sec[1:], key=key)
        elif sec[0] == "library":
            sec[1:] = sorted(sec[1:], key=key)
        elif sec[0] == "network":
            for e in sec[1:]:
                if isinstance(e, list) and e[0] == "net":
                    for p in e[2:]:
                        if isinstance(p, list) and p[0] == "pins":
                            p[1:] = sorted(p[1:])
                if isinstance(e, list) and e[0] == "class":
                    names = [t for t in e[2:] if not isinstance(t, list)]
                    rest = [t for t in e[2:] if isinstance(t, list)]
                    e[2:] = sorted(names) + rest
            nets = sorted([e for e in sec[1:] if e[0] == "net"], key=key)
            classes = sorted([e for e in sec[1:] if e[0] == "class"], key=key)
            sec[1:] = nets + classes
        elif sec[0] == "wiring":
            sec[1:] = sorted(split_wires(sec[1:]), key=key)
    return tree


if __name__ == "__main__":
    path = sys.argv[1]
    tree = parse(open(path).read())
    with open(path, "w") as f:
        f.write(dump(canon(tree, os.path.basename(path))) + "\n")
