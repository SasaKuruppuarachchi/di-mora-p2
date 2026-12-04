#!/usr/bin/env python3
"""Cut a subset of nodes out of a recovered DI-MORA P2 GLB and write it as GLB and STL.

The recovered meshes (see cad/README.md) are flat glTF scenes: one root node whose
children are part instances named "<component path>-<instance>". This script keeps
only the children whose names match one of the given regular expressions, drops every
mesh, material, accessor and buffer view that is no longer used, and writes:

  OUT.glb   metres, Y up (same frame as the input)
  OUT.stl   binary STL in millimetres, same axes, all kept parts merged

Usage:
  python3 -I extract_subassembly.py IN.glb OUT_STEM REGEX [REGEX ...]

Standard library only. MIT licence (see LICENSES/MIT.txt).
"""
import json
import re
import struct
import sys


def read_glb(path):
    data = open(path, 'rb').read()
    magic, version, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF' or version != 2:
        raise SystemExit(f'{path}: not a glTF 2.0 binary')
    off, doc, binchunk = 12, None, b''
    while off < length:
        clen, ctype = struct.unpack_from('<I4s', data, off)
        chunk = data[off + 8:off + 8 + clen]
        if ctype == b'JSON':
            doc = json.loads(chunk)
        elif ctype == b'BIN\x00':
            binchunk = chunk
        off += 8 + clen
    return doc, binchunk


def mat_from_node(n):
    """Column-major 4x4 (glTF convention) as a flat list."""
    if 'matrix' in n:
        return list(n['matrix'])
    t = n.get('translation', [0, 0, 0])
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    s = n.get('scale', [1, 1, 1])
    r = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w),
         2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w),
         2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]
    return [r[0] * s[0], r[1] * s[0], r[2] * s[0], 0,
            r[3] * s[1], r[4] * s[1], r[5] * s[1], 0,
            r[6] * s[2], r[7] * s[2], r[8] * s[2], 0,
            t[0], t[1], t[2], 1]


def matmul(a, b):  # column-major a*b
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def apply(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12],
            m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def accessor_data(doc, binchunk, idx):
    acc = doc['accessors'][idx]
    bv = doc['bufferViews'][acc['bufferView']]
    start = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    ncomp = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[acc['type']]
    fmt = {5126: 'f', 5125: 'I', 5123: 'H', 5121: 'B'}[acc['componentType']]
    size = struct.calcsize(fmt)
    stride = bv.get('byteStride', size * ncomp)
    out = []
    for i in range(acc['count']):
        vals = struct.unpack_from('<' + fmt * ncomp, binchunk, start + i * stride)
        out.append(vals if ncomp > 1 else vals[0])
    return out


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    src, stem, pats = sys.argv[1], sys.argv[2], [re.compile(p) for p in sys.argv[3:]]
    doc, binchunk = read_glb(src)
    nodes = doc['nodes']
    roots = doc['scenes'][doc.get('scene', 0)]['nodes']

    # Walk the scene graph and keep leaf nodes whose name matches.
    kept = []  # (node index, world matrix)
    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]

    def walk(i, parent):
        n = nodes[i]
        m = matmul(parent, mat_from_node(n))
        if 'mesh' in n and any(p.search(n.get('name', '')) for p in pats):
            kept.append((i, m))
        for c in n.get('children', []):
            walk(c, m)

    for r in roots:
        walk(r, ident)
    if not kept:
        raise SystemExit('no node matched')

    # Rebuild a minimal document. Kept parts become children of one new root with
    # their world matrices baked in, so the output does not depend on the input root.
    new = {'asset': {'version': '2.0', 'generator': 'di-mora-p2 cad/scripts/extract_subassembly.py'},
           'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'name': stem.split('/')[-1], 'children': []}],
           'meshes': [], 'materials': [], 'accessors': [], 'bufferViews': [], 'buffers': [{'byteLength': 0}]}
    blob = bytearray()
    mesh_map, mat_map, acc_map = {}, {}, {}

    def copy_accessor(ai):
        if ai in acc_map:
            return acc_map[ai]
        acc = dict(doc['accessors'][ai])
        bv = doc['bufferViews'][acc['bufferView']]
        s = bv.get('byteOffset', 0)
        while len(blob) % 4:
            blob.append(0)
        nbv = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': bv['byteLength']}
        for k in ('byteStride', 'target'):
            if k in bv:
                nbv[k] = bv[k]
        blob.extend(binchunk[s:s + bv['byteLength']])
        new['bufferViews'].append(nbv)
        acc['bufferView'] = len(new['bufferViews']) - 1
        new['accessors'].append(acc)
        acc_map[ai] = len(new['accessors']) - 1
        return acc_map[ai]

    def copy_material(mi):
        if mi not in mat_map:
            new['materials'].append(doc['materials'][mi])
            mat_map[mi] = len(new['materials']) - 1
        return mat_map[mi]

    tris = []
    for ni, m in kept:
        n = nodes[ni]
        mi = n['mesh']
        if mi not in mesh_map:
            mesh = doc['meshes'][mi]
            prims = []
            for p in mesh['primitives']:
                q = {'attributes': {k: copy_accessor(v) for k, v in p['attributes'].items()}}
                if 'indices' in p:
                    q['indices'] = copy_accessor(p['indices'])
                if 'material' in p:
                    q['material'] = copy_material(p['material'])
                if 'mode' in p:
                    q['mode'] = p['mode']
                prims.append(q)
            new['meshes'].append({'name': mesh.get('name', ''), 'primitives': prims})
            mesh_map[mi] = len(new['meshes']) - 1
        new['nodes'].append({'name': n.get('name', ''), 'mesh': mesh_map[mi], 'matrix': m})
        new['nodes'][0]['children'].append(len(new['nodes']) - 1)
        # triangles for the STL, in world coordinates
        for p in doc['meshes'][mi]['primitives']:
            if p.get('mode', 4) != 4:
                continue
            pos = [apply(m, v) for v in accessor_data(doc, binchunk, p['attributes']['POSITION'])]
            idx = accessor_data(doc, binchunk, p['indices']) if 'indices' in p else list(range(len(pos)))
            for k in range(0, len(idx) - 2, 3):
                tris.append((pos[idx[k]], pos[idx[k + 1]], pos[idx[k + 2]]))
    if not new['materials']:
        del new['materials']
    while len(blob) % 4:
        blob.append(0)
    new['buffers'][0]['byteLength'] = len(blob)
    js = json.dumps(new, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(stem + '.glb', 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON') + js)
        f.write(struct.pack('<I4s', len(blob), b'BIN\x00') + bytes(blob))

    with open(stem + '.stl', 'wb') as f:
        hdr = b'DI-MORA P2 recovered display mesh, mm, Y up'
        f.write(hdr.ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            a, b, c = [tuple(v * 1000.0 for v in p) for p in (a, b, c)]
            u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            nx, ny, nz = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
            ln = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
            f.write(struct.pack('<12fH', nx / ln, ny / ln, nz / ln, *a, *b, *c, 0))
    print(f'{stem}: {len(kept)} parts, {len(tris)} triangles')
    for ni, _ in kept:
        print('  ', nodes[ni].get('name'))


if __name__ == '__main__':
    main()
