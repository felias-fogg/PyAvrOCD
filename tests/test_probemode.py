"""
The test suite for switching a PICkit 4 or Snap between MPLAB mode and AVR mode (pyavrocd.probemode).
Faked at the pyusb level like test_bulktransport: no real USB device is opened.
"""
#pylint: disable=missing-function-docstring
from unittest import TestCase
from unittest.mock import MagicMock, Mock, call, patch

import usb.core

from pyedbglib.hidtransport.hidtransportbase import HidTool
from pyedbglib.util import binary

import pymcuprog.pymcuprog_errors
from pymcuprog.toolconnection import ToolUsbHidConnection

from pyavrocd import probemode
from pyavrocd import main as main_module
from pyavrocd.backend import ProbeCandidate
from pyavrocd.bulktransport import CmsisDapBulkTransport
from pyavrocd.main import options, startup
from tests.test_bulktransport import UsbTestCase, fake_device

SNAP_MPLAB = 0x9018
SNAP_BOOT = 0x9019
PK4_MPLAB = 0x9012
PK4_BOOT = 0x9017


def switchable(product : int, serial : str = "BUR1") -> MagicMock:
    """A fake device in MPLAB mode or its bootloader, with a bulk endpoint to write to"""
    device = fake_device(product=product, serial=serial)
    device.write = Mock(side_effect=lambda ep, data, timeout: len(data))
    return device


class TestProbeMode(UsbTestCase):
    """probe_mode and enter_mplab_mode, on a connected probe"""

    def test_avr_mode(self):
        for pid in (0x2177, 0x2180):
            transport = Mock(device=HidTool(0x03EB, pid, "S"))
            self.assertEqual(probemode.probe_mode(transport), 'avr')

    def test_cmsis_dap(self):
        self.assertEqual(probemode.probe_mode(Mock(spec=CmsisDapBulkTransport)), 'cmsis-dap')

    def test_no_modes(self):
        self.assertIsNone(probemode.probe_mode(Mock(device=HidTool(0x03EB, 0x2141, "S"))))   # Atmel-ICE
        self.assertIsNone(probemode.probe_mode(Mock(device=None)))
        self.assertIsNone(probemode.probe_mode(None))

    def test_enter_mplab_mode_sends_avrdudes_key(self):
        # avrdude: SCOPE_GENERAL, CMD3_FW_UPGRADE, version 0, then 00 70 6d 6a
        self.assertEqual(binary.pack_be32(probemode.MPLAB_MODE_KEY), bytearray(b'\x00\x70\x6d\x6a'))
        with patch('pyavrocd.probemode.housekeepingprotocol.Jtagice3HousekeepingProtocol') as hk:
            probemode.enter_mplab_mode('transport')
        hk.assert_called_once_with('transport')
        hk.return_value.enter_upgrade_mode.assert_called_once_with(key=0x00706D6A)


