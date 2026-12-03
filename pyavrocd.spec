# -*- mode: python ; coding: utf-8 -*-
import os
import platform
from PyInstaller.utils.hooks import collect_submodules

binlist = []
if platform.uname().system == "Darwin":
    # The release workflow builds libusb itself and points here, because
    # Homebrew's bottle is built for the runner's own macOS and would set the
    # deployment target of the whole package. Without the variable -- a local
    # build on this machine -- the Homebrew copy is used as before.
    _libusb = os.environ.get("PYAVROCD_LIBUSB_PREFIX")
    if _libusb:
        binlist = [(_libusb + '/lib/libusb-1.0.0.dylib', '.'),
                   (_libusb + '/lib/libusb-1.0.a', '.'),
                   (_libusb + '/lib/libusb-1.0.dylib', '.')]
    elif platform.uname().machine == "x86_64":
        binlist = [('/usr/local/Cellar/libusb/1.0.*/lib/libusb-1.0.0.dylib','.'),
                   ('/usr/local/Cellar/libusb/1.0.*/lib/libusb-1.0.a', '.'),
                   ('/usr/local/Cellar/libusb/1.0.*/lib/libusb-1.0.dylib', '.')]
    else: # arm64
        binlist = [('/opt/homebrew/Cellar/libusb/1.0.*/lib/libusb-1.0.0.dylib','.'),
                   ('/opt/homebrew/Cellar/libusb/1.0.*/lib/libusb-1.0.a', '.'),
                   ('/opt/homebrew/Cellar/libusb/1.0.*/lib/libusb-1.0.dylib', '.')]


# Only the device descriptions: xavrdebugger loads them by name at runtime
# (getdeviceinfo("pyavrocd.deviceinfo.devices." + devicename)), so import
# analysis cannot see them. Collecting all of pyavrocd.deviceinfo would also
# drag in the three generator scripts harvest.py, collect.py and addsvd.py,
# and through addsvd its import of svd2py -- none of which the server imports.
hiddenimports = []
hiddenimports += collect_submodules('pyavrocd.deviceinfo.devices')
# jtag2.usb_backend imports libusb_package by name, which import analysis cannot see either; without
# it, its hook does not run and the bundle has no libusb-1.0.dll for JTAGICE mkII / AVR Dragon
# (measured: only a libusb0.dll that PyInstaller's pyusb hook found in the system). A dependency on
# Windows only.
if platform.uname().system == "Windows":
    hiddenimports += ['libusb_package']

# The SVD files travel as one archive, pyavrocd/svd.zip: 'monitor ioregister'
# reads the MCU's register description from it, and --svdexport writes them all
# out. It is not committed, so it is built here, on every run, from svd/ -- every
# PyInstaller call (release.yml, build-armeabihf.yml, by hand) gets a current one
# without a step of its own. The plain svd/ folder still goes into the Arduino
# tools package as well (packer.sh), where the cores' platform.txt finds it as
# {runtime.tools.avr-debugger.path}/svd/.
import subprocess
import sys
subprocess.run([sys.executable, os.path.join('extras', 'make_svd_zip.py')], check=True)
datalist : list = [(os.path.join('pyavrocd', 'svd.zip'), 'pyavrocd')]

# actions/python-versions builds its CPython unstripped, and PyInstaller bundles
# libpython as it finds it: the x86_64 and aarch64 artifacts came to 41 MB against
# 23.5 MB for i686, whose Python comes from the distribution and is stripped
# there. So strip on Linux. Not on macOS, where it touches the code signature and
# PyInstaller falls back to 'strip -S' anyway, and not on Windows, where the
# symbols live in separate .pdb files that are never collected. A missing strip
# binary does no harm -- PyInstaller catches the failure, warns and keeps the
# unstripped copy -- and it disables itself for libraries with an .hmac or .chk
# file beside them.
do_strip = platform.uname().system == 'Linux'

a = Analysis(
    ['pyavrocd/main.py'],
    pathex=['pyavrocd/deviceinfo/devices/', 'pyavrocd/deviceinfo'],
    binaries= binlist,
    datas=datalist,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
      pyz,
      a.scripts,
      [],
      exclude_binaries=True,
      name='pyavrocd',
      debug=False,
      bootloader_ignore_signals=False,
      strip=do_strip,
      upx=True,
      console=True,
      disable_windowed_traceback=False,
      argv_emulation=False,
      target_arch=None,
      codesign_identity=None,
      entitlements_file=None,
      contents_directory='pyavrocd-util',
    )
coll = COLLECT(
      exe,
      a.binaries,
      a.datas,
      strip=do_strip,
      upx=True,
      upx_exclude=[],
      name='pyavrocd',
    )

