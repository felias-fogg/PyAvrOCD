"""
A pyedbglib transport for EDBG-based probes that speak CMSIS-DAP v2, i.e., over USB bulk instead of HID.

The PICkit 5 with its CMSIS-DAP firmware (switched with pycmsisdapswitcher) implements the EDBG vendor
commands AVR_CMD, AVR_RSP and AVR_EVT and with them the JTAGICE3/AVR8 protocol of the Atmel-ICE, the
PICkit 4 and the Snap; only the transport differs (confirmed by Microchip in pymcuprog issue #61). So
everything above the transport is pyedbglib's and pymcuprog's own code, unchanged: this class does over
libusb what pyedbglib's CyHidApiTransport does over hidapi. Being a HidTransportBase, it is treated by
pymcuprog as a USB HID tool, for the housekeeping session, the reboot and the disconnect alike.

The PICkit Basic, the Snap and the PICkit 4 have the same USB interface in their CMSIS-DAP v2
firmware. In the PICkit Basic's released firmware (01.01.0015) only the housekeeping scope answers;
the AVR8 and ISP scopes stay silent, after which the probe answers nothing until it is unplugged
(measured 2026-11-26). Microchip's test images from pymcuprog issue #61 (PICkit 5 1.4.46, PICkit
Basic 1.3.54, Snap 1.3.48, PICkit 4 1.3.45) pass the end-to-end tests over debugWIRE, UPDI and JTAG
(2026-12-07). A firmware floor at sign-on, which would turn the released PICkit Basic firmware away
with a message, is still missing; until then, UNSUPPORTED only names the probe when none is found.
"""
import logging
from typing import Any

import usb.core
import usb.util

import pymcuprog.backend
from pymcuprog.toolconnection import ToolUsbHidConnection
from pymcuprog.pymcuprog_errors import PymcuprogToolConnectionError
from pyedbglib.hidtransport.hidtransportbase import HidTool, HidTransportBase
from pyedbglib.protocols import housekeepingprotocol
from pyedbglib.pyedbglib_errors import PyedbglibHidError

from pyavrocd.backend import ProbeCandidate
from pyavrocd.jtag2 import usb_backend

VENDOR_MICROCHIP : int = 0x04D8
PRODUCTS : dict[int, str] = { 0x90B0 : 'pickit5',      # CMSIS-DAP firmware
                              0x90B1 : 'snap',         # CMSIS-DAP v2 firmware, instead of the HID one
                              0x90AC : 'pickit_basic',    # CMSIS-DAP firmware 1.3.54 and later
                              0x90AF : 'pickit4' }        # CMSIS-DAP v2 firmware, instead of the HID one
UNSUPPORTED : dict[int, str] = { 0x90AC : 'PICkit Basic' }   # CMSIS-DAP firmware, but no AVR8 scope
PACKET_SIZE : int = 512
TIMEOUT_MS : int = 5000     # a reply to AVR_CMD or AVR_RSP takes milliseconds; HID waits forever

def usb_serial(device : Any) -> str:
    """Serial number from the USB descriptor, or "" when it cannot be read"""
    try:
        return str(usb.util.get_string(device, device.iSerialNumber) or "").rstrip("\0")
    except (usb.core.USBError, ValueError, NotImplementedError):
        return ""

def usb_product(device : Any, default : str) -> str:
    """Product string from the USB descriptor, or default"""
    try:
        return str(usb.util.get_string(device, device.iProduct) or default)
    except (usb.core.USBError, ValueError, NotImplementedError):
        return default

def find_devices(products : dict[int, str]) -> list[Any]:
    """The attached Microchip devices whose product IDs are in products"""
    return [d for d in usb.core.find(find_all=True, idVendor=VENDOR_MICROCHIP, backend=usb_backend())
            if d.idProduct in products]

def discover(tool : str | None = None) -> list[ProbeCandidate]:
    """All attached CMSIS-DAP v2 probes PyAvrOCD can use, optionally only those of one kind"""
    return [ProbeCandidate(tool=PRODUCTS[d.idProduct], product=usb_product(d, PRODUCTS[d.idProduct]),
                               address=usb_serial(d), bulk=True)
            for d in find_devices(PRODUCTS) if tool is None or PRODUCTS[d.idProduct] == tool]

def unsupported_attached() -> list[str]:
    """Names of attached probes in CMSIS-DAP mode that cannot debug AVRs (for an explanation)"""
    try:
        return [UNSUPPORTED[d.idProduct] for d in find_devices(UNSUPPORTED)]
    except (usb.core.NoBackendError, usb.core.USBError):
        return []


class BulkDeviceInfo():
    """What PyAvrOCD asks hidapi's device object for: the strings of the open probe"""
    def __init__(self, product : str, serial : str) -> None:
        self.product : str = product
        self.serial : str = serial

    def get_product_string(self) -> str:
        """Product string, as hidapi's device.get_product_string()"""
        return self.product

    def get_serial_number_string(self) -> str:
        """Serial number, as hidapi's device.get_serial_number_string()"""
        return self.serial


