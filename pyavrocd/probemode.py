"""
Switching a PICkit 4 or a Snap between MPLAB mode and AVR mode, as avrdude's -x mode=avr|mplab does
(jtag3.c, jtag3_open_common, avrdude 8.1). Nothing is flashed: both modes are part of the probe's
native firmware, which changes mode on a command.

- MPLAB mode -> AVR mode (--mode avr): on the MPLAB-mode device, a bulk write to endpoint 2 of
  F0 01 and, 250 ms later, ED (reset); in its bootloader, E6 (leave the bootloader). The probe
  re-enumerates as an EDBG tool on USB HID under Atmel's vendor ID.
- AVR mode -> MPLAB mode (--mode mplab, monitor mode mplab): the EDBG housekeeping command
  FW_UPGRADE with the key 00 70 6D 6A ('pmj').

The CMSIS-DAP v2 firmware is a firmware of its own (see bulktransport): getting in or out of it
means flashing, which PyAvrOCD leaves to MPLAB X and pycmsisdapswitcher.
"""
import logging
import platform
import time
from typing import Any

import usb.core
import usb.util

import pymcuprog.backend
from pyedbglib.hidtransport.hidtransportbase import HidTransportBase
from pyedbglib.protocols import housekeepingprotocol

from pyavrocd.bulktransport import PROBES, CmsisDapBulkTransport, find_devices, usb_serial

VENDOR_ATMEL : int = 0x03EB
AVR_MODE : dict[int, str] = { 0x2177 : 'pickit4', 0x2180 : 'snap' }   # under VENDOR_ATMEL
SWITCHABLE : dict[int, str] = { pid : tool for tool, probe in PROBES.items() for pid in probe.avr_switch }
SWITCH_ENDPOINT : int = 0x02
ENTER_AVR_MODE : bytes = b'\xf0\x01'
RESET : bytes = b'\xed'
LEAVE_BOOTLOADER : bytes = b'\xe6'
MPLAB_MODE_KEY : int = 0x00706D6A
SWITCH_WAIT : float = 10.0     # s, for the probe to come back in AVR mode (not measured yet)
WRITE_TIMEOUT_MS : int = 1000

def probe_mode(transport : HidTransportBase | None) -> str | None:
    """
    The mode of the connected probe: 'avr' for a PICkit 4 or Snap in AVR mode, 'cmsis-dap' for a
    probe with the CMSIS-DAP v2 firmware, None for a probe that has no modes
    """
    if isinstance(transport, CmsisDapBulkTransport):
        return 'cmsis-dap'
    device = getattr(transport, 'device', None)
    if device is not None and device.vendor_id == VENDOR_ATMEL and device.product_id in AVR_MODE:
        return 'avr'
    return None

def enter_mplab_mode(transport : HidTransportBase) -> None:
    """Send a PICkit 4 or Snap in AVR mode to MPLAB mode; it leaves the bus at once"""
    housekeepingprotocol.Jtagice3HousekeepingProtocol(transport).enter_upgrade_mode(key=MPLAB_MODE_KEY)

def switchable_probes(tool : str | None, serialnumber : str | None) -> list[Any]:
    """The PICkit 4s and Snaps in MPLAB mode or their bootloader that -t and -u allow"""
    return [d for d in find_devices(SWITCHABLE)
            if (tool is None or SWITCHABLE[d.idProduct] == tool) and
               (not serialnumber or usb_serial(d).lower().endswith(serialnumber.lower()))]

def send_switch(device : Any, logger : logging.Logger) -> None:
    """The commands that make device change to AVR mode (see the module docstring)"""
    if device.idProduct in PROBES[SWITCHABLE[device.idProduct]].boot:
        device.write(SWITCH_ENDPOINT, LEAVE_BOOTLOADER, WRITE_TIMEOUT_MS)
    else:
        device.write(SWITCH_ENDPOINT, ENTER_AVR_MODE, WRITE_TIMEOUT_MS)
        time.sleep(0.25)
        try:
            device.write(SWITCH_ENDPOINT, RESET, WRITE_TIMEOUT_MS)
        except usb.core.USBError as e:      # the probe may be gone before the transfer is done
            logger.debug("Reset after the switch: %s", e)
    usb.util.dispose_resources(device)

def wait_for_avr_mode(tool : str, logger : logging.Logger) -> bool:
    """Wait until a probe of this kind is there in AVR mode, at most SWITCH_WAIT seconds"""
    deadline : float = time.monotonic() + SWITCH_WAIT
    while time.monotonic() < deadline:
        time.sleep(0.5)
        if pymcuprog.backend.Backend().get_available_hid_tools(tool_name=tool):
            return True
    logger.critical("The %s did not come back in AVR mode within %d seconds", PROBES[tool].name, SWITCH_WAIT)
    logger.critical("Unplug it and plug it in again")
    return False

def switch_to_avr_mode(tool : str | None, serialnumber : str | None, logger : logging.Logger,
                           quiet : bool = False, on_arm : bool = False) -> bool:
    """
    --mode avr: switch the PICkit 4 or Snap in MPLAB mode that -t and -u allow to AVR mode and wait
    for it to come back. Without such a probe, nothing happens (it may be in AVR mode already).
    Returns False if the switch was not possible or the probe did not come back.
    'quiet': a debug session follows (--arduino-ide implies --mode avr), whose own probe search
    reports a missing probe. Then only a switch that was tried and failed is an error; not being
    able to look (no libusb) or finding no probe or more than one in MPLAB mode is not.
    'on_arm': running on Windows on Arm, where libusb may not be able to send the switch.
    """
    report = logger.debug if quiet else logger.critical
    try:
        found = switchable_probes(tool, serialnumber)
    except usb.core.NoBackendError:
        report("--mode avr needs libusb to talk to a probe in MPLAB mode")
        return quiet
    except usb.core.USBError as e:
        report("Cannot look for a probe in MPLAB mode: %s", e)
        return quiet
    if not found:
        (logger.debug if quiet else logger.info)("No PICkit 4 or Snap in MPLAB mode found, nothing to switch")
        return True
    if len(found) > 1:
        report = logger.warning if quiet else logger.critical
        report("More than one PICkit 4 or Snap in MPLAB mode%s! Use -t or -u to select.",
                   ", none switched" if quiet else "")
        for d in found:
            report(" Tool: %s, SN: %s", PROBES[SWITCHABLE[d.idProduct]].name, usb_serial(d))
        return quiet
    device = found[0]
    tool = SWITCHABLE[device.idProduct]
    logger.info("Switching the %s to AVR mode ...", PROBES[tool].name)
    try:
        send_switch(device, logger)
    except usb.core.USBError as e:
        logger.critical("Could not switch the %s to AVR mode: %s", PROBES[tool].name, e)
        if platform.system() == 'Linux':
            logger.critical("Perhaps you need to install the udev rules first:")
            logger.critical("Download https://pyavrocd.io/99-edbg-debuggers.rules,")
            logger.critical("review, edit, and install under /etc/udev/rules.d/.")
        elif on_arm:
            logger.critical("On Windows on Arm, USB bulk transfer through libusb may not work:")
            logger.critical("switch it on another computer with 'pyavrocd --mode avr'")
        return False
    if not wait_for_avr_mode(tool, logger):
        return False
    logger.info("The %s is in AVR mode", PROBES[tool].name)
    return True
