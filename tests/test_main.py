"""
The test suit for main module
"""
#pylint: disable=protected-access,missing-function-docstring,invalid-name,line-too-long,missing-class-docstring,too-many-public-methods
import itertools
import logging
from unittest.mock import MagicMock, Mock, call, patch, ANY
from unittest import TestCase
from types import SimpleNamespace
import os
import sys
import tempfile
from usb.core import NoBackendError
import pymcuprog.pymcuprog_errors
from pymcuprog.toolconnection import ToolUsbHidConnection
from pyavrocd.bulktransport import ToolUsbBulkConnection
from pyavrocd.main import options,  setup_logging, \
     process_arguments, startup_helper_prog, run_server, startup, handle_simavr, \
     find_probe, EDBG_PRODUCTS, version_tuple
from pyavrocd import main as main_module
from pyavrocd.backend import ProbeCandidate
from pyavrocd.xavrdebugger import EdbgBackend, EdbgProbe


def hid_tool(pid=0x2141, product='Atmel-ICE CMSIS-DAP', sn='J42700018184'):
    """an EDBG tool as libusb (idVendor, idProduct) and hidapi (the rest) see it"""
    return SimpleNamespace(idVendor=0x3EB, idProduct=pid, vendor_id=0x3EB, product_id=pid,
                           product_string=product, serial_number=sn)

def no_hid_tools():
    return MagicMock(get_available_hid_tools=MagicMock(return_value=[]))

def without_real_usb(test : TestCase) -> None:
    """
    The hints for probes in other modes look for them on USB whenever no probe is found. The real libusb
    would start its event thread on macOS, and a SIGTERM to the process could then go to that thread
    (see test_termination).
    """
    unsupported = patch('pyavrocd.main.bulktransport.other_modes_attached', return_value=[])
    unsupported.start()
    test.addCleanup(unsupported.stop)

