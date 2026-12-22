#!/usr/bin/env python3
"""
This an end-to-end test running avr-gdb, debugging different test programs testing the
outputs of avr-gdb with Pexpect. The GDB server needs to be run separately using the
serv.h bash script.

The specification of the tests is given by the YAML file e2e.yml
"""

#pylint: disable=line-too-long,too-many-locals,too-many-lines
import fnmatch
from typing import Any
import pprint
import collections
import argparse
import logging
import textwrap
import sys
import copy
import re
import shutil
import subprocess
from time import sleep, monotonic
import os
import pexpect
from pexpect import spawn, run, EOF, TIMEOUT
import yaml
import usb
import usb.core
import usb.util
import serial
import serial.tools.list_ports
from pyavrocd import jtag1, jtag2

logger = logging.getLogger()
schema = { 'includes': [ '<STR>' ],
            'tests':
                 { '<STR>':
                       { 'virtual': '<BOOL>',
                         'requires': { 'ram_atmost': '<NUMBER>',
                                       'ram_atleast': '<NUMBER>',
                                       'flash_atmost': '<NUMBER>',
                                       'flash_atleast': '<NUMBER>',
                                       'boot': '<BOOL>',
                                       'dw': '<BOOL>',
                                       'jtag': '<BOOL>',
                                       'updi': '<BOOL>',
                                       'arduino': '<BOOL>',
                                       'cadc': '<BOOL>',
                                       'autopower': '<BOOL>',
                                       'nolto': '<BOOL>',
                                       'dirty': '<BOOL>',
                                       'onlyhwbp': '<BOOL>',
                                       'slowstep': '<BOOL>',
                                       'hwwatch': '<BOOL>',
                                       'resetto0': '<BOOL>' },
                         'import': '<STR>',
                         'after': '<STR>',
                         'sketch': '<STR>',
                         'serverargs': '<STR>',
                         'compilerargs': '<STR>',
                         'upload': '<STR>',
                         'steps': [ {
                             'import': '<STR>',
                             'stimulus': '<STR>',
                             'response': '<STR>',
                             'responses': [ '<STR>' ],
                             'success': '<STR>',
                             'fail': '<STR>',
                             'interrupt': '<NUMBER>',
                             'timeout': '<NUMBER>',
                             'restart_gdb': '<BOOL>' } ] } },
           'devices':
                  { '<STR>': {
                        'virtual': '<BOOL>',
                        'import': '<STR>',
                        'mcu': '<STR>',
                        'board': '<STR>',
                        'variant': '<STR>',
                        'pinout': '<STR>',
                        'chip': '<STR>',
                        'architecture': '<STR>',
                        'LTO': '<STR>',
                        'provides':
                             { 'ram': '<NUMBER>',
                               'flash': '<NUMBER>',
                               'boot': '<BOOL>',
                               'dw': '<BOOL>',
                               'jtag': '<BOOL>',
                               'updi': '<BOOL>',
                               'arduino': '<BOOL>',
                               'cadc': '<BOOL>',
                               'autopower': '<BOOL>',
                               'dirty': '<BOOL>',
                               'nolto': '<BOOL>',
                               'nolock': '<BOOL>',
                               'onlyhwbp': '<BOOL>',
                               'usb': '<BOOL>' },
                        'clocks': [ '<NUMBER>' ],
                        'core': '<STR>',
                        'led_builtin': '<NUMBER>',
                        'setup': '<STR>' } },
           'cores':
                  { '<STR>': {
                        'virtual': '<BOOL>',
                        'import': '<STR>',
                        'options': {
                            'cpu': '<BOOL>',
                            'clock': '<BOOL>',
                            'chip': '<BOOL>',
                            'bootloader': '<BOOL>',
                            'LTO': '<BOOL>',
                            'pinout': '<BOOL>',
                            'variant': '<BOOL>' },
                        'default': '<NUMBER>',
                        'toolchain': '<STR>',
                        'clock': {
                            '<NUMBER>': {
                                'code': '<STR>',
                                'value': '<STR>' } } } } }

def setup_options(parser : argparse.ArgumentParser) -> None:
    """
    Define the different options
    """
    parser.add_argument('-b', '--baud',
                            type=int,
                            dest='baud',
                            help='Communication speed of attached dw-link debugger or SerialUPDI adapter',
                            default=115200)
    parser.add_argument('-c', '--clock',
                            type=float,
                            dest='clock',
                            help='MCU clock frequency in MHz',
                            choices=[1, 2, 4, 5, 8, 10, 16, 20, 1.2, 9.6 ],
                            default=None)
    parser.add_argument('-d', '--device',
                            type=str,
                            dest='dev',
                            help='Device to debug')
    parser.add_argument('-p', '--pretty-print', dest='pp', action='store_true',
                            help="Pretty print specification and exit")
    parser.add_argument('-P', '--port', type=int, dest='port', default=2000,
                            help="Port of the GDB server (default 2000); needed for parallel runs")
    parser.add_argument('--power-cycle-command', dest='powercycle', default=None,
                            help="Passed on to the server: a command that power-cycles the target, so "
                            "that debugWIRE tests run unattended (give an absolute path: the server "
                            "runs in the copy of this folder when started by runparallel.py)")
    parser.add_argument('-s', '--spec-file', dest='spec', default='e2e.yml',
                            help='Specfication file (default e2e.yml)')
    parser.add_argument('--toolchain', dest='toolchain', default=None,
                            help="Folder with the avr-gcc for the make sketches (default: the core's "
                            "'toolchain' in cores.yml, else the first avr-gcc on the PATH)")
    parser.add_argument('-u', '--usbsn', dest='usbsn', default=None,
                            help="Serial number (or its end) of the debugger to use, "
                            "when more than one is attached")
    parser.add_argument('-t', '--test', dest='script', action='append',
                            help="Test to execute (give multiple times) (default all compatible tests)")
    parser.add_argument('-v', '--verbose',
                        default='info', choices=['debug', 'info',
                                                     'warning', 'error', 'critical'],
                        help="Logging verbosity level")

def fatal_error(filename : str, *messages : str) -> None:
    """
    Reports error and then exits.
    """
    logger.critical("Fatal Error with specification file: %s", filename)
    for m in messages:
        logger.critical(m)
    sys.exit(1)

