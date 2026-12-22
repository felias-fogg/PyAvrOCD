"""
The test suite for the SerialUpdiBackend class (SerialUPDI), against a fake UPDI stack
"""
#pylint: disable=protected-access,missing-function-docstring
import itertools
from unittest import TestCase
from unittest.mock import MagicMock, patch

from pymcuprog.serialupdi import constants
from pymcuprog.pymcuprog_errors import PymcuprogError

from pyavrocd import serialupdibackend as su
from pyavrocd.backend import ProbeCandidate, BackendError, BackendNotSupportedError
from pyavrocd.session import OcdLockedError
from pyavrocd.serialupdibackend import SerialUpdiBackend, TOOL
from pyavrocd.main import options, find_probe
from pyavrocd.errors import FatalError
from tests.test_main import without_real_usb

CANDIDATE = ProbeCandidate(tool=TOOL, product='SerialUPDI', address='/dev/cu.usbmodem1')
OCD = 0x0F80


class FakeUpdi:
    """
    UpdiApplication as far as the backend uses it: the data space as a dict, the CS space as a
    dict, and an OCD that stops at once and counts a step as one word
    """
    def __init__(self) -> None:
        self.mem : dict[int, int] = {}
        self.cs : dict[int, int] = {su.ASI_OCD_STATUS: 0}
        self.keys : list[bytes] = []
        self.flash_writes : list[tuple[int, int]] = []
        self.erased : list[int] = []
        self.readwrite = MagicMock()
        self.readwrite.read_cs.side_effect = lambda a: self.cs.get(a, 0)
        self.readwrite.write_cs.side_effect = self._write_cs
        self.readwrite.read_data.side_effect = lambda a, n: bytearray(self.mem.get(a + i, 0) for i in range(n))
        self.readwrite.write_data.side_effect = self._write_data
        self.readwrite.write_key.side_effect = lambda size, key: self.keys.append(key)
        dl = self.readwrite.datalink
        dl.ld.side_effect = lambda a: self.mem.get(a, 0)
        dl.st.side_effect = self.mem.__setitem__
        dl.ld16.side_effect = lambda a: bytearray([self.mem.get(a, 0), self.mem.get(a + 1, 0)])
        dl.st16.side_effect = self._st16
        self.nvm = MagicMock()
        self.nvm.write_flash.side_effect = lambda a, d: self.flash_writes.append((a, len(d)))
        self.nvm.erase_flash_page.side_effect = self.erased.append
        self.in_prog_mode = MagicMock(return_value=False)
        self.enter_progmode = MagicMock()
        self.leave_progmode = MagicMock()

    def _st16(self, a : int, v : int) -> None:
        self.mem[a] = v & 0xFF
        self.mem[a + 1] = v >> 8

    def _write_data(self, a : int, data : bytes) -> None:
        for i, v in enumerate(data):
            self.mem[a + i] = v

    def word(self, offset : int) -> int:
        return self.mem.get(OCD + offset, 0) | self.mem.get(OCD + offset + 1, 0) << 8

    def _write_cs(self, a : int, v : int) -> None:
        self.cs[a] = v
        if a == su.ASI_OCD_CTRLA and v == su.OCD_STOP:
            self.cs[su.ASI_OCD_STATUS] = su.OCD_STOPPED
        elif a == su.ASI_OCD_CTRLA and v == su.OCD_RUN:
            if self.word(su.OCD_TRAPENL) & su.TRAP_STEP:
                self._st16(OCD + su.OCD_PC, self.word(su.OCD_PC) + 1)
                self.cs[su.ASI_OCD_STATUS] = su.OCD_STOPPED
            else:
                self.cs[su.ASI_OCD_STATUS] = 0


def backend(device : str = 'avr128da28', iface : str = 'updi', argv : list[str] | None = None) -> SerialUpdiBackend:
    with patch('pyavrocd.session.logging.getLogger', MagicMock()):
        b = SerialUpdiBackend(CANDIDATE, device, iface, options(['-d', device] + (argv or [])))
    b.provider = MagicMock()
    b.provider.avr = FakeUpdi()
    return b


