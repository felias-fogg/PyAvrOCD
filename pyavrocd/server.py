"""
GDB Server module
"""
from typing import Any

# args, logging
import logging
import signal
import platform
from logging import getLogger
import argparse

# utilities
import errno
import sys
import time

# communication
import socket
import select

# debugger modules

from pyavrocd.handler import GdbHandler, RECEIVE_BUFFER
from pyavrocd.errors import  EndOfSession, TerminationRequest, ProbeNotResponding
from pyavrocd.termination import interrupt
from pyavrocd.backend import DebugBackend

PORT_WAIT : float = 15.0    # s, see RspServer._listen
# errno of a port in use: EADDRINUSE, on Windows WSAEADDRINUSE
ADDRESS_IN_USE : frozenset[int] = frozenset({errno.EADDRINUSE, getattr(errno, 'WSAEADDRINUSE', errno.EADDRINUSE)})
# Windows may report a port in use as WSAEACCES, as it did for SO_REUSEADDR against another
# listener (unit-tests-matrix on windows-latest, 2026-12-20); only as winerror, because on other
# systems EACCES means a privileged port, which never becomes free
WINDOWS_IN_USE : frozenset[int] = frozenset({10013, 10048})     # WSAEACCES, WSAEADDRINUSE

def port_in_use(e : OSError) -> bool:
    """Whether e, raised by bind, says that the port is in use"""
    return e.errno in ADDRESS_IN_USE or getattr(e, 'winerror', None) in WINDOWS_IN_USE

