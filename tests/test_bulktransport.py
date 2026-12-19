"""
The test suite for the CMSIS-DAP v2 bulk transport (PICkit 5 in CMSIS-DAP mode).
Faked at the pyusb level: no real USB device is opened.
"""
#pylint: disable=protected-access,missing-function-docstring
from types import SimpleNamespace
from typing import Any
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch

import usb.core
import usb.util

import pymcuprog.backend
from pymcuprog.pymcuprog_errors import PymcuprogToolConnectionError
from pymcuprog.toolconnection import ToolUsbHidConnection
from pyedbglib.pyedbglib_errors import PyedbglibHidError

from pyavrocd import bulktransport
from pyavrocd.bulktransport import (CmsisDapBulkTransport, EdbgToolBackend, ToolUsbBulkConnection,
                                        PACKET_SIZE, TIMEOUT_MS)

VENDOR = 0x04D8
PK5 = 0x90B0
SNAP_V2 = 0x90B1
PK_BASIC = 0x90AC
PK4_V2 = 0x90AF

class FakeEndpoint:     # pylint: disable=too-few-public-methods
    """A pyusb endpoint: address, attributes, and what was written or is to be read"""
    def __init__(self, address : int, attributes : int = usb.util.ENDPOINT_TYPE_BULK) -> None:
        self.bEndpointAddress = address     # pylint: disable=invalid-name
        self.bmAttributes = attributes      # pylint: disable=invalid-name
        self.write = Mock(side_effect=lambda data, timeout: len(data))
        self.read = Mock(return_value=b'\x81\x11\x00\x01\x80')


class FakeInterface(list):
    """A pyusb interface: iterating it gives its endpoints"""
    def __init__(self, number : int, iclass : int, endpoints : list[FakeEndpoint]) -> None:
        super().__init__(endpoints)
        self.bInterfaceNumber = number      # pylint: disable=invalid-name
        self.bInterfaceClass = iclass       # pylint: disable=invalid-name


def fake_device(product : int = PK5, serial : str = "020026703RYN066639",
                    name : str = "PICkit 5 CMSIS-DAP", interfaces : list[FakeInterface] | None = None) -> Any:
    """A pyusb device with a serial number, a product string and a configuration"""
    if interfaces is None:
        interfaces = [FakeInterface(0, 0xFF, [FakeEndpoint(0x01), FakeEndpoint(0x82)]),
                      FakeInterface(1, 0x02, [FakeEndpoint(0x83, usb.util.ENDPOINT_TYPE_INTR)])]
    return SimpleNamespace(idVendor=VENDOR, idProduct=product, iSerialNumber=3, iProduct=2,
                           strings={3: serial, 2: name},
                           get_active_configuration=Mock(return_value=interfaces))


def get_string(device : Any, index : int) -> str:
    """usb.util.get_string for a fake device"""
    return device.strings[index]