class TestMain(TestCase):

    def setUp(self):
        without_real_usb(self)

    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=False))
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_none(self):
        args = options([])
        self.assertEqual(args.webhelp, False)
        self.assertEqual(args.attach, False)
        self.assertEqual(args.cmd, None)
        self.assertEqual(args.dev, None)
        self.assertEqual(args.interface, None)
        self.assertEqual(args.manage, ['none'])
        self.assertEqual(args.port, 2000)
        self.assertEqual(args.clkprg, 1000)
        self.assertEqual(args.clkdeb, None)
        self.assertEqual(args.kbps, 750)
        self.assertEqual(args.tool, None)
        self.assertEqual(args.serialnumber, None)
        self.assertEqual(args.verbose, 'info')
        self.assertEqual(args.version, False)
        self.assertEqual(args.xarg, None)
        self.assertEqual(args.baud, 115200)
        self.assertEqual(args.reboot, False)
        self.assertEqual(args.nomm, False)
        self.assertEqual(args.skipsig, False)
        self.assertEqual(args.f, None)
        self.assertEqual(args.F_CPU, None)   # the default (1 MHz) is applied in process_arguments
        self.assertEqual(args.atexit, None)
        self.assertEqual(args.breakpoints, 'all')
        self.assertEqual(args.caching, 'enable')
        self.assertEqual(args.debugwire, None)
        self.assertEqual(args.erasebeforeload, None)
        self.assertEqual(args.load, None)
        self.assertEqual(args.onlywhenloaded, None)
        self.assertEqual(args.rangestepping, 'enable')
        self.assertEqual(args.singlestep, 'safe')
        self.assertEqual(args.timers, 'run')
        self.assertEqual(args.verify, 'enable')

    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=False))
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_tools_questionmark(self):
        args = options(["-d", "mcu", "-t", "?"])
        self.assertEqual(args.dev, "mcu")
        self.assertEqual(args.tool, "?")
        sys.exit.assert_called_once()

    @patch('pyavrocd.main.sys.exit', MagicMock())
    @patch('pyavrocd.main.webbrowser.open')
    def test_options_webhelp(self, mock_web):
        options(["-H"])
        mock_web.assert_called_once()
        sys.exit.assert_called_once()


    @patch('builtins.print')
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_device_with_interface_questionmark(self, mocked_print):
        options(["-d", "?", "-i", "pdi"])
        sys.exit.assert_called_once()
        mocked_print.assert_has_calls([call("Supported devices with debugging interface 'pdi':"), call('None')])

    @patch('builtins.print')
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_device_questionmark(self, mocked_print):
        options(["-d", "?"])
        sys.exit.assert_called_once()
        mocked_print.assert_has_calls([call("Supported devices:")])

    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=True))
    @patch('pyavrocd.main.argparse.ArgumentParser.parse_known_args')
    def test_add_pyavrocd_options(self,mockparse):
        mockparse.return_value = (SimpleNamespace(dev="atmega328p",
                                                     webhelp=False,
                                                     version=False,
                                                     svdexport=None,
                                                     interface="debugwire",
                                                     manage=[],
                                                     tool='dwlink',
                                                     verbose='all',
                                                     kbps=None), [])
        options(["-d", "atmega328p"])
        mockparse.assert_called_with(["-d", "atmega328p", "@pyavrocd.options"])

    @patch('pyavrocd.main.sys.exit', MagicMock())
    @patch('pyavrocd.main.importlib.metadata.version')
    def test_options_version(self, mockversion):
        mockversion.return_value = "VERSION"
        options(["--version"])
        sys.exit.assert_called_once()

    @patch('builtins.print')
    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.svdzip.export', return_value=['a.svd', 'LICENSE'])
    def test_options_svdexport(self, mock_export, mock_exit, mocked_print):
        options(["--svdexport", "~/svd files"])
        folder = os.path.abspath(os.path.expanduser("~/svd files"))
        mock_export.assert_called_once_with(folder)
        mocked_print.assert_any_call(f"2 files written to {folder}")
        mock_exit.assert_any_call(0)

    @patch('builtins.print')
    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.svdzip.export', side_effect=OSError("read-only file system"))
    def test_options_svdexport_fails(self, _mock_export, mock_exit, mocked_print):
        options(["--svdexport", "/x"])
        mocked_print.assert_any_call("Could not export the SVD files: read-only file system")
        mock_exit.assert_any_call(1)

    @patch('builtins.print')
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_questionmarks(self, mocked_print):
        options(['-i?', '-m', '?', '--verbose=?'])
        sys.exit.assert_called_once()
        mocked_print.assert_has_calls([
            call('Possible interfaces (-i) are: ', end=''),
            call('debugwire, jtag, pdi, updi'),
            call('Possible (repeatable) fuse management options (-m) are: '),
            call('all, none, bootrst, nobootrst, dwen, nodwen, ocden, noocden, lockbits, nolockbits, eesave, noeesave, bootend, nobootend, oscfreq, nooscfreq', '(default = none)'),
            call('Possible verbosity levels (-v) are: '),
            call('all, debug, info, warning, error, critical', '(default = info)')])


    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=False))
    @patch('pyavrocd.main.sys.exit', MagicMock())
    def test_options_list(self):
        args = options(["-m", "all", "-m", "nobootrst", "-m=nodwen"])
        self.assertEqual(args.manage, [ "none", "all", "nobootrst", "nodwen"])
        sys.exit.assert_not_called()

    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=False))
    def test_options_arduino_ide(self):
        self.assertEqual(options(["-d", "atmega328p"]).arduino_ide, None)
        args = options(["-d", "atmega328p", "--arduino-ide"])
        self.assertTrue(args.once)
        self.assertEqual(args.arduino_ide, ['--once', '--outdated-elf', 'refuse', '--mode', 'avr'])
        self.assertEqual(args.mode, 'avr')
        self.assertEqual(options(["-d", "atmega328p", "--arduino-ide", "--mode", "keep"]).mode, 'keep')
        self.assertEqual(args.unknown_options, [])

    @patch('pyavrocd.main.os.path.exists', MagicMock(return_value=False))
    @patch.dict('pyavrocd.main.IDE_EXPANSIONS', {'arduino_ide' : ['--once', '-p', '3000']})
    def test_options_arduino_ide_in_place(self):
        # an option after the meta option wins, one before it is overridden
        self.assertEqual(options(["--arduino-ide", "-p", "4000"]).port, 4000)
        self.assertEqual(options(["-p", "4000", "--arduino-ide"]).port, 3000)
        self.assertEqual(options(["-d", "atmega328p", "--arduino-ide"]).dev, "atmega328p")

    def test_options_arduino_ide_from_file(self):
        # argparse reads @files before the actions run, so the meta option works there, too.
        # A real file: patching open or os.path.exists is global and also hits gettext,
        # which argparse consults for its messages under a non-English locale.
        real_exists = os.path.exists
        with tempfile.TemporaryDirectory() as tmp:
            optfile = os.path.join(tmp, "ide.options")
            with open(optfile, "w", encoding="utf-8") as f:
                f.write("--arduino-ide\n")
            with patch('pyavrocd.main.os.path.exists',
                           side_effect=lambda p: p != 'pyavrocd.options' and real_exists(p)):
                args = options(["-d", "atmega328p", "@" + optfile])
        self.assertTrue(args.once)

    @patch('pyavrocd.main.logging.basicConfig', MagicMock())
    @patch('pyavrocd.main.sys.stdout', MagicMock)
    def test_setup_logging_debug(self):
        args = SimpleNamespace()
        args.verbose = "debug"
        setup_logging(args, False)
        logging.basicConfig.assert_called_with(stream=sys.stdout, level='DEBUG', format='[%(levelname)s] %(name)s: %(message)s') #pylint: disable=no-member

    @patch('pyavrocd.main.logging.basicConfig', MagicMock())
    @patch('pyavrocd.main.sys.stdout', MagicMock)
    def test_setup_logging_info(self):
        args = SimpleNamespace()
        args.verbose = "info"
        setup_logging(args,  True)
        logging.basicConfig.assert_called_with(stream=sys.stdout, level='INFO', format='[%(levelname)s] %(message)s')  #pylint: disable=no-member

    def test_process_arguments_manage_override(self):
        args = SimpleNamespace()
        args.dev = 'atmega328p'
        args.interface = 'debugwire'
        args.version = None
        args.cmd = None
        args.tool = None
        args.manage = ['all', 'nobootrst', 'nodwen']
        args.F_CPU = '1000000L'
        args.clkprg = 1000
        args.clkdeb = 200
        args.kbps = None
        self.assertEqual(process_arguments(args, MagicMock()), (None, 'atmega328p', 'debugwire'))
        self.assertEqual(args.manage, ['ocden', 'lockbits', 'eesave', 'bootend', 'oscfreq'])

    def test_process_arguments_gdb_manage_none_port(self):
        args = SimpleNamespace()
        args.dev = 'atmega328p'
        args.interface = 'debugwire'
        args.version = None
        args.cmd = [ 'tcl_port 56', 'gdb_port 9999' ]
        args.tool = None
        args.F_CPU = '1000000L'
        args.manage = ['all', 'nobootrst', 'nodwen', 'none', 'eesave' ]
        args.clkprg = 1000
        args.clkdeb = 200
        args.kbps = None
        self.assertEqual(process_arguments(args, MagicMock()), (None, 'atmega328p', 'debugwire'))
        self.assertEqual(args.manage, ['eesave'])
        self.assertEqual(args.port, 9999)

    def test_process_arguments_default_clkdeb(self):
        args = SimpleNamespace()
        args.cmd = None
        args.manage = []
        args.dev = 'atmega328p'
        args.interface = 'debugwire'
        args.version = None
        args.tool = None
        args.F_CPU = '2000000L'
        args.clkprg = 1000
        args.kbps = None
        args.clkdeb = None
        self.assertEqual(process_arguments(args, MagicMock()), (None, 'atmega328p', 'debugwire'))
        self.assertEqual(args.clkdeb, 400)

    def test_process_arguments_default_kbps(self):
        args = SimpleNamespace()
        args.cmd = None
        args.manage = []
        args.dev = 'atmega328p'
        args.interface = 'debugwire'
        args.version = None
        args.tool = None
        args.F_CPU = '4000000L'
        args.clkprg = 1000
        args.kbps = None
        args.clkdeb = None
        self.assertEqual(process_arguments(args, MagicMock()), (None, 'atmega328p', 'debugwire'))
        self.assertEqual(args.kbps, None)

    @patch('builtins.print')
    def test_process_arguments_neg_freq(self, mocked_print):
        args = SimpleNamespace()
        args.dev = 'atmega328p'
        args.interface = 'debugwire'
        args.version = None
        args.cmd = None
        args.tool = None
        args.manage = []
        args.clkprg = -10
        args.clkdeb = None
        args.F_CPU = '1000000L'
        args.kbps = None
        self.assertEqual(process_arguments(args, MagicMock()), (1, "", ""))
        mocked_print.assert_has_calls([call("Negative frequency or communication speed values are discouraged")])

    @patch('builtins.print')
    def test_process_arguments_no_device(self, mocked_print):
        args = SimpleNamespace()
        args.dev = None
        args.interface = 'debugwire'
        args.version = None
        args.cmd = None
        args.tool = None
        args.manage = []
        args.clkprg = 1000
        args.clkdeb = None
        args.F_CPU = '1000000L'
        args.kbps = None
        args.reboot = False
        args.mode = None
        self.assertEqual(process_arguments(args, MagicMock()), (1, "", ""))
        mocked_print.assert_has_calls([call("Please specify target MCU with -d option")])
        args.mode = 'avr'      # switching the probe's mode needs no device
        args.F_CPU = '1000000L'
        self.assertEqual(process_arguments(args, MagicMock()), (None, "", ""))
        args.mode = 'keep'     # but not switching it does
        args.F_CPU = '1000000L'
        self.assertEqual(process_arguments(args, MagicMock()), (1, "", ""))

    @patch('builtins.print')
    def test_process_arguments_wrong_iface(self, mocked_print):
        args = SimpleNamespace()
        args.dev = 'atmega328p'
        args.interface = 'jtag'
        args.version = None
        args.cmd = None
        args.tool = None
        args.manage = ['all', 'nobootrst', 'nodwen']
        args.clkprg = 1000
        args.clkdeb = None
        args.F_CPU = '1000000L'
        args.kbps = None
        self.assertEqual(process_arguments(args, MagicMock()), (1, "", ""))
        mocked_print.assert_has_calls([call("Device 'atmega328p' does not have the interface 'jtag'")])

    @patch('builtins.print')
    def test_process_arguments_no_support(self, mocked_print):
        args = SimpleNamespace()
        args.dev = 'atmega31'
        args.interface = 'jtag'
        args.version = None
        args.cmd = None
        args.tool = None
        args.manage = ['all', 'nobootrst', 'nodwen']
        args.clkprg = 1000
        args.clkdeb = None
        args.F_CPU = '1000000L'
        args.kbps = None
        self.assertEqual(process_arguments(args, MagicMock()), (1, "", ""))
        mocked_print.assert_has_calls([call("Device 'atmega31' is not supported by PyAvrOCD")])

    @patch('pyavrocd.main.subprocess.Popen')
    def test_startup_helper_prog_nop(self, mocked_popen):
        args = SimpleNamespace()
        args.prg = 'nop'
        startup_helper_prog(args, MagicMock())
        mocked_popen.assert_not_called()

    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.shutil.which')
    @patch('pyavrocd.main.subprocess.Popen')
    def test_startup_helper_prog_call(self, mocked_popen, mocked_which, mocked_exit):
        args = SimpleNamespace()
        args.prg = 'prog'
        mocked_which.return_value = '/bin/prog'
        startup_helper_prog(args, MagicMock())
        mocked_popen.assert_called_with(os.path.abspath('/bin/prog'))
        mocked_exit.assert_not_called()

    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.shutil.which')
    @patch('pyavrocd.main.subprocess.Popen')
    def test_startup_helper_prog_none(self, mocked_popen, mocked_which, mocked_exit):
        args = SimpleNamespace()
        args.prg = 'prog'
        mocked_which.return_value = None
        startup_helper_prog(args, MagicMock())
        mocked_popen.assert_not_called()
        mocked_exit.assert_called_once()

    @patch('pyavrocd.main.subprocess.Popen')
    def test_handle_simavr_empty(self, mocked_popen):
        args = SimpleNamespace()
        args.prg = None
        self.assertFalse(handle_simavr(args, 'atmega328p'))
        mocked_popen.assert_not_called()

    @patch('pyavrocd.main.subprocess.Popen')
    def test_handle_simavr_nop(self, mocked_popen):
        args = SimpleNamespace()
        args.prg = 'nop'
        self.assertFalse(handle_simavr(args, 'atmega328p'))
        mocked_popen.assert_not_called()

    @patch('pyavrocd.main.shutil.which')
    @patch('pyavrocd.main.subprocess.Popen')
    def test_handle_simavr_not_called(self, mocked_popen, mocked_which):
        args = SimpleNamespace()
        args.prg = '/usr/bin/simavr'
        mocked_which.return_value = None
        self.assertTrue(handle_simavr(args, 'atmega328p'))
        mocked_popen.assert_not_called()

    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.shutil.which')
    @patch('pyavrocd.main.subprocess.Popen')
    def test_handle_simavr_called(self, mocked_popen, mocked_which, mocked_exit):
        args = SimpleNamespace()
        args.prg = 'simavr'
        args.port = 2000
        args.F_CPU = '16000000UL'
        args.xarg = ['-oout.log', '--add-trace=LED=trace@0x0038/0xff']
        mocked_which.return_value =  '/usr/bin/simavr'
        self.assertTrue(handle_simavr(args, 'atmega328p'))
        mocked_popen.assert_called_once()
        mocked_exit.assert_not_called()

    def test_run_server_success(self):
        mock_server = MagicMock()
        mock_server.serve.return_value = 0
        mock_logger = MagicMock()
        self.assertEqual(run_server(mock_server, mock_logger), 0)

    def test_run_server_error(self):
        mock_server = Mock(serve=Mock(side_effect = ValueError()))
        self.assertEqual(run_server(mock_server, Mock()), 1)

    @patch('pyavrocd.xavrdebugger.time.sleep',Mock())
    def test_reboot(self):
        mockbackend = MagicMock(reboot_tool=Mock(), connect_to_tool=Mock())
        self.assertEqual(EdbgBackend.reboot_probe(EdbgProbe(mockbackend, Mock()), Mock(), Mock()), True)
        mockbackend.reboot_tool.assert_called_once()
        mockbackend.connect_to_tool.assert_called_once()

    @patch('pyavrocd.xavrdebugger.time.sleep',Mock())
    def test_reboot_timeout(self):
        mockbackend = MagicMock(reboot_tool=Mock(), connect_to_tool=Mock(side_effect=ValueError()))
        mock_logger = Mock()
        self.assertEqual(EdbgBackend.reboot_probe(EdbgProbe(mockbackend, Mock()), Mock(), mock_logger), False)
        mock_logger.critical.assert_called_with("... could not reconnect")

    def test_startup_fail(self):
        mock_logger = Mock()
        self.assertEqual(startup(['-t', 'dwlink'], mock_logger), 1)

    @patch('pyavrocd.main.sys.stdout.write')
    def test_startup_no_args(self, mock_print):
        self.assertRaises(SystemExit,startup, [], Mock)
        self.assertEqual(mock_print.call_count,1)

    @patch('pyavrocd.main.importlib.metadata.version', return_value='2.0.0')
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    def test_startup_unknown_args_are_logged(self, _dwlink, _version):
        # an option a later PyAvrOCD may introduce: logged, not rejected (with its value)
        mock_logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p', '-t', 'dwlink', '-z', '--future-option', '5'],
                                 mock_logger), 1)                  # 1: no dw-link attached
        mock_logger.error.assert_has_calls([call("Unknown command-line option(s) ignored: %s",
                                                 "-z --future-option 5")])

    @patch('pyavrocd.main.importlib.metadata.version', return_value='2.0.0')
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    def test_startup_arduino_ide_is_logged(self, _dwlink, _version):
        mock_logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p', '-t', 'dwlink', '--arduino-ide'],
                                 mock_logger), 1)                  # 1: no dw-link attached
        mock_logger.info.assert_has_calls([call("--arduino-ide stands for: %s",
                                                "--once --outdated-elf refuse --mode avr")])

    @patch('pyavrocd.main.importlib.metadata.version', return_value='2.0.0rc1')
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    def test_startup_min_version(self, mock_dwlink, _version):
        mock_logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p', '-t', 'dwlink', '--min-version', '2.1'], mock_logger), 1)
        mock_logger.critical.assert_has_calls([call("This setup needs PyAvrOCD %s or later, but version %s is installed",
                                                    '2.1', '2.0.0rc1')])
        mock_dwlink.assert_not_called()                             # stopped before looking for a probe
        mock_logger.reset_mock()
        startup(['-d', 'atmega328p', '-t', 'dwlink', '--min-version', '2.0.0'], mock_logger)
        mock_dwlink.assert_called_once()                            # 2.0.0rc1 counts as 2.0.0
        mock_logger.reset_mock()
        startup(['-d', 'atmega328p', '-t', 'dwlink', '--min-version', 'abc'], mock_logger)
        mock_logger.error.assert_has_calls([call("Ignoring --min-version '%s': not a version number", 'abc')])

    def test_version_tuple(self):
        self.assertEqual(version_tuple('2.0.0rc1'), (2, 0, 0))
        self.assertEqual(version_tuple(' 1.10 '), (1, 10))
        self.assertIsNone(version_tuple('v2'))
        self.assertLess(version_tuple('1.9'), version_tuple('1.10'))

    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    def test_startup_no_dwlink(self, mock_dwlink, mock_version):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        self.assertEqual(startup(['-d', 'atmega328p', '-t', 'dwlink'], mock_logger), 1)
        mock_logger.critical.assert_has_calls([call('No compatible tool discovered')])
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
        self.assertEqual(mock_dwlink.call_count,1)

    @patch('pyavrocd.main.serve')
    @patch('pyavrocd.main.Jtag2Backend.reboot_probe', return_value=True)
    @patch('pyavrocd.main.find_probe')
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    def test_startup_reboot_jtag2_only(self, _version, mock_find, mock_reboot, mock_serve):
        dragon = ProbeCandidate(tool='dragon', product='AVRDRAGON', address='00A200050860')
        mock_find.return_value = (False, dragon)
        mock_logger = MagicMock()
        self.assertEqual(startup(['--reboot-debugger'], mock_logger), 0)
        mock_reboot.assert_called_once_with(dragon, ANY, mock_logger)
        mock_serve.assert_not_called()
        mock_logger.info.assert_called_with('Terminating ...')

    @patch('pyavrocd.main.serve', return_value=0)
    @patch('pyavrocd.main.DwlinkBackend.reboot_probe', return_value=True)
    @patch('pyavrocd.main.dwlinkbackend.discover')
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    def test_startup_reboot_dwlink(self, _version, mock_discover, mock_reboot, mock_serve):
        dwlink = ProbeCandidate(tool='dwlink', product='dw-link', address='/dev/cu.usbmodem242101')
        mock_discover.return_value = [dwlink]
        mock_logger = MagicMock()
        self.assertEqual(startup(['--reboot-debugger', '-t', 'dwlink'], mock_logger), 0)  # no device
        mock_reboot.assert_called_once_with(dwlink, ANY, mock_logger)
        self.assertEqual(mock_reboot.call_args.args[1].baud, 115200)
        mock_serve.assert_not_called()
        mock_reboot.reset_mock()
        self.assertEqual(startup(['--reboot-debugger', '-t', 'dwlink', '-d', 'attiny85'], mock_logger), 0)
        mock_reboot.assert_called_once()
        mock_serve.assert_called_once()
        mock_reboot.return_value = False
        self.assertEqual(startup(['--reboot-debugger', '-t', 'dwlink', '-d', 'attiny85'], mock_logger), 1)
        mock_serve.assert_called_once()                               # not again
        mock_logger.reset_mock()
        # no tool, no device: USB is searched first, which must not really happen here (hidapi and libusb
        # start threads of their own, and a later test that sends itself SIGTERM would lose it to them)
        with patch('pyavrocd.main.usb_probes', return_value=([], True)):
            self.assertEqual(startup(['--reboot-debugger', '-u', '242101'], mock_logger), 1)
        mock_logger.info.assert_any_call("For a JTAGICE mkI, add '-t %s'", 'jtagice1')

    @patch('pyavrocd.main.usb_probes', return_value=([], True))
    @patch('pyavrocd.main.windows_on_arm', return_value=False)
    @patch('pyavrocd.main.find_probe', return_value=(True, None))
    @patch('pyavrocd.main.probemode.switch_to_avr_mode', return_value=True)
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    def test_startup_mode_avr(self, _version, mock_switch, mock_find, mock_woa, _usb):
        mock_logger = MagicMock()
        # without a device, only the switch
        self.assertEqual(startup(['--mode', 'avr', '-t', 'snap', '-u', '5036'], mock_logger), 0)
        mock_switch.assert_called_once_with('snap', '5036', mock_logger, quiet=False)
        mock_find.assert_not_called()
        # with a device, the session follows; the switch is quiet then
        self.assertEqual(startup(['--mode', 'a', '-d', 'atmega328p'], mock_logger), 1)
        mock_find.assert_called_once()
        self.assertEqual(mock_switch.call_args.kwargs, {'quiet' : True})
        # 'keep' does not switch
        mock_switch.reset_mock()
        self.assertEqual(startup(['--arduino-ide', '--mode', 'keep', '-d', 'atmega328p'], mock_logger), 1)
        mock_switch.assert_not_called()
        # a failed switch ends it
        mock_switch.return_value = False
        mock_find.reset_mock()
        self.assertEqual(startup(['--mode', 'avr', '-d', 'atmega328p'], mock_logger), 1)
        mock_find.assert_not_called()
        # no libusb bulk on Windows on Arm: an error only if the switch is all that was asked for
        mock_switch.reset_mock()
        mock_woa.return_value = True
        self.assertEqual(startup(['--mode', 'avr'], mock_logger), 1)
        mock_find.reset_mock()
        self.assertEqual(startup(['--mode', 'avr', '-d', 'atmega328p'], mock_logger), 1)  # 1: no probe found
        mock_find.assert_called_once()
        mock_switch.assert_not_called()

    @patch('pyavrocd.main.windows_on_arm', return_value=False)
    @patch('pyavrocd.main.usb_probes')
    @patch('pyavrocd.main.probemode.switch_to_avr_mode', return_value=True)
    def test_switch_to_avr_mode_before_session(self, mock_switch, mock_usb, _woa):
        # the IDE passes --mode avr every time: a PICkit 4 or Snap in MPLAB mode is switched only if it
        # is clearly the probe meant, so that one in use by MPLAB X is left alone
        logger = MagicMock()
        ice = ProbeCandidate('atmelice', 'Atmel-ICE CMSIS-DAP', 'J4')
        for argv, on_usb, switched in ((['-d', 'atmega328p'], [], True),
                                       (['-d', 'atmega328p'], [ice], False),       # a probe is ready
                                       (['-d', 'atmega328p', '-t', 'atmelice'], [], False),
                                       (['-d', 'atmega328p', '-t', 'dwlink'], [], False),
                                       (['-d', 'atmega328p', '-t', 'snap'], [], True)):
            with self.subTest(argv=argv, on_usb=on_usb):
                mock_switch.reset_mock()
                mock_usb.return_value = (on_usb, True)
                self.assertTrue(main_module.switch_to_avr_mode(options(argv + ['--mode', 'avr']), True, logger))
                self.assertEqual(mock_switch.called, switched)
        logger.critical.assert_not_called()

    @patch('pyavrocd.main.serve')
    @patch('pyavrocd.main.probemode.enter_mplab_mode')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.find_probe')
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    def test_startup_mode_mplab(self, _version, mock_find, mock_backend, mock_enter, mock_serve):
        mock_logger = MagicMock()
        mock_find.return_value = (False, ProbeCandidate('snap', 'MPLAB Snap ICD CMSIS-DAP', 'BUR1'))
        self.assertEqual(startup(['--mode', 'mplab', '-d', 'atmega328p'], mock_logger), 0)
        tool = mock_backend.return_value.connect_to_tool.call_args.args[0]
        self.assertEqual((type(tool), tool.serialnumber, tool.tool_name), (ToolUsbHidConnection, 'BUR1', 'snap'))
        mock_enter.assert_called_once_with(mock_backend.return_value.transport)
        mock_serve.assert_not_called()
        # the CMSIS-DAP v2 firmware and probes without modes are refused
        for probe in (ProbeCandidate('snap', 'Snap CMSIS-DAP', 'BUR1', bulk=True),
                      ProbeCandidate('atmelice', 'Atmel-ICE CMSIS-DAP', 'J4')):
            mock_find.return_value = (False, probe)
            mock_enter.reset_mock()
            self.assertEqual(startup(['--mode', 'mplab'], mock_logger), 1)
            mock_enter.assert_not_called()
        # a probe that cannot be connected
        mock_find.return_value = (False, ProbeCandidate('pickit4', 'MPLAB PICkit 4 CMSIS-DAP', 'BUR2'))
        mock_backend.return_value.connect_to_tool.side_effect = \
          pymcuprog.pymcuprog_errors.PymcuprogToolConnectionError("busy")
        self.assertEqual(startup(['--mode', 'mplab'], mock_logger), 1)
        mock_enter.assert_not_called()

    @patch('pyavrocd.main.time.sleep', Mock())
    @patch('pyavrocd.main.time.monotonic', Mock(side_effect=itertools.count()))
    @patch('pyavrocd.main.dwlinkbackend.discover', Mock(return_value=[]))
    @patch('pyavrocd.main.pymcuprog.backend.Backend', Mock(return_value=no_hid_tools()))
    @patch('pyavrocd.main.importlib.metadata.version', Mock(return_value='VERSION'))
    @patch('pyavrocd.main.usb.core.find', Mock(side_effect=NoBackendError("")))
    @patch('pyavrocd.main.platform.system')
    def test_startup_no_libusb(self, mock_system):
        # the EDBG tools do not need libusb; without it, only JTAGICE mkII / AVR Dragon are missed
        for system, hint in (('Darwin', "'brew install libusb'"), ('Linux', "'sudo apt install libusb-1.0-0'")):
            mock_system.return_value = system
            mock_logger = MagicMock()
            self.assertEqual(startup(['-d', 'atmega328p'], mock_logger), 1)
            mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
            mock_logger.critical.assert_called_with('No compatible tool discovered')
            mock_logger.warning.assert_called_with('A JTAGICE mkII or AVR Dragon needs libusb: %s', hint)

    @patch('pyavrocd.main.time.sleep', Mock())
    @patch('pyavrocd.main.time.monotonic', Mock(side_effect=itertools.count()))
    @patch('pyavrocd.main.pymcuprog.backend.Backend', Mock(return_value=no_hid_tools()))
    @patch('pyavrocd.main.platform.system', Mock(return_value='Darwin'))
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.usb.core.find')
    def test_startup_no_tools(self, mock_find,  mock_version, mock_dwlink):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        mock_find.return_value=[ SimpleNamespace(idVendor=0x3EB, idProduct=0x2139) ]
        self.assertEqual(startup(['-d', 'atmega328p'], mock_logger), 1)
        self.assertEqual(mock_dwlink.call_count,1)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
        mock_logger.critical.assert_has_calls([call('No compatible tool discovered')])
        mock_logger.warning.assert_not_called()

    @patch('pyavrocd.main.time.sleep', Mock())
    @patch('pyavrocd.main.time.monotonic', Mock(side_effect=itertools.count()))
    @patch('pyavrocd.main.dwlinkbackend.discover')
    @patch('pyavrocd.main.usb.core.find')
    @patch('pyavrocd.main.pymcuprog.backend.Backend', Mock(return_value=no_hid_tools()))
    @patch('pyavrocd.main.platform.system', Mock(return_value='Linux'))
    def test_startup_linux_no_udev(self, mock_find, mock_dwlink):
        mock_find.return_value=[ hid_tool() ]  # libusb lists the Atmel-ICE, hidapi does not
        mock_logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p'], mock_logger), 1)
        mock_logger.critical.assert_has_calls([call("Perhaps you need to install the udev rules first:"),
                                               call("Download https://pyavrocd.io/99-edbg-debuggers.rules,"),
                                               call("review, edit, and install under /etc/udev/rules.d/."),
                                               call("No compatible tool discovered")])
        mock_dwlink.assert_not_called()     # an Arduino on a serial port would be reset for nothing

    @patch('pyavrocd.main.time.sleep', Mock())
    @patch('pyavrocd.main.time.monotonic', Mock(side_effect=itertools.count()))
    @patch('pyavrocd.main.dwlinkbackend.discover', Mock(return_value=[]))
    @patch('pyavrocd.main.usb.core.find', Mock(side_effect=NoBackendError("")))
    @patch('pyavrocd.main.pymcuprog.backend.Backend', Mock(return_value=no_hid_tools()))
    @patch('pyavrocd.main.platform.system', Mock(return_value='Windows'))
    def test_startup_windows_nothing(self):
        mock_logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p'], mock_logger), 1)
        mock_logger.critical.assert_called_with("No compatible tool discovered")
        self.assertIn("WinUSB", " ".join(c.args[0] for c in mock_logger.warning.call_args_list))
        self.assertIn("Windows on Arm", mock_logger.warning.call_args_list[1].args[0])

    @patch('pyavrocd.main.EdbgBackend', MagicMock())
    @patch('pyavrocd.main.RspServer', MagicMock())
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.usb.core.find')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')   # the backend the probe is connected with
    def test_startup_with_tool(self, mock_toolbackend, mock_backend, mock_find,  mock_version, mock_dwlink):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        t3 = hid_tool()
        mock_find.return_value=[ t3 ]
        mock_backend.return_value = MagicMock(connect_to_tool=Mock(),get_available_hid_tools=MagicMock(return_value=[t3]),transport=Mock())
        mock_toolbackend.return_value = mock_backend.return_value
        self.assertNotEqual(startup(['-d', 'atmega328p', '-v=all'], mock_logger), 1)
        self.assertEqual(mock_dwlink.call_count,0)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION'),
                                               call('Connected to %s, SN: %s', ANY, ANY),
                                               call('Starting GDB server')])

    @patch('pyavrocd.main.EdbgBackend', MagicMock())
    @patch('pyavrocd.main.RspServer', MagicMock())
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    @patch('pyavrocd.main.usb.core.find', return_value=[])
    @patch('pyavrocd.main.jtag2.discover', return_value=[])
    @patch('pyavrocd.main.bulktransport.discover')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')   # the backend the probe is connected with
    def test_startup_connection_by_transport(self, mock_toolbackend, mock_backend, mock_bulk, *_):
        # a Snap is 'snap' with the HID and with the CMSIS-DAP v2 firmware: the transport decides
        hid_snap = hid_tool(pid=0x2180, product='MPLAB Snap ICD CMSIS-DAP', sn='021038102RYN')
        bulk_snap = ProbeCandidate('snap', 'Snap CMSIS-DAP', '021038102RYN005036', bulk=True)
        for hid, bulk, connection in (([hid_snap], [], ToolUsbHidConnection),
                                      ([], [bulk_snap], ToolUsbBulkConnection)):
            with self.subTest(connection=connection.__name__):
                mock_backend.return_value = MagicMock(get_available_hid_tools=MagicMock(return_value=hid))
                mock_bulk.return_value = bulk
                mock_toolbackend.reset_mock()
                self.assertNotEqual(startup(['-d', 'atmega328p'], MagicMock()), 1)
                tool = mock_toolbackend.return_value.connect_to_tool.call_args.args[0]
                self.assertIs(type(tool), connection)

    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.usb.core.find')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')   # the backend the probe is connected with
    def test_startup_oserror_busy(self, mock_toolbackend, mock_backend, mock_find,  mock_version, mock_dwlink):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        t3 = hid_tool()
        mock_find.return_value=[ t3 ]
        mock_backend.return_value = MagicMock(connect_to_tool=Mock(side_effect=OSError("open failed")),
                                                  get_available_hid_tools=MagicMock(return_value=[t3]),
                                                  transport=Mock())
        mock_toolbackend.return_value = mock_backend.return_value
        self.assertEqual(startup(['-d', 'atmega328p', '-v=all'], mock_logger), 1)
        self.assertEqual(mock_dwlink.call_count,0)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
        mock_logger.critical.assert_has_calls([call('Debug probe busy, cannot connect')])

    @patch('pyavrocd.main.EdbgBackend', MagicMock())
    @patch('pyavrocd.main.RspServer', MagicMock())
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.usb.core.find')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')   # the backend the probe is connected with
    def test_startup_oserror_other(self, mock_toolbackend, mock_backend, mock_find,  mock_version):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        t3 = hid_tool()
        mock_find.return_value=[ t3 ]
        mock_backend.return_value = MagicMock(connect_to_tool=Mock(side_effect=OSError("other")),
                                                  get_available_hid_tools=MagicMock(return_value=[t3]),
                                                  transport=Mock())
        mock_toolbackend.return_value = mock_backend.return_value
        self.assertEqual(startup(['-d', 'atmega328p', '-v=all'], mock_logger), 1)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
        mock_logger.critical.assert_has_calls([call('Could not connect to debug probe: %s', 'other')])

    @patch('pyavrocd.main.RspServer', MagicMock())
    @patch('pyavrocd.main.EdbgBackend', MagicMock(reboot_probe=EdbgBackend.reboot_probe))
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.usb.core.find')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')   # the backend the probe is connected with
    def test_startup_reboot(self, mock_toolbackend, mock_backend, mock_find,  mock_version):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        t3 = hid_tool()
        mock_find.return_value=[ t3 ]
        mock_backend.return_value = MagicMock(connect_to_tool=Mock(),get_available_hid_tools=MagicMock(return_value=[t3]),transport=Mock())
        mock_toolbackend.return_value = mock_backend.return_value
        self.assertNotEqual(startup(['-d', 'atmega328p', '-v=all', '--reboot'], mock_logger), 1)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION'),
                                           call('Connected to %s, SN: %s', ANY, ANY),
                                           call('Rebooting debugger...'),
                                           call('Reconnected to %s', ANY),
                                           call('Starting GDB server')])
        mock_logger.critical.assert_not_called()

    @patch('pyavrocd.main.sys.exit')
    @patch('pyavrocd.main.shutil.which')
    @patch('pyavrocd.main.subprocess.Popen')
    def test_startup_simavr(self, mocked_popen, mocked_which, mocked_exit):
        mocked_which.return_value =  '/usr/bin/simavr'
        self.assertEqual(startup(['-d', 'atmega328p', '-s=simavr'], Mock()), 0)
        mocked_popen.assert_called_once()
        mocked_exit.assert_not_called()

    @patch('pyavrocd.main.platform.system', MagicMock(return_value='Linux'))
    @patch('pyavrocd.main.importlib.metadata.version')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.usb.core.find')
    def test_startup_two_tools(self, mock_find, mock_backend, mock_version):
        mock_logger = MagicMock()
        mock_version.return_value='VERSION'
        t1 = hid_tool(0x2140, "PROD1", "S/N01")
        t2 = hid_tool(0x2141, "PROD2", "S/N02")
        t3 = SimpleNamespace(idVendor=0x3EB, idProduct=0x2139)
        t4 = SimpleNamespace(idVendor=0x3EC, idProduct=0x2140)
        mock_find.return_value=(t1, t2, t3, t4)
        mock_backend.return_value = MagicMock(connect_to_tool=Mock(side_effect=pymcuprog.pymcuprog_errors.PymcuprogToolConnectionError("")),get_available_hid_tools=MagicMock(return_value=[t1,t2]))
        self.assertEqual(startup(['-d', 'atmega328p'], mock_logger), 1)
        self.assertEqual(mock_backend.call_count,1)
        mock_logger.info.assert_has_calls([call('This is PyAvrOCD version %s', 'VERSION')])
        mock_logger.critical.assert_has_calls([call('More than one compatible tool! Use -t or -u to select.'),
                                                   call(' Tool: %s, SN: %s', 'PROD1', 'S/N01'),
                                                   call(' Tool: %s, SN: %s', 'PROD2', 'S/N02')])