class TestSerialUpdiBackend(TestCase):
    """Tests for SerialUpdiBackend"""

    def test_updi_only(self) -> None:
        with self.assertRaises(BackendNotSupportedError):
            backend('atmega328p', 'debugwire')

    def test_baud(self) -> None:
        self.assertEqual(backend().baud, 115200)
        self.assertEqual(backend(argv=['-C', '230']).baud, 230000)
        self.assertEqual(backend(argv=['-C', '115.2']).baud, 115200)
        self.assertEqual(backend(argv=['-C', '0.6']).baud, 600)
        self.assertEqual(backend(argv=['-C', '230.4']).baud, 230400)

    def test_baud_out_of_range(self) -> None:
        for kbps in ['0.5', '230.5', '460.8']:
            with self.subTest(kbps=kbps), self.assertRaises(BackendError):
                backend(argv=['-C', kbps])

    def test_attach_stops_and_arms(self) -> None:
        b = backend()
        fake = b.provider.avr
        b._attach_and_stop()
        self.assertEqual(fake.keys, [su.KEY_OCD])
        self.assertEqual(fake.cs[su.ASI_OCD_CTRLA], su.OCD_STOP)
        self.assertEqual(fake.word(su.OCD_TRAPENL), su.TRAP_SWBP | su.TRAP_HWBP)

    def test_locked(self) -> None:
        b = backend()
        b.provider.avr.cs[constants.UPDI_ASI_SYS_STATUS] = 1 << constants.UPDI_ASI_SYS_STATUS_LOCKSTATUS
        with self.assertRaises(OcdLockedError):
            b._attach_and_stop()

    def test_pc_v1_and_v0(self) -> None:
        b = backend()
        b.provider.avr._st16(OCD + su.OCD_PC, 0x191)
        self.assertEqual(b._pc_read_raw(), 0x190)
        b._v0 = True                          # tinyAVR 0/1: PC+1 in bytes
        b.provider.avr._st16(OCD + su.OCD_PC, 0x322)
        self.assertEqual(b._pc_read_raw(), 0x190)

    def test_single_step_restores_traps(self) -> None:
        b = backend()
        fake = b.provider.avr
        b._attach_and_stop()
        fake._st16(OCD + su.OCD_PC, 0x101)
        b._single_step()
        self.assertEqual(fake.word(su.OCD_PC), 0x102)
        self.assertEqual(fake.word(su.OCD_TRAPENL), su.TRAP_SWBP | su.TRAP_HWBP)

    def test_program_counter_write(self) -> None:
        b = backend()
        b._attach_and_stop()
        b.program_counter_write(0x200)        # address minus one, then the empty step
        self.assertEqual(b._pc_read_raw(), 0x200)

    def test_execute_instruction_injects(self) -> None:
        b = backend()
        b._attach_and_stop()
        b._regfile = None
        b.execute_instruction(0x0000)
        self.assertEqual(b.provider.avr.word(su.OCD_INSN0), 0x0000)
        b.execute_instruction(0x9508)
        self.assertEqual(b.provider.avr.word(su.OCD_INSN0), 0x9508)

    def test_comparators(self) -> None:
        b = backend()
        fake = b.provider.avr
        b.hardware_breakpoint_set(1, 0x12346)
        self.assertEqual(fake.word(su.OCD_BP1A), 0x2347)
        self.assertEqual(fake.mem[OCD + su.OCD_BP1AT], 0x01)
        self.assertEqual(fake.mem[OCD + su.OCD_TRAPENH], su.TRAPENH_BP1)
        b._go_to(0x400)                       # the cursor on BP0
        self.assertEqual(fake.word(su.OCD_BP0A), 0x401)
        self.assertEqual(fake.mem[OCD + su.OCD_TRAPENH], su.TRAPENH_BP0 | su.TRAPENH_BP1)
        self.assertEqual(fake.cs[su.ASI_OCD_CTRLA], su.OCD_RUN)
        b.stop()
        b._go()
        self.assertEqual(fake.mem[OCD + su.OCD_TRAPENH], su.TRAPENH_BP1)
        b.hardware_breakpoint_clear(1)
        self.assertEqual(fake.mem[OCD + su.OCD_TRAPENH], 0)
        with self.assertRaises(BackendError):
            b.hardware_breakpoint_set(2, 0x100)

    def test_poll_event(self) -> None:
        b = backend()
        fake = b.provider.avr
        b._attach_and_stop()
        b._go()
        self.assertIsNone(b.poll_event())
        fake.cs[su.ASI_OCD_STATUS] = su.OCD_STOPPED
        fake._st16(OCD + su.OCD_PC, 0x191)
        self.assertEqual(b.poll_event(), 0x320)
        self.assertIsNone(b.poll_event())

    def test_flash_in_chunks(self) -> None:
        b = backend()
        fake = b.provider.avr
        b._swbp_planted = {0x210: 0x1234, 0x400: 0x5678}
        b.write_flash_pages(0x200, bytes(0x200), True)
        self.assertEqual(fake.flash_writes, [(0x800200, 0x100), (0x800300, 0x100)])
        self.assertEqual(b._swbp_planted, {0x400: 0x5678})
        self.assertTrue(b.erase_flash_page(0x400, True))
        self.assertEqual(fake.erased, [0x800400])

    def test_flash_chunks_follow_small_pages(self) -> None:
        b = backend('attiny3217')
        fake = b.provider.avr
        b.program_flash_page(0x80, bytes(0x80))
        self.assertEqual(fake.erased, [0x8080])
        self.assertEqual(fake.flash_writes, [(0x8080, 0x80)])

    def test_regfile(self) -> None:
        b = backend()
        b._regfile_write_raw(bytes(range(32)))
        self.assertEqual(b._regfile_read_raw(), bytearray(range(32)))
        self.assertEqual(b.provider.avr.mem[OCD + su.OCD_R0 + 31], 31)