class UsbTestCase(TestCase):
    """Patches pyusb's device search and string reading for each test"""
    def setUp(self) -> None:
        self.devices : list[Any] = []
        patches = [patch('pyavrocd.bulktransport.usb_backend', Mock(return_value=None)),
                   patch('pyavrocd.bulktransport.usb.core.find',
                         Mock(side_effect=lambda **kw: [d for d in self.devices
                                                        if d.idVendor == kw.get('idVendor')])),
                   patch('pyavrocd.bulktransport.usb.util.get_string', Mock(side_effect=get_string))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def transport(self) -> CmsisDapBulkTransport:
        """A transport over the fake devices; disconnected again when the test ends"""
        t = CmsisDapBulkTransport()
        self.addCleanup(setattr, t, 'connected', False)    # so that __del__ does not touch pyusb
        return t


class TestDiscovery(UsbTestCase):
    """Finding the probes: detect_devices, discover, other_modes_attached"""

    def test_detect_none(self):
        self.assertEqual(len(self.transport().devices), 0)

    def test_detect_one(self):
        self.devices = [fake_device()]
        t = self.transport()
        self.assertEqual(len(t.devices), 1)
        tool = t.devices[0]
        self.assertEqual((tool.vendor_id, tool.product_id), (VENDOR, PK5))
        self.assertEqual(tool.serial_number, "020026703RYN066639")
        self.assertEqual(tool.product_string, "PICkit 5 CMSIS-DAP")
        self.assertEqual(tool.packet_size, PACKET_SIZE)

    def test_detect_two_ignores_others(self):
        self.devices = [fake_device(serial="A1"), fake_device(serial="B2"),
                        fake_device(product=PK_BASIC, serial="C3"), fake_device(product=0x1234, serial="D4")]
        self.assertEqual([d.serial_number for d in self.transport().devices], ["A1", "B2", "C3"])

    def test_serial_unreadable(self):
        dev = fake_device()
        self.devices = [dev]
        with patch('pyavrocd.bulktransport.usb.util.get_string',
                   Mock(side_effect=usb.core.USBError("access denied"))):
            self.assertEqual(bulktransport.usb_serial(dev), "")
            self.assertEqual(bulktransport.usb_product(dev, "pickit5"), "pickit5")

    def test_discover(self):
        self.devices = [fake_device(serial="A1"), fake_device(product=PK_BASIC, serial="C3")]
        found = bulktransport.discover()
        self.assertEqual(len(found), 2)
        self.assertEqual((found[0].tool, found[0].product, found[0].address),
                         ('pickit5', "PICkit 5 CMSIS-DAP", "A1"))
        self.assertEqual((found[1].tool, found[1].address), ('pickit_basic', "C3"))
        self.assertEqual(len(bulktransport.discover('pickit5')), 1)
        self.assertEqual(len(bulktransport.discover('pickit_basic')), 1)
        self.assertEqual(bulktransport.discover('atmelice'), [])

    def test_discover_pickit4_v2(self):
        # the PICkit 4 with the CMSIS-DAP v2 firmware is a 'pickit4' like the HID one; only 'bulk' tells them apart
        self.devices = [fake_device(product=PK4_V2, serial="BUR202972177\0\0\0\0\0\0", name="PICkit 4 CMSIS-DAP")]
        found = bulktransport.discover()
        self.assertEqual((found[0].tool, found[0].address, found[0].bulk), ('pickit4', "BUR202972177", True))
        self.assertEqual(len(bulktransport.discover('pickit4')), 1)
        self.assertEqual(bulktransport.discover('pickit5'), [])

    def test_discover_snap_v2(self):
        # the Snap with the CMSIS-DAP v2 firmware is a 'snap' like the HID one; only 'bulk' tells them apart
        self.devices = [fake_device(product=SNAP_V2, serial="B2", name="Snap CMSIS-DAP")]
        found = bulktransport.discover()
        self.assertEqual((found[0].tool, found[0].address, found[0].bulk), ('snap', "B2", True))
        self.assertEqual(len(bulktransport.discover('snap')), 1)
        self.assertEqual(bulktransport.discover('pickit5'), [])

    def test_all_cmsis_v2_pids_are_products(self):
        # the PICkit Basic has four of them; only 0x90AC has been seen here
        for pid in (0x90AB, 0x90AC, 0x90AD, 0x90AE):
            self.assertEqual(bulktransport.PRODUCTS[pid], 'pickit_basic')
        self.assertFalse(set(bulktransport.PRODUCTS) & set(bulktransport.OTHER_MODES))

    def test_other_modes_attached(self):
        # a probe in CMSIS-DAP v2 mode is no other mode; MPLAB mode and the bootloader are
        self.devices = [fake_device(serial="A1"), fake_device(product=0x9018, serial="S1"),
                        fake_device(product=0x9036, serial="P5"), fake_device(product=0x9057, serial="B0")]
        hints = bulktransport.other_modes_attached()
        self.assertEqual(len(hints), 3)
        self.assertEqual(hints[0], ["The Snap is in MPLAB mode. Start PyAvrOCD with --mode avr to switch it to "
                                    "AVR mode."])
        self.assertIn("PICkit 5 is in MPLAB mode. AVR targets need its CMSIS-DAP firmware, 1.4.3 or later",
                      hints[1][0])
        self.assertIn(bulktransport.FIRMWARE_SOURCE, hints[1][1])
        self.assertEqual(hints[2][0], "The PICkit Basic is in its recovery bootloader.")

    def test_other_modes_pickit4(self):
        self.devices = [fake_device(product=0x9012, serial="BUR1")]
        self.assertIn("--mode avr", bulktransport.other_modes_attached()[0][0])

    def test_other_modes_not_switchable(self):
        # MPLAB-mode IDs that avrdude does not switch keep avrdude's advice; --mode avr has not been tried on them
        self.devices = [fake_device(product=0x901B, serial="BUR1")]
        self.assertEqual(bulktransport.other_modes_attached()[0][1], "avrdude -c pickit4_isp -Pusb -xmode=avr")

    def test_other_modes_switchable_bootloader(self):
        # the bootloader of a PICkit 4 or Snap is left with --mode avr, that of a PICkit 5 is not
        self.devices = [fake_device(product=0x9017, serial="BUR1"), fake_device(product=0x9035, serial="P5")]
        hints = bulktransport.other_modes_attached()
        self.assertIn("--mode avr", hints[0][-1])
        self.assertNotIn("--mode avr", " ".join(hints[1]))

    def test_other_modes_attached_without_libusb(self):
        with patch('pyavrocd.bulktransport.usb.core.find', Mock(side_effect=usb.core.NoBackendError("none"))):
            self.assertEqual(bulktransport.other_modes_attached(), [])


@patch('pyavrocd.bulktransport.usb.util.dispose_resources')
@patch('pyavrocd.bulktransport.usb.util.release_interface')
@patch('pyavrocd.bulktransport.usb.util.claim_interface')
class TestConnect(UsbTestCase):
    """Opening and closing a probe: connect, hid_connect, disconnect"""

    def test_connect_only_probe(self, claim, _release, _dispose):
        self.devices = [fake_device()]
        t = self.transport()
        self.assertTrue(t.connect())
        self.assertTrue(t.connected)
        claim.assert_called_once_with(self.devices[0], 0)
        self.assertEqual((t.ep_out.bEndpointAddress, t.ep_in.bEndpointAddress), (0x01, 0x82))
        self.assertEqual(t.hid_device.get_serial_number_string(), "020026703RYN066639")
        self.assertEqual(t.hid_device.get_product_string(), "PICkit 5 CMSIS-DAP")
        self.assertTrue(t.connect())        # already connected
        claim.assert_called_once()

    def test_connect_by_serial_suffix(self, claim, _release, _dispose):
        self.devices = [fake_device(serial="AAA111"), fake_device(serial="BBB222")]
        t = self.transport()
        self.assertTrue(t.connect(serial_number="b222"))    # case does not matter
        self.assertEqual(t.device.serial_number, "BBB222")
        claim.assert_called_once_with(self.devices[1], 0)

    def test_connect_ambiguous(self, claim, _release, _dispose):
        self.devices = [fake_device(serial="AAA111"), fake_device(serial="BBB111")]
        t = self.transport()
        self.assertFalse(t.connect(serial_number="111"))
        self.assertFalse(t.connected)
        claim.assert_not_called()

    def test_connect_none(self, claim, _release, _dispose):
        self.devices = [fake_device(serial="AAA111")]
        self.assertFalse(self.transport().connect(serial_number="999"))
        claim.assert_not_called()

    def test_connect_product_filter(self, _claim, _release, _dispose):
        self.devices = [fake_device()]
        self.assertFalse(self.transport().connect(product='snap'))
        self.assertTrue(self.transport().connect(product='pickit5'))

    def test_hid_connect_chooses_vendor_interface(self, claim, _release, _dispose):
        interfaces = [FakeInterface(0, 0x02, [FakeEndpoint(0x81, usb.util.ENDPOINT_TYPE_INTR)]),
                      FakeInterface(1, 0xFF, [FakeEndpoint(0x83, usb.util.ENDPOINT_TYPE_INTR)]),
                      FakeInterface(2, 0xFF, [FakeEndpoint(0x84), FakeEndpoint(0x05)])]
        self.devices = [fake_device(interfaces=interfaces)]
        t = self.transport()
        self.assertTrue(t.connect())
        claim.assert_called_once_with(self.devices[0], 2)
        self.assertEqual((t.interface, t.ep_out.bEndpointAddress, t.ep_in.bEndpointAddress), (2, 0x05, 0x84))

    def test_hid_connect_without_bulk_interface(self, claim, _release, _dispose):
        self.devices = [fake_device(interfaces=[FakeInterface(0, 0xFF, [FakeEndpoint(0x01)])])]
        with self.assertRaises(PyedbglibHidError):
            self.transport().connect()
        claim.assert_not_called()

    def test_disconnect(self, _claim, release, dispose):
        self.devices = [fake_device()]
        t = self.transport()
        t.connect()
        t.disconnect()
        release.assert_called_once_with(self.devices[0], 0)
        dispose.assert_called_once_with(self.devices[0])
        self.assertFalse(t.connected)
        self.assertIsNone(t.hid_device)

    def test_disconnect_tolerates_usberror(self, _claim, release, dispose):
        self.devices = [fake_device()]
        t = self.transport()
        t.connect()
        release.side_effect = usb.core.USBError("gone")
        t.disconnect()
        dispose.assert_called_once()
        self.assertFalse(t.connected)

    def test_disconnect_when_not_open(self, _claim, release, dispose):
        t = self.transport()
        t.hid_disconnect()
        release.assert_not_called()
        dispose.assert_not_called()


class TestTransfer(UsbTestCase):
    """Moving packets: hid_write, hid_read, hid_transfer"""

    def setUp(self) -> None:
        super().setUp()
        claim = patch('pyavrocd.bulktransport.usb.util.claim_interface', Mock())
        claim.start()
        self.addCleanup(claim.stop)
        self.devices = [fake_device()]
        self.t = self.transport()
        self.t.connect()

    def test_write_not_padded(self):
        frame = bytearray(b'\x80\x11\x00\x05\x0e\x00\x01\x80\x00')
        self.assertEqual(self.t.hid_write(frame), len(frame))
        self.t.ep_out.write.assert_called_once_with(bytes(frame), timeout=TIMEOUT_MS)

    def test_read_full_packet(self):
        reply = self.t.hid_read()
        self.assertIsInstance(reply, bytearray)
        self.assertEqual(reply, bytearray(b'\x81\x11\x00\x01\x80'))
        self.t.ep_in.read.assert_called_once_with(PACKET_SIZE, timeout=TIMEOUT_MS)

    def test_transfer(self):
        self.assertEqual(self.t.hid_transfer(bytearray(b'\x81')), bytearray(b'\x81\x11\x00\x01\x80'))
        self.t.ep_out.write.assert_called_once()
        self.t.ep_in.read.assert_called_once()

    def test_write_error(self):
        self.t.ep_out.write.side_effect = usb.core.USBError("pipe")
        with self.assertRaises(PyedbglibHidError):
            self.t.hid_write(bytearray(b'\x80'))

    def test_read_timeout(self):
        self.t.ep_in.read.side_effect = usb.core.USBTimeoutError("timeout")
        with self.assertRaises(PyedbglibHidError):
            self.t.hid_read()

    def test_hid_info(self):
        self.t.logger = MagicMock()
        self.t.hid_info()
        self.assertEqual(self.t.logger.info.call_count, 2)


class TestEdbgToolBackend(TestCase):
    """Connecting pymcuprog's Backend to a HID or a bulk probe"""

    def test_hid_tool_is_delegated(self):
        connection = ToolUsbHidConnection(serialnumber="X", tool_name="snap")
        with patch.object(pymcuprog.backend.Backend, 'connect_to_tool') as parent, \
             patch('pyavrocd.bulktransport.CmsisDapBulkTransport') as bulk:
            EdbgToolBackend().connect_to_tool(connection)
        parent.assert_called_once_with(connection)
        bulk.assert_not_called()

    @staticmethod
    def probe_with_firmware(bulk : Mock, housekeeping : Mock, pid : int, firmware : tuple[int, int, int]) -> None:
        """The probe that the bulk transport connects to, and the firmware its housekeeping reports"""
        bulk.return_value.connect.return_value = True
        bulk.return_value.device.product_id = pid
        housekeeping.return_value.get_byte.side_effect = firmware[:2]
        housekeeping.return_value.get_le16.return_value = firmware[2]

    @patch('pyavrocd.bulktransport.housekeepingprotocol.Jtagice3HousekeepingProtocol')
    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport')
    def test_bulk_tool(self, bulk, housekeeping):
        self.probe_with_firmware(bulk, housekeeping, PK5, (1, 4, 46))
        backend = EdbgToolBackend()
        backend.connect_to_tool(ToolUsbBulkConnection(serialnumber="066639", tool_name="pickit5"))
        bulk.return_value.connect.assert_called_once_with(serial_number="066639", product="pickit5")
        self.assertIs(backend.transport, bulk.return_value)
        housekeeping.assert_called_once_with(bulk.return_value)
        housekeeping.return_value.start_session.assert_called_once()
        self.assertTrue(backend.connected_to_tool)

    @patch('pyavrocd.bulktransport.housekeepingprotocol.Jtagice3HousekeepingProtocol')
    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport')
    def test_bulk_tool_not_found(self, bulk, housekeeping):
        bulk.return_value.connect.return_value = False
        backend = EdbgToolBackend()
        with self.assertRaises(PymcuprogToolConnectionError):
            backend.connect_to_tool(ToolUsbBulkConnection(serialnumber="nope", tool_name="pickit5"))
        housekeeping.assert_not_called()
        self.assertFalse(backend.connected_to_tool)

    @patch('pyavrocd.bulktransport.housekeepingprotocol.Jtagice3HousekeepingProtocol')
    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport')
    def test_firmware_at_floor(self, bulk, housekeeping):
        self.probe_with_firmware(bulk, housekeeping, PK_BASIC, (1, 3, 54))
        backend = EdbgToolBackend()
        backend.connect_to_tool(ToolUsbBulkConnection(serialnumber="000901", tool_name="pickit_basic"))
        self.assertTrue(backend.connected_to_tool)
        bulk.return_value.disconnect.assert_not_called()

    @patch('pyavrocd.bulktransport.housekeepingprotocol.Jtagice3HousekeepingProtocol')
    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport')
    def test_firmware_below_floor(self, bulk, housekeeping):
        # the released PICkit Basic firmware, 01.01.0015, has no AVR: turned away, the probe let go
        self.probe_with_firmware(bulk, housekeeping, PK_BASIC, (1, 1, 21))
        backend = EdbgToolBackend()
        with self.assertRaises(PymcuprogToolConnectionError) as cm:
            backend.connect_to_tool(ToolUsbBulkConnection(serialnumber="000901", tool_name="pickit_basic"))
        self.assertIn("PICkit Basic with CMSIS-DAP firmware 1.1.21, which cannot debug AVR targets; "
                      "1.3.54 or later is needed", str(cm.exception))
        self.assertFalse(backend.connected_to_tool)
        housekeeping.return_value.end_session.assert_called_once()
        bulk.return_value.disconnect.assert_called_once()

    @patch('pyavrocd.bulktransport.housekeepingprotocol.Jtagice3HousekeepingProtocol')
    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport')
    def test_firmware_build_counts(self, bulk, housekeeping):
        # 1.4.2 is below the PICkit 5's floor 1.4.3, 1.3.99 too; the build is compared last
        for firmware in ((1, 4, 2), (1, 3, 99)):
            self.probe_with_firmware(bulk, housekeeping, PK5, firmware)
            with self.assertRaises(PymcuprogToolConnectionError):
                EdbgToolBackend().connect_to_tool(ToolUsbBulkConnection(serialnumber=None, tool_name="pickit5"))

    @patch('pyavrocd.bulktransport.CmsisDapBulkTransport', Mock(side_effect=usb.core.USBError("busy")))
    def test_bulk_tool_usberror(self):
        with self.assertRaises(PymcuprogToolConnectionError) as cm:
            EdbgToolBackend().connect_to_tool(ToolUsbBulkConnection(serialnumber=None, tool_name="pickit5"))
        self.assertIn("busy", str(cm.exception))