class TestFindProbe(TestCase):
    """main picks the probe: one on USB (EDBG or JTAGICE mkII / AVR Dragon), else dw-link on a serial port"""

    CLONE = ProbeCandidate('jtagice2', 'JTAGICE mkII', '090000004262')
    DRAGON = ProbeCandidate('dragon', 'AVRDRAGON', '00A200050860')
    ICE = hid_tool()
    ICE_CANDIDATE = ProbeCandidate('atmelice', 'Atmel-ICE CMSIS-DAP', 'J42700018184')
    PORT = ProbeCandidate('dwlink', 'dw-link', '/dev/cu.usbmodem242101')

    def find(self, jtag2_found=(), hid=(), ports=(), cmd=(), intf='debugwire', system='Darwin', usb_bus=(),
             *, recent=False):
        """
        find_probe with the given probes attached; returns ((abort, probe), logger, sleep). 'recent':
        this server signed off from a mkII or Dragon a moment ago
        """
        logger = MagicMock()
        args = options(['-d', 'attiny85'] + list(cmd))
        def hid_tools(serialnumber_substring='', tool_name=None):
            return [t for t in hid if t.serial_number.lower().endswith(serialnumber_substring.lower())
                    and tool_name in (None, EDBG_PRODUCTS[t.product_id])]
        jtag2_discover = jtag2_found if callable(jtag2_found) else \
          lambda t=None: [c for c in jtag2_found if t in (None, c.tool)]
        # one second per call to the clock: the wait for a re-enumerating probe takes no real time
        with patch('pyavrocd.main.jtag2.discover', side_effect=jtag2_discover), \
             patch('pyavrocd.main.pymcuprog.backend.Backend',
                       return_value=MagicMock(get_available_hid_tools=MagicMock(side_effect=hid_tools))), \
             patch('pyavrocd.main.dwlinkbackend.discover', return_value=list(ports)), \
             patch('pyavrocd.main.usb.core.find', return_value=list(usb_bus)), \
             patch('pyavrocd.main.platform.system', return_value=system), \
             patch('pyavrocd.main.jtag2backend.signed_off_recently', return_value=recent), \
             patch('pyavrocd.main.time.monotonic', side_effect=itertools.count()), \
             patch('pyavrocd.main.time.sleep') as sleep:
            return find_probe(args, intf, logger), logger, sleep

    def test_one_alone(self):
        for found, hid, probe in (([self.DRAGON], [], self.DRAGON), ([], [self.ICE], self.ICE_CANDIDATE)):
            result, logger, sleep = self.find(found, hid, ports=[self.PORT])
            self.assertEqual(result, (False, probe))      # USB first, the serial port is not looked at
            logger.critical.assert_not_called()
            sleep.assert_not_called()

    def test_ambiguous_across_families(self):
        result, logger, _ = self.find([self.DRAGON], [self.ICE])
        self.assertEqual(result, (True, None))
        logger.critical.assert_has_calls([call("More than one compatible tool! Use -t or -u to select."),
                                          call(" Tool: %s, SN: %s", 'Atmel-ICE CMSIS-DAP', 'J42700018184'),
                                          call(" Tool: %s, SN: %s", 'AVRDRAGON', '00A200050860')])
        self.assertEqual(self.find([self.CLONE, self.DRAGON])[0], (True, None))

    def test_selected_by_tool_and_by_serial(self):
        both = ([self.CLONE, self.DRAGON], [self.ICE])
        self.assertEqual(self.find(*both, cmd=['-t', 'jtagice2'])[0], (False, self.CLONE))
        self.assertEqual(self.find(*both, cmd=['-t', 'atmelice'])[0], (False, self.ICE_CANDIDATE))
        self.assertEqual(self.find(*both, cmd=['-u', '0860'])[0], (False, self.DRAGON))
        self.assertEqual(self.find(*both, cmd=['-u', 'a200050860'])[0], (False, self.DRAGON)) # case does not matter
        self.assertEqual(self.find(*both, cmd=['-u', '18184'])[0], (False, self.ICE_CANDIDATE))
        self.assertEqual(self.find([], [hid_tool(0x2111, 'EDBG CMSIS-DAP', 'ATML1')])[0][1].tool, 'edbg')

    def test_waits_for_reenumeration(self):
        # after a sign-off, the probe is back on the bus only after a few seconds; waited for when
        # -u names it, -t names a mkII or Dragon, or this server signed off from one a moment ago
        for cmd, recent in ((['-u', '4262'], False), (['-t', 'jtagice2'], False), ([], True)):
            attempts = iter([[], [], [self.CLONE]])
            result, _, sleep = self.find(lambda t=None, a=attempts: next(a), cmd=cmd, recent=recent)
            self.assertEqual(result, (False, self.CLONE))
            self.assertEqual(sleep.call_count, 2)

    def test_nothing_on_usb(self):
        result, logger, sleep = self.find(ports=[])
        self.assertEqual(result, (True, None))
        sleep.assert_not_called()                            # no mkII or Dragon was signed off from
        logger.critical.assert_called_with("No compatible tool discovered")
        logger.info.assert_any_call("be coming back on USB: try again in a few seconds")

    def test_nothing_after_the_wait(self):
        result, logger, sleep = self.find(ports=[], recent=True)
        self.assertEqual(result, (True, None))
        self.assertGreater(sleep.call_count, 0)
        logger.critical.assert_called_with("No compatible tool discovered")

    def test_dwlink_when_nothing_on_usb(self):
        # no wait: it used to cost every start from the IDE 5 s, which cannot pass -t dwlink
        result, _, sleep = self.find(ports=[self.PORT])
        self.assertEqual(result, (False, self.PORT))
        sleep.assert_not_called()
        # right after a session with a mkII or Dragon, dw-link is found once the wait is over
        result, _, sleep = self.find(ports=[self.PORT], recent=True)
        self.assertEqual(result, (False, self.PORT))
        self.assertGreater(sleep.call_count, 0)

    def test_no_wait_when_a_serial_port_is_meant(self):
        # -t dwlink, or -u naming the port of dw-link: no mkII or Dragon to wait for
        for cmd in (['-t', 'dwlink'], ['-u', '242101']):
            result, _, sleep = self.find(ports=[self.PORT], cmd=cmd)
            self.assertEqual(result, (False, self.PORT))
            sleep.assert_not_called()

    def test_no_wait_when_an_edbg_tool_is_meant(self):
        result, logger, sleep = self.find([self.DRAGON], ports=[self.PORT], cmd=['-t', 'atmelice'])
        self.assertEqual(result, (True, None))
        sleep.assert_not_called()
        logger.critical.assert_called_with("No compatible tool discovered")

    def test_no_libusb(self):
        def no_libusb(t=None):
            raise NoBackendError("none")
        self.assertEqual(self.find(no_libusb, [self.ICE])[0], (False, self.ICE_CANDIDATE))
        result, logger, _ = self.find(no_libusb, cmd=['-t', 'dragon'])
        self.assertEqual(result, (True, None))
        logger.warning.assert_called_with('A JTAGICE mkII or AVR Dragon needs libusb: %s', "'brew install libusb'")

    def test_linux_without_udev_rules(self):
        # libusb lists the probes, but hidapi leaves the Atmel-ICE out / the Dragon's serial number is unreadable
        for found, bus, cmd in (([], [hid_tool()], []), ([ProbeCandidate('dragon', 'AVRDRAGON', '')], [], []),
                                ([ProbeCandidate('jtagice2', 'JTAGICE mkII', '')], [], ['-t', 'jtagice2'])):
            result, logger, _ = self.find(found, ports=[self.PORT], system='Linux', usb_bus=bus, cmd=cmd)
            self.assertEqual(result, (True, None))
            logger.critical.assert_any_call("Perhaps you need to install the udev rules first:")
            logger.critical.assert_called_with("No compatible tool discovered")
        # with rights: on to dw-link
        self.assertEqual(self.find(ports=[self.PORT], system='Linux')[0], (False, self.PORT))

    def test_not_debugwire(self):
        result, logger, _ = self.find(ports=[self.PORT], intf='updi', system='Windows')
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("No compatible tool discovered")
        self.assertIn("WinUSB", " ".join(c.args[0] for c in logger.warning.call_args_list))