class TestSerialUpdiConnect(TestCase):
    """Tests for the connect: retry and UPDI clock"""

    @staticmethod
    def provider(sib : bytes) -> MagicMock:
        prov = MagicMock()
        prov.avr = FakeUpdi()
        prov.avr.readwrite.read_sib.side_effect = None
        prov.avr.readwrite.read_sib.return_value = bytearray(sib)
        return prov

    def connect(self, device : str, sib : bytes, failures : int) -> tuple[SerialUpdiBackend, MagicMock]:
        b = backend(device)
        b.provider = None
        prov = self.provider(sib)
        effects : list[object] = [PymcuprogError("UPDI initialisation failed"), IndexError()][:failures] + [prov]
        with patch('pyavrocd.serialupdibackend.NvmAccessProviderSerial', side_effect=effects) as cls, \
             patch('pyavrocd.serialupdibackend.ToolSerialConnection'), \
             patch('pyavrocd.serialupdibackend.time.sleep'):
            b._connect()
        return b, cls

    def test_dx_32mhz(self) -> None:
        b, cls = self.connect('avr128da28', b'    AVR P:2D:1-3M2 (A8.KV001.0)\x00', 0)
        self.assertEqual(cls.call_count, 1)
        self.assertFalse(b._v0)
        self.assertEqual(b.provider.avr.cs[constants.UPDI_ASI_CTRLA], su.UPDICLKSEL_32MHZ)

    def test_tiny_16mhz_after_retry(self) -> None:
        b, cls = self.connect('attiny1616', b'tinyAVR P:0D:0-3M2 (01.59B15.0) ', 1)
        self.assertEqual(cls.call_count, 2)
        self.assertTrue(b._v0)
        self.assertEqual(b.provider.avr.cs[constants.UPDI_ASI_CTRLA], su.UPDICLKSEL_16MHZ)

    def test_gives_up(self) -> None:
        with self.assertRaises(FatalError):
            self.connect('attiny1616', b'', su.CONNECT_TRIES)