def parse_specification(specfile : str) -> dict [ str, Any ]:
    """
    Parse the specification, which can contain an 'includes' entry.
    The list of of include files is then visited as well. Cyclic includes
    are forbidden.
    """
    result : dict[str, Any] = { }
    openlist = [ specfile ]
    closedlist = [ ]
    while openlist:
        nextspec = openlist.pop()
        closedlist.append(nextspec)
        try:
            with open(nextspec, "r", encoding='utf-8') as f:
                nextresult = yaml.safe_load(f)
        except FileNotFoundError:
            fatal_error(nextspec, "No such file!")
        except yaml.parser.ParserError as m:
            fatal_error(nextspec, "Parsing error: %s" % str(m))
        except yaml.scanner.ScannerError as m:
            fatal_error(nextspec, "Scanner error: %s" % str(m))
        check_spec(schema, nextresult, [], nextspec)
        if not set(openlist+closedlist).isdisjoint(nextresult.get('includes', [ ])):
            fatal_error("There are includes that have appeared in other files", nextspec)
        openlist += nextresult.get('includes', [ ])
        if 'includes' in nextresult:
            del nextresult['includes']
        result = merge_specs(nextspec, result, nextresult)
    return result

def check_spec(item : dict [ str, Any ] , d : str | float | dict | list,
                     chain : list [ Any ], filename : str) -> None:
    """
    Check the spec 'd' against a schema 'item'
    'chain' is the chain of keys so far and 'filename' is the current
    spec filename. Both are only used to provide reasonable error messages.
    """
    if item == '<NUMBER>':
        if not isinstance(d, (int, float)):
            fatal_error(filename,
                            "There is an error in path %s" % chain,
                            "Expected '%s' to be a number" % d)
    elif item == '<BOOL>':
        if not isinstance(d, bool) and d is not None:
            fatal_error(filename,
                            "There is an error in path %s" % chain,
                            "Expected '%s' to be a bool" % d)
    elif item == '<STR>':
        if not isinstance(d, str):
            fatal_error(filename,
                            "There is an error in path %s" % chain,
                            "Expected '%s' to be a string" % d)
    elif isinstance(item, list):
        if not isinstance(d, list):
            fatal_error(filename,
                            "There is an error in path %s" % chain,
                            "Expected that '%s' is a list" % d)
        for el in d:
            check_spec(item[0], el, chain, filename)
    elif isinstance(item, dict):
        if not isinstance(d, dict):
            fatal_error(filename,
                            "There is an error in path %s" % chain,
                            "Expected that '%s' is a dict" % d)
        else:
            legal = list(item.keys())
            used = list(d.keys())
            if legal == [ '<STR>' ]:
                if not all(isinstance(s, str) for s in used):
                    fatal_error(filename,
                                    "There is an error in path %s" % chain,
                                    "Expected strings as keys but got '%s'" % used)
                else:
                    for k in used:
                        check_spec(item['<STR>'], d[k], chain + [k], filename)
            elif legal == [ '<NUMBER>' ]:
                if not all(isinstance(n, (float, int)) for n in used):
                    fatal_error(filename,
                                    "There is an error in path %s" % chain,
                                    "Expected only numbers as keys but got '%s'" % used)
                else:
                    for k in used:
                        check_spec(item['<NUMBER>'], d[k], chain + [k], filename)
            else:
                if not set(used) <= set(legal):
                    fatal_error(filename,
                                    "There is an error in path %s" % chain,
                                    "Expected only keys %s but got %s" % (legal, used))
                else:
                    for k in used:
                        check_spec(item[k], d[k], chain + [k], filename)


def merge_specs(filename : str, result : dict [ str , Any ], new : dict [ str, Any ]) -> dict [ str, Any ]:
    """
    Merges specs into one big spec.
    'filename' is the file name of the current spec file
    'result' is the result accumulated so far before the merge
    'new' is rthe spec we just read
    Note that all spec files can contain entries under the keys 'tests', 'devices', 'cores'.
    However, the inside these categories the keays have to be unique.
    """
    for top in ('tests', 'devices', 'cores'):
        if top in new:
            if top not in result:
                result[top] = { }
            for k,v in new[top].items():
                if k in result[top]:
                    fatal_error(filename,
                    "Key '%s' in category '%s' has been used before" % (k,top))
                result[top][k] = v
    return result


def deep_update(source : dict [ Any, Any ], overrides : dict [ Any, Any ]) -> dict [ Any, Any ]:
    """
    Update a nested dictionary or similar mapping.
    Modify ``source`` in place.
    """
    for key, value in overrides.items():
        if isinstance(value, collections.abc.Mapping) and value:
            returned = deep_update(source.get(key, {}), dict(value))
            source[key] = returned
        else:
            source[key] = overrides[key]
    return source

def process_imports(spec : dict[ str, Any ]) -> None:
    """
    Go over the three spec categories and add specified imports (except for the steps list, which will be covered later).
    Multi level imports are possible. We only stop when no more import is requested. So, so do not to request
    a cyclic import!
    """
    while True:
        importing = False
        for d in [ 'tests', 'devices', 'cores' ]:
            for k,v in spec[d].items():
                if 'import' in v.keys():
                    importing = True
                    i = v['import']
                    if i not in spec[d]:
                        logger.critical("Tried to import '%s' in specification of '%s', but failed", i, k)
                        sys.exit(1)
                    new = copy.deepcopy(spec[d][i])
                    new.pop('virtual', None)
                    v.pop('import', None)
                    new = deep_update(new,v)
                    spec[d][k] = new
        if not importing:
            break

def apply_core_lto(spec : dict [ str, Any ]) -> None:
    """
    'nolto' (LTO can be switched off, which C++ type information needs) is declared with the MCU
    families, on the assumption of a core with an LTO menu. It only holds if the device's core has
    such an option ('LTO: true' among its options); the Arduino core, for one, always compiles
    with -flto.
    """
    for name, device in spec['devices'].items():
        provides = device.get('provides') or {}
        core = spec['cores'].get(device.get('core'), {})
        if provides.get('nolto') and not (core.get('options') or {}).get('LTO'):
            provides['nolto'] = False
            logger.debug("Device '%s': its core '%s' cannot switch off LTO", name, device.get('core'))