class TestFindJtagice1(TestCase):
    """For the JTAG parts it knows, the JTAGICE mkI is looked for on the serial ports"""

    MKI = ProbeCandidate('jtagice1', 'JTAGICE mkI', '/dev/cu.usbserial-23210')
    OTHER = ProbeCandidate('jtagice1', 'JTAGICE mkI', '/dev/cu.usbmodem242101', 'SN42')

    def setUp(self):
        without_real_usb(self)

    def find(self, device='atmega16', ports=(), cmd=(), usb_found=()):
        logger = MagicMock()
        args = options(['-d', device] + list(cmd))
        with patch('pyavrocd.main.usb_probes', return_value=(list(usb_found), True)), \
             patch('pyavrocd.main.jtag1backend.discover', return_value=list(ports)), \
             patch('pyavrocd.main.dwlinkbackend.discover', return_value=list(ports)), \
             patch('pyavrocd.main.platform.system', return_value='Darwin'), \
             patch('pyavrocd.main.time.monotonic', side_effect=itertools.count()), \
             patch('pyavrocd.main.time.sleep'):
            return find_probe(args, 'jtag', logger), logger

    def test_the_only_serial_port(self):
        self.assertEqual(self.find(ports=[self.MKI])[0], (False, self.MKI))
        self.assertEqual(self.find(ports=[self.MKI], cmd=['-t', 'jtagice1'])[0], (False, self.MKI))

    def test_usb_first(self):
        dragon = ProbeCandidate('dragon', 'AVRDRAGON', '00A200050860')
        self.assertEqual(self.find(ports=[self.MKI], usb_found=[dragon])[0], (False, dragon))

    def test_ambiguous_and_selected(self):
        result, logger = self.find(ports=[self.MKI, self.OTHER])
        self.assertEqual(result, (True, None))
        logger.critical.assert_any_call(" Port: %s%s", '/dev/cu.usbmodem242101', ", SN: SN42")
        self.assertEqual(self.find(ports=[self.MKI, self.OTHER], cmd=['-u', '23210'])[0], (False, self.MKI))

    def test_part_the_mki_does_not_know(self):
        result, logger = self.find('atmega324p', ports=[self.MKI])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("No compatible tool discovered")
        result, logger = self.find('atmega324p', ports=[self.MKI], cmd=['-t', 'jtagice1'])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("The %s cannot debug the %s", 'JTAGICE mkI', 'atmega324p')

    def test_no_serial_port(self):
        result, logger = self.find(ports=[])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("No compatible tool discovered")