@patch('pyavrocd.probemode.time.sleep')
@patch('pyavrocd.probemode.usb.util.dispose_resources')
class TestSwitchToAvrMode(UsbTestCase):
    """--mode avr: find the probe in MPLAB mode, send avrdude's commands, wait for the HID tool"""

    def setUp(self) -> None:
        super().setUp()
        self.logger = Mock()
        self.hid_tools = Mock(return_value=['tool'])
        p = patch('pyavrocd.probemode.pymcuprog.backend.Backend',
                  Mock(return_value=Mock(get_available_hid_tools=self.hid_tools)))
        p.start()
        self.addCleanup(p.stop)

    def test_mplab_mode(self, dispose, sleep):
        self.devices = [switchable(SNAP_MPLAB)]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger))
        self.assertEqual(self.devices[0].write.call_args_list,
                         [call(0x02, b'\xf0\x01', 1000), call(0x02, b'\xed', 1000)])
        sleep.assert_any_call(0.25)
        dispose.assert_called_once_with(self.devices[0])
        self.hid_tools.assert_called_with(tool_name='snap')

    def test_bootloader(self, _dispose, _sleep):
        self.devices = [switchable(PK4_BOOT)]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger))
        self.devices[0].write.assert_called_once_with(0x02, b'\xe6', 1000)
        self.hid_tools.assert_called_with(tool_name='pickit4')

    def test_reset_may_fail(self, _dispose, _sleep):
        # the probe can leave the bus before the reset transfer is done
        self.devices = [switchable(PK4_MPLAB)]
        self.devices[0].write.side_effect = [2, usb.core.USBError("gone")]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger))

    def test_switch_fails(self, _dispose, _sleep):
        self.devices = [switchable(PK4_MPLAB)]
        self.devices[0].write.side_effect = usb.core.USBError("access denied")
        self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger))
        self.hid_tools.assert_not_called()

    def test_nothing_to_switch(self, _dispose, _sleep):
        # no probe in MPLAB mode: it may be in AVR mode already, so the server goes on
        self.devices = [fake_device()]      # a PICkit 5 in CMSIS-DAP mode is no candidate
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger))
        self.hid_tools.assert_not_called()

    def test_not_a_mplab_id_avrdude_switches(self, _dispose, _sleep):
        self.devices = [switchable(0x901B)]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger))
        self.devices[0].write.assert_not_called()

    def test_ambiguous(self, _dispose, _sleep):
        self.devices = [switchable(SNAP_MPLAB, "BUR1"), switchable(PK4_MPLAB, "BUR2")]
        self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger))
        for d in self.devices:
            d.write.assert_not_called()

    def test_selected_by_tool_and_serial(self, _dispose, _sleep):
        for tool, serial, chosen in (('pickit4', None, 1), (None, 'r1', 0), ('snap', 'bur2', None)):
            self.devices = [switchable(SNAP_MPLAB, "BUR1"), switchable(PK4_MPLAB, "BUR2")]
            self.assertTrue(probemode.switch_to_avr_mode(tool, serial, self.logger))
            for i, d in enumerate(self.devices):
                self.assertEqual(d.write.called, i == chosen)

    def test_does_not_come_back(self, _dispose, _sleep):
        self.devices = [switchable(SNAP_MPLAB)]
        self.hid_tools.return_value = []
        with patch('pyavrocd.probemode.SWITCH_WAIT', 0.05):
            self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger))

    def test_without_libusb(self, _dispose, _sleep):
        with patch('pyavrocd.bulktransport.usb.core.find', Mock(side_effect=usb.core.NoBackendError("none"))):
            self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger))
            self.logger.critical.assert_called_once()

    def test_quiet_when_nothing_to_switch(self, _dispose, _sleep):
        # before a session (--arduino-ide): not being able to look or finding nothing is no error
        with patch('pyavrocd.bulktransport.usb.core.find', Mock(side_effect=usb.core.NoBackendError("none"))):
            self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger, quiet=True))
        self.devices = [fake_device()]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger, quiet=True))
        self.logger.critical.assert_not_called()
        self.logger.info.assert_not_called()

    def test_quiet_ambiguous(self, _dispose, _sleep):
        # several in MPLAB mode: none switched, a warning, and the session goes on
        self.devices = [switchable(SNAP_MPLAB, "BUR1"), switchable(PK4_MPLAB, "BUR2")]
        self.assertTrue(probemode.switch_to_avr_mode(None, None, self.logger, quiet=True))
        for d in self.devices:
            d.write.assert_not_called()
        self.logger.warning.assert_called()
        self.logger.critical.assert_not_called()

    def test_quiet_failed_switch_is_an_error(self, _dispose, _sleep):
        # a switch that was tried has touched the probe: that is an error even before a session
        self.devices = [switchable(PK4_MPLAB)]
        self.devices[0].write.side_effect = usb.core.USBError("access denied")
        self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger, quiet=True))
        self.logger.critical.assert_called()
        self.assertNotIn("Windows on Arm", str(self.logger.critical.call_args_list))

    def test_failed_switch_on_arm(self, _dispose, _sleep):
        # tried there as well; only a failure says that libusb may be the reason
        self.devices = [switchable(PK4_MPLAB)]
        self.devices[0].write.side_effect = usb.core.USBError("Entity not found")
        with patch('pyavrocd.probemode.platform.system', return_value='Windows'):
            self.assertFalse(probemode.switch_to_avr_mode(None, None, self.logger, on_arm=True))
        self.logger.critical.assert_any_call("On Windows on Arm, USB bulk transfer through libusb may not work:")


class TestStartupMode(TestCase):
    """--mode in main: the switch before a session, and the one-shot to MPLAB mode"""

    @patch('pyavrocd.main.usb_probes', return_value=([], True))
    @patch('pyavrocd.main.windows_on_arm', return_value=False)
    @patch('pyavrocd.main.find_probe', return_value=(True, None))
    @patch('pyavrocd.main.probemode.switch_to_avr_mode', return_value=True)
    @patch('pyavrocd.main.importlib.metadata.version', return_value='VERSION')
    def test_startup_mode_avr(self, _version, mock_switch, mock_find, mock_woa, _usb):
        mock_logger = MagicMock()
        # without a device, only the switch
        self.assertEqual(startup(['--mode', 'avr', '-t', 'snap', '-u', '5036'], mock_logger), 0)
        mock_switch.assert_called_once_with('snap', '5036', mock_logger, quiet=False, on_arm=False)
        mock_find.assert_not_called()
        # with a device, the session follows; the switch is quiet then
        self.assertEqual(startup(['--mode', 'a', '-d', 'atmega328p'], mock_logger), 1)
        mock_find.assert_called_once()
        self.assertEqual(mock_switch.call_args.kwargs, {'quiet' : True, 'on_arm' : False})
        # 'keep' does not switch
        mock_switch.reset_mock()
        self.assertEqual(startup(['--arduino-ide', '--mode', 'keep', '-d', 'atmega328p'], mock_logger), 1)
        mock_switch.assert_not_called()
        # a failed switch ends it
        mock_switch.return_value = False
        mock_find.reset_mock()
        self.assertEqual(startup(['--mode', 'avr', '-d', 'atmega328p'], mock_logger), 1)
        mock_find.assert_not_called()
        # on Windows on Arm, the switch is tried as well, and told where it runs
        mock_switch.reset_mock()
        mock_switch.return_value = True
        mock_woa.return_value = True
        self.assertEqual(startup(['--mode', 'avr'], mock_logger), 0)
        self.assertEqual(mock_switch.call_args.kwargs, {'quiet' : False, 'on_arm' : True})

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
