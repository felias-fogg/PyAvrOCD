"""
AVR GDB server main program
"""
# args, logging
from typing import Any
from collections.abc import Callable
import webbrowser
import platform
import importlib.metadata
import sys
import os
import argparse
import logging
import re
import shutil
import subprocess
import contextlib
import time
from logging import getLogger


# communication
import usb
import usb.core
import usb.util

# elftools
from elftools.elf.elffile import ELFFile

# debugger modules
import pymcuprog
import pymcuprog.backend
from pymcuprog.toolconnection import ToolUsbHidConnection
from pymcuprog.pymcuprog_errors import PymcuprogToolConnectionError

import pyedbglib

from pyavrocd import dwlinkbackend
from pyavrocd import jtag2
from pyavrocd.xavrdebugger import EdbgBackend, EdbgProbe
from pyavrocd import jtag2backend
from pyavrocd.jtag2backend import Jtag2Backend
from pyavrocd.dwlinkbackend import DwlinkBackend
from pyavrocd.elfdevice import check_elf_device
from pyavrocd import bulktransport
from pyavrocd.bulktransport import EdbgToolBackend, ToolUsbBulkConnection
from pyavrocd import jtag1backend
from pyavrocd import serialupdibackend
from pyavrocd import probemode
from pyavrocd.jtag1backend import Jtag1Backend
from pyavrocd.serialupdibackend import SerialUpdiBackend
from pyavrocd.backend import DebugBackend, ProbeCandidate
from pyavrocd.deviceinfo.devices.alldevices import dev_id, dev_iface
from pyavrocd.monitor import monopts
from pyavrocd import svdzip
from pyavrocd.server import RspServer


# What a meta option stands for: defaults that only make sense when an IDE starts the server.
# Options that a core sets itself do not belong here.
IDE_EXPANSIONS : dict[str, list[str]] = { 'arduino_ide' : ['--once', '--outdated-elf', 'refuse',
                                                           '--mode', 'avr'] }

class ExpandAction(argparse.Action):
    """
    Parse the expansion of a meta option into the namespace, as if it stood in place of the
    option: options after it win, options before it are overridden. The expansion is stored
    under the option's dest, so that main can log it.
    """
    def __call__(self, parser : argparse.ArgumentParser, namespace : argparse.Namespace,
                     values : Any, option_string : str | None = None) -> None:
        expansion : list[str] = IDE_EXPANSIONS[self.dest]
        parser.parse_known_args(expansion, namespace)
        setattr(namespace, self.dest, expansion)

def svd_export_and_exit(target : str) -> None:
    """--svdexport: write the SVD files of all MCUs into the folder target, then exit"""
    folder : str = os.path.abspath(os.path.expanduser(target))
    try:
        written : list[str] = svdzip.export(folder)
    except OSError as e:
        print("Could not export the SVD files: {}".format(e))
        sys.exit(1)
    else:
        print("{} files written to {}".format(len(written), folder))
        sys.exit(0)