def fake_dwarf(*units):
    """DWARF info whose compilation units have the given (version, comp_dir, dirs, files) line tables"""
    cus = []
    programs = {}
    for version, comp_dir, dirs, files in units:
        attributes = {'DW_AT_comp_dir': SimpleNamespace(value=comp_dir)} if comp_dir is not None else {}
        cu = SimpleNamespace(get_top_DIE=lambda a=attributes: SimpleNamespace(attributes=a))
        cus.append(cu)
        programs[id(cu)] = SimpleNamespace(header={
            'version': version, 'include_directory': tuple(dirs),
            'file_entry': tuple(SimpleNamespace(name=n, dir_index=i) for n, i in files)})
    return SimpleNamespace(iter_CUs=lambda: iter(cus), line_program_for_CU=lambda cu: programs[id(cu)])


class TestOutdatedElf(TestCase):
    """Warn when the sources have changed after the program being debugged was built"""

    def test_line_table_files_dwarf2_and_dwarf5(self):
        # up to DWARF 4, index 0 is the compilation directory; from DWARF 5 on, the first table entry
        dwarf = fake_dwarf((2, b'/build', [b'/sketch', b'/core'], [(b'x.cpp', 0), (b'Blink.ino', 1), (b'wiring.c', 2)]),
                           (5, b'/ignored', [b'/build5', b'/sketch5'], [(b'y.cpp', 0), (b'App.ino', 1)]),
                           (3, None, [], [(b'/abs/z.h', 0)]))
        self.assertEqual(main_module.line_table_files(dwarf),
                         {os.path.normpath(p) for p in ('/build/x.cpp', '/sketch/Blink.ino', '/core/wiring.c',
                                                        '/build5/y.cpp', '/sketch5/App.ino', '/abs/z.h')})

    def make(self, folder, files_newer):
        """An 'ELF' and two sources in folder, the ones named in files_newer changed after the build"""
        elf = os.path.join(folder, 'Blink.ino.elf')
        sources = {name: os.path.join(folder, name) for name in ('Blink.ino', 'helper.h')}
        for path in [elf] + list(sources.values()):
            with open(path, 'w', encoding='ascii') as f:
                f.write('x')
        for name, path in sources.items():
            os.utime(path, (1000, 2000 if name in files_newer else 500))
        os.utime(elf, (1000, 1000))
        dwarf = fake_dwarf((2, folder.encode(), [], [(b'Blink.ino', 0), (b'helper.h', 0), (b'gone.c', 0)]))
        return elf, MagicMock(return_value=MagicMock(has_dwarf_info=lambda: True, get_dwarf_info=lambda: dwarf))

    def test_newer_sources_found(self):
        with tempfile.TemporaryDirectory() as folder:
            for newer in ((), ('Blink.ino',), ('Blink.ino', 'helper.h')):
                elf, elffile = self.make(folder, newer)
                with patch('pyavrocd.main.ELFFile', elffile):
                    found = main_module.sources_newer_than_elf(elf)
                self.assertEqual(found, sorted(os.path.join(folder, n) for n in newer))   # gone.c left out

    def test_nothing_without_elf_or_on_errors(self):
        self.assertEqual(main_module.sources_newer_than_elf(None), [])
        self.assertEqual(main_module.sources_newer_than_elf('/nonexistent/x.elf'), [])
        with tempfile.TemporaryDirectory() as folder:
            elf, _ = self.make(folder, ('Blink.ino',))
            self.assertEqual(main_module.sources_newer_than_elf(elf), [])            # not an ELF file at all

    def test_warning(self):
        logger = MagicMock()
        with patch('pyavrocd.main.sources_newer_than_elf', return_value=[]):
            self.assertFalse(main_module.check_outdated_elf('x.elf', True, logger))
        logger.warning.assert_not_called()
        logger.critical.assert_not_called()
        names = ['/s/f%d.cpp' % i for i in range(7)]
        with patch('pyavrocd.main.sources_newer_than_elf', return_value=names):
            self.assertFalse(main_module.check_outdated_elf('x.elf', False, logger))
        logger.critical.assert_not_called()
        texts = [c.args for c in logger.warning.call_args_list]
        self.assertEqual(texts[0], ("The binary was built before these source files were modified:",))
        self.assertEqual(texts[1:6], [("  %s", n) for n in names[:5]])
        self.assertEqual(texts[6], ("  ... and %d more", 2))
        self.assertIn("You are debugging the previous version: recompile first!", texts[7][0])

    def test_refused(self):
        logger = MagicMock()
        with patch('pyavrocd.main.sources_newer_than_elf', return_value=['/s/Blink.ino']):
            self.assertTrue(main_module.check_outdated_elf('x.elf', True, logger))
        logger.warning.assert_not_called()
        texts = [c.args for c in logger.critical.call_args_list]
        self.assertEqual(texts[1], ("  %s", '/s/Blink.ino'))
        self.assertIn("then start debugging again", texts[-1][0])

    def test_option(self):
        self.assertEqual(options(["-d", "atmega328p"]).outdated_elf, 'warn')
        self.assertEqual(options(["--arduino-ide"]).outdated_elf, 'refuse')
        self.assertEqual(options(["--arduino-ide", "--outdated-elf", "warn"]).outdated_elf, 'warn')