def import_steps(spec : dict [ str, Any ]) -> None:
    """
    Splice in a step list at the point where the import is mentioned. The imports are
    resolved recursively, so an imported test may import other tests itself, and the
    order in which the tests appear in the specification does not matter. Cyclic imports
    are reported instead of being expanded until we run out of memory.
    """
    resolved : dict [ str, list [ dict [ str, Any ] ] ] = { }
    pending : list [ str ] = [ ]

    def resolve(name : str, importer : str) -> list [ dict [ str, Any ] ]:
        if name in resolved:
            return resolved[name]
        if name in pending:
            logger.critical("Cyclic step imports: %s", " -> ".join(pending + [ name ]))
            sys.exit(1)
        test = spec['tests'].get(name, None)
        if test is None:
            logger.critical("Could not import '%s' steps into '%s'.", name, importer)
            sys.exit(1)
        pending.append(name)
        newlist : list [ dict [ str, Any ] ] = [ ]
        for s in test.get('steps', [ ]):
            if 'import' in s:
                newlist += resolve(s['import'], name)
            else:
                newlist.append(s)
        pending.pop()
        resolved[name] = newlist
        return newlist

    for t in spec['tests']:
        spec['tests'][t]['steps'] = resolve(t, t)

# Libraries the sketches need, kept here so that every machine compiles the same
# thing. Without this the compilation depends on what happens to sit in the
# sketchbook of whoever runs the tests.
LIBRARIES = "libraries"

AVRDUDE_MIN = (8, 0)