def options(cmd: list[str]) -> argparse.Namespace:
    """
    Option processing. Returns processed options.
    """
    parser : argparse.ArgumentParser
    parser = argparse.ArgumentParser(prog="pyavrocd",
            usage="%(prog)s [options]\nGDB server for AVR MCUs",
            fromfile_prefix_chars='@',
            formatter_class=argparse.RawTextHelpFormatter,
            #description='GDB server for 8-bit AVR MCUs'
                                         )
    parser.add_argument("-H", "--webhelp",
                            action='store_true',
                            help="Open web page with help text")

    parser.add_argument("-a", "--attach",
                            action='store_true',
                            help="Start without resetting the MCU")

    parser.add_argument("-c",
                            action='append',
                            dest='cmd',
                            #help="Command to set gdb port (OpenOCD style)",
                            help=argparse.SUPPRESS,
                            type=str)

    parser.add_argument("-C", "--comm-speed",
                            metavar="CS",
                            dest='kbps',
                            default=None,
                            help="Communication speed for (U)PDI (kbps) (def.: 750; SerialUPDI: 115.2)",
                            #help=argparse.SUPPRESS,
                            type=float)


    parser.add_argument("-d", "--device",
                            dest='dev',
                            type=str,
                            help="Device to debug, list supported MCUs with '?'")

    parser.add_argument("-e", "--elf-file",
                            metavar="EF",
                            dest='elffile',
                            help="ELF file, will be checked for '-mrelax' optimization")

    parser.add_argument("-D", "--debug-clock",
                            metavar="DC",
                            dest='clkdeb',
                            type=int,
                            help="JTAG clock frequency for debugging (kHz) (def.: 200)")

    parser.add_argument("-f", type=str, help=argparse.SUPPRESS)

    parser.add_argument("-F", "--F_CPU",
                            type=str,
                            default=None,
                            help="CPU clock frequency in Hz (default 1000000)")

    interface_choices : list[str] = ['debugwire', 'jtag', 'pdi', 'updi']
    parser.add_argument("-i", "--interface",
                            metavar="IF",
                            type=str,
                            choices= ['?'] + interface_choices,
                            help="Debugging interface to use, use '?' for list")

    manage_choices : list [str] = ['all', 'none', 'bootrst', 'nobootrst', 'dwen', 'nodwen',
                          'ocden', 'noocden', 'lockbits', 'nolockbits', 'eesave', 'noeesave',
                          'bootend', 'nobootend', 'oscfreq', 'nooscfreq']
    parser.add_argument("-m", "--manage",
                            metavar="FUSE",
                            action='append',
                            dest='manage',
                            default = [ 'none' ],
                            type=str,
                            choices= ['?'] + manage_choices,
                            help="Fuse to manage (give multiple times), use '?' for list")

    parser.add_argument('-p', '--port',  type=int, default=2000, dest='port',
                            help='Local port on machine (default: 2000)')

    parser.add_argument("-P", "--prog-clock",
                            metavar="PC",
                            dest='clkprg',
                            type=int,
                            default=1000,
                            help="JTAG clock frequency for programming (kHz) (d.: 1000)")

    parser.add_argument('-s', '--start',  dest='prg',
                            help='Start specified program (e.g., simavr or gede)')

    tool_choices : list [str] = sorted(EDBG_TOOLS | BULK_TOOLS | JTAG2_TOOLS | SERIAL_TOOLS)
    parser.add_argument("-t", "--tool",
                            metavar="TOOL",
                            type=str,
                            choices= ['?'] + tool_choices,
                            help="Tool to connect to, use '?' to list options")

    parser.add_argument("-u", "--usbsn",
                            metavar="SN",
                            type=str,
                            dest='serialnumber',
                            help="Suffix of USB serial number or serial port name")


    level_choices : list[str] = ['all', 'debug', 'info', 'warning', 'error', 'critical']
    parser.add_argument("-v", "--verbose",
                            metavar="LEVEL",
                            default="info", choices= ['?'] + level_choices,
                            help="Verbosity level for logger, use '?' to list levels")

    parser.add_argument("-V", "--version",
                            help="Print PyAvrOCD version number and exit",
                            action="store_true")

    parser.add_argument("--svdexport",
                            metavar="FOLDER",
                            help=argparse.SUPPRESS)

    parser.add_argument("-x", "--xarg",
                            metavar="XARG",
                            type=str,
                            action='append',
                            help="Extra argument for simavr (give multiple times)")

    parser.add_argument("--mode",
                            choices=['avr', 'mplab', 'keep', 'a', 'm', 'k'],
                            help=argparse.SUPPRESS)

    parser.add_argument("--once",
                            dest='once',
                            action='store_true',
                            help="Terminate when GDB disconnects or detaches")

    parser.add_argument("--outdated-elf",
                            dest='outdated_elf',
                            choices=['warn', 'refuse'],
                            default='warn',
                            help=argparse.SUPPRESS)

    parser.add_argument("--arduino-ide",
                            dest='arduino_ide',
                            nargs=0,
                            action=ExpandAction,
                            help=argparse.SUPPRESS)

    parser.add_argument("--min-version",
                            dest='minversion',
                            metavar="VERSION",
                            help=argparse.SUPPRESS)

    parser.add_argument("--dw-link-baud",
                            dest='baud',
                            type=int,
                            default=115200,
                            help=argparse.SUPPRESS)

    parser.add_argument("--reboot-debugger",
                            dest='reboot',
                            action='store_true',
                            help=argparse.SUPPRESS)

    parser.add_argument("--memory-map-disable",
                            dest='nomm',
                            action='store_true',
                            help=argparse.SUPPRESS)

    parser.add_argument("--skip-signature-verification",
                            dest='skipsig',
                            action='store_true',
                            help=argparse.SUPPRESS)

    parser.add_argument("--power-cycle-command",
                            dest='powercycle',
                            type=str,
                            default=None,
                            help=argparse.SUPPRESS)

    option_name : str
    option_type : tuple[ str | None, str | None, list [ str ] ]
    for option_name, option_type in monopts.items():
        if option_type[0] == 'cli':
            default : str | None = option_type[1]
            choices : list[str] = option_type[2][:] # copy all options after the None entry
            choices += [ opt[0] for opt in choices ]
            parser.add_argument("--" + option_name, help=argparse.SUPPRESS,
                                    type=str, choices=choices, default=default)

    # Parse args and return
    if os.path.exists('pyavrocd.options'):
        cmd.append('@pyavrocd.options')
    if len(cmd) == 0:
        cmd.append('-h')
    cmd = [x for x in cmd if not x.startswith('@') or os.path.exists(x[1:]) ]

    # Unknown options are not rejected but reported (in main, once logging is set up): an IDE
    # integration such as a core's platform.txt may pass an option that a later PyAvrOCD
    # introduced, and an older one should still run. --min-version is for when it must not.
    args : argparse.Namespace
    unknown : list[str]
    args, unknown = parser.parse_known_args(cmd)
    args.unknown_options = unknown

    if args.webhelp:
        webbrowser.open('https://pyavrocd.io/latest/command-line-options/')
        sys.exit(0)

    if args.version:
        print("PyAvrOCD version {}".format(importlib.metadata.version("pyavrocd")))
        sys.exit(0)

    if args.svdexport:
        svd_export_and_exit(args.svdexport)

    questionmark : bool = False
    alldev : list[str]
    if args.dev == "?":
        questionmark = True
        if args.interface and args.interface != '?':
            print("Supported devices with debugging interface '%s':" % args.interface)
            alldev = [x for x in sorted(dev_id)
                                      if args.interface in dev_iface[dev_id[x]].lower().split("+")]
        else:
            print("Supported devices:")
            alldev = sorted(dev_id)
        for d in alldev[:-1]:
            print(d,sep="",end=", ")
        if alldev:
            print(alldev[-1])
        else:
            print("None")

    if args.interface == '?':
        questionmark = True
        args.interface = None
        print("Possible interfaces (-i) are: ", end="")
        print(', '.join(map(str, interface_choices)))

    if '?' in args.manage:
        questionmark = True
        print("Possible (repeatable) fuse management options (-m) are: ")
        print(', '.join(map(str, manage_choices)),  "(default = %s)" % 'none')

    if args.tool == '?':
        questionmark = True
        print("Possible tools (-t) are: ")
        print(', '.join(map(str, tool_choices)))

    if args.verbose == '?':
        questionmark = True
        args.verbose = 'info'
        print("Possible verbosity levels (-v) are: ")
        print(', '.join(map(str, level_choices)), "(default = %s)" % vars(parser.parse_args([]))['verbose'])

    if questionmark:
        sys.exit(0)

    return args