class TestExplainMissingProbe(TestCase):
    """explain_missing_probe looks for probes in other modes only if a Microchip probe can have been meant"""

    def test_no_scan_with_other_tool(self):
        with patch('pyavrocd.main.bulktransport.other_modes_attached', return_value=[]) as scan:
            main_module.explain_missing_probe(SimpleNamespace(tool='dwlink'), True, MagicMock())
        scan.assert_not_called()

    def test_scan_without_tool(self):
        logger = MagicMock()
        with patch('pyavrocd.main.bulktransport.other_modes_attached',
                   return_value=[['The Snap is in MPLAB mode.', 'avrdude ...']]) as scan:
            main_module.explain_missing_probe(SimpleNamespace(tool=None), True, logger)
        scan.assert_called_once()
        logger.warning.assert_has_calls([call('%s', 'The Snap is in MPLAB mode.'), call('%s', 'avrdude ...')])

    def test_no_mkii_advice_after_mode_hint(self):
        # a probe in MPLAB mode is the reason: the advice on the mkII and the Dragon would be noise
        for hints, advice in (([['The PICkit 5 is in MPLAB mode. ...', 'see ...']], False), ([], True)):
            with self.subTest(hints=bool(hints)), \
                 patch('pyavrocd.main.bulktransport.other_modes_attached', return_value=hints), \
                 patch('pyavrocd.main.platform.system', return_value='Darwin'):
                logger = MagicMock()
                main_module.explain_missing_probe(SimpleNamespace(tool=None), True, logger)
                lines = " ".join(str(c.args[0]) for c in logger.info.call_args_list + logger.warning.call_args_list)
                self.assertEqual('JTAGICE mkII' in lines, advice)