class TestSerialUpdiActivate(TestCase):
    """The signature is read only with the core stopped"""

    def test_stops_before_signature(self) -> None:
        b = backend('attiny1616')
        fake = b.provider.avr
        order : list[str] = []
        fake.readwrite.write_key.side_effect = lambda size, key: order.append('key')
        def read(memory : dict[str, object], offset : int, n : int) -> bytearray:
            self.assertEqual((memory['name'], offset, n), ('signatures', 0, 3))
            order.append('stopped' if fake.cs[su.ASI_OCD_STATUS] & su.OCD_STOPPED else 'running')
            return bytearray([0x1E, 0x94, 0x21])
        b.provider.read.side_effect = read
        self.assertEqual(b._activate_interface(), 0x1E9421)
        self.assertEqual(order, ['key', 'stopped'])

    def test_locked_gets_expected_id(self) -> None:
        b = backend('attiny1616')
        b.provider.avr.cs[constants.UPDI_ASI_SYS_STATUS] = 1 << constants.UPDI_ASI_SYS_STATUS_LOCKSTATUS
        self.assertEqual(b._activate_interface(), 0x1E9421)
        b.provider.read.assert_not_called()


class TestSerialUpdiEeprom(TestCase):
    """EEPROM and user row writes change only the bytes given"""

    def test_eeprom_only_given_bytes_by_page(self) -> None:
        b = backend('attiny1616')            # EEPROM at 0x1400, pages of 32 bytes
        nvm = b.provider.avr.nvm
        b.eeprom_write(4, bytes([0xA5, 0x5A]))
        nvm.write_eeprom.assert_called_once_with(0x1404, bytearray([0xA5, 0x5A]))
        nvm.write_eeprom.reset_mock()
        b.eeprom_write(30, bytes(range(6)))   # crosses the page boundary at 32
        self.assertEqual([c.args for c in nvm.write_eeprom.call_args_list],
                         [(0x141E, bytearray([0, 1])), (0x1420, bytearray([2, 3, 4, 5]))])

    def test_user_row_read_merge_erase_write(self) -> None:
        b = backend('attiny1616')            # user row at 0x1300, 32 bytes
        b.provider.read.return_value = bytearray(range(32))
        nvm = b.provider.avr.nvm
        b.usig_write(2, bytes([0xEE, 0xFF]))
        nvm.erase_user_row.assert_called_once_with(0x1300, 32)
        expected = bytearray(range(32))
        expected[2:4] = bytes([0xEE, 0xFF])
        nvm.write_user_row.assert_called_once_with(0x1300, expected)


class TestSerialUpdiErase(TestCase):
    """Chip erase with EESAVE set temporarily"""

    def test_link_is_set_up_again_before_progmode(self) -> None:
        b = backend(argv=['-m', 'eesave'])  # AVR128DA28: EESAVE is bit 0 of fuse 5
        fake = b.provider.avr
        order = MagicMock()
        order.attach_mock(fake.leave_progmode, 'leave')
        order.attach_mock(fake.enter_progmode, 'enter')
        order.attach_mock(fake.readwrite.datalink.init_datalink, 'relink')
        order.attach_mock(fake.nvm.chip_erase, 'erase')
        with patch.object(b, 'read_fuse', return_value=bytearray([0x00])), \
             patch.object(b, 'write_fuse') as wf:
            b.erase_chip(True)
        # leave_progmode disables UPDI: without the relink, enter_progmode gets no answer
        self.assertEqual([c[0] for c in order.mock_calls], ['leave', 'relink', 'enter', 'erase'])
        self.assertEqual(fake.cs[constants.UPDI_ASI_CTRLA], su.UPDICLKSEL_32MHZ)
        self.assertEqual([c.args for c in wf.call_args_list], [(5, bytes([0x01])), (5, bytes([0x00]))])


class TestSerialUpdiRefetch(TestCase):
    """A reprogrammed page that holds the PC makes the core fetch anew"""

    def test_pc_in_page_is_written_again(self) -> None:
        b = backend()
        b._attach_and_stop()
        fake = b.provider.avr
        fake._st16(OCD + su.OCD_PC, 0x3B2 + 1)       # stopped at byte address 0x764
        with patch.object(b, 'program_counter_write') as pcw:
            b.program_flash_page(0x600, bytes(0x200))
            pcw.assert_called_once_with(0x3B2)
            pcw.reset_mock()
            b.program_flash_page(0x800, bytes(0x200))
            pcw.assert_not_called()