def avrdude_version() -> tuple [ int, int ] | None:
    """
    Version of the avrdude on PATH, which is the one the sketch Makefiles call.
    That is not the avrdude arduino-cli uses for uploads; a core brings its own.
    """
    try:
        done = subprocess.run(["avrdude"], capture_output=True, text=True,
                              timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.search(r"version\s+(\d+)\.(\d+)", done.stdout + done.stderr, re.IGNORECASE)
    return (int(found.group(1)), int(found.group(2))) if found else None

def check_avrdude(spec : dict [ str, Any ], script_list : list [ str ]) -> bool:
    """
    Some sketch Makefiles set fuses with 'avrdude -T "config ..."', which needs
    avrdude 8 or later. Those recipes are prefixed with '-', so make swallows the
    failure and the test then runs against fuses that were never changed. Refuse
    to start instead of measuring the wrong thing.
    """
    needy = [ ]
    for test in script_list:
        sketch = spec['tests'][test].get('sketch')
        if not sketch:
            continue
        makefile = os.path.join('sketches', sketch, 'Makefile')
        if not os.path.exists(makefile):
            continue
        with open(makefile, encoding="utf-8") as src:
            if any('avrdude' in line and ' -T' in line for line in src):
                needy.append(test)
    if not needy:
        return True
    version = avrdude_version()
    if version is None:
        logger.critical("No avrdude on PATH, but %s set fuses with it", sorted(needy))
        return False
    if version < AVRDUDE_MIN:
        logger.critical("avrdude %d.%d is too old for %s, which need 'avrdude -T config' "
                        "from version %d.%d on", version[0], version[1], sorted(needy),
                        AVRDUDE_MIN[0], AVRDUDE_MIN[1])
        return False
    return True

def check_clocks(spec : dict [ str, Any ]) -> None:
    """
    Check that every clock frequency a device offers has an entry in the clock table of
    its core, and that the core's default clock is one the device offers. Both can go
    wrong unnoticed when a device inherits its clock list from a chip but overrides the
    core, or when a core inherits a clock table from a core with a different set.
    """
    cores = spec.get('cores', { })
    problems : list [ str ] = [ ]
    for name, dev in spec.get('devices', { }).items():
        if dev.get('virtual'):
            continue
        core = dev.get('core', None)
        if core is None:
            continue
        if core not in cores:
            problems.append(f"{name}: core '{core}' is not described in the specification")
            continue
        table = cores[core].get('clock', { })
        clocks = dev.get('clocks', [ ])
        unknown = [c for c in clocks if c not in table]
        if unknown:
            problems.append(f"{name}: core '{core}' has no clock entry for "
                                f"{', '.join(str(u) for u in unknown)} MHz")
        default = cores[core].get('default', None)
        if default is not None and clocks and default not in clocks:
            problems.append(f"{name}: default clock {default} MHz of core '{core}' "
                                f"is not among the clocks of this device")
    if problems:
        for p in problems:
            logger.critical("%s", p)
        sys.exit(1)

def select_tests(spec : dict[ str, Any], dev : str, candidates : list[ str ]) -> tuple [ list [str ], list [ str ] ]:
    """
    Select tests according to which requirements are satisfied by the DUT.
    Returns list of all non-virtual tests, and all selected tests
    """
    testlist = [ ]
    alltests = candidates if candidates else [ t for t in spec['tests'] if 'virtual' not in spec['tests'][t]]
    provides = spec['devices'][dev]['provides']
    for t in alltests:
        if t not in spec['tests']:
            logger.critical("%s is not a known test", t)
            sys.exit(1)
        if requirements_met(spec['tests'][t].get('requires',{ }), provides):
            logger.debug("Test selected: %s", t)
            testlist.append(t)
        else:
            if candidates:
                logger.warning("Test '%s' is not feasible for %s", t, dev)
            else:
                logger.debug("Test '%s' is not feasible for %s", t, dev)
    return alltests, testlist

def order_tests(spec : dict[ str, Any], dev : str, selected : list[ str ]) -> list [ str ]:
    """
    Make every test that has to run directly after another one ('after') follow it,
    inserting the predecessor (and its own predecessors) where they do not already
    come right before. A predecessor shared by two tests therefore runs twice. A test
    that has already run as a predecessor is not run again, and a test whose
    predecessor is not feasible for the DUT is dropped.
    """
    provides = spec['devices'][dev]['provides']
    ordered : list [ str ] = [ ]
    inserted : list [ str ] = [ ] # run as predecessors, not (yet) as selected tests
    for t in selected:
        chain = [ t ]
        while pred := spec['tests'][chain[0]].get('after', None):
            if pred not in spec['tests'] or spec['tests'][pred].get('virtual', False):
                logger.critical("Test '%s' has to run after '%s', which is not a known test", chain[0], pred)
                sys.exit(1)
            if pred in chain:
                logger.critical("Cycle in 'after': %s", " -> ".join([ pred ] + chain))
                sys.exit(1)
            chain.insert(0, pred)
        needed = chain[:-1]
        infeasible = [ p for p in needed if not requirements_met(spec['tests'][p].get('requires', { }), provides) ]
        if infeasible:
            logger.warning("Test '%s' is not feasible for %s: it has to run after '%s'", t, dev, infeasible[-1])
            continue
        if t in inserted:
            inserted.remove(t)
            continue
        if needed and ordered[-len(needed):] != needed:
            logger.info("Test '%s' has to run directly after %s", t, needed)
            ordered += needed
            inserted += needed
        ordered.append(t)
    return ordered

def requirements_met(req : dict[ str, Any ], prov : dict[ str, Any ]) -> bool:
    """
    Check that all requirements 'req' are provided by 'prov'
    """
    ok = True
    for r in req:
        if r == 'ram_atleast':
            if req[r] > prov['ram']:
                ok = False
        elif r == 'ram_atmost':
            if req[r] < prov['ram']:
                ok = False
        elif r == 'flash_atleast':
            if req[r] > prov['flash']:
                ok = False
        elif r == 'flash_atmost':
            if req[r] < prov['flash']:
                ok = False
        else:
            if req[r] != prov.get(r, False):
                ok = False
    return ok

def check_ports(usbsn : str | None = None) -> str | None:
    """
    The serial port of a dw-link (version 7 or later): every USB serial port, or the one whose name
    ends in 'usbsn', is asked for the mkII sign-on at the start speed. Opening the port may reset
    the Arduino, so the sign-on is tried for a few seconds.
    """
    for s in serial.tools.list_ports.comports():
        if s.vid is None or (usbsn and not s.device.endswith(usbsn)):
            continue
        try:
            transport = jtag2.Jtag2SerialTransport(s.device)
        except jtag2.Jtag2Error:
            continue
        try:
            protocol = jtag2.Jtag2Protocol(transport)
            deadline = monotonic() + 4
            while monotonic() < deadline:
                try:
                    if protocol.sign_on(300).ident == 'dw-link':
                        protocol.sign_off()
                        return s.device
                    break
                except jtag2.Jtag2Error:
                    transport.flush()
        finally:
            transport.close()
    return None

def check_mki_ports(usbsn : str | None = None) -> str | None:
    """
    The serial port of a JTAGICE mkI: every USB serial port, or the one whose name ends in 'usbsn',
    is asked for the mkI sign-on (AVR060). A probe found at another speed than the start speed is
    set back to it, where avrdude and the server look first.
    """
    for s in serial.tools.list_ports.comports():
        if s.vid is None or (usbsn and not s.device.endswith(usbsn)):
            continue
        try:
            transport = jtag1.Jtag1SerialTransport(s.device)
        except jtag1.Jtag1Error:
            continue
        try:
            protocol = jtag1.Jtag1Protocol(transport)
            if protocol.sync() != jtag1.START_BAUD:
                protocol.set_baud(jtag1.START_BAUD)
            return s.device
        except jtag1.Jtag1Error:
            pass
        finally:
            transport.close()
    return None

def check_serialupdi_ports(usbsn : str | None = None) -> str | None:
    """
    The serial port of a SerialUPDI adapter: the only USB serial port, or the one whose name ends
    in 'usbsn'. Nothing on it can be asked, as for the server (-t serialupdi); a SIB read here would
    leave UPDI enabled for the server, and such starts failed now and then (2026-12-20).
    """
    ports = [s.device for s in serial.tools.list_ports.comports()
             if s.vid is not None and (not usbsn or s.device.endswith(usbsn))]
    if len(ports) > 1:
        logger.critical("More than one serial port for SerialUPDI, select one with -u: %s", ", ".join(ports))
        sys.exit(1)
    return ports[0] if ports else None

# USB vendor IDs of the debug probes: Atmel, and Microchip for the PICkit 5 in CMSIS-DAP mode
PROBE_VENDORS : tuple[int, ...] = (0x3EB, 0x4D8)

# What a probe adds to the 'provides' of the device it debugs, by avrdude's programmer name
PROBE_PROVIDES : dict[str, dict[str, Any]] = {
    # JTAGICE mkI: PyAvrOCD sets only hardware breakpoints with it; a safe single step takes about
    # 300 ms (the probe refreshes its copy of the I/O registers after every stop); its reset
    # starts at 0, whatever BOOTRST says (measured on an ATmega16)
    'jtag1' : { 'onlyhwbp' : True, 'slowstep' : True, 'resetto0' : True, 'hwwatch' : True },
    # JTAG: the OCD's data comparators give hardware watchpoints (2 bytes), with the EDBG probes,
    # the JTAGICE mkII, the AVR Dragon and the mkI (above)
    'atmelice_jtag' : { 'hwwatch' : True },
    'powerdebugger_jtag' : { 'hwwatch' : True },
    'pickit4_jtag' : { 'hwwatch' : True },
    'snap_jtag' : { 'hwwatch' : True },
    'pickit5_jtag' : { 'hwwatch' : True },
    'pickit_basic_jtag' : { 'hwwatch' : True },
    'jtag2' : { 'hwwatch' : True },
    'dragon_jtag' : { 'hwwatch' : True },
    }

def usb_serial(dev : Any) -> str:
    """
    Serial number of a USB device, or '' if it cannot be read
    """
    try:
        # the JTAGICE mkII ends its serial number with a NUL
        return str(usb.util.get_string(dev, dev.iSerialNumber) or '').rstrip('\0')
    except (usb.core.USBError, ValueError, NotImplementedError):
        return ''

def identify_programmer(intf : str, usbsn : str | None = None) -> tuple [ str, str ]:
    """
    Return pair of debugger id and port name for avrdude
    'intf' must be one of 'isp', 'jtag', or 'updi'
    'usbsn' selects one of several attached debuggers by (the end of) its serial number;
    avrdude then gets 'usb:<serial number>' as its port
    """
    debuggers = { 0x2140: 'jtag3',
                  0x2141: 'atmelice_',
                  0x2144: 'powerdebugger_',
                  0x2111: 'xplainedpro_',
                  0x2169: 'xplainedpro_',
                  0x2145: 'xplainedmini_',
                  0x2175: 'pkobn_',
                  0x2177: 'pickit4_',
                  0x2180: 'snap_',
                  0x90B0: 'pickit5_',     # PICkit 5 in CMSIS-DAP mode (VID 0x04D8)
                  0x90B1: 'snap_',        # Snap with the CMSIS-DAP v2 firmware (VID 0x04D8)
                  0x90AC: 'pickit_basic_',  # PICkit Basic in CMSIS-DAP mode (VID 0x04D8)
                  0x90AF: 'pickit4_',     # PICkit 4 with the CMSIS-DAP v2 firmware (VID 0x04D8)
                  0x2103: 'jtag2',        # JTAGICE mkII: 'jtag2' for JTAG, 'jtag2isp' (see below)
                  0x2107: 'dragon_' }

    tools = [d for d in usb.core.find(find_all=True) if
                       d.idVendor in PROBE_VENDORS and d.idProduct in debuggers]
    if usbsn:
        tools = [d for d in tools if usb_serial(d).endswith(usbsn)]
    if len(tools) > 1:
        logger.critical("More than one debug tool connected! Select one with -u.")
        sys.exit(1)
    if len(tools) == 1:
        name = debuggers[tools[0].idProduct] + intf
        if tools[0].idProduct == 0x2103:  # avrdude calls the mkII's JTAG programmer just 'jtag2'
            name = 'jtag2' if intf == 'jtag' else 'jtag2' + intf
        return name, ("usb:" + usb_serial(tools[0])) if usbsn else "usb"
    if intf == 'isp': # dw-link, as an ISP programmer for avrdude
        portname = check_ports(usbsn)
        if portname:
            return 'jtag2isp', portname
    if intf == 'jtag': # JTAGICE mkI
        portname = check_mki_ports(usbsn)
        if portname:
            return 'jtag1', portname
    if intf == 'updi': # SerialUPDI
        portname = check_serialupdi_ports(usbsn)
        if portname:
            return 'serialupdi', portname
    if usbsn:
        logger.critical("No debugger with serial number '%s' found", usbsn)
        sys.exit(1)
    logger.critical("No compatible debugger found")
    sys.exit(1)

def build_fqbn(dev : str, clock_value : float , spec : dict [ str, Any ]) -> str:
    """
    Build up the FQBN.
    """
    # Basic FQBN consisting out of core, architecture, and board
    fqbn = ( spec['devices'][dev]['core'] + ':' + spec['devices'][dev]['architecture'] +
        ':' +  spec['devices'][dev]['board'] )
    options_dict = spec['cores'][spec['devices'][dev]['core']].get('options',{})

    # Determine all applicable options
    options = [o for o in options_dict if options_dict[o] and (o in spec['devices'][dev] or o == 'clock')]
    logger.debug("Possible options: %s", options)

    # Now add all applicable options, first needs to be attached using ':'
    sep = ':'
    while options:
        if 'chip' in options: # add chip first (if applicable)
            opt = 'chip'
            options.remove('chip')
        else:
            opt = options.pop()
        if opt == 'clock':
            val = spec['cores'][spec['devices'][dev]['core']]['clock'][clock_value]['code']
        else:
            val = spec['devices'][dev][opt]
        fqbn += sep + opt + '=' + val
        sep = ','
    return fqbn

def version_key(name : str) -> list [ Any ]:
    """
    Sort key for version strings like 7.3.0-atmel3.6.1-azduino7b1: numbers as numbers
    """
    return [ (0, int(t)) if t.isdigit() else (1, t) for t in re.split(r'(\d+)', name) if t ]

def resolve_toolchain(spec : dict [ str, Any ], dev : str, override : str | None) -> str | None:
    """
    Folder of the avr-gcc for the make sketches of 'dev', or None for the PATH as it is.
    --toolchain wins; otherwise the core's 'toolchain' in cores.yml names an arduino-cli
    tool as '<package>:<tool>', of which the newest installed version is taken. The
    location of arduino-cli's data folder differs between hosts, which is why the spec
    names the tool and not the path.
    """
    if override:
        folder = override
    else:
        wanted = spec['cores'][spec['devices'][dev]['core']].get('toolchain', None)
        if not wanted:
            return None
        package, tool = wanted.split(':')
        data = subprocess.run(['arduino-cli', 'config', 'get', 'directories.data'],
                              capture_output=True, text=True, check=False).stdout.strip()
        base = os.path.join(data, 'packages', package, 'tools', tool)
        versions = sorted((v for v in os.listdir(base)) if os.path.isdir(base) else [], key=version_key)
        if not versions:
            logger.critical("Toolchain '%s' of core '%s' is not installed (no %s)",
                            wanted, spec['devices'][dev]['core'], base)
            sys.exit(1)
        folder = os.path.join(base, versions[-1], 'bin')
    if not shutil.which('avr-gcc', path=folder):
        logger.critical("No avr-gcc in %s", folder)
        sys.exit(1)
    logger.info("Toolchain for make: %s", folder)
    return folder

def check_make_toolchain(spec : dict [ str, Any ], dev : str, script_list : list [ str ],
                             toolchain : str | None) -> bool:
    """
    The make sketches need an avr-gcc. resolve_toolchain has checked a configured one; without
    one, the PATH has to provide it, which it does not on every host. Refuse to start then,
    naming the tests that would fail and the two ways out.
    """
    if toolchain is not None:
        return True
    def compiles(test : str) -> bool:
        """Does the Makefile of the test's sketch call the compiler? Some only run avrdude."""
        sketch = spec['tests'][test].get('sketch')
        makefile = os.path.join('sketches', sketch or '', 'Makefile')
        if not sketch or not os.path.exists(makefile):
            return False
        with open(makefile, encoding="utf-8") as src:
            return any(re.search(r'avr-gcc|\$\((CC|CXX)\)', line) for line in src)
    needy = [ test for test in script_list if compiles(test) ]
    if not needy or shutil.which('avr-gcc'):
        return True
    logger.critical("No avr-gcc on the PATH, but %s are built with make; give --toolchain or a "
                    "'toolchain' for core '%s' in cores.yml", sorted(needy), spec['devices'][dev]['core'])
    return False

def run_compile_command(cmd : str, toolchain : str | None = None) -> bool:
    """
    Compile sketch by running 'cmd' and return success value.
    'toolchain' is put first on the PATH for this command.
    """
    logger.debug("Command: %s", cmd)
    env = None
    if toolchain:
        env = dict(os.environ, PATH=toolchain + os.pathsep + os.environ.get('PATH', ''))
    cmd_out, exit_status =  run(cmd, withexitstatus=1, env=env)
    logger.debug("Result: %s", cmd_out.decode("utf-8"))
    return exit_status == 0


def compile_arduino(sketch : str, spec : dict [ str, Any ],
                        dev : str, clock : float) -> bool:
    """
    Compile an Arduino sketch
    """
    logger.info("Compile '%s.ino' with arduino-cli for %s / clock: %s MHz", sketch, dev, clock)
    fqbn = build_fqbn(dev, clock, spec)
    logger.info("FQBN: %s", fqbn)
    cmd = f"arduino-cli compile --clean -b {fqbn} --export-binaries"
    cmd += f" --libraries {LIBRARIES}"     # so that a host's sketchbook does not matter
    cmd += f" --optimize-for-debug --output-dir sketches/{sketch} sketches/{sketch}"
    return run_compile_command(cmd)

def compile_make(sketch : str, spec : dict [ str, Any ],
                     dev : str, clock : float, prog : str, port : str,
                     toolchain : str | None = None) -> bool:
    """
    Call make.
    """
    logger.info("Compile '%s' with make for %s / clock: %s MHz", sketch, dev, clock)
    mcu = spec['devices'][dev]['mcu']
    cclock = spec['cores'][spec['devices'][dev]['core']]['clock'][clock]['value']
    # A Makefile that sets fuses needs to know which the part has. DWEN in
    # particular exists only on debugWIRE parts, and some tests run on JTAG parts
    # as well.
    provides = spec['devices'][dev]['provides']
    caps = " ".join(f"{name.upper()}={'yes' if provides.get(name) else 'no'}"
                    for name in ('dw', 'jtag', 'updi'))
    # A board that declares 'nolock' cannot have its lock bits written, whatever
    # debugger is attached to it: on the Xplained Mini boards the SUFFER fuses
    # prevent it. An mEDBG counts as well, because an Xplained Mini run as the
    # bare chip it carries picks a device entry that knows nothing of the board.
    medbg = prog.startswith('xplainedmini')
    if medbg and not provides.get('nolock'):
        logger.warning("The attached debugger is an mEDBG, which cannot write lock bits, "
                       "although device '%s' does not declare 'nolock'", dev)
    caps += " LOCK=" + ("no" if provides.get('nolock') or medbg else "yes")
    cmd = f"make -C sketches/{sketch} PORT={port} MCU={mcu} F_CPU={cclock} PROG={prog}"
    cmd += f" {caps} fresh"
    wait_for_probe(port)
    return run_compile_command(cmd, toolchain)

def wait_for_probe(port : str, timeout : float = 5.0) -> None:
    """
    The JTAGICE mkII and the AVR Dragon leave the bus for about 3 s after a sign-off, the one of
    the server of the previous test as well. avrdude started in that time does not find them.
    So, for a port 'usb:<serial number>', wait until that probe is back.
    """
    if not port.startswith("usb:"):
        return
    wanted = port[4:]
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if any(usb_serial(d) == wanted for d in usb.core.find(find_all=True,
                   custom_match=lambda dev: dev.idVendor in PROBE_VENDORS)):
            return
        sleep(0.3)
    logger.warning("Probe with serial number %s did not come back within %.0f s", wanted, timeout)

#pylint: disable=unused-argument
def do_upload(sketch : str, upload_options : str,
                  spec : dict  [ str, Any ], dev : str,
                  programmer : str, port : str) -> bool:
    """
    Upload a sketch
    """
    return False

def progress() -> None:
    """
    Just print a dot to signal progress
    """
    print(".",end='')
    sys.stdout.flush()

def report_failure(child : pexpect.spawn , mes : str) -> tuple [ bool, int ]:
    """
    Report failure and exit.
    """
    print()
    child.close()
    logger.error(mes)
    return False, 0

def match(line : str, expect_list : list [ str ]) -> bool:
    """
    Check whether the 'expect_list' contains a wildcard string that matches into the 'line'
    returned by the debugger. Return a boolean value.
    """
    for p in expect_list:
        if fnmatch.filter(line.split('\n'), '*' + p + '*'):
            return True
    return False

def remove_echo(cmd : str, response : str) -> str:
    """
    Remove echo from response.
    """
    response = response.replace("\n", " ").replace("\r", "")
    echo = f"{cmd} +{cmd} "
    index = response.find(cmd)+len(echo)
    if response.find(cmd) >= 0:
        return response[index+8:]
    return response

def exec_step(child : pexpect.spawn, step : dict [ str, Any ]) -> tuple [ bool, int ]:
    """
    Execute one step and return whether the step was successful. In addition return 1, 0, -1 if the step
    was finished with early success, regularly, or with early failure, respectively.
    """
    progress()
    logger.debug("Sending command '%s'", step['stimulus'])
    try:
        child.sendline(step['stimulus'])
    except OSError:
        child.close()
        return False, 0
    interrupt = step.get('interrupt', None)
    if interrupt:
        child.expect(["\\+", TIMEOUT], timeout=5) # wait for the + of the GDB tracer
        sleep(interrupt)
        child.sendcontrol('C')
        logger.debug("Sending ^C")
        sleep(1)
        resp = child.expect([ r"\(gdb\)", TIMEOUT, EOF],
                                timeout=5)
        if resp >= 1:
            return report_failure(child,
                        "Received TIMEOUT/EOF in response to ^C after '%s'" %
                            step['stimulus'])
        if not match(child.before, [ "SIGINT" ]):
            return report_failure(child,
                                      "After sending %s and ^C expected SIGINT but got %s" %
                                      (step['stimulus'], child.before))
        return True, 0
    resp = child.expect([r"\(gdb\)", TIMEOUT, EOF,
                             r'Please power-cycle the target system'],
                            timeout=step.get('timeout', 5))
    if resp == 3:
        print()
        logger.warning("*** Power-cycle target system! ***")
        resp = child.expect([ r"\(gdb\)", TIMEOUT, EOF], timeout=60)
        if resp != 0:
            return report_failure(child, "Failed during power-cycling")
    logger.debug("Response: %s", remove_echo(step['stimulus'], child.before))
    if resp >= 1:
        if step['stimulus'] == 'quit':
            return True, 0
        return report_failure(child,
                            "Received TIMEOUT or EOF after '%s'" %
                                  step['stimulus'])
    expect_list = step.get('responses', [])
    if not expect_list and step.get('response', None):
        expect_list = [ step['response'] ]
    if expect_list:
        if match(child.before, expect_list):
            return True, 0
        return report_failure(child, "After sending %s expected %s but got %s" %
                                  (step['stimulus'], expect_list, child.before))
    if step.get('success', False):
        if match(child.before, [ step['success'] ]):
            return True, 1
        return True, 0
    if step.get('fail', False):
        if match(child.before, [ step['fail'] ]):
            return True, -1
        return True, 0
    return True, 0


def server_options(args : argparse.Namespace, spec : dict [ str, Any ]) -> list [ str ]:
    """
    Options for pyavrocd.options beyond the test's own: the server gets the same probe and
    port as the tests, and the stimuli connect to that port
    """
    serveropts : list [ str ] = []
    if args.usbsn:
        serveropts += [ '-u', args.usbsn ]
    if args.powercycle:
        serveropts += [ '--power-cycle-command', args.powercycle ]   # one line: spaces are fine
    if args.baud != 115200:
        serveropts += [ '--dw-link-baud', str(args.baud) ]   # e.g. 57600 on an XMini
    if args.port != 2000:
        serveropts += [ '-p', str(args.port) ]
        replaced = 0
        for test in spec['tests'].values():
            for step in test.get('steps', None) or []:
                if ':2000' in step.get('stimulus', ''):
                    step['stimulus'] = step['stimulus'].replace(':2000', f':{args.port}')
                    replaced += 1
        logger.debug("GDB server port %d in %d stimuli", args.port, replaced)
    return serveropts

def exec_all_steps(script : str, steps : list [ dict [ str, Any ] ], dev : str, spec : dict [ str , Any],
                       serveropts : list [ str ] | None = None) -> bool:
    """
    Run the script in AVR-GDB
    'serveropts' go into pyavrocd.options in addition to the test's own (port, probe)
    """
    print("Running", script, end='')
    sys.stdout.flush()
    sketch = spec['tests'][script].get('sketch', '')
    binary = ""
    if sketch:
        binary = "sketches/" + sketch + "/" + sketch + ".ino.elf"
        logger.debug("Check for %s", binary)
        if not os.path.exists(binary):
            binary = "sketches/" + sketch + "/" + sketch + ".elf"
            if not os.path.exists(binary):
                logger.critical("Binary not found")
                sys.exit(1)
    with open("pyavrocd.options", "w", encoding="utf-8") as f:
        f.write("\n".join(['-d', spec['devices'][dev]['mcu'], '-m', 'all' ] + (serveropts or [])))
        f.write("\n")
        if spec['tests'][script].get('serverargs', None):
            f.write("\n".join(spec['tests'][script]['serverargs'].split(" ")))
    sleep(1)
    child = start_gdb(script, binary)
    if child is None:
        return False
    for s in steps:
        if s.get('restart_gdb', False):
            # a new GDB process with the same ELF file; the server keeps running (extended-remote)
            child.close(force=True)
            logger.debug("GDB restarted")
            child = start_gdb(script, binary)
            if child is None:
                return False
            continue
        ok, succfail = exec_step(child, s)
        if not ok:
            child.close()
            return False
        if succfail != 0:
            child.close()
            return succfail == 1
    child.close()
    return True

def start_gdb(script : str, binary : str) -> pexpect.spawn | None:
    """
    Start AVR-GDB with 'binary' (may be empty) and wait for its prompt; None if it does not come
    """
    # The responses in the specs are gdb's English messages; a localized gdb (German on one of
    # the Linux hosts: 'Haltepunkt 1' for 'Breakpoint 1') would fail them. LC_ALL=C overrides
    # LANG and LANGUAGE.
    child = spawn("avr-gdb " + binary + " -n", encoding="utf-8", env={**os.environ, 'LC_ALL': 'C'})
    resp = child.expect([r"\(gdb\)", TIMEOUT, EOF],timeout=5)
    logger.debug("Initial response: %s", child.before)
    if resp >= 1:
        report_failure(child, "Failed %s calling avr-gdb" % script)
        return None
    # Responses are matched line by line, so a line gdb wrapped to the terminal
    # width does not match any more. Where the wrap falls depends on the length of
    # the paths it prints, which differs from machine to machine.
    for setting in ("set width unlimited", "set height unlimited"):
        child.sendline(setting)
        if child.expect([r"\(gdb\)", TIMEOUT, EOF], timeout=5) >= 1:
            report_failure(child, "Failed %s sending '%s'" % (script, setting))
            return None
    return child

def end_extended_server(steps : list [ dict [ str, Any ] ]) -> None:
    """
    After a failed test in extended-remote mode: its server waits for GDB to come back, as it
    should, and would hold the probe until the next test gives up waiting. So connect once more
    and end it with 'monitor exit' (through GDB, which works on every host).
    """
    target = next((s['stimulus'] for s in steps if 'extended-remote' in s.get('stimulus', '')), None)
    if target is None:
        return
    end = monotonic() + 2
    while os.path.exists('pyavrocd.running') and monotonic() < end:
        sleep(0.1)
    if not os.path.exists('pyavrocd.running'):
        return
    logger.info("Ending the server left behind by the failed test")
    out, status = run("avr-gdb -n -batch -ex '" + target.strip('"') + "' -ex 'monitor exit'",
                      withexitstatus=1, timeout=30)
    logger.debug("Exit status %s: %s", status, out.decode("utf-8", "replace") if out else "")

def wait_for_server_exit(timeout : float = 30) -> None:
    """
    Wait until the server of the previous test has ended. serv.sh keeps
    pyavrocd.running while it runs; before it is gone, the server may still be
    cleaning up and hold the probe, and avrdude cannot open it.
    """
    end = monotonic() + timeout
    while os.path.exists('pyavrocd.running'):
        if monotonic() > end:
            logger.warning("The server of the previous test has not ended after %d s", timeout)
            return
        sleep(0.1)

def run_scripts(scripts : list [ str ], spec : dict [ str, Any ],
                    dev : str, clock : float, progger : str, port : str, *,
                    serveropts : list [ str ] | None = None,
                    toolchain : str | None = None) -> tuple [ list [ str ], list [ str ] ]:
    """
    Run all selected test 'scripts' (given as list of identifiers)
    """
    # If no clock value has been given, then apply default (from core) if applicable
    if clock is None and spec['cores'][spec['devices'][dev]['core']].get('default', None):
        clock = spec['cores'][spec['devices'][dev]['core']]['default']
    if clock:
        # as the cores do in the IDE: the server derives the JTAG clock while debugging from it
        serveropts = (serveropts or []) + [ '-F', str(round(clock * 1_000_000)) ]
    compiled = []
    failed_comp = []
    failed_run = []
    previous_ok = True
    for s in scripts:
        logger.info("Run test '%s'", s)
        # order_tests has put the predecessor right before this test
        if spec['tests'][s].get('after', None) and not previous_ok:
            logger.error("Test '%s' not run: '%s' before it failed", s, spec['tests'][s]['after'])
            print("FAILED")
            failed_run.append(s)
            continue
        previous_ok = False
        wait_for_server_exit() # before avrdude or the next server needs the probe
        sketch = spec['tests'][s].get('sketch', None)
        comp_ok = True
        run_ok = True
        # compile sketch (if necessary)
        if sketch:
            if sketch in compiled:
                logger.info("Program %s has been compiled already", sketch)
            elif os.path.exists(f"sketches/{sketch}/{sketch}.ino"):
                comp_ok = compile_arduino(sketch, spec, dev, clock)
            elif os.path.exists(f"sketches/{sketch}/Makefile"):
                comp_ok = compile_make(sketch, spec, dev, clock, progger, port, toolchain)
            else:
                logger.critical("Program '%s' was not found", sketch)
                comp_ok = False
            if comp_ok:
                compiled.append(sketch)
            else:
                failed_comp.append(s)
                continue
        # upload (if desired)
        upload = spec['tests'][s].get('upload', None)
        if upload:
            run_ok = do_upload(sketch, spec['tests'][s]['upload'], spec, dev, progger, port)
        # execute all steps after starting GDB
        steps = spec['tests'][s].get('steps', None)
        if steps and run_ok:
            run_ok = exec_all_steps(s, steps, dev, spec, serveropts)
            if not run_ok:
                end_extended_server(steps)
        if not run_ok:
            print("FAILED")
            failed_run.append(s)
        else:
            print("OK")
            previous_ok = True
    return failed_comp, failed_run


def main() -> int:
    """
    Main routine. Sets up everything and runs the tests.
    """

    # process options
    parser = argparse.ArgumentParser(usage="%(prog)s [options]",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent('''\n\
    End-to-end test for GDBserver
            '''))
    setup_options(parser)
    args = parser.parse_args()

    # set up logging
    args.verbose = args.verbose.strip()
    if args.verbose.upper() in ["INFO", "WARNING", "ERROR", "CRITICAL"]:
        form = "[%(levelname)s] %(message)s"
    else:
        form = "[%(levelname)s] %(message)s"
    logging.basicConfig(stream=sys.stderr,level=args.verbose.upper(), format = form)

    # delete spurious pyavrocd.options file
    if os.path.exists('pyavrocd.options'):
        logger.info("Deleting spurious 'pyavrocd.options' file")
        os.remove('pyavrocd.options')
    # a marker left by a serv.sh that was killed would make every test wait
    if os.path.exists('pyavrocd.running'):
        logger.info("Deleting spurious 'pyavrocd.running' file")
        os.remove('pyavrocd.running')

    # read specifications and process
    spec = parse_specification(args.spec)
    process_imports(spec)
    apply_core_lto(spec)
    import_steps(spec)
    check_clocks(spec)

    # check if only pretty printing is required
    if args.pp:
        pprint.pprint(spec)
        sys.exit(0)

    # check that a device argument has been given
    if args.dev is None:
        logger.critical("No device has been specified")
        sys.exit(1)

    # check that specified device is supported
    if not spec['devices'].get(args.dev,None) or spec['devices'][args.dev].get('virtual',False):
        logger.critical("Device '%s' is unknown'", args.dev)
        return 1

    # check clock speed
    if args.clock and args.clock not in spec['devices'][args.dev].get('clocks', []):
        logger.critical("Clock frequency %s MHz is not supported on %s for end-to-end tests", args.clock, args.dev)
        return 1

    # determine programming interface
    if 'dw' in spec['devices'][args.dev]['provides']:
        interface = 'isp'
    elif 'jtag' in spec['devices'][args.dev]['provides']:
        interface = 'jtag'
    elif 'updi' in spec['devices'][args.dev]['provides']:
        interface = 'updi'
    else:
        logger.critical("No programming interface for '%s' known", args.dev)
        return 1

    #determine programmer and port
    programmer, port = identify_programmer(interface, args.usbsn)
    spec['devices'][args.dev]['provides'].update(PROBE_PROVIDES.get(programmer, {}))

    serveropts : list [ str ] = server_options(args, spec)
    if programmer == 'serialupdi':   # the server takes a serial port for it only when told so
        serveropts += [ '-t', 'serialupdi' ] + ([] if args.usbsn else [ '-u', port ])
        if args.baud != 115200:          # for SerialUPDI, the baud rate is the server's -C
            ix = serveropts.index('--dw-link-baud')
            serveropts[ix:ix+2] = [ '-C', str(args.baud/1000) ]

    # create list of feasible tests
    all_scripts, script_list = select_tests(spec, args.dev, args.script)
    script_list = order_tests(spec, args.dev, script_list)

    if not check_avrdude(spec, script_list):
        return 1

    # check the compiler for the make sketches before the first test, not when the first
    # of them is reached halfway through the run
    toolchain = resolve_toolchain(spec, args.dev, args.toolchain)
    if not check_make_toolchain(spec, args.dev, script_list, toolchain):
        return 1

    # run scripts
    try:
        failed_comp, failed_scripts = run_scripts(script_list, spec, args.dev, args.clock, programmer, port,
                                                      serveropts=serveropts,
                                                      toolchain=toolchain)
    except KeyError as e:
        logger.critical("Missing value for key %s", str(e))
        return 1
    except Exception as e:
        logger.critical("Terminated because of error: %s", str(e))
        raise e

    # tell result
    logger.info("All tests:               %s", len(all_scripts))
    logger.info("Tried:                   %s", len(script_list))
    logger.info("Successful runs:         %s", len(script_list)-len(failed_comp)-len(failed_scripts))
    logger.info("Compilations failed:     %s", len(failed_comp))
    logger.info("Scripts failed:          %s", len(failed_scripts))
    if [ e for e in all_scripts if e not in script_list]:
        logger.info("Skipped tests:           %s", [ e for e in all_scripts if e not in script_list])
    if failed_scripts + failed_comp:
        logger.error("Some tests failed.")
    if failed_comp:
        logger.error("Failed compilations: %s", failed_comp)
    if failed_scripts:
        logger.error("Failed scripts:      %s", failed_scripts)
    if failed_scripts + failed_comp:
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())


