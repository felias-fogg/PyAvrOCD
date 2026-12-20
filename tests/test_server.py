"""
The test suit for server module
"""
#pylint: disable=protected-access,missing-function-docstring,invalid-name,line-too-long,missing-class-docstring,too-many-public-methods
import errno
import itertools
import logging
import socket
import threading
import time
from unittest.mock import  Mock, call, patch, create_autospec
from unittest import TestCase
from types import SimpleNamespace

from pyavrocd.xavrdebugger import EdbgBackend
from pyavrocd.server import RspServer, port_in_use
from pyavrocd.handler import GdbHandler
from pyavrocd.errors import  EndOfSession, TerminationRequest

def ACTIVE() -> Mock:
    """The monitor of a handler whose debug session has started"""
    return Mock(is_debugger_active=Mock(return_value=True), is_leaveonexit=Mock(return_value=True))

class TestRspServer(TestCase):

    def setUp(self):
        self.rs = None

    def set_up(self):
        mock_dbg = create_autospec(EdbgBackend)
        mock_dbg.device = 'atmega328p'
        args = SimpleNamespace()
        args.port = 2000
        args.once = False
        self.rs = RspServer(mock_dbg, "atemga328p", args, "Tool")
        self.rs.logger = Mock()
        self.rs.logger.info = Mock()
        self.rs.logger.getEffectiveLevel.return_value = logging.INFO

    def test_signal_server(self):
        self.set_up()
        with self.assertRaises(TerminationRequest):
            self.rs._signal_server(None, None)
        self.assertTrue(self.rs._terminate)
        self.rs.logger.info.assert_called_with("System requested termination using SIGTERM signal")

    def test_interrupt_server(self):
        self.set_up()
        with self.assertRaises(KeyboardInterrupt):
            self.rs._interrupt_server(None, None)

    def test_signal_server_during_cleanup(self):
        self.set_up()
        self.rs._terminate = True
        self.rs._signal_server(None, None) # must not raise
        self.rs.logger.info.assert_called_with("System requested termination using SIGTERM signal")

    def test_signal_server_during_cleanup_after_detach(self):
        # the session ended by detach, not by SIGTERM: _terminate is not set
        self.set_up()
        self.rs._cleaning_up = True
        self.rs._signal_server(None, None) # must not raise
        self.assertFalse(self.rs._terminate)

    def test_interrupt_server_during_cleanup(self):
        self.set_up()
        self.rs._cleaning_up = True
        self.rs._interrupt_server(None, None) # must not raise
        self.rs.logger.info.assert_called_with("Ctrl-C ignored: cleaning up")

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_SIGTERM_during_cleanup_after_detach(self, mock_handler, mock_select, mock_socket):
        # what an IDE does: detach, then SIGTERM while the server is still cleaning up
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(close=Mock()), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = EndOfSession("")
        mock_handler.return_value = Mock(mon=ACTIVE(), spec=GdbHandler)
        mock_select.side_effect = [(1,0,0)]
        cleanup_done = []
        def stop_debugging(**_kwargs):
            self.rs._signal_server(None, None) # SIGTERM arrives in the middle of the cleanup
            self.rs._interrupt_server(None, None) # and a Ctrl-C, for good measure
            cleanup_done.append(True)
        self.rs.avrdebugger.stop_debugging.side_effect = stop_debugging
        self.assertEqual(self.rs.serve(), 0)
        self.assertEqual(cleanup_done, [True])
        self.rs.gdb_socket.close.assert_called_once() #pylint: disable=no-member
        self.rs.connection.close.assert_called_once() #pylint: disable=no-member

    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_SIGTERM(self, mock_handler, mock_select, mock_socket):
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(close=Mock()), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = TerminationRequest()
        mock_handler.return_value = Mock(mon=ACTIVE(), spec=GdbHandler)
        mock_select.side_effect = [(1,0,0)]
        self.assertEqual(self.rs.serve(), 0)
        self.rs.avrdebugger.stop_debugging.assert_called_once()
        self.rs.gdb_socket.close.assert_called_once() #pylint: disable=no-member
        self.rs.connection.close.assert_called_once() #pylint: disable=no-member

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve(self, mock_handler, mock_select, mock_socket):
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = [b'123', b'123', b'']
        mock_handler.return_value = Mock(spec=GdbHandler, mon=None, extended_remote_mode=False)
        mock_select.side_effect = [(1,0,0), (1,0,0), (1,0,0)]
        self.assertEqual(self.rs.serve(), 0)
        self.rs.logger.info.assert_has_calls([call('Listening on port %s for gdb connection', 2000),
                                              call('Connection from %s', '111.222.333.444'),
                                              call('Connection closed by GDB'),
                                              call('Leaving GDB server')])
        self.assertEqual(self.rs.logger.info.call_count, 6)

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_extended_remote_mode(self, mock_handler, mock_select, mock_socket):
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = [b'123', b'123', b'',KeyboardInterrupt]
        mock_handler.return_value = Mock(spec=GdbHandler, mon=None, extended_remote_mode=True, _once=False)
        mock_select.side_effect = [(1,0,0), (1,0,0), (1,0,0), (1,0,0)]
        self.assertEqual(self.rs.serve(), 1)
        self.rs.logger.info.assert_has_calls([call('Listening on port %s for gdb connection', 2000),
                                              call('Connection from %s', '111.222.333.444'),
                                              call('Connection closed by GDB'),
                                              call('Listening on port %s for gdb connection', 2000),
                                              call('Connection from %s', '111.222.333.444'),
                                              call('Terminated by Ctrl-C'),
                                              call('Leaving GDB server')])
        self.assertEqual(self.rs.logger.info.call_count, 10)


    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_EOS(self, mock_handler, mock_select, mock_socket):
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = EndOfSession("")
        mock_handler.return_value = Mock(mon=None, spec=GdbHandler)
        mock_select.side_effect = [(1,0,0), (1,0,0), (1,0,0)]
        self.assertEqual(self.rs.serve(), 0)
        self.rs.logger.info.assert_has_calls([call('Listening on port %s for gdb connection', 2000),
                                              call('Connection from %s', '111.222.333.444'),
                                              call('End of session'),
                                              call('Leaving GDB server')])
        self.assertEqual(self.rs.logger.info.call_count,7)

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_releases_probe_without_session(self, mock_handler, mock_select, mock_socket):
        # a session that never started (e.g., debugWIRE not active) ends without stop_debugging,
        # but the probe is released all the same (dw-link signs off)
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = EndOfSession("")
        mock_handler.return_value = Mock(mon=Mock(is_debugger_active=Mock(return_value=False)), spec=GdbHandler)
        mock_select.side_effect = [(1,0,0), (1,0,0), (1,0,0)]
        self.assertEqual(self.rs.serve(), 0)
        self.rs.avrdebugger.stop_debugging.assert_not_called()
        self.rs.avrdebugger.release.assert_called_once_with()

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_SIGTERM_before_gdb_connects(self, mock_handler, mock_socket):
        # an IDE ends the server while it still waits for GDB: no session has started, the interface
        # was never activated, so nothing is to be stopped (on JTAG, the OCDEN cleanup locked up a
        # PICkit 4 with the CMSIS-DAP v2 firmware); the probe is released all the same
        self.set_up()
        mock_socket.return_value.accept.side_effect = TerminationRequest()
        self.assertEqual(self.rs.serve(), 0)
        mock_handler.assert_not_called()
        self.rs.avrdebugger.stop_debugging.assert_not_called()
        self.rs.avrdebugger.release.assert_called_once_with()
        self.rs.gdb_socket.close.assert_called_once() #pylint: disable=no-member

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_probe_gone(self, mock_handler, mock_select, mock_socket):
        # an error outside the packet handlers, e.g. the probe unplugged while events are polled
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_handler.return_value = Mock(mon=None, spec=GdbHandler)
        mock_handler.return_value.poll_events.side_effect = OSError(19, "No such device")
        mock_select.side_effect = [(0,0,0), (0,0,0)]
        self.assertEqual(self.rs.serve(), 1)
        self.rs.logger.critical.assert_called_once()
        self.assertEqual(self.rs.logger.critical.call_args[0][0], "Forced exit: %s")
        self.assertIn("No such device", str(self.rs.logger.critical.call_args[0][1]))


    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('builtins.print')
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_KI(self, mock_handler, mock_select, mock_socket, mock_print):
        self.set_up()
        mock_socket.return_value.accept.return_value = (Mock(close=Mock()), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = KeyboardInterrupt("")
        mock_handler.return_value = Mock(mon=ACTIVE(), spec=GdbHandler)
        mock_select.side_effect = [(1,0,0), (1,0,0), (1,0,0)]
        self.rs.logger.getEffectiveLevel.return_value = logging.CRITICAL
        self.assertEqual(self.rs.serve(), 1)
        mock_print.assert_has_calls([call('Listening on port 2000 for gdb connection')])
        self.rs.avrdebugger.stop_debugging.assert_called_once()
        self.rs.gdb_socket.close.assert_called_once() #pylint: disable=no-member
        self.rs.connection.close.assert_called_once() #pylint: disable=no-member

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    @patch('pyavrocd.server.select.select')
    @patch('pyavrocd.server.GdbHandler')
    def test_serve_frees_port_before_cleanup(self, mock_handler, mock_select, mock_socket):
        # the cleanup can take seconds after a failure: the port is freed before it
        self.set_up()
        order = []
        mock_socket.return_value.close.side_effect = lambda: order.append('port')
        mock_socket.return_value.accept.return_value = (Mock(), '111.222.333.444')
        mock_socket.return_value.accept.return_value[0].recv.side_effect = TerminationRequest()
        mock_handler.return_value = Mock(mon=ACTIVE(), spec=GdbHandler)
        mock_select.side_effect = [(1,0,0)]
        self.rs.avrdebugger.stop_debugging.side_effect = lambda **_kw: order.append('stop')
        self.rs.avrdebugger.release.side_effect = lambda: order.append('release')
        self.assertEqual(self.rs.serve(), 0)
        self.assertEqual(order, ['port', 'stop', 'release'])

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.socket.socket')
    def test_listen_waits_for_port(self, mock_socket):
        # a server that is still ending holds the port: wait, warn once, then listen
        self.set_up()
        in_use = OSError(errno.EADDRINUSE, "Address already in use")
        mock_socket.return_value.bind.side_effect = [in_use, in_use, None]
        self.assertIs(self.rs._listen(), mock_socket.return_value)
        self.assertEqual(mock_socket.return_value.bind.call_count, 3)
        self.assertEqual(mock_socket.return_value.close.call_count, 2)  # the two failed attempts
        mock_socket.return_value.listen.assert_called_once_with(1)
        self.rs.logger.warning.assert_called_once()

    @patch('pyavrocd.server.time.sleep',Mock())
    @patch('pyavrocd.server.time.monotonic', Mock(side_effect=itertools.count(step=5)))
    @patch('pyavrocd.server.socket.socket')
    def test_listen_gives_up(self, mock_socket):
        self.set_up()
        mock_socket.return_value.bind.side_effect = OSError(errno.EADDRINUSE, "Address already in use")
        self.assertIsNone(self.rs._listen())
        self.rs.logger.critical.assert_any_call("Port %d is still in use, perhaps by another GDB server", 2000)

    @patch('pyavrocd.server.socket.socket')
    def test_listen_other_error(self, mock_socket):
        # only a port in use is waited for
        self.set_up()
        mock_socket.return_value.bind.side_effect = OSError(errno.EACCES, "Permission denied")
        with self.assertRaises(OSError):
            self.rs._listen()
        self.rs.logger.warning.assert_not_called()

    def test_port_in_use_windows(self):
        # Windows reports a port held by another listener as WSAEACCES under SO_REUSEADDR; elsewhere,
        # EACCES is a privileged port, which is not waited for
        windows = PermissionError(errno.EACCES, "An attempt was made to access a socket in a way forbidden")
        windows.winerror = 10013
        self.assertTrue(port_in_use(windows))
        self.assertTrue(port_in_use(OSError(errno.EADDRINUSE, "Address already in use")))
        self.assertFalse(port_in_use(PermissionError(errno.EACCES, "Permission denied")))

    @patch('pyavrocd.server.signal.signal',Mock())
    @patch('pyavrocd.server.socket.socket')
    def test_serve_port_stays_in_use(self, mock_socket):
        self.set_up()
        with patch.object(self.rs, '_listen', return_value=None):
            self.assertEqual(self.rs.serve(), 1)
        self.rs.avrdebugger.stop_debugging.assert_not_called()
        self.rs.avrdebugger.release.assert_called_once_with()
        mock_socket.assert_not_called()

    @staticmethod
    def free_port() -> int:
        """A port nobody listens on"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]

    def test_listen_real_port(self):
        # with real sockets: another server's listener blocks the port, and once it is closed,
        # _listen gets the port. The other server is an older PyAvrOCD, which set SO_REUSEADDR
        # on Windows as well, or this one. On Windows, two sockets with SO_REUSEADDR share the port.
        for older in (True, False):
            with self.subTest(older=older):
                self.set_up()
                self.rs.port = self.free_port()
                if older:
                    other = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    other.bind(("127.0.0.1", self.rs.port))
                    other.listen(1)
                else:
                    other = self.rs._listen()
                timer = threading.Timer(1.0, other.close)
                timer.start()
                try:
                    started = time.monotonic()
                    sock = self.rs._listen()
                    self.assertIsNotNone(sock)
                    self.assertGreaterEqual(time.monotonic() - started, 0.9)
                    sock.close()
                finally:
                    timer.cancel()
                    timer.join()
                    other.close()
                self.rs.logger.warning.assert_called_once()

    def test_listen_after_time_wait(self):
        # a connection that the server closed first stays in TIME_WAIT on the GDB port: the next
        # server must get the port at once all the same
        self.set_up()
        self.rs.port = self.free_port()
        listener = self.rs._listen()
        client = socket.create_connection(("127.0.0.1", self.rs.port))
        conn, _ = listener.accept()
        conn.close()                    # the server side closes first: its end goes to TIME_WAIT
        client.recv(1)                  # the FIN arrives
        client.close()
        listener.close()
        started = time.monotonic()
        sock = self.rs._listen()
        self.assertIsNotNone(sock)
        sock.close()
        self.assertLess(time.monotonic() - started, 0.4)
        self.rs.logger.warning.assert_not_called()