def setup_logging(args : argparse.Namespace, log_rsp : bool) -> None:
    """
    Setup logging
    """
    if args.verbose:
        args.verbose = args.verbose.strip()
    if args.verbose.upper() in ["INFO", "WARNING", "ERROR", "CRITICAL"]:
        form = "[%(levelname)s] %(message)s"
    else:
        form = "[%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(stream=sys.stdout,level=args.verbose.upper(), format = form)

    if args.verbose.lower() == "debug":
        getLogger('pyedbglib.hidtransport.hidtransportbase').setLevel(logging.CRITICAL)
        getLogger('pyedbglib.protocols.housekeepingprotocol').setLevel(logging.INFO)
        getLogger('pyedbglib.protocols.jtagice3protocol').setLevel(logging.INFO)
        if not log_rsp:
            getLogger('pyavrocd.rsp').setLevel(logging.CRITICAL)
    if args.verbose.lower() != "debug":
        # suppress messages from hidtransport
        getLogger('pyedbglib.hidtransport.hidtransportbase').setLevel(logging.CRITICAL)
        # suppress spurious error messages from pyedbglib
        getLogger('pyedbglib.protocols').setLevel(logging.CRITICAL)
        # we do not want to see the "read flash" messages
        getLogger('pymcuprog.avr8target').setLevel(logging.ERROR)
        # we do not want to see the message 'Looking for ...' from getdeviceinfo
        getLogger('pymcuprog.deviceinfo.deviceinfo').setLevel(logging.ERROR)
        # suppress errors of not connecting: It is intended!
        getLogger('pymcuprog.nvm').setLevel(logging.CRITICAL)
        # pymcuprog's SerialUPDI stack reports every link-up, SIB field and reset step;
        # the backend says once what matters (port, baud, SIB)
        getLogger('pymcuprog.serialupdi').setLevel(logging.WARNING)

