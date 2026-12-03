"""
The SVD files (register descriptions) of the MCUs, shipped as one zip archive
beside this module. 'monitor ioregister' reads the description of the MCU at
hand from it, once per session and only when asked for, and --svdexport and
'monitor svdexport' write all of them out, for an IDE.

The archive is built from the repository's svd/ folder by extras/make_svd_zip.py.
In a source checkout where it has not been built, that folder is read instead;
a wheel or the stand-alone bundle has no such folder, so a release that lacks
the archive cannot hide behind it.
"""
import functools
import importlib.resources
import os
import zipfile
import xml.etree.ElementTree as ET
from typing import Any

ARCHIVE : str = "svd.zip"

def archive_path() -> str:
    """Where the archive is: beside this module, in a checkout, a wheel or the bundle"""
    return str(importlib.resources.files("pyavrocd") / ARCHIVE)

def checkout_folder() -> str:
    """The svd/ folder of a source checkout, one level above the package"""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "svd")

def source(path : str | None = None) -> str | None:
    """The archive (or, in a checkout without one, the svd/ folder) to read from; None if there is none"""
    if path:
        return path
    if os.path.isfile(archive_path()):
        return archive_path()
    if os.path.isdir(checkout_folder()):
        return checkout_folder()
    return None

def _names(where : str) -> list[str]:
    """The plain files of an archive or folder, without directory parts"""
    if os.path.isdir(where):
        return sorted(n for n in os.listdir(where) if os.path.isfile(os.path.join(where, n)) and
                      (n.endswith(".svd") or n in ("LICENSE", "README.md")))
    with zipfile.ZipFile(where) as archive:
        return [ n for n in archive.namelist() if not n.endswith('/') and os.path.basename(n) == n ]

def _content(where : str, name : str) -> bytes:
    """One file out of an archive or folder; KeyError if it is not there"""
    if os.path.isdir(where):
        if name not in _names(where):
            raise KeyError(name)
        with open(os.path.join(where, name), "rb") as f:
            return f.read()
    with zipfile.ZipFile(where) as archive:
        return archive.read(name)

def _text(element : ET.Element, tag : str) -> str:
    """The stripped text of a child, or "" when there is none"""
    return (element.findtext(tag) or "").strip()

def _number(element : ET.Element, tag : str) -> int:
    """A child holding a number, hexadecimal (0x...) or decimal"""
    return int(_text(element, tag), 0)

def _field(f : ET.Element) -> dict[str, Any]:
    result : dict[str, Any] = { 'name': _text(f, 'name'), 'description': _text(f, 'description'),
                                'bitRange': _text(f, 'bitRange') }
    values = f.findall('enumeratedValues/enumeratedValue')
    if values:
        result['enumeratedValues'] = { 'enumeratedValue':
                                       [ { 'name': _text(v, 'name'), 'description': _text(v, 'description'),
                                           'value': _number(v, 'value') } for v in values ] }
    return result

def _register(r : ET.Element) -> dict[str, Any]:
    result : dict[str, Any] = { 'name': _text(r, 'name'), 'description': _text(r, 'description'),
                                'addressOffset': _number(r, 'addressOffset'), 'size': _number(r, 'size') }
    fields = r.findall('fields/field')
    if fields:
        result['fields'] = { 'field': [ _field(f) for f in fields ] }
    return result

def parse(xml : bytes) -> dict[str, Any]:
    """
    The parts of an SVD file that 'monitor ioregister' needs, nested as svd2py
    nests them: device -> peripherals -> peripheral -> registers -> register ->
    fields -> field -> enumeratedValues -> enumeratedValue. Lists are always lists,
    also of one element; 'fields' and 'enumeratedValues' are left out when empty.
    Descriptions lose the blanks around them.
    """
    device = ET.fromstring(xml)
    peripherals = [ { 'name': _text(p, 'name'), 'description': _text(p, 'description'),
                      'baseAddress': _number(p, 'baseAddress'),
                      'registers': { 'register': [ _register(r) for r in p.findall('registers/register') ] } }
                    for p in device.findall('peripherals/peripheral') ]
    return { 'device': { 'name': _text(device, 'name'), 'peripherals': { 'peripheral': peripherals } } }

@functools.lru_cache(maxsize=4)
def read(device : str, path : str | None = None) -> dict[str, Any] | None:
    """The description of one MCU (e.g. 'atmega328p'), or None if there is none"""
    where = source(path)
    if where is None:
        return None
    try:
        return parse(_content(where, device.lower() + ".svd"))
    except (KeyError, FileNotFoundError):
        return None

def export(directory : str, path : str | None = None) -> list[str]:
    """
    Write every SVD file, with the licence and the README, into directory (created if
    need be). Returns the paths written; raises FileNotFoundError if there is nothing to
    export from, OSError if the directory cannot be written.
    """
    where = source(path)
    if where is None:
        raise FileNotFoundError("This installation of PyAvrOCD has no SVD files")
    os.makedirs(directory, exist_ok=True)
    written = []
    for name in _names(where):
        target = os.path.join(directory, name)
        with open(target, "wb") as out:
            out.write(_content(where, name))
        written.append(target)
    return written