class RspServer():
    """
    This is the GDB RSP server, setting up the connection to the GDB debugger, reading
    and responding, and terminating. The important part is calling the handle_data
    method of the handler.
    """

    def __init__(self, avrdebugger : DebugBackend,
                     devicename : str,
                     args : argparse.Namespace,
                     toolname : str) -> None:
        self.avrdebugger : DebugBackend = avrdebugger
        self.devicename : str = devicename
        self.port : int = args.port
        self.toolname : str = toolname
        self._terminate : bool = False
        self._cleaning_up : bool = False # set when serve() has reached its finally clause
        self.logger : logging.Logger = getLogger("pyavrocd.rspserver")
        self.args : argparse.Namespace = args
        self.connection : socket.socket | None = None
        self.gdb_socket : socket.socket | None = None
        self.address : int | None = None
        self.handler : GdbHandler | None = None

    def _signal_server(self, _signo : int ,_frame : Any) -> None:
        self.logger.info("System requested termination using SIGTERM signal")
        # already terminating, for whatever reason (SIGTERM, detach, dropped connection):
        # do not interrupt the cleanup -- an IDE sends SIGTERM right after the detach
        if self._terminate or self._cleaning_up:
            return
        self._terminate = True
        interrupt(TerminationRequest()) # deferred while a probe transaction is under way

    def _interrupt_server(self, _signo : int ,_frame : Any) -> None:
        if self._cleaning_up:
            self.logger.info("Ctrl-C ignored: cleaning up")
            return
        interrupt(KeyboardInterrupt()) # like the default handler, but deferred as above

    def _listen(self) -> socket.socket | None:
        """
        The listening socket on the GDB port, or None if the port stays in use. SO_REUSEADDR gets
        past connections in TIME_WAIT, but not past another socket listening on the port (measured
        on macOS, 2026-12-19). That is nearly always a PyAvrOCD that is still ending: after a
        failure, its end can take seconds (a SIGTERM waits for the probe command under way, the
        cleanup runs into timeouts), and the IDE may start the next server meanwhile. So wait for
        the port up to PORT_WAIT seconds, longer than the probes' read timeouts. A SIGTERM or
        Ctrl-C ends the waiting, as the handlers are installed already.
        On Windows, SO_REUSEADDR means something else: it lets a second socket bind a port that
        another one listens on, if that one has SO_REUSEADDR as well (measured in the CI,
        2026-12-20), so two servers would share the port. There SO_EXCLUSIVEADDRUSE takes its place.
        """
        deadline : float = time.monotonic() + PORT_WAIT
        waiting : bool = False
        while True:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if sys.platform == "win32":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1) # pylint: disable=no-member
            else:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", self.port))
            except OSError as e:
                sock.close()
                if not port_in_use(e):
                    raise
                if time.monotonic() >= deadline:
                    self.logger.critical("Port %d is still in use, perhaps by another GDB server", self.port)
                    self.logger.critical("End it, or choose another port with -p")
                    return None
                if not waiting:
                    self.logger.warning("Port %d is in use, probably by a PyAvrOCD that is still ending; "
                                            "waiting up to %d seconds", self.port, PORT_WAIT)
                    waiting = True
                time.sleep(0.5)
                continue
            sock.listen(1)
            sock.settimeout(0.5) # necessary in order to allow for Ctrl-C under Windows
            return sock

    def _establish_connection(self) -> socket.socket:
        """
        Establish communication with the GDB client.
        """
        # make sure that this message can be seen
        self.logger.info("Listening on port %s for gdb connection", self.port)
        if self.logger.getEffectiveLevel() not in {logging.DEBUG, logging.INFO}:
            print("Listening on port {} for gdb connection".format(self.port))
        while self.connection is None:
            try:
                if self.gdb_socket:
                    self.connection, self.address = self.gdb_socket.accept()
            except socket.timeout:
                pass
        self.connection.setblocking(False)
        self.logger.info('Connection from %s', self.address)
        return self.connection

    def _handle_communication_drop(self) -> None:
        """
        Reestablish communication or terminate
        """
        if self.connection:
            self.connection.close()
        self.connection = None
        if self.handler and self.handler.extended_remote_mode and not self.args.once:
            self.handler.comsocket = self._establish_connection()
        else:
            self._terminate = True

    def serve(self) -> int:
        """
        Serve away ...
        """
        self.avrdebugger.guard_transactions()
        signal.signal(signal.SIGTERM, self._signal_server)
        signal.signal(signal.SIGINT, self._interrupt_server)
        try:
            self.gdb_socket = self._listen()
            if self.gdb_socket is None:
                return 1
            self.handler = GdbHandler(self._establish_connection(), self.avrdebugger, self.devicename,
                                          self.args, self.toolname)
            while not self._terminate:
                try:
                    assert self.connection, "Connection socket is None"
                    ready = select.select([self.connection], [], [], 0.2)
                    if ready[0]:
                        data : bytes = self.connection.recv(RECEIVE_BUFFER)
                        if len(data) > 0:
                            self.handler.handle_data(data)
                        else:
                            self.logger.info("Connection closed by GDB")
                            self._handle_communication_drop()
                    else:
                        self.handler.handle_data(None)
                    self.handler.poll_events()
                except ConnectionError:
                    self.logger.warning("Connection reset by GDB")
                    self._handle_communication_drop()
            return 0 # termination because of dropped connection
        except EndOfSession: # raised by 'detach' command
            self.logger.info("End of session")
            return 0
        except TerminationRequest: # raised by SIGTERM handler
            return 0
        except KeyboardInterrupt: # caused by user interrupt
            self.logger.info("Terminated by Ctrl-C")
            return 1
        except ProbeNotResponding as e: # see xavrdebugger.limit_hid_reads
            self.logger.critical("%s", e)
            self.logger.critical("Unplug the probe, or the board with the on-board debugger, and plug it in again.")
            self.logger.critical("With an mEDBG on a UPDI target: close the serial monitor "
                                     "before starting the debugger.")
            return 1
        except Exception as e:
            self.logger.critical("Forced exit: %s", e)
            return 1
        finally:
            self._cleaning_up = True
            self.logger.info("Leaving GDB server")
            # Nobody can connect any more: free the port first, not after the cleanup, which can
            # take seconds after a failure -- a server started meanwhile would find it in use.
            if self.gdb_socket:
                self.gdb_socket.close()
                self.logger.info("Socket closed")
            # Only a session that has started needs stopping. A session starts in the handler, at GDB's
            # qSupported; without a handler, GDB has not even connected, and the interface was never
            # activated. Cleaning up there anyway (OCDEN on JTAG: enter and leave programming mode on an
            # inactive interface) locked up a PICkit 4 with the CMSIS-DAP v2 firmware (2026-12-07).
            if self.avrdebugger and self.avrdebugger.is_set_up() and \
                self.handler is not None and self.handler.mon is not None and \
                self.handler.mon.is_debugger_active():
                self.avrdebugger.stop_debugging(leave=self.handler.mon.is_leaveonexit(), graceful=True)
            if self.avrdebugger:
                try:
                    self.avrdebugger.release()
                except Exception as e: # pylint: disable=broad-exception-caught
                    self.logger.debug("Releasing the probe: %s", e)
            # sleep 0.5 second before closing in order to allow the client to close first
            if platform.system() != "Windows":
                time.sleep(0.5) # under Windows, a system exception is raised
            if self.connection:
                self.connection.close()
                self.logger.info("Connection closed")
            self.logger.info("GDB server terminated")