#pylint: disable=too-many-branches
def process_arguments(args : argparse.Namespace, logger : logging.Logger) -> tuple [None|int, str, str]:
    """
    Process the parsed options. Return triple of
    - return value (if program should be terminated, else None);
    - device name
    - interface string
    """
    # Whether -F was given: the oscillator fuse (-m oscfreq) must not follow the default
    args.fcpu_given = args.F_CPU is not None
    args.F_CPU = int((args.F_CPU or "1000000").rstrip('UL'))

    if args.cmd:
        portcmd : list[str] = [c for c in args.cmd if 'gdb_port' in c]
        if portcmd:
            cmd : str = portcmd[0]
            args.port = int(cmd[cmd.index('gdb_port')+len('gdb_port'):])

    if args.tool:
        args.tool = args.tool.strip()

    if args.dev:
        args.dev = args.dev.strip()

    manage :list[str] = []
    for f in args.manage:
        if f == 'all':
            manage = ['bootrst', 'dwen', 'ocden', 'lockbits', 'eesave', 'bootend', 'oscfreq']
        elif f == 'none':
            manage = []
        elif f.startswith('no'):
            with contextlib.suppress(ValueError):
                manage.remove(f[2:])
        else:
            manage.append(f)
    args.manage = manage

    if args.clkdeb is None:
        args.clkdeb = min(2000, args.F_CPU//5000)

    if args.clkprg < 0 or args.clkdeb < 0 or (args.kbps and args.kbps < 0):
        print("Negative frequency or communication speed values are discouraged")
        return 1, "", ""

    device : str = args.dev

    if not device and not args.reboot and not (args.mode and args.mode[0] in 'am'):
        print("Please specify target MCU with -d option")
        return 1, "", ""
    if device:
        device = device.lower()
        if device not in dev_id:
            print("Device '%s' is not supported by PyAvrOCD" % device)
            return 1, "", ""
    else:
        return None, "", "" # We only want to reboot or switch the probe's mode

    intf : list[str]
    if args.interface:
        intf = [args.interface]
    else:
        intf = [x for x in ['debugwire', 'jtag', 'pdi', 'updi']
                    if x in dev_iface[dev_id[device]].lower().split('+')]
    logger.debug("Device: %s", device)
    logger.debug("Possible interfaces: %s", intf)
    logger.debug("Interfaces of chip: %s",  dev_iface[dev_id[device]].lower())
    if not intf:
        print("Device '%s' does not have a compatible debugging interface" % device)
        return 1, "", ""
    if len(intf) == 1 and intf[0] not in dev_iface[dev_id[device]].lower():
        print ("Device '%s' does not have the interface '%s'" % (device, intf[0]))
        return 1, "", ""
    if len(intf) > 1:
        print("Debugging interface for device '%s' ambiguous: '%s'" % (device, intf))
        return 1, "", ""
    args.dev = device
    return None, device, intf[0]

def handle_simavr(args : argparse.Namespace, device : str) -> bool:
    """
    Checks whether simavr shall be started, and if so, will prepare the start, and will return
    with True when simavr exits. If simavr shall not be started, return False.
    """
    if not args.prg:
        return False
    args.prg = args.prg.strip()
    if os.path.basename(args.prg) != 'simavr':
        return False
    prg : str = shutil.which(args.prg)
    if not prg:
        print("Could not find program '%s'" % args.prg)
        return True
    prg = os.path.abspath(prg)
    simavr_args = [ "-g", str(args.port), "-f", str(args.F_CPU), "-m", device ]
    if args.xarg:
        simavr_args += args.xarg
    print("Simavr starts: %s" %  " ".join([ prg ] + simavr_args), flush=True)
    print("Listening on port %d for gdb connection" % args.port, flush=True)
    sim : subprocess.Popen = subprocess.Popen( [ prg ] + simavr_args, bufsize=0, shell=False)
    sim.wait()
    return True

def version_tuple(version : str) -> tuple[int, ...] | None:
    """The numeric part of a version string as a tuple, e.g. (2, 0, 0) for '2.0.0rc1'; None if there is none"""
    match = re.match(r"\d+(\.\d+)*", version.strip())
    return tuple(int(part) for part in match.group(0).split('.')) if match else None

def version_sufficient(installed : str, required : str | None, logger : logging.Logger) -> bool:
    """
    False if --min-version asks for a newer PyAvrOCD than this one. A suffix such as 'rc1' is
    not taken into account, so 2.0.0rc1 counts as 2.0.0.
    """
    if not required:
        return True
    wanted = version_tuple(required)
    if wanted is None:
        logger.error("Ignoring --min-version '%s': not a version number", required)
        return True
    have = version_tuple(installed) or ()
    if have < wanted:
        logger.critical("This setup needs PyAvrOCD %s or later, but version %s is installed", required, installed)
        return False
    return True

def check_elf_file_for_relax_optimization(elf_file : str, logger : logging.Logger) -> bool:
    """
    Checks whether the program had been compiled with the -mrelax optimization option.
    If so, it spits out a critical log message and returns True.
    Otherwise, it will return False.
    """
    logger.debug("Checking ELF %s file for -mrelax", elf_file)
    if elf_file is None:
        return False
    try:
        with open (elf_file, 'rb') as f:
            ef = ELFFile(f)
            dwarfinfo = ef.get_dwarf_info()
            for cu in dwarfinfo.iter_CUs():
                for die in cu.iter_DIEs():
                    for attr in die.attributes.values():
                        if 'DW_AT_producer' in attr.name:
                            logger.debug("Command line of producer: %s", attr.value.decode('ascii'))
                            if '-mrelax' in  attr.value.decode('ascii'):
                                logger.critical("Cannot debug programs compiled with '-mrelax'")
                                return True
    except FileNotFoundError:
        logger.error("ELF file '%s' not found", elf_file)
        return False
    except Exception as e:
        logger.error("Could not read ELF file '%s' because '%s'", elf_file, str(e))
        return False
    return False

def line_table_files(dwarfinfo : Any) -> set[str]:
    """
    The full names of the source files in the line tables of all compilation units. Up to DWARF 4,
    directory index 0 means the compilation directory, which is not in the table; from DWARF 5 on,
    it is the first entry of the table (pyelftools presents both under the same names).
    """
    names : set[str] = set()
    for cu in dwarfinfo.iter_CUs():
        program = dwarfinfo.line_program_for_CU(cu)
        if program is None:
            continue
        dirs = list(program.header['include_directory'])
        if program.header['version'] < 5:
            comp_dir = cu.get_top_DIE().attributes.get('DW_AT_comp_dir')
            dirs.insert(0, comp_dir.value if comp_dir else b'')
        for entry in program.header['file_entry']:
            name = entry.name.decode(errors='replace')
            if not os.path.isabs(name) and entry.dir_index is not None and entry.dir_index < len(dirs):
                name = os.path.join(dirs[entry.dir_index].decode(errors='replace'), name)
            names.add(os.path.normpath(name))
    return names

def sources_newer_than_elf(elf_file : str | None) -> list[str]:
    """
    The source files named in the line tables of the ELF file that have been changed after it was
    built, i.e., the program being debugged is not the one in the editor. Arduino builds name the
    original sketch files there (e.g., .../Arduino/Blink/Blink.ino), not only the copies in the build
    folder. Files that are not there any more are left out; nothing is reported if the ELF file
    cannot be read (check_elf_file_for_relax_optimization says so).
    """
    if elf_file is None:
        return []
    try:
        built = os.path.getmtime(elf_file)
        with open(elf_file, 'rb') as f:
            ef = ELFFile(f)
            if not ef.has_dwarf_info():
                return []
            names = line_table_files(ef.get_dwarf_info())
    except Exception: # pylint: disable=broad-exception-caught # a hint only, never a reason to stop
        return []
    return sorted(n for n in names if os.path.isfile(n) and os.path.getmtime(n) > built)

def check_outdated_elf(elf_file : str | None, refuse : bool, logger : logging.Logger) -> bool:
    """
    Say so if the sources have been changed after the ELF file was built: in the Arduino IDE, Debug
    takes the binary of the last 'Verify' or 'Upload', and someone who has just fixed a bug would
    otherwise debug the old code without noticing. With 'refuse' (--outdated-elf refuse, part of
    --arduino-ide), this is critical and True is returned: the server does not start, and the IDE
    then brings the gdb-server terminal with the message to the front, where a warning is easily
    missed once the session runs.
    """
    newer = sources_newer_than_elf(elf_file)
    if not newer:
        return False
    log = logger.critical if refuse else logger.warning
    log("The binary was built before these source files were modified:")
    for name in newer[:5]:
        log("  %s", name)
    if len(newer) > 5:
        log("  ... and %d more", len(newer) - 5)
    if refuse:
        log("Recompile, then start debugging again")
    else:
        log("You are debugging the previous version: recompile first!")
    return refuse

def startup_helper_prog(args : argparse.Namespace, logger : logging.Logger) -> None:
    """
    Starts program requested by user, e.g., a debugger GUI
    """
    if args.prg and args.prg != "nop":
        args.prg = args.prg.strip()
        prg : str = shutil.which(args.prg)
        if prg:
            prg = os.path.abspath(prg)
            logger.info("Starting %s", prg)
            subprocess.Popen(prg)
        else:
            logger.critical("Could not find program '%s'", args.prg)
            sys.exit(1)

def run_server(server: RspServer, logger : logging.Logger) -> int:
    """
    Startup server and serve until done.
    """
    try:
        return server.serve()
    except (ValueError, Exception) as e:
        if logger.getEffectiveLevel() != logging.DEBUG:
            logger.critical("Fatal Error: %s",e)
            return 1
        raise
    return 0

EDBG_PRODUCTS : dict[int, str] = { 0x2140 : 'jtagice3', 0x2141 : 'atmelice', 0x2144 : 'powerdebugger',
                                   0x2111 : 'edbg', 0x2169 : 'edbg', 0x2145 : 'medbg', 0x2175 : 'nedbg',
                                   0x2FC0 : 'nedbg', 0x2177 : 'pickit4', 0x2180 : 'snap' }
EDBG_TOOLS : frozenset[str] = frozenset(EDBG_PRODUCTS.values())
JTAG2_TOOLS : frozenset[str] = frozenset(jtag2.PRODUCTS.values())
BULK_TOOLS : frozenset[str] = frozenset(bulktransport.PRODUCTS.values())   # EDBG over CMSIS-DAP v2 bulk
SERIAL_TOOLS : frozenset[str] = frozenset({'dwlink', jtag1backend.TOOL, serialupdibackend.TOOL})  # on a serial port
REENUMERATION_WAIT : float = 5.0   # s, see find_probe

def find_probe(args : argparse.Namespace, intf : str,
                   logger : logging.Logger) -> tuple[bool, ProbeCandidate | None]:
    """
    The probe to debug with. Returns (abort, probe); abort is True if there is none or the choice is
    ambiguous, after the reason has been logged. First the probes on USB, EDBG tools (HID) and
    JTAGICE mkII / AVR Dragon (bulk) alike: one of them is taken if it is the only one, -t and -u
    narrowing the choice. Only if there is none on USB, or -t or -u mean a serial port, a probe is
    looked for there, by the target's interface: dw-link for debugWIRE, the JTAGICE mkI for the JTAG
    parts it knows, a SerialUPDI adapter for UPDI.
    A JTAGICE mkII or AVR Dragon leaves the bus for 1.5 to 3 s after every sign-off, avrdude's at the
    end of an upload too, and a server started right after it would not find the probe. So, with
    nothing on USB, wait for it up to REENUMERATION_WAIT seconds -- but only when such a probe can be
    meant: -t names one, -u names a probe on USB, or this server signed off from one less than
    REENUMERATION_WAIT seconds ago (jtag2backend.signed_off_recently). Waiting always cost every
    dw-link start from the IDE 5 s (measured 2026-11-18), as the IDE cannot pass -t. Not covered: an
    upload with avrdude through a mkII or Dragon followed by a start without -t within those seconds;
    the message then says to try again.
    """
    serial_meant : bool = args.tool in SERIAL_TOOLS or \
      (bool(args.serialnumber) and serial_port_with_suffix(args.serialnumber))
    found : list[ProbeCandidate] = []
    libusb : bool = True
    if args.tool not in SERIAL_TOOLS:
        wait : bool = not serial_meant and args.tool not in EDBG_TOOLS | BULK_TOOLS and \
          (args.tool in JTAG2_TOOLS or bool(args.serialnumber) or
           jtag2backend.signed_off_recently(REENUMERATION_WAIT))
        deadline : float = time.monotonic() + (REENUMERATION_WAIT if wait else 0)
        while True:
            found, libusb = usb_probes(args, logger)
            if found or time.monotonic() >= deadline:
                break
            time.sleep(0.3)
    if len(found) == 1:
        return False, found[0]
    if len(found) > 1:
        logger.critical("More than one compatible tool! Use -t or -u to select.")
        for c in found:
            logger.critical(" Tool: %s, SN: %s", c.product, c.address)
        return True, None
    if not serial_meant and windows_on_arm():
        # the search above did not find a PICkit 5 in CMSIS-DAP v2 mode there, and its CDC serial port
        # was taken for dw-link (user, 2026-12-20); presumably libusb lists the probe, but cannot read
        # its serial number, without which the search passes over it
        bulk : list[str] = bulk_probes_on_bus()
        if bulk:
            for product in bulk:
                logger.critical("%s is connected, but cannot be opened", product)
            explain_bulk_failure_on_arm(logger)
            return True, None
    lacking_rules : bool = not serial_meant and lacking_udev_rules(logger)   # always ask: it explains
    if lacking_rules or (args.tool is not None and args.tool not in SERIAL_TOOLS):
        logger.critical("No compatible tool discovered")
        explain_missing_probe(args, libusb, logger)
        return True, None
    explain = lambda: explain_missing_probe(args, libusb, logger)  # pylint: disable=unnecessary-lambda-assignment
    if args.tool == serialupdibackend.TOOL or (args.tool is None and intf == 'updi'):
        return find_serialupdi(args, intf, logger, explain)
    if args.tool == jtag1backend.TOOL or (args.tool is None and intf == 'jtag'):
        return find_jtagice1(args, intf, logger, explain)
    return find_dwlink(args, intf, logger, explain)

def usb_probes(args : argparse.Namespace, logger : logging.Logger) -> tuple[list[ProbeCandidate], bool]:
    """
    The probes on USB that -t and -u allow, and whether libusb is there. The EDBG tools are found
    through hidapi and do not need it; JTAGICE mkII and AVR Dragon do.
    """
    found : list[ProbeCandidate] = []
    if args.tool is None or args.tool in EDBG_TOOLS:
        found += [ProbeCandidate(tool=args.tool or EDBG_PRODUCTS.get(t.product_id, 'edbg'),
                                     product=t.product_string, address=t.serial_number)
                  for t in pymcuprog.backend.Backend().get_available_hid_tools(
                      serialnumber_substring=args.serialnumber or '', tool_name=args.tool)]
    libusb : bool = True
    if args.tool is None or args.tool in JTAG2_TOOLS:
        try:
            # without a serial number, the probe cannot be opened either (Linux without udev rules)
            found += [c for c in jtag2.discover(args.tool) if c.address and
                      (not args.serialnumber or c.matches(args.serialnumber))]
        except usb.core.NoBackendError:
            logger.debug("No libusb, cannot look for JTAGICE mkII / AVR Dragon")
            libusb = False
    if libusb and (args.tool is None or args.tool in BULK_TOOLS):
        try:
            found += [c for c in bulktransport.discover(args.tool) if c.address and
                      (not args.serialnumber or c.matches(args.serialnumber))]
        except usb.core.NoBackendError:
            logger.debug("No libusb, cannot look for a PICkit 5 or Snap in CMSIS-DAP v2 mode")
            libusb = False
    return found, libusb

def lacking_udev_rules(logger : logging.Logger) -> bool:
    """
    Linux: is there a probe on USB that this user may not open? libusb lists it all the same, but
    hidapi leaves an EDBG tool out, and the serial number of a JTAGICE mkII / AVR Dragon or of a
    probe in CMSIS-DAP v2 mode cannot be read. If so, say how to install the udev rules.
    """
    if platform.system() != 'Linux':
        return False
    try:
        edbg_on_bus = [d for d in usb.core.find(find_all=True, idVendor=0x3EB) if d.idProduct in EDBG_PRODUCTS]
        lacking = any(not c.address for c in jtag2.discover() + bulktransport.discover()) or \
          len(pymcuprog.backend.Backend().get_available_hid_tools()) < len(edbg_on_bus)
    except (usb.core.NoBackendError, usb.core.USBError):
        return False
    if lacking:
        logger.critical("Perhaps you need to install the udev rules first:")
        logger.critical("Download https://pyavrocd.io/99-edbg-debuggers.rules,")
        logger.critical("review, edit, and install under /etc/udev/rules.d/.")
    return lacking

def explain_missing_probe(args : argparse.Namespace, libusb : bool, logger : logging.Logger) -> None:
    """
    After 'No compatible tool discovered': a Microchip probe whose firmware cannot debug AVRs, or else
    why a JTAGICE mkII or AVR Dragon may not have been seen. Such a probe is the reason, so the advice
    on the mkII and the Dragon would only be noise after it.
    """
    if args.tool is None or args.tool in BULK_TOOLS:     # only then can one of these have been meant
        hints : list[list[str]] = bulktransport.other_modes_attached()
        for hint in hints:
            for line in hint:
                logger.warning("%s", line)
        if hints:
            return
    if args.tool is not None and args.tool not in JTAG2_TOOLS:
        return
    if platform.system() == 'Windows':
        logger.warning("A JTAGICE mkII or AVR Dragon needs a libusb driver, e.g., ")
        logger.warning("WinUSB, installed with Zadig; on Windows on Arm, they may not work")
    elif not libusb:
        logger.warning("A JTAGICE mkII or AVR Dragon needs libusb: %s",
                           "'brew install libusb'" if platform.system() == 'Darwin'
                           else "'sudo apt install libusb-1.0-0'")
    logger.info("A JTAGICE mkII or AVR Dragon that has just been used, e.g., by avrdude, may still")
    logger.info("be coming back on USB: try again in a few seconds")

IMAGE_FILE_MACHINE_ARM64 : int = 0xAA64

def windows_on_arm() -> bool:
    """
    Windows on an Arm machine. The x64 build runs emulated there and sees itself as x64, so only
    IsWow64Process2, which reports the native machine as well, tells (Windows 10 1709 and later).
    """
    if sys.platform != 'win32':
        return False
    import ctypes                               # pylint: disable=import-outside-toplevel
    from ctypes import wintypes                 # pylint: disable=import-outside-toplevel
    try:
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        is_wow64_process2 = kernel32.IsWow64Process2
    except (AttributeError, OSError):           # older Windows: not on Arm either
        return False
    is_wow64_process2.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.USHORT),
                                      ctypes.POINTER(wintypes.USHORT)]
    is_wow64_process2.restype = wintypes.BOOL
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    process_machine, native_machine = wintypes.USHORT(), wintypes.USHORT()
    if not is_wow64_process2(kernel32.GetCurrentProcess(), ctypes.byref(process_machine),
                                 ctypes.byref(native_machine)):
        return False
    return native_machine.value == IMAGE_FILE_MACHINE_ARM64

