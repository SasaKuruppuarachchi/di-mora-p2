#!/usr/bin/env python3
"""Merge the WireViz BOMs of all sub-harnesses + fuse/relay box content into bom/harness-bom.tsv."""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import defs  # noqa: E402
import fusebox  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    items = {}
    for hn in defs.ORDER:
        path = os.path.join(ROOT, "wireviz", hn + ".bom.tsv")
        with open(path) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                desc = row["Description"]
                if desc.startswith("Connector, Splice") or desc.startswith("Connector, Backbone tee"):
                    desc = "Splice / tee (ultrasonic splice + adhesive heat-shrink)" if "Splice" in desc else desc
                key = (desc, row.get("MPN", ""), row["Unit"])
                q = float(row["Qty"]) if row["Qty"] else 0.0
                it = items.setdefault(key, [0.0, set()])
                it[0] += q
                it[1].add(hn)
    for fid, rating, typ, *_ in fusebox.FUSES:
        if fid in ("PB-F1",):
            continue
        key = ("Fuse %s %g A (%s)" % (typ, rating, fid), "", "")
        items[key] = [1.0, {"fuse-relay-box"}]
    for rid, part, *_ in fusebox.RELAYS:
        items[("Relay %s: %s" % (rid, part), "", "")] = [1.0, {"fuse-relay-box"}]
    extra = [("Fuse/relay box enclosure 130x80x61 mm (CAD 'FuseBoc') with ATO holders, relay sockets, 6 studs, "
              "4 flanged Deutsch receptacles DT04-08PA, DT04-12PB, DT04-12PC, DTP04-4P", 1),
             ("Firewall grommet, split, potted (ECU, throttle-body and stator leads at the main hoop)", 1),
             ("Convoluted/DR-25 sleeving and adhesive boots, per branch (allow 1 m per 1 m of bundle)", 1),
             ("Tie-wraps / P-clips on the frame tubes every 150 mm", 1)]
    for d, q in extra:
        items[(d, "", "")] = [float(q), {"all"}]
    os.makedirs(os.path.join(ROOT, "bom"), exist_ok=True)
    out = os.path.join(ROOT, "bom", "harness-bom.tsv")
    with open(out, "w") as f:
        f.write("Id\tDescription\tMPN\tQty\tUnit\tUsed in\n")
        rows = sorted(items.items(), key=lambda kv: (not kv[0][0].startswith("Cable"), not kv[0][0].startswith("Wire"), kv[0][0]))
        for i, ((d, mpn, unit), (q, hs)) in enumerate(rows, 1):
            qs = ("%.2f" % q).rstrip("0").rstrip(".")
            f.write("%d\t%s\t%s\t%s\t%s\t%s\n" % (i, d, mpn, qs, unit, ", ".join(sorted(hs))))
    print("BOM lines:", len(items), "->", out)


if __name__ == "__main__":
    main()
