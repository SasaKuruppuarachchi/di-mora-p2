"""Zip a Gerber/drill folder with fixed timestamps (reproducible archive). Usage: fabzip.py <dir> <zip>"""
import os
import sys
import zipfile

src, dst = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
    for name in sorted(os.listdir(src)):
        zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        with open(os.path.join(src, name), "rb") as f:
            z.writestr(zi, f.read())
print(f"{os.path.basename(dst)}: {len(os.listdir(src))} files")
