"""
The debugger backend for SerialUPDI: a USB-UART adapter whose TX and RX are joined into the one
UPDI line (TX through a Schottky diode or a resistor), for the AVR8X parts (tinyAVR 0/1/2, megaAVR 0,
AVR Dx/Ex). The probe-independent session logic is in session.py; this module supplies the
primitives it needs.

The UPDI layers -- physical, data link, NVM drivers for every NVM version -- are pymcuprog's
(pymcuprog.serialupdi, through NvmAccessProviderSerial). The OCD on top of them is not documented
by Microchip. What this module knows about it is the work of feline-felicity's avr-absurd
(https://github.com/feline-felicity/avr-absurd, MIT licence, see the notice below), which found
the registers by experiment (guesswork.md there):
- the OCD registers sit in the data space at ocd_base (0x0F80): two breakpoint comparators, the
  trap enable bits (single step, hardware breakpoints, software breakpoints), the stop cause, the
  instruction injection registers, and copies of PC, SP, SREG and r0..r31
- the OCD is unlocked with the UPDI key 'OCD     ', and stopped and started through ASI_OCD_CTRLA
- OCD.PC holds PC+1 (in words; on OCD version 0, tinyAVR 0/1, in bytes); a value written there is
  the address minus one, and the next step executes nothing but brings the PC there
- an injected instruction is executed instead of the one at the PC by the next step
- the UPDI clock has to be raised from the default 4 MHz: with a faster CPU, a single step
  executes two instructions (measured on an AVR128DA28 at 24 MHz, 2026-12-20). The fastest
  setting differs: 32 MHz on the Dx/Ex parts, 16 MHz on tinyAVR 0/1/2 and megaAVR 0 (NVM P:0),
  where the value for 32 MHz is reserved (datasheets); at their default of 4 MHz, an ATtiny1616 at
  20 MHz executed two instructions per step as well (measured 2026-12-20)

What is different from the other backends:
- the probe is a bare serial port: which one, -u names (or the only one there is), and the
  adapter cannot be asked anything; the SIB of the target is the first sign of life
- no target voltage, no timers control, no reboot
- software breakpoints by the server (SwbpSupport.SERVER): BREAKs are programmed into flash page
  by page in debug mode through the NVM controller, and a step over one injects the original
  instruction, so a hit costs no flash cycles
- comparator BP0 is the run-to cursor (hardware breakpoint 0 of hardwarebp.py), BP1 is GDB's
  second hardware breakpoint
- programming mode (fuses, chip erase) resets the MCU and disables UPDI when it is left, so the
  OCD is unlocked and stopped again afterwards

avr-absurd licence notice (for the OCD register knowledge and the procedures derived from it):

    MIT License, Copyright (c) 2026 feline-felicity

    Permission is hereby granted, free of charge, to any person obtaining a copy of this software
    and associated documentation files (the "Software"), to deal in the Software without
    restriction, including without limitation the rights to use, copy, modify, merge, publish,
    distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
    Software is furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all copies or
    substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
    BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
    NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
    DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
from collections.abc import Callable
from typing import Any
import argparse
import functools
import time

from serial.tools import list_ports
from serial import SerialException

from pymcuprog.nvmserialupdi import NvmAccessProviderSerial
from pymcuprog.toolconnection import ToolSerialConnection
from pymcuprog.pymcuprog_errors import PymcuprogError
from pymcuprog.serialupdi import constants
from pymcuprog.serialupdi.application import decode_sib

from pyavrocd.backend import SwbpSupport, BackendError, BackendNotSupportedError, ProbeCandidate
from pyavrocd.session import AvrSession, OcdLockedError
from pyavrocd.termination import transaction
from pyavrocd.errors import FatalError

TOOL : str = 'serialupdi'
PRODUCT : str = 'SerialUPDI'
DEFAULT_BAUD : int = 115200       # pymcuprog's and avr-absurd's default; -C sets another one
# Recommended UPDI baud range (datasheets, e.g. AVR128DA Table 35-1): the link comes up, and
# every BREAK falls back, at the 4 MHz default UPDI clock (max. 225 kbps, 230400 measured to
# work); the raised clock (32 MHz, or 16 MHz on NVM P:0 parts) needs at least 0.6/0.3 kbps.
MIN_BAUD : int = 600
MAX_BAUD : int = 230400

# OCD registers, offsets from ocd_base (avr-absurd)
OCD_BP0A, OCD_BP0AT, OCD_BP1A, OCD_BP1AT = 0x00, 0x02, 0x04, 0x06
OCD_TRAPENL, OCD_TRAPENH = 0x08, 0x09
OCD_CAUSE = 0x0C
OCD_INSN0, OCD_INSN1 = 0x10, 0x12
OCD_PC, OCD_SP, OCD_SREG, OCD_R0 = 0x14, 0x18, 0x1C, 0x20
TRAP_HWBP : int = 0x0002          # in TRAPEN (16 bit): hardware breakpoints, globally
TRAP_STEP : int = 0x0004          # single step
TRAP_SWBP : int = 0x2000          # BREAK instructions stop the core
TRAPENH_BP0, TRAPENH_BP1 = 0x01, 0x02   # in TRAPENH: the single comparators

# UPDI control/status space beyond pymcuprog's constants (avr-absurd)
ASI_OCD_CTRLA : int = 0x04
ASI_OCD_STATUS : int = 0x05
OCD_STOP, OCD_RUN, OCD_STOPPED = 0x01, 0x02, 0x01
UPDICLKSEL_32MHZ : int = 0x00     # ASI_CTRLA; the default is 4 MHz (0x03)
UPDICLKSEL_16MHZ : int = 0x01     # the fastest on NVM P:0 parts, where 0x00 is reserved
CONNECT_TRIES : int = 2           # see _connect
KEY_OCD : bytes = b'OCD     '

HALT_TIMEOUT : float = 1.0        # s, for a stop or a step to show in ASI_OCD_STATUS
RESET_TIMEOUT : float = 1.0       # s, for the system reset to be over
READ_CHUNK : int = 0x100          # UPDI's repeat counter
FLASH_CHUNK : int = 0x100         # see _flash_write


def discover() -> list[ProbeCandidate]:
    """Every USB serial port is a candidate; whether a target answers on it, only the SIB tells"""
    return [ProbeCandidate(tool=TOOL, product=PRODUCT, address=port.device, serial=port.serial_number or "")
            for port in list_ports.comports() if port.vid is not None]


def _atomic(method : Callable[..., Any]) -> Callable[..., Any]:
    """Run a method that talks to the target inside one probe transaction (backend.py, rule 6)"""
    @functools.wraps(method)
    def wrapper(*args : Any, **kwargs : Any) -> Any:
        with transaction():
            return method(*args, **kwargs)
    return wrapper


#pylint: disable=too-many-public-methods,too-many-instance-attributes
class SerialUpdiBackend(AvrSession):
    """
    Backend for SerialUPDI adapters
    """
    SWBP_SUPPORT = SwbpSupport.SERVER

    def __init__(self, candidate : ProbeCandidate, devicename : str, iface : str,
                     args : argparse.Namespace) -> None:
        AvrSession.__init__(self, devicename, iface, args)
        if iface != 'updi':
            raise BackendNotSupportedError("{} can only debug UPDI targets".format(PRODUCT))
        self.candidate : ProbeCandidate = candidate
        self.baud : int = round(args.kbps * 1000) if args.kbps else DEFAULT_BAUD
        if not MIN_BAUD <= self.baud <= MAX_BAUD:
            raise BackendError("{} communication speed must be between {} and {} kbaud".
                                   format(PRODUCT, MIN_BAUD/1000, MAX_BAUD/1000))
        self.provider : NvmAccessProviderSerial | None = None
        self._ocd : int = self.device_info.get('ocd_base', 0x0F80)
        self._v0 : bool = False            # OCD version 0 (tinyAVR 0/1): PC in bytes
        self._updiclk : int = UPDICLKSEL_32MHZ
        self._running : bool = True        # may the target run? Unknown counts as running
        self._bp1 : int | None = None      # byte address of GDB's second hardware breakpoint
        self._sib : str = ""
        self.logger.debug("%s backend on %s at %d baud", PRODUCT, candidate.address, self.baud)
        if self.manage == []:
            self.manage = [ 'none' ]
        self.logger.info("Managing fuses: %s", ", ".join(self.manage))

    # ----- the UPDI stack -------------------------------------------------------------

    def _app(self) -> Any:
        """pymcuprog's UpdiApplication"""
        if self.provider is None:
            raise FatalError("Not connected to {}".format(PRODUCT))
        return self.provider.avr

    def _connect(self) -> None:
        """
        Open the port, read the SIB, and raise the UPDI clock. A second try if the first finds no
        target: after a session that ended without disabling UPDI, the next start on an ATtiny1616
        failed in 4 of 24 starts (2026-12-20). Three times pymcuprog gave up with 'UPDI
        initialisation failed' after its double break; once STATUSA read 0x03 and the SIB was all
        blanks, on which pymcuprog stumbles with an IndexError. The second try worked when it was
        there to be made.
        """
        for attempt in range(1, CONNECT_TRIES + 1):
            try:
                self.provider = NvmAccessProviderSerial(
                    ToolSerialConnection(serialport=self.candidate.address, baudrate=self.baud), self.device_info)
                break
            except SerialException as e:
                raise FatalError("Cannot open {}: {}".format(self.candidate.address, e)) from e
            except (PymcuprogError, IndexError, ValueError) as e:
                if attempt == CONNECT_TRIES:
                    raise FatalError("No UPDI target answers on {}: {}".format(self.candidate.address, e)) from e
                self.logger.info("No answer from the UPDI target (%s), trying again", e)
        app = self._app()
        raw = app.readwrite.read_sib()      # the provider has chosen the NVM driver from it already
        self._sib = bytes(raw).decode(errors='replace').strip('\x00 ')
        sib = decode_sib(raw)
        self._v0 = sib['OCD'] == '0'
        self._updiclk = UPDICLKSEL_16MHZ if sib['NVM'] == '0' else UPDICLKSEL_32MHZ
        self._raise_updi_clock()

    @_atomic
    def _raise_updi_clock(self) -> None:
        self._app().readwrite.write_cs(constants.UPDI_ASI_CTRLA, self._updiclk)
        time.sleep(0.01)

    def _close(self) -> None:
        if self.provider is not None:
            phy = self.provider.avr.phy
            if phy.ser is not None:
                phy.ser.close()
                phy.ser = None
        self.provider = None

    # ----- small helpers on the OCD registers -------------------------------------------

    def _cs_read(self, addr : int) -> int:
        with transaction():
            return int(self._app().readwrite.read_cs(addr))

    def _cs_write(self, addr : int, value : int) -> None:
        with transaction():
            self._app().readwrite.write_cs(addr, value)

    def _ld(self, offset : int) -> int:
        with transaction():
            return int(self._app().readwrite.datalink.ld(self._ocd + offset))

    def _st(self, offset : int, value : int) -> None:
        with transaction():
            self._app().readwrite.datalink.st(self._ocd + offset, value & 0xFF)

    def _ld16(self, offset : int) -> int:
        with transaction():
            data = self._app().readwrite.datalink.ld16(self._ocd + offset)
        return data[0] | (data[1] << 8)

    def _st16(self, offset : int, value : int) -> None:
        with transaction():
            self._app().readwrite.datalink.st16(self._ocd + offset, value & 0xFFFF)

    def _halted(self) -> bool:
        return bool(self._cs_read(ASI_OCD_STATUS) & OCD_STOPPED)

    def _wait_halted(self, timeout : float) -> bool:
        deadline = time.monotonic() + timeout
        while not self._halted():
            if time.monotonic() > deadline:
                return False
        return True

    def _set_comparator(self, ix : int, address : int | None) -> None:
        """Comparator ix (0, 1) to byte address 'address', or off (None)"""
        addr_reg, top_reg, enable = (OCD_BP0A, OCD_BP0AT, TRAPENH_BP0) if ix == 0 else \
                                    (OCD_BP1A, OCD_BP1AT, TRAPENH_BP1)
        with transaction():
            trapenh = self._ld(OCD_TRAPENH)
            if address is None:
                self._st(OCD_TRAPENH, trapenh & ~enable)
                self._st16(addr_reg, 0)
                self._st(top_reg, 0)
                return
            # bit 0 is the enable bit of OCD version 0; version 1 ignores it (avr-absurd)
            self._st16(addr_reg, (address & 0xFFFF) | 0x01)
            self._st(top_reg, address >> 16)
            self._st(OCD_TRAPENH, trapenh | enable)

    def _arm(self) -> None:
        """The traps every session needs: BREAKs and the comparators stop the core"""
        self._st16(OCD_TRAPENL, TRAP_SWBP | TRAP_HWBP | (self._ld(OCD_TRAPENH) << 8 & 0x0300))

    @_atomic
    def _ocd_run(self) -> None:
        self._cs_write(ASI_OCD_CTRLA, OCD_RUN)
        self._running = True

    def _unlock_ocd(self) -> None:
        """OCD key, then stop the core; raises OcdLockedError for a locked chip"""
        app = self._app()
        with transaction():
            if app.readwrite.read_cs(constants.UPDI_ASI_SYS_STATUS) & \
              (1 << constants.UPDI_ASI_SYS_STATUS_LOCKSTATUS):
                raise OcdLockedError("The chip is locked")
            app.readwrite.write_key(constants.UPDI_KEY_64, KEY_OCD)
        self.stop()
        if not self._halted():
            raise FatalError("The OCD does not stop the core")
        self._arm()

    # ===== AvrSession primitives ==========================================================

    def _sign_on(self, announce : bool = False) -> None:
        if self.provider is None:
            self._connect()
        if announce:
            self.logger.info("Signed on to: %s on %s at %d baud, SIB: %s", PRODUCT, self.candidate.address,
                                 self.baud, self._sib)

    def _sign_off(self) -> None:
        """The port stays open for the whole session; see release"""

    def _target_voltage(self) -> float:
        """Only asked on debugWIRE targets"""
        raise BackendNotSupportedError("{} cannot measure the target voltage".format(PRODUCT))

    def _configure_session(self) -> None:
        """Nothing to tell the adapter"""

    def _activate_interface(self, graceful : bool = False) -> int:
        """
        The UPDI link is up since the sign-on; the device id is the signature. The core is stopped
        before it is read: on an ATtiny1616 running a loop that only fetches instructions (rjmp .-2,
        or nop + rjmp), every UPDI read in the NVM area -- signature row, fuses, flash -- timed out
        (STATUSB 3, access layer time-out), while SRAM and I/O could be read (measured 2026-12-20).
        A locked chip cannot be read at all; it gets the expected id here, and _attach_and_stop
        reports the lock, after which the chip is erased and the signature checked.
        """
        _dummy = graceful
        with transaction():
            locked = self._cs_read(constants.UPDI_ASI_SYS_STATUS) & (1 << constants.UPDI_ASI_SYS_STATUS_LOCKSTATUS)
        if locked:
            return int(self.device_info['device_id'])
        self._unlock_ocd()
        sig = self.read_sig(0, 3)
        return int.from_bytes(sig, 'big')

    def _attach_and_stop(self) -> None:
        self._unlock_ocd()

    def _erase_locked_chip(self) -> None:
        """Chip erase with the erase key; it unlocks the chip"""
        self._complain_if_no_lockbits_permission()
        with transaction():
            self._app().unlock()
        self.logger.info("Chip erased and unlocked")
        self._reconnect()
        if self.args.load == 'n': # if noinitialload is active, change to readbeforewrite
            self.args.load = 'r'

    def _clear_all_breakpoints(self) -> None:
        self._set_comparator(0, None)
        self._set_comparator(1, None)
        self._bp1 = None
        self._swbp_wanted.clear()

    def _debugwire_disable(self) -> None:
        raise BackendNotSupportedError("{} has no debugWIRE".format(PRODUCT))

    def _detach(self) -> None:
        """The traps off, so that the core runs on without the OCD"""
        self._st16(OCD_TRAPENL, 0)

    def _deactivate_interface(self) -> None:
        self._cs_write(constants.UPDI_CS_CTRLB, (1 << constants.UPDI_CTRLB_UPDIDIS_BIT) |
                                                  (1 << constants.UPDI_CTRLB_CCDETDIS_BIT))

    def _leave_progmode(self) -> None:
        with transaction():
            self._app().leave_progmode()

    def _ocd_erase(self) -> None:
        with transaction():
            self._app().nvm.chip_erase()

    def _go(self) -> None:
        self._set_comparator(0, None)
        self._ocd_run()

    def _go_to(self, address : int) -> None:
        self._set_comparator(0, address)
        self._ocd_run()

    @_atomic
    def _single_step(self) -> None:
        trapenl = self._ld(OCD_TRAPENL)
        self._st(OCD_TRAPENL, trapenl | TRAP_STEP)
        self._cs_write(ASI_OCD_CTRLA, OCD_RUN)
        if not self._wait_halted(HALT_TIMEOUT):
            raise FatalError("Timeout waiting for the AVR core to halt after a step")
        self._st(OCD_TRAPENL, trapenl)
        self._running = False

    def _regfile_read_raw(self) -> bytearray:
        with transaction():
            return bytearray(self._app().readwrite.read_data(self._ocd + OCD_R0, 32))

    def _regfile_write_raw(self, regs : bytes) -> None:
        with transaction():
            self._app().readwrite.write_data(self._ocd + OCD_R0, bytearray(regs))

    def _pc_read_raw(self) -> int:
        raw = self._ld16(OCD_PC)
        return (raw >> 1) - 1 if self._v0 else raw - 1

    def _no_isp(self) -> None:
        raise BackendNotSupportedError("{} has no ISP".format(PRODUCT))

    def _isp_open(self) -> None:
        self._no_isp()

    def _isp_enter(self) -> None:
        self._no_isp()

    def _isp_leave(self) -> None:
        self._no_isp()

    def _isp_device_id(self) -> int:
        self._no_isp()
        return 0

    def _isp_read_fuse(self, addr : int) -> bytes:
        self._no_isp()
        return b''

    def _isp_write_fuse(self, addr : int, data : bytearray) -> None:
        self._no_isp()

    def _isp_read_lock(self) -> bytes:
        self._no_isp()
        return b''

    def _isp_erase(self) -> None:
        self._no_isp()

    def _isp_write_flash(self, address : int, data : bytes) -> None:
        self._no_isp()

    # ===== DebugBackend ==================================================================

    def guard_transactions(self) -> None:
        """Every access to the target runs inside termination.transaction() in this module"""

    def is_set_up(self) -> bool:
        return self.provider is not None

    def release(self) -> None:
        """Close the port"""
        self._close()

    def get_toolname(self) -> str:
        return PRODUCT

    def reactivate(self) -> None:
        """Callers expect a reset (after a load)"""
        self.reset()

    def switch_to_progmode(self) -> bool:
        """NVM programming mode; it holds the MCU in reset, so the OCD session is gone"""
        with transaction():
            self._app().enter_progmode()
        self._running = False
        return True

    def switch_to_debmode(self) -> bool:
        """Leaving programming mode resets the MCU and disables UPDI: connect and stop again"""
        app = self._app()
        if not app.in_prog_mode():
            return True
        with transaction():
            app.leave_progmode()
        self._reconnect()
        return True

    def _relink(self) -> None:
        """UPDI up again after pymcuprog's leave_progmode disabled it"""
        with transaction():
            self._app().readwrite.datalink.init_datalink()
        self._raise_updi_clock()

    def _reconnect(self) -> None:
        """UPDI up again after it was disabled, the OCD unlocked, and the core stopped"""
        self._relink()
        self._running = True
        self._unlock_ocd()
        if self._bp1 is not None:
            self._set_comparator(1, self._bp1)

    def stop(self) -> None:
        if not self._halted():
            self._cs_write(ASI_OCD_CTRLA, OCD_STOP)
            if not self._wait_halted(HALT_TIMEOUT):
                raise FatalError("Timeout waiting for the AVR core to halt")
        self._running = False

    @_atomic
    def reset(self) -> None:
        """System reset; the OCD keeps the core stopped at the reset vector"""
        self.logger.info("MCU reset")
        self._cs_write(constants.UPDI_ASI_RESET_REQ, constants.UPDI_RESET_REQ_VALUE)
        self._cs_write(constants.UPDI_ASI_RESET_REQ, 0x00)
        deadline = time.monotonic() + RESET_TIMEOUT
        while self._cs_read(constants.UPDI_ASI_SYS_STATUS) & (1 << constants.UPDI_ASI_SYS_STATUS_RSTSYS):
            if time.monotonic() > deadline:
                raise FatalError("The MCU does not come out of reset")
        self.stop()
        self._arm()
        self.logger.debug("PC after reset: 0x%X", self._pc_read_raw() << 1)

    def poll_event(self) -> int | None:
        if not self._running:
            return None
        if not self._halted():
            return None
        self._running = False
        return self.program_counter_read() << 1

    @_atomic
    def program_counter_write(self, program_counter : int) -> None:
        """OCD.PC takes the address minus one; the next step executes nothing but gets there (avr-absurd)"""
        if self._v0:
            self._st16(OCD_PC, (program_counter << 1) & 0xFFFF)
            # OCD v0 does not make that empty step if the new PC is at a BREAK; an injected nop
            # does it there as well (avr-absurd)
            self._st16(OCD_INSN0, 0x0000)
        else:
            self._st16(OCD_PC, program_counter & 0xFFFF)
        self._single_step()

    @_atomic
    def execute_instruction(self, opcode : int) -> None:
        """The one-word instruction 'opcode' instead of the one at the PC (SwbpSupport.SERVER)"""
        self._update_regfile_in_target()
        if self._v0:
            # OCD v0 executes the injected and the flash instruction; writing the PC back masks the
            # latter (avr-absurd)
            self._st16(OCD_PC, self._ld16(OCD_PC))
        self._st16(OCD_INSN0, opcode)
        self._single_step()

    def stack_pointer_read(self) -> bytearray:
        return bytearray(self._ld16(OCD_SP).to_bytes(2, 'little'))

    def stack_pointer_write(self, data : bytes) -> None:
        self._st16(OCD_SP, int.from_bytes(bytes(data[:2]), 'little'))

    def status_register_read(self) -> bytearray:
        return bytearray([self._ld(OCD_SREG)])

    def status_register_write(self, data : bytes) -> None:
        self._st(OCD_SREG, data[0])

    # ----- memories -------------------------------------------------------------------

    def _memory(self, name : str) -> dict[str, Any]:
        if self.memory_info is None:
            raise FatalError("No memory info available")
        return self.memory_info.memory_info_by_name(name)

    def _provider(self) -> NvmAccessProviderSerial:
        if self.provider is None:
            raise FatalError("Not connected to {}".format(PRODUCT))
        return self.provider

    def _read(self, name : str, offset : int, numbytes : int) -> bytearray:
        with transaction():
            return bytearray(self._provider().read(self._memory(name), offset, numbytes))

    def _write(self, name : str, offset : int, data : bytes) -> None:
        with transaction():
            self._provider().write(self._memory(name), offset, bytearray(data))

    def sram_read(self, address : int, numbytes : int) -> bytearray:
        data = bytearray()
        while numbytes > 0:
            chunk = min(numbytes, READ_CHUNK)
            with transaction():
                data += self._app().readwrite.read_data(address, chunk)
            address += chunk
            numbytes -= chunk
        return data

    def sram_write(self, address : int, data : bytes) -> None:
        with transaction():
            self._app().readwrite.write_data(address, bytearray(data))

    def _flash_read(self, address : int, numbytes : int, prog_mode : bool = False) -> bytearray:
        return self._read('flash', address, numbytes)

    def eeprom_read(self, address : int, numbytes : int, prog_mode : bool = False) -> bytes:
        return bytes(self._read('eeprom', address, numbytes))

    def eeprom_write(self, address : int, data : bytes, prog_mode : bool = False) -> None:
        """
        Only the bytes given, page by page. pymcuprog's provider aligns a write to the start of the
        page and fills the gap with 0xFF: two bytes at EEPROM offset 4 of an ATtiny1616 set bytes 0
        to 3 to 0xFF (measured 2026-12-20), and gdb writes a value's bytes in separate packets.
        """
        eeprom = self._memory('eeprom')
        page = eeprom['page_size']
        with transaction():
            nvm = self._app().nvm
            while data:
                chunk = min(len(data), page - address % page)
                nvm.write_eeprom(eeprom['address'] + address, bytearray(data[:chunk]))
                address += chunk
                data = data[chunk:]

    def usig_read(self, address : int, numbytes : int, prog_mode : bool = False) -> bytes:
        return bytes(self._read('user_row', address, numbytes))

    def usig_write(self, address : int, data : bytes, prog_mode : bool = False) -> None:
        """
        Read, merge, erase, write the whole row: on the Dx/Ex parts the user row is flash, which is
        written only after an erase, and pymcuprog's provider would fill the rest of the row with
        0xFF anyway (see eeprom_write)
        """
        urow = self._memory('user_row')
        row = self._read('user_row', 0, urow['size'])
        row[address:address + len(data)] = data
        with transaction():
            nvm = self._app().nvm
            nvm.erase_user_row(urow['address'], urow['size'])
            nvm.write_user_row(urow['address'], row)

    def read_fuse(self, addr : int, size : int) -> bytearray:
        return self._read('fuses', addr, size)

    def write_fuse(self, addr : int, data : bytes) -> None:
        self._write('fuses', addr, data)

    def read_lock(self, addr : int, size : int) -> bytearray:
        return self._read('lockbits', addr, size)

    def write_lock(self, addr : int, data : bytes) -> None:
        self._write('lockbits', addr, data)

    def read_sig(self, addr : int, size : int) -> bytearray:
        return self._read('signatures', addr, size)

    # ----- flash programming ------------------------------------------------------------

    def erase_chip(self, prog_mode : bool) -> None:
        """
        Chip erase in programming mode. EESAVE (active high on AVR8X) is set for the erase if it is
        managed and not set, as EdbgBackend does it; a fuse takes effect only after a reset, and
        leaving and entering programming mode is one.
        """
        if not prog_mode:
            self.switch_to_progmode()
        eesave_base : int = self.device_info.get('eesave_base', -1)
        eesave_mask : int = self.device_info.get('eesave_mask', 0)
        original : int | None = None
        app = self._app()
        try:
            if 'eesave' in self.manage and eesave_base >= 0 and eesave_mask:
                fuse = self.read_fuse(eesave_base, 1)[0]
                if not fuse & eesave_mask:
                    self.logger.info("EESAVE will be temporarily set")
                    self.write_fuse(eesave_base, bytes([fuse | eesave_mask]))
                    original = fuse
                    with transaction():
                        app.leave_progmode()        # disables UPDI
                    self._relink()
                    with transaction():
                        app.enter_progmode()
            with transaction():
                app.nvm.chip_erase()
            self.logger.info("Flash memory erased")
            if original is not None:
                self.write_fuse(eesave_base, bytes([original]))
                self.logger.info("EESAVE fuse restored")
        finally:
            if not prog_mode:
                self.switch_to_debmode()

    def erase_flash_page(self, address : int, prog_mode : bool) -> bool:
        """The NVM controller writes only into erased flash, so the page is erased"""
        with transaction():
            self._app().nvm.erase_flash_page(self._memory('flash')['address'] + address)
        return True

    def write_flash_pages(self, address : int, data : bytes, prog_mode : bool) -> None:
        """
        Write erased pages. The new contents replace planted BREAKs in this range; a breakpoint that
        is still wanted is planted again before the target runs.
        """
        for planted in [a for a in self._swbp_planted if address <= a < address + len(data)]:
            del self._swbp_planted[planted]
        self._flash_write(address, data)

    def program_flash_page(self, address : int, data : bytes) -> None:
        """
        One page in debug mode, for software breakpoints. If the core is stopped in this page, the
        PC is written again: a core stopped at a BREAK has fetched it already, and after the BREAK
        was removed from flash, it stopped there once more on the next run (ATtiny1616, e2e test
        tictactoe, 2026-12-20). Writing the PC makes it fetch anew (the empty step of avr-absurd).
        """
        self.erase_flash_page(address, False)
        self._flash_write(address, data)
        pc = self._pc_read_raw() << 1
        if address <= pc < address + len(data):
            self.program_counter_write(pc >> 1)

    def _flash_write(self, address : int, data : bytes) -> None:
        """
        Erased flash, in chunks of at most FLASH_CHUNK bytes. pymcuprog's provider writes a page in
        one go, and a 512 byte page of an AVR128DA28 then came out with 16 words wrong, always words
        0xB0 to 0xBF holding those meant for 0xC0 to 0xCF; in chunks of 256 or 64 bytes, none
        (measured 2026-12-20, CH343, at 57600, 115200 and 230400 baud, UPDI clock 4 and 32 MHz).
        """
        flash = self._memory('flash')
        chunk = min(FLASH_CHUNK, flash['page_size'])
        with transaction():
            nvm = self._app().nvm
            for offset in range(0, len(data), chunk):
                nvm.write_flash(flash['address'] + address + offset, bytearray(data[offset:offset+chunk]))

    # ----- breakpoints --------------------------------------------------------------------

    def hardware_breakpoint_set(self, ix : int, address : int) -> None:
        """ix 1 is comparator BP1; 0, the run-to cursor, is set by run_to"""
        if ix != 1:
            raise BackendError("No hardware breakpoint {}".format(ix))
        self._bp1 = address
        self._set_comparator(1, address)

    def hardware_breakpoint_clear(self, ix : int) -> None:
        if ix != 1:
            return
        self._bp1 = None
        self._set_comparator(1, None)
