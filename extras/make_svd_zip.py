#!/usr/bin/env python3
"""
Build pyavrocd/svd.zip from the repository's svd/ folder: every SVD file, the
licence they are published under, and the README. The archive is package data,
in the wheel as in the PyInstaller bundle; pyavrocd/svdzip.py reads it.

It is not committed. pyavrocd.spec builds it before every PyInstaller run, and
the release workflow before building the wheel. The same files give the same
archive: sorted, with a fixed time stamp.

    python3 extras/make_svd_zip.py            # build it
    python3 extras/make_svd_zip.py --check    # is it there and up to date?
"""
import argparse
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "svd")
TARGET = os.path.join(ROOT, "pyavrocd", "svd.zip")
FIXED_TIME = (2020, 1, 1, 0, 0, 0)

def members() -> list[str]:
    """What goes into the archive, sorted"""
    return sorted(n for n in os.listdir(SOURCE)
                  if n.endswith(".svd") or n in ("LICENSE", "README.md"))

def content(name : str) -> bytes:
    """One file of svd/"""
    with open(os.path.join(SOURCE, name), "rb") as f:
        return f.read()

def build() -> None:
    """Write the archive"""
    names = members()
    with zipfile.ZipFile(TARGET, "w") as archive:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, content(name), compresslevel=9)
    print("%s: %d files, %d bytes" % (os.path.relpath(TARGET, ROOT), len(names), os.path.getsize(TARGET)))

def check() -> bool:
    """Is the archive there, with exactly the files of svd/?"""
    if not os.path.isfile(TARGET):
        print("%s is missing" % os.path.relpath(TARGET, ROOT))
        return False
    with zipfile.ZipFile(TARGET) as archive:
        stale = archive.namelist() != members() or any(archive.read(n) != content(n) for n in members())
    if stale:
        print("%s does not match svd/" % os.path.relpath(TARGET, ROOT))
        return False
    print("%s is up to date" % os.path.relpath(TARGET, ROOT))
    return True

def main() -> int:
    """Build, or with --check only check"""
    parser = argparse.ArgumentParser(description="build the SVD archive that PyAvrOCD ships")
    parser.add_argument("--check", action="store_true", help="only check that it is there and up to date")
    if parser.parse_args().check:
        return 0 if check() else 1
    build()
    return 0

if __name__ == "__main__":
    sys.exit(main())