class CmsisDapBulkTransport(HidTransportBase):
    """The EDBG vendor commands over the vendor-specific bulk interface of CMSIS-DAP v2"""
    connected : bool        # set by HidTransportBase.__init__, which is not annotated

    def __init__(self) -> None:
        # set before the base class's constructor, which calls detect_devices()
        self.hid_device : BulkDeviceInfo | None = None
        self.usb_devices : dict[str, Any] = {}     # serial number -> pyusb device
        self.usb_device : Any = None
        self.interface : int = -1
        self.ep_out : Any = None
        self.ep_in : Any = None
        super().__init__()
        self.logger = logging.getLogger(__name__)

    def detect_devices(self) -> int:
        """Collect the attached probes; return how many there are"""
        for device in find_devices(PRODUCTS):
            serial = usb_serial(device)
            product = usb_product(device, PRODUCTS[device.idProduct])
            tool = HidTool(device.idVendor, device.idProduct, serial, product, "Microchip")
            tool.packet_size = PACKET_SIZE
            self.devices.append(tool)
            self.usb_devices[serial] = device
            self.logger.debug("Detected %04X/%04X: '%s' (%s)", device.idVendor, device.idProduct,
                                  product, serial)
        return len(self.devices)

    def connect(self, serial_number : str | None = None, product : str | None = None) -> bool:
        """
        Open the one probe whose serial number ends in serial_number and whose tool name is
        product (if given); False if there is none or more than one
        """
        if self.connected:
            return True
        suffix = (serial_number or "").lower()
        matching = [d for d in self.devices
                    if d.serial_number.lower().endswith(suffix) and
                    (product is None or PRODUCTS.get(d.product_id) == product)]
        if len(matching) != 1:
            self.logger.debug("%d CMSIS-DAP bulk probes match serial '%s', tool '%s'",
                                  len(matching), serial_number, product)
            return False
        self.device = matching[0]
        self.hid_connect(self.device)
        self.connected = True
        return True

    def hid_connect(self, device : HidTool) -> HidTool:
        """Claim the vendor-specific interface and find its bulk endpoints"""
        usb_device = self.usb_devices[device.serial_number]
        for intf in usb_device.get_active_configuration():
            if intf.bInterfaceClass != 0xFF:
                continue
            ep_out = usb.util.find_descriptor(intf, custom_match=lambda e:
                         usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT and
                         usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK)
            ep_in = usb.util.find_descriptor(intf, custom_match=lambda e:
                         usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN and
                         usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK)
            if ep_out is None or ep_in is None:
                continue
            usb.util.claim_interface(usb_device, intf.bInterfaceNumber)
            self.usb_device, self.interface = usb_device, intf.bInterfaceNumber
            self.ep_out, self.ep_in = ep_out, ep_in
            self.hid_device = BulkDeviceInfo(device.product_string, device.serial_number)
            self.logger.debug("Opened %s (%s), interface %d, endpoints 0x%02X/0x%02X",
                                  device.product_string, device.serial_number, self.interface,
                                  ep_out.bEndpointAddress, ep_in.bEndpointAddress)
            return device
        raise PyedbglibHidError("No CMSIS-DAP v2 bulk interface on {}".format(device.product_string))

    def hid_disconnect(self) -> None:
        """Release the interface and the device"""
        if self.usb_device is not None:
            try:
                usb.util.release_interface(self.usb_device, self.interface)
            except usb.core.USBError:
                pass
            usb.util.dispose_resources(self.usb_device)
        self.usb_device = None
        self.hid_device = None

    def hid_info(self) -> None:
        """Log the strings of the open probe"""
        if self.hid_device is not None:
            self.logger.info("Product: %s", self.hid_device.get_product_string())
            self.logger.info("Serial Number: %s", self.hid_device.get_serial_number_string())

    def hid_transfer(self, data_send : bytearray) -> bytearray:
        """Send a command and return the reply"""
        self.hid_write(data_send)
        return self.hid_read()

    def hid_write(self, data_send : bytearray) -> int:
        """
        Send one packet. Unlike a HID report, a bulk packet is not padded to the full size:
        the probe takes the length from the frame header.
        """
        try:
            return int(self.ep_out.write(bytes(data_send), timeout=TIMEOUT_MS))
        except usb.core.USBError as e:
            raise PyedbglibHidError("Writing to {} failed: {}".format(self.device.product_string, e)) from e

    def hid_read(self) -> bytearray:
        """Receive one packet"""
        try:
            return bytearray(self.ep_in.read(PACKET_SIZE, timeout=TIMEOUT_MS))
        except usb.core.USBError as e:
            raise PyedbglibHidError("Reading from {} failed: {}".format(self.device.product_string, e)) from e


class ToolUsbBulkConnection(ToolUsbHidConnection):  # pylint: disable=too-few-public-methods
    # a marker class: its type alone tells EdbgToolBackend to use the bulk transport
    """Which probe to connect to, as ToolUsbHidConnection, for a probe on CMSIS-DAP v2 bulk"""


class EdbgToolBackend(pymcuprog.backend.Backend):
    """pymcuprog's Backend, which also connects to an EDBG probe on CMSIS-DAP v2 bulk"""
    def connect_to_tool(self, toolconnection : Any) -> None:
        if not isinstance(toolconnection, ToolUsbBulkConnection):
            super().connect_to_tool(toolconnection)
            return
        try:
            transport = CmsisDapBulkTransport()     # finds the probes
            if not transport.connect(serial_number=toolconnection.serialnumber,
                                         product=toolconnection.tool_name):
                raise PymcuprogToolConnectionError("Unable to connect to USB device")
        except usb.core.USBError as e:
            raise PymcuprogToolConnectionError("Unable to connect to USB device ({})".format(e)) from e
        self.transport = transport
        self.housekeeper = housekeepingprotocol.Jtagice3HousekeepingProtocol(self.transport)
        self.housekeeper.start_session()
        self.connected_to_tool = True