JTAG2_NAMES : dict[str, str] = { 'jtagice2' : "JTAGICE mkII", 'dragon' : "AVR Dragon" }

def bulk_probes_on_bus() -> list[str]:
    """
    The attached probes that need USB bulk transfer, by product ID alone, which needs no access to
    the device: on Windows on Arm, libusb presumably lists them without being able to open them
    (see find_probe)
    """
    try:
        names : list[str] = [JTAG2_NAMES[jtag2.PRODUCTS[d.idProduct]] for d in
                             usb.core.find(find_all=True, idVendor=jtag2.VENDOR_ATMEL, backend=jtag2.usb_backend())
                             if d.idProduct in jtag2.PRODUCTS]
        names += ["{} with the CMSIS-DAP v2 firmware".format(
                      bulktransport.PROBES[bulktransport.PRODUCTS[d.idProduct]].name)
                  for d in bulktransport.find_devices(bulktransport.PRODUCTS)]
    except (usb.core.NoBackendError, usb.core.USBError):
        return []
    return names

def explain_bulk_failure_on_arm(logger : logging.Logger) -> None:
    """
    After a probe that needs USB bulk transfer through libusb (JTAGICE mkII, AVR Dragon, the CMSIS-DAP
    v2 firmware) could not be opened or used: on Windows on Arm, that may be the reason. Whether
    libusb works there at all is still open, so the probe is tried first and this said only then.
    """
    if not windows_on_arm():
        return
    logger.critical("On Windows on Arm, USB bulk transfer through libusb may not work")
    logger.critical("Probes that work there: Atmel-ICE, Snap and PICkit 4 in AVR mode, the EDBG/mEDBG/nEDBG")
    logger.critical("debuggers on evaluation boards (all USB HID), and dw-link (serial port)")