class TestFindSerialUpdi(TestCase):
    """For UPDI targets, a SerialUPDI adapter is looked for on the serial ports, with or without -t"""

    ADAPTER = ProbeCandidate('serialupdi', 'SerialUPDI', '/dev/cu.usbmodem51850102641')
    OTHER = ProbeCandidate('serialupdi', 'SerialUPDI', '/dev/cu.usbserial-23210', 'SN42')

    def setUp(self):
        without_real_usb(self)

    def find(self, intf='updi', device='attiny1616', ports=(), cmd=(), usb_found=()):
        """find_probe with the given serial ports; returns ((abort, probe), logger)"""
        logger = MagicMock()
        args = options(['-d', device] + list(cmd))
        dwlink = [ProbeCandidate('dwlink', 'dw-link', c.address, c.serial) for c in ports]
        mki = [ProbeCandidate('jtagice1', 'JTAGICE mkI', c.address, c.serial) for c in ports]
        with patch('pyavrocd.main.usb_probes', return_value=(list(usb_found), True)), \
             patch('pyavrocd.main.serialupdibackend.discover', return_value=list(ports)), \
             patch('pyavrocd.main.dwlinkbackend.discover', return_value=dwlink), \
             patch('pyavrocd.main.jtag1backend.discover', return_value=mki), \
             patch('pyavrocd.main.platform.system', return_value='Darwin'), \
             patch('pyavrocd.main.time.monotonic', side_effect=itertools.count()), \
             patch('pyavrocd.main.time.sleep'):
            return find_probe(args, intf, logger), logger

    def test_the_only_serial_port_without_tool(self):
        result, logger = self.find(ports=[self.ADAPTER])
        self.assertEqual(result, (False, self.ADAPTER))
        logger.critical.assert_not_called()
        self.assertEqual(self.find(ports=[self.ADAPTER], cmd=['-t', 'serialupdi'])[0], (False, self.ADAPTER))

    def test_usb_first(self):
        ice = ProbeCandidate('atmelice', 'Atmel-ICE CMSIS-DAP', 'J42700018184')
        self.assertEqual(self.find(ports=[self.ADAPTER], usb_found=[ice])[0], (False, ice))

    def test_ambiguous_and_selected_by_serial(self):
        result, logger = self.find(ports=[self.ADAPTER, self.OTHER])
        self.assertEqual(result, (True, None))
        logger.critical.assert_any_call(" Port: %s%s", '/dev/cu.usbserial-23210', ", SN: SN42")
        self.assertEqual(self.find(ports=[self.ADAPTER, self.OTHER], cmd=['-u', '23210'])[0], (False, self.OTHER))
        self.assertEqual(self.find(ports=[self.ADAPTER, self.OTHER], cmd=['-u', 'SN42'])[0], (False, self.OTHER))

    def test_no_serial_port(self):
        result, logger = self.find()
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("No compatible tool discovered")
        result, logger = self.find(cmd=['-t', 'serialupdi'])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("No serial port for %s found", 'SerialUPDI')

    def test_other_interfaces_get_their_own_serial_probe(self):
        self.assertEqual(self.find('debugwire', 'attiny85', ports=[self.ADAPTER])[0][1].tool, 'dwlink')
        self.assertEqual(self.find('jtag', 'atmega16', ports=[self.ADAPTER])[0][1].tool, 'jtagice1')

    def test_tool_for_another_interface(self):
        result, logger = self.find('debugwire', 'attiny85', ports=[self.ADAPTER], cmd=['-t', 'serialupdi'])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("%s can only debug UPDI targets", 'SerialUPDI')
        result, logger = self.find(ports=[self.ADAPTER], cmd=['-t', 'dwlink'])
        self.assertEqual(result, (True, None))
        logger.critical.assert_called_with("dw-link can only debug debugWIRE targets")