class TestWindowsOnArm(TestCase):
    """A probe on libusb bulk is refused on Windows on Arm once it is chosen; HID and serial probes are not"""

    PK5 = ProbeCandidate('pickit5', 'PICkit 5 CMSIS-DAP', '020026703AUR002990', bulk=True)
    DRAGON = ProbeCandidate('dragon', 'AVRDRAGON', '00A200050860')
    ICE = ProbeCandidate('atmelice', 'Atmel-ICE CMSIS-DAP', 'J42700018184')
    PORT = ProbeCandidate('dwlink', 'dw-link', 'COM3')

    @staticmethod
    def kernel32(native_machine=None):
        """kernel32 whose IsWow64Process2 reports native_machine, or that lacks it (None)"""
        def is_wow64_process2(_process, process_machine, native):
            process_machine._obj.value = 0x8664   # pylint: disable=protected-access
            native._obj.value = native_machine     # pylint: disable=protected-access
            return 1
        if native_machine is None:
            return SimpleNamespace(GetCurrentProcess=MagicMock(return_value=-1))
        return SimpleNamespace(IsWow64Process2=is_wow64_process2, GetCurrentProcess=MagicMock(return_value=-1))

    def test_windows_on_arm(self):
        for platform_, native, expected in (('darwin', None, False), ('linux', None, False),
                                            ('win32', 0xAA64, True), ('win32', 0x8664, False),
                                            ('win32', None, False)):
            with self.subTest(platform=platform_, native=native), \
                 patch('pyavrocd.main.sys.platform', platform_), \
                 patch('ctypes.WinDLL', create=True, return_value=self.kernel32(native)):
                self.assertIs(main_module.windows_on_arm(), expected)

    def test_refused_on_arm(self):
        for probe in (self.PK5, self.DRAGON):
            logger = MagicMock()
            with patch('pyavrocd.main.windows_on_arm', return_value=True):
                self.assertTrue(main_module.refuse_bulk_on_windows_on_arm(probe, logger))
            first = logger.critical.call_args_list[0].args
            self.assertIn('Windows on Arm', first[0])
            self.assertEqual(first[1], probe.product)
            self.assertIn('Atmel-ICE', logger.critical.call_args_list[1].args[0])

    def test_allowed(self):
        for probe, arm in ((self.ICE, True), (self.PORT, True), (self.PK5, False), (self.DRAGON, False)):
            with self.subTest(probe=probe.tool, arm=arm), \
                 patch('pyavrocd.main.windows_on_arm', return_value=arm):
                self.assertFalse(main_module.refuse_bulk_on_windows_on_arm(probe, MagicMock()))

    @patch('pyavrocd.main.windows_on_arm', return_value=True)
    @patch('pyavrocd.main.dwlinkbackend.discover', return_value=[])
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    @patch('pyavrocd.main.usb.core.find', return_value=[])
    @patch('pyavrocd.main.jtag2.discover', return_value=[])
    @patch('pyavrocd.main.bulktransport.discover')
    @patch('pyavrocd.main.pymcuprog.backend.Backend')
    @patch('pyavrocd.main.EdbgToolBackend')
    def test_startup_does_not_connect(self, mock_toolbackend, mock_backend, mock_bulk, *_):
        mock_backend.return_value = no_hid_tools()
        mock_bulk.return_value = [self.PK5]
        logger = MagicMock()
        self.assertEqual(startup(['-d', 'atmega328p'], logger), 1)
        mock_toolbackend.return_value.connect_to_tool.assert_not_called()
        self.assertIn('Windows on Arm', logger.critical.call_args_list[0].args[0])


class TestUdevRulesCmsisV2(TestCase):
    """On Linux without the udev rules, a probe in CMSIS-DAP v2 mode shows up without a serial number"""

    def test_linux_without_udev_rules(self):
        unreadable = ProbeCandidate('pickit5', 'PICkit 5 CMSIS-DAP', '', bulk=True)
        logger = MagicMock()
        with patch('pyavrocd.main.platform.system', return_value='Linux'), \
             patch('pyavrocd.main.usb.core.find', return_value=[]), \
             patch('pyavrocd.main.jtag2.discover', return_value=[]), \
             patch('pyavrocd.main.bulktransport.discover', return_value=[unreadable]), \
             patch('pyavrocd.main.pymcuprog.backend.Backend', return_value=no_hid_tools()):
            self.assertTrue(main_module.lacking_udev_rules(logger))
            logger.critical.assert_any_call("Perhaps you need to install the udev rules first:")
            with patch('pyavrocd.main.bulktransport.discover',
                       return_value=[ProbeCandidate('pickit5', 'PICkit 5 CMSIS-DAP', '0200267', bulk=True)]):
                self.assertFalse(main_module.lacking_udev_rules(MagicMock()))