def explained_on_arm(make_backend : Callable[[], DebugBackend],
                         logger : logging.Logger) -> Callable[[], DebugBackend]:
    """make_backend for a probe on USB bulk, which adds explain_bulk_failure_on_arm to a failure"""
    def make() -> DebugBackend:
        try:
            return make_backend()
        except Exception:
            explain_bulk_failure_on_arm(logger)
            raise
    return make

def find_dwlink(args : argparse.Namespace, intf : str, logger : logging.Logger,
                    explain : Callable[[], None] = lambda: None) -> tuple[bool, ProbeCandidate | None]:
    """
    dw-link on a serial port. Returns (abort, probe) like find_probe. Which serial port is dw-link
    only the sign-on tells, and opening a port resets an Arduino; so the probe is taken only if
    exactly one USB serial port is there, or -u names one by the end of its name or of the USB serial
    number of the device behind it. 'explain' adds
    to 'No compatible tool discovered' why a probe on USB may have been missed.
    """
    if intf and intf != 'debugwire':   # no interface: no device, only --reboot-debugger
        if args.tool == "dwlink":
            logger.critical("dw-link can only debug debugWIRE targets")
        else:
            logger.critical("No compatible tool discovered")
            explain()
        return True, None
    if args.baud not in jtag2.BAUD_CODES:
        logger.critical("--dw-link-baud: %d bps is not possible, choose one of %s", args.baud,
                            ", ".join(str(b) for b in sorted(jtag2.BAUD_CODES)))
        return True, None
    found = [c for c in dwlinkbackend.discover()
             if not args.serialnumber or c.matches(args.serialnumber)]
    if not found:
        logger.critical("No compatible tool discovered")
        explain()
        return True, None
    if len(found) > 1:
        logger.critical("More than one serial port; name the one of dw-link with -u, e.g., -u %s",
                            found[0].address.split('/')[-1])
        for c in found:
            if c.serial:
                logger.critical(" Port: %s, SN: %s", c.address, c.serial)
            else:
                logger.critical(" Port: %s", c.address)
        return True, None
    return False, found[0]

def find_jtagice1(args : argparse.Namespace, intf : str, logger : logging.Logger,
                      explain : Callable[[], None] = lambda: None) -> tuple[bool, ProbeCandidate | None]:
    """
    The JTAGICE mkI on a serial port, for the JTAG parts it knows. Returns (abort, probe) like
    find_probe. As for dw-link, only an unambiguous serial port is taken, or the one -u names.
    """
    if intf and (intf != 'jtag' or not jtag1backend.supported_part(args.dev)):  # no interface: only --reboot-debugger
        if args.tool == jtag1backend.TOOL:
            logger.critical("The %s cannot debug the %s", jtag1backend.PRODUCT, args.dev)
        else:
            logger.critical("No compatible tool discovered")
            explain()
        return True, None
    found = [c for c in jtag1backend.discover()
             if not args.serialnumber or c.matches(args.serialnumber)]
    if not found:
        logger.critical("No compatible tool discovered")
        explain()
        return True, None
    if len(found) > 1:
        logger.critical("More than one serial port; name the one of the %s with -u, e.g., -u %s",
                            jtag1backend.PRODUCT, found[0].address.split('/')[-1])
        for c in found:
            logger.critical(" Port: %s%s", c.address, ", SN: " + c.serial if c.serial else "")
        return True, None
    return False, found[0]

def find_serialupdi(args : argparse.Namespace, intf : str, logger : logging.Logger,
                        explain : Callable[[], None] = lambda: None) -> tuple[bool, ProbeCandidate | None]:
    """
    A SerialUPDI adapter, for UPDI targets: with -t serialupdi, or without -t when nothing is on USB.
    Returns (abort, probe) like find_probe. The adapter cannot be asked anything, so only an
    unambiguous serial port is taken, or the one -u names.
    """
    if intf and intf != 'updi':   # no interface: only --reboot-debugger
        logger.critical("%s can only debug UPDI targets", serialupdibackend.PRODUCT)
        return True, None
    found = [c for c in serialupdibackend.discover()
             if not args.serialnumber or c.matches(args.serialnumber)]
    if not found:
        if args.tool == serialupdibackend.TOOL:
            logger.critical("No serial port for %s found", serialupdibackend.PRODUCT)
        else:
            logger.critical("No compatible tool discovered")
            explain()
        return True, None
    if len(found) > 1:
        logger.critical("More than one serial port; name the one of the %s adapter with -u, e.g., -u %s",
                            serialupdibackend.PRODUCT, found[0].address.split('/')[-1])
        for c in found:
            logger.critical(" Port: %s%s", c.address, ", SN: " + c.serial if c.serial else "")
        return True, None
    return False, found[0]

def serial_port_with_suffix(suffix : str) -> bool:
    """Is there a USB serial port (where dw-link may be) whose name or serial number ends in suffix?"""
    return any(c.matches(suffix) for c in dwlinkbackend.discover())

#pylint: disable=too-many-branches
def startup(command_line : list[str], logger : logging.Logger) -> int:
    """
    Configures the CLI, connects to a tool, and starts debugger
    """
    log_rsp : bool = False # will becomce true when verbosity is 'all'

    args : argparse.Namespace = options(command_line)

    # verbose option 'all' is a special one
    if args.verbose == "all":
        log_rsp = True
        args.verbose = "debug"

    # set up logging
    setup_logging(args, log_rsp)

    # process arguments
    result : int | None
    device : str
    intf : str
    result, device, intf = process_arguments(args, logger)
    if result is not None:
        return result

    # check whether simavr should be started, and if so, do that exclusively
    if device and handle_simavr(args, device):
        return 0 # returning after simavr has finished

    # now report startup
    logger.info("This is PyAvrOCD version %s", importlib.metadata.version("pyavrocd"))
    if args.unknown_options:
        logger.error("Unknown command-line option(s) ignored: %s", " ".join(args.unknown_options))
    if args.arduino_ide:
        logger.info("--arduino-ide stands for: %s", " ".join(args.arduino_ide))
    if not version_sufficient(importlib.metadata.version("pyavrocd"), args.minversion, logger):
        return 1

    # check that ELF file has not been produced using the -mrelax option
    if check_elf_file_for_relax_optimization(args.elffile, logger):
        return 1
    if check_outdated_elf(args.elffile, args.outdated_elf == 'refuse', logger):
        return 1
    if not args.skipsig and check_elf_device(args.elffile, device, logger):
        return 1

    if args.mode and args.mode[0] == 'a':
        if not switch_to_avr_mode(args, bool(device), logger):
            return 1
        if not device:
            return 0

    abort, probe = find_probe(args, intf, logger)
    if abort or probe is None:
        return 1
    if args.mode and args.mode[0] == 'm':
        return switch_to_mplab_mode(probe, logger)
    if probe.tool in JTAG2_TOOLS:
        logger.info("Connected to %s, SN: %s", probe.product, probe.address)
        return reboot_or_serve(Jtag2Backend, probe,
                                   explained_on_arm(lambda: Jtag2Backend(probe, device, intf, args), logger),
                                   device, intf, args, probe.product, logger)
    if probe.tool == jtag1backend.TOOL:
        logger.info("Using %s on %s", jtag1backend.PRODUCT, probe.address)
        return reboot_or_serve(Jtag1Backend, probe, lambda: Jtag1Backend(probe, device, intf, args),
                                   device, intf, args, probe.product, logger)
    if probe.tool == serialupdibackend.TOOL:
        logger.info("Using %s on %s", serialupdibackend.PRODUCT, probe.address)
        return reboot_or_serve(SerialUpdiBackend, probe, lambda: SerialUpdiBackend(probe, device, intf, args),
                                   device, intf, args, probe.product, logger)
    if probe.tool == 'dwlink':
        logger.info("Using dw-link on %s", probe.address)
        result = reboot_or_serve(DwlinkBackend, probe, lambda: DwlinkBackend(probe, device, intf, args),
                                     device, intf, args, probe.product, logger)
        if result and args.reboot and not device and args.tool is None:
            # without a device and a tool, a serial port is taken for dw-link's
            logger.info("For a JTAGICE mkI, add '-t %s'", jtag1backend.TOOL)
        return result

    backend : pymcuprog.backend.Backend = EdbgToolBackend()
    tool : ToolUsbHidConnection = \
      ToolUsbBulkConnection(serialnumber=probe.address, tool_name=probe.tool) if probe.bulk \
      else ToolUsbHidConnection(serialnumber=probe.address, tool_name=args.tool)
    # Now try to connect
    try:
        toolname : str = "Unknown tool"
        backend.connect_to_tool(tool)
        toolname = backend.transport.hid_device.get_product_string()
        tool.serialnumber = backend.transport.hid_device.get_serial_number_string()
        logger.info("Connected to %s, SN: %s", toolname, tool.serialnumber)
    except (PymcuprogToolConnectionError, OSError, pyedbglib.protocols.avrcmsisdap.AvrCommandError) as e:
        if "open failed" in str(e):
            logger.critical("Debug probe busy, cannot connect")
        else:
            logger.critical("Could not connect to debug probe: %s", str(e))
        if probe.bulk:
            explain_bulk_failure_on_arm(logger)
        return 1

    # tool is connected, now we can start
    return reboot_or_serve(EdbgBackend, EdbgProbe(backend, tool),
                               lambda: EdbgBackend(backend.transport, device, intf, args),
                               device, intf, args, toolname, logger)

def switch_to_avr_mode(args : argparse.Namespace, session : bool, logger : logging.Logger) -> bool:
    """
    --mode avr (see probemode). Returns False if PyAvrOCD has to stop. Without a session, the switch
    is all that was asked for, and whatever stands in its way is an error. Before a session --
    --arduino-ide implies --mode avr -- a probe is switched only if it is clearly the one meant:
    not when -t names another kind of probe, and not when a probe that can debug is on USB already,
    so that a PICkit 4 or Snap that is in MPLAB mode for MPLAB X is left alone. Where nothing can
    be switched, the session's own probe search speaks.
    """
    if session:
        if args.tool is not None and args.tool not in probemode.AVR_MODE.values():
            return True
        if usb_probes(args, logger)[0]:
            logger.debug("--mode avr: a debug probe is ready, nothing switched")
            return True
    return probemode.switch_to_avr_mode(args.tool, args.serialnumber, logger, quiet=session,
                                            on_arm=windows_on_arm())

def switch_to_mplab_mode(probe : ProbeCandidate, logger : logging.Logger) -> int:
    """
    --mode mplab: send a PICkit 4 or Snap in AVR mode back to MPLAB mode and end, like
    avrdude -x mode=mplab (see probemode). Returns the exit code.
    """
    if probe.tool not in probemode.AVR_MODE.values():
        logger.critical("The %s has no MPLAB mode", probe.product)
        return 1
    if probe.bulk:
        logger.critical("The %s runs its CMSIS-DAP v2 firmware; back to the native firmware", probe.product)
        logger.critical("only with MPLAB X or pycmsisdapswitcher")
        return 1
    backend : pymcuprog.backend.Backend = pymcuprog.backend.Backend()
    try:
        backend.connect_to_tool(ToolUsbHidConnection(serialnumber=probe.address, tool_name=probe.tool))
        probemode.enter_mplab_mode(backend.transport)
    except (PymcuprogToolConnectionError, OSError, pyedbglib.protocols.jtagice3protocol.Jtagice3ResponseError) as e:
        logger.critical("Could not switch the %s to MPLAB mode: %s", probe.product, e)
        return 1
    logger.info("The %s is switched to MPLAB mode", probe.product)
    return 0

#pylint: disable=too-many-positional-arguments,too-many-arguments
def reboot_or_serve(backend_class : type[DebugBackend], candidate : Any,
                        make_backend : Callable[[], DebugBackend], device : str, intf : str,
                        args : argparse.Namespace, toolname : str, logger : logging.Logger) -> int:
    """
    --reboot-debugger first, if asked for; then serve, unless there is no device, which means that
    only a reboot was wanted. 'candidate' is what backend_class.reboot_probe needs to find the probe.
    """
    if args.reboot:
        if not backend_class.reboot_probe(candidate, args, logger):
            return 1
        if not device:
            logger.info("Terminating ...")
            return 0
    return serve(make_backend, device, intf, args, toolname, logger)

#pylint: disable=too-many-positional-arguments,too-many-arguments
def serve(make_backend : Callable[[], DebugBackend], device : str, intf : str,
              args : argparse.Namespace, toolname : str, logger : logging.Logger) -> int:
    """
    Create the backend for the connected tool and run the GDB server with it
    """
    logger.info("Starting GDB server")
    try:
        avrdebugger = make_backend()
        if args.debugwire and args.debugwire[0] != 'k':     # 'keep' overrides an earlier --debugwire
            if intf != 'debugwire':
                if args.debugwire[0] == 'd':
                    logger.critical("Cannot disable debugWIRE on %s target", intf)
                    return 1
                logger.warning("Ignoring --debugwire option on %s target", intf)
            else:
                if args.debugwire[0] == 'd' and intf == 'debugwire':
                    try:
                        avrdebugger.cold_dw_disable()
                    finally:
                        avrdebugger.release() # as the server does at its end, also after an error
                    return 0
        server = RspServer(avrdebugger, device, args, toolname)
    except Exception as e:
        if logger.getEffectiveLevel() != logging.DEBUG:
            logger.critical("Fatal Error: %s",e)
            return 1
        raise
    startup_helper_prog(args, logger)
    return run_server(server, logger)

def main() -> int:
    """
    This generates the root logger and forwards it as well as the arguments to the startup function
    """
    try:
        logger = getLogger()
        return startup(sys.argv[1:], logger)
    except KeyboardInterrupt:
        logger.info("Terminated by Ctrl-C")
        return 1

if __name__ == "__main__":
    sys.exit(main())
