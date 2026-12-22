# Release Notes

## Release v2.4.0
- **SerialUPDI adapters can be used as debug probes** for all UPDI MCUs. A SerialUPDI adapter is a cheap USB-UART adapter with a Schottky diode between TX and RX. The debugging part is based on what [avr-absurd](https://github.com/feline-felicity/avr-absurd) found out about the on-chip debugger. Tested with members of all UPDI families except AVR SD and AVR LA. If no other debug probe is connected and there is only one serial port, PyAvrOCD uses it for UPDI targets by itself, also in the Arduino IDE. Otherwise, name the port with `-u` (in the Arduino IDE, in a `pyavrocd.options` file in the sketch folder). Do not use adapters with a high-voltage function on MCUs other than tinyAVR 0/1/2 (see [supported debug probes](supported-debuggers.md)).
- **`--comm-speed` (`-C`) accepts decimal values**, e.g., `-C 115.2`. For SerialUPDI, it sets the baud rate in kbaud, between 0.6 and 230.4 (default 115.2).
- **AVR SD and AVR LA MCUs get a warning** at the start of a debugging session, because they have not been tested with PyAvrOCD yet.

## Release v2.3.0
- **PICkit 5 is now supported** (when using the alternative CMSIS-DAP v2 software).
- **PICkit Basic is now supported** (when using the alternative CMSIS-DAP v2 software).
- **PICkit 4 and Snap can be switched to AVR mode by PyAvrOCD**: `--mode avr` does what `avrdude -x mode=avr` does and then starts the session. `--mode mplab` and `monitor mode mplab` switch back.
- **AVR Dragon no longer hangs after a session with Microchip Studio.** Studio leaves a setting behind that made the Dragon hang at the next power cycle of the target until it was replugged. PyAvrOCD now sets the setting back at each sign-on.
- **Ending PyAvrOCD before GDB has connected leaves the target alone.** On JTAG, the cleanup could lock up a PICkit 4 with the CMSIS-DAP v2 firmware.
- **Python 3.15 is supported** for the installation from PyPI.

## Release v2.2.0
- **SVD data has been reorganized** so that it is shipped only once per bundle, inside the Python package as a ZIP file. The size of the executable is reduced from roughly 12 to 4 MB.
- With the above change comes a **new command-line option** `--svdexport <folder>` and a **new monitor command** `monitor svdexport <folder>`. Both will write all SVD files into the specified folder, which can then be used by an IDE.
- **Split bitfields in SVDs are now handled correctly**. This means that in an SVD window and the output of `monitor ioreg`, such bit  fields are not any longer overlapping with other bitfields.
- **Hangs caused by serial I/O while connecting to a debug probe** are now prohibited.
- **Connection to non-responding debug probes will be terminated** instead of waiting indefinitely in an unkillable state.

## Release v2.1.0

- **The Arduino IDE now refuses to debug an outdated program.** If you change the sketch and click *Debug* without *Verify* first, the IDE would debug the previous version. PyAvrOCD now notices this and says so in the gdb-server terminal. Outside the Arduino IDE, it only warns (option `--outdated-elf`).
- **Debugging is refused when there is a target mismatch**:  When the program has been compiled for target that is not identical with the target specified with the `--device` option, debugging is refused.
- **UPDI chips: the fuses that the program dictates are set automatically** (`-m bootend`, `-m oscfreq`, part of `-m all`). BOOTEND/BOOTSIZE is set so that the program's interrupt vector table is where the chip looks for it. This fixes sketches that hung at the first interrupt. The 16/20 MHz oscillator is selected according to `--F_CPU`.
- **Debugging with dw-link starts about 5 seconds faster** in the Arduino IDE.
- **Single-stepping is faster**, about 12 ms instead of 20 ms per step.
- **Data breakpoints** (watchpoints) are now supported on JTAG targets. Either one double byte or two single byte variables are supported.  
- With dw-link, GDB could show outdated register values after a single step from a breakpoint. This is fixed.

## Release v2.0.0

- **dw-link users have to update to dw-link 7.** PyAvrOCD now talks to dw-link using the JTAGICE mkII protocol instead of passing GDB's messages through, and dw-link 6 is no longer supported. dw-link is now an Arduino library: install `dw-link` with the Library Manager and upload the example sketch `dw-link` to the Uno, or flash `dw-link.hex` from the [releases page](https://github.com/felias-fogg/dw-link/releases).
- **The Python package needs Python 3.11 or later**; Python 3.10 reached its end of life in October 2026. The binaries are not affected.
- **New debug probes**: the *AVR JTAGICE mkII* (including clones) and the *AVR Dragon*, for debugWIRE and JTAG targets. Under Windows, they need a WinUSB driver, which can be installed with [Zadig](https://zadig.akeo.ie); the libusb library is now included. On Linux, the [udev rules file](https://pyavrocd.io/99-edbg-debuggers.rules) now covers them as well.
- **And, for historical interest, the very first one**: the *AVR JTAG ICE* (JTAGICE mkI) and its clones on a serial port, for the JTAG MCUs it was made for, with hardware breakpoints only. Microchip Studio 7 no longer supports it.
- The **SVD** folder has been moved from pyavrocd-utils to the root folder of the tools package.
- The discovery of debug probes has been reworked: PyAvrOCD uses any compatible probe as long as it is the only one, and `-t` and `-u` select one otherwise. `-u` now also accepts the end of the USB serial number of a device behind a serial port, e.g., a genuine Arduino Uno running dw-link, which, unlike the port name, does not change when the board is plugged into another USB socket.
- `-D` and `-P` set the JTAG clock of the JTAGICE mkII and the AVR Dragon as well.
- `--reboot-debugger` now works for all debug probes.
- New option `--power-cycle-command`, which runs a command to power-cycle the target when debugWIRE needs it and the probe cannot do it itself. This is mainly for running e2e tests.
- New option `--min-version`, which asserts that PyAvrOCD has at least this version. This option is intended to be used in IDEs.
- New option `--arduino-ide`, which consists of all options common to the Arduino IDE invocation, not containing any invocation-dependent arguments.
- Unknown options will not lead to a critical error with subsequent termination, but are now simply marked as an error in the log.
- A SIGTERM or SIGINT, e.g., from an IDE stopping the debug session, no longer interrupts a probe transaction halfway.
- On UPDI targets, single-stepping after the PC has been set onto a software breakpoint (`jump`, `set $pc`, or an IDE's "set next statement") now executes the instruction there (after the breakpoint has been removed from flash).

## Release v1.7.0

- The binaries run on older systems again: Linux x86_64 and ARM64 need GLIBC 2.35 instead of 2.38, so Debian 12, Ubuntu 22.04 and Raspberry Pi OS bookworm are supported once more. On macOS, the ARM64 binaries need 11.0 (Big Sur) and the Intel binaries 10.15 (Catalina), where both needed 14 (Sonoma) before.
- Every tool package now states what it requires in its `package.json`, under `systemBaseline`, measured from the binaries themselves.
- The SVD files are now part of the Linux packages as well, so the peripheral register view works there too.
- The stand-alone `pyavrocd` archives for Linux were incomplete and would not start. This is fixed.
- The Linux binaries are about 15 MB smaller.
- simavr is now available for 32-bit Windows, for those who still run the old Java-based Arduino IDE.

## Release v1.6.0

- Hopefully, the Linux binaries will be forward-compatible more often now that we are not using *staticx* anymore.
- The *extended remote mode* has now been implemented according to the GDB specifications. For example, after a disconnect, the GDB server will wait for a reconnect.
- A new option `--once` has been added (inspired by the gdbserver option of the same name). it forces termination of the GDB server when the GDB client quits, even when in *extended remote mode*. This is important for situations when PyAvrOCD is used in IDEs.
- Internally, the end-to-end tests have been refactored. Now tests, devices, and cores are specified using YAML files.

## Release v1.5.8

- New avr-gdb (17.2.2) client, which does not crash on Ubuntu 24.04 anymore.

## Release v1.5.7

- Option `--xargs` changed to `--xarg`, which can be used multiple times.
- Option `--reboot-tool` can now be used without specifying an MCU.
- Simavr is now called without using a shell.
- From now on, there will also be executables for i686-linux.

## Release v1.5.6

- Added `monitor exit` command so that the GDB server can be shut down from GDB
- Added microUPDI as a programmer (for modern ATtinys and ATmegas)
- Fixed recognition of unconnected target for microUPDI and added graceful shutdown
- An armv7l (Linux 32-bit ARM) binary is now offered as well compatible with Raspberry Pi 3
- Additionally, PyAvrOCD is now packaged with AVR-GDB 17.2.1, which solves the incompatibility problem with dw-link.

## Release v1.5.5

- The included simavr version has been upgraded from 1.7 to 1.8.

## Release v1.5.4

- Now, PyAvrOCD is also tightly integrated with PlatformIO. It has a PlatformIO manifest, and thanks to the new command `monitor disconnect` , it gracefully terminates when debugging is stopped. The key to making PyAvrOCD available inside PlatformIO is the forked platform:

```
https://github.com/felias-fogg/platform-atmelavr.git
```

## Release v1.5.2

- The `monitor ioregister` command has been extended. Now it will display possible values of a uniquily specified bitfield if the values are specified in the SVD file.
- In addition, a few changes to the documentation have been made, in particular to the debugging section. There is now a hint how display the assembly code of a function and a description of the `monitor ioregister` command.

## Release v1.5.1

- The main addition is the new monitor command: `monitor ioregister <ioreg-expression>` [`<integer>`]. It can be used to inspect and set I/O registers and bitfields in I/O registers.
- SRAM reads and writes initiated by the debugger are now again filtered by write-only and read-only restrictions from the ATDF files.

## Release v1.4.0

- Support for the Dx and Ex series was added (and tested).

## Release v1.3.2

- You can now debug on a UPDI target even when the bootloader option has been set (but the bootloader will be deleted so that it cannot interfere with the debugger).

## Release v1.3.1

- New command-line option `--elf-file`. The specified ELF file is checked for having been compiled with `-mrelax`. If so, debugging is refused.

## Release v1.3.0

- Support for modern ATtinys has been added. Now, you can use SpenceKonde's megaTinyCore (presently using my fork of this package).

## Release v1.2.3

- The default value for`--comm-speed` (UPDI communication speed) is now 750 kbps (as it is for Microchip Studio). Use lower values with care!
- The default MCU clock frequency (F_CPU) is again 1,000,000 Hz

## Release v1.2.2

- Wrong correction of default value for the UPDI communication speed.

## Release v1.2.1

- Added: Range stepping has been accelerated by lifting the step-over functionality to range-stepping when one step-over is recognised. This speeds up range-stepping significantly.
- Fixed: MCUs do now run when debugging has finished
- Fixed: All hardware breakpoints are now deallocated after a breakpoint hit so that no false assumptions are made, which may be caused by a previous RESET, which erased all hardware breakpoints.
- Fixed: Internal temporary breakpoint assignment for range stepping got confused when 0 hardware breakpoints were reserved.
- The wait interval after writing to the USER ROW has been extended to 70 ms (because of an ATmega808, which apparently needed that).
- Changed: The default MCU clock frequency (F_CPU) is now 8,000,000 Hz. This means that the default UPDI baudrate is 450k. This is necessary because for 20 MHz MCUs, 400 kbps is too slow! With 400 kbps, single-step and breakpoint skidding was observed.
- Achievement: All tests are passed on all modern 0-series ATmegas.

## Release v1.2.0

- Added: UPDI targets can now be debugged
- Added: Option `--comm-speed` meant for UPDI and PDI communication speed.
- Changed: `timers run` cannot be set for UPDI targets
- Fixed PC masking when flash memory size is not a power of two in PyAvrOCD as well as in AVR-GDB.
- Fixed: Setting a single register in the RSP handler works now.
- Fixed: Reattaching an MCU did not work for JTAG targets, but is now possible.

## Release v1.1.2

- Fixed: Recognition of  ATtiny48/88 did not work as advertised, but now it does again.

## Release v1.1.1

- Fixed: Removed dependence of non-system dynamic libraries from macOS avr-gdb executables.

## Release v1.1.0

- Fixed a bug in avr-gdb 17.1.1 which made display of SRAM contents in the UI impossible
- Fixed a problem in the webbrowser call so that webhelp (`-H`) also works with Python < 3.14
- `--debugwire enable` and `--debugwire disable` work now with dw-link as well
- Added the option `--attach,` which makes it possible to re-attach to an MCU that is in debugging mode
- In connection with that, the `atexit` monitor command has been generalized from debugWIRE targets to all targets. One can now specify `monitor atexit stay` meaning that when PyAvrOCD is terminated, debugging mode will not be stopped, so that later on one can re-attach.
- An explicit test to distinguish between ATtiny2313 and ATtiny2313, which have the same chip signature but have their OCD register at a different location. This leads to strange errors when one ignores that.
- Added all possible alternative chip signatures MCUs may present when in debugging mode. For instance, an ATmega1284 pretends to be an ATmega1284P when in debugging mode. This became necessary because when re-attaching to an MCU, one cannot switch to programming mode in order to read out the true chip signature, but one must rely on the device ID returned by `activate_physical`.

## Release v1.0.0

- First stable release (covering all classic parts)

## Release v0.22.0

- All e2e tests are passed on all MCUs on my desk using all the different debuggers.
- New way to handle non-zero unused PC bits. If an MCU returns non-zero unused PC bits, these are masked out in PyAvrOCD.
- Non-zero unused bits in return addresses (which disturb line-stepping and backtracing) are now handled with a patch in AVR-GDB. I make the patched version available in the repo [avr-gdb](https://github.com/felias-fogg/avr-gdb), and it is distributed in the debug-enabled packages.
- The option `onlycaching` of the command `monitor load` has been renamed to `noinitialload`

## Release v0.21.0

- New CLI option: `--reboot-debugger` will reboot before starting the debug session (can be slow)
- `--debugwire enable` and `--debugwire disable` are now also possible
- End-to-end tests for ATTinyCore/MiniCore and MightCore finished
- `udev rule` handling changed. `--install-udev-rules` has been removed, and the user is now asked to download and manually copy the rule file instead of relying on a command that has to be prefixed by sudo
- Some small fixes

## Release v0.20.0

- Upgraded to Python 3.14 because HIDAPI is now available as a wheel under Windows for this Python version
- Ctrl-C synchronization with the ordinary GDB packet flow so that interruptions are possible even under heavy single-stepping
- Timer mode issues for JTAG targets has been fixed

## Release v0.19.0

- From this version on, dw-link (if used) is required to send its version number and it will be required to honor the monitor option value commands and the fuse bit manage requests.

- It is now possible to specify a `--dw-link-baud` option (for, e.g., the Xplained boards)

- The `ArduinoCore-avr (1.8.6)` fork has been removed to avoid confusion.

## Release v0.18.1

- Fixed a few `simavr` integration problems.

## Release v0.18.0

- `simavr` has been added to the binary tools. With that, one can now start the simulator by using the "virtual programmer" simavr when starting the debugging process.

## Release v0.17.1

- From now on, releases will also contain a working 32-bit package for Windows.

## Release v0.17.0

- The use of the simulator `simavr` is now supported. If this program is specified with the `-s` option, then the simulator is started with the right options, and no hardware probe will be used. Note that the current version of simavr (1.7) will not work. You can build simavr from source from the main branch of the current repo, however.
- New option `-F` for specifying the CPU clock frequency (in the same way as when specifying it in the compilation process). It will be used to derive a default value for the JTAG debugging frequency and to pass it on to `simavr` if used.

## Release v0.16.5

- The SVD files have been re-generated in order to remove FUSEs and LOCKBITs and add SREG and SP (that was a regression).
- New option value for `monitor load`: `onlycache`. This is helpful when dealing with the Xplained Mini boards. It will load the GDB server cache only instead of flashing the MCU memory. Of course, this only makes sense if you are sure that the program has already been loaded into flash memory. It is not a default setting. You have to activate it by supplying a `pyavrocd.option` file.
- Added three debug-enabled packages: ArduinoCore-avr (1.8.6), ATTinyCore (2.0.0), and Atmel Xplained Mini.

## Release v0.16.4

- On an ATmega328P XPlained Mini, I sometimes got errors when activating the physical interface: "AVR8_FAILURE_CLOCK_ERROR: Failure when increasing communication clock rate". If this error occurs, we now simply retry. This appears to work smoothly.
- Captured "Cannot open HID" exception when trying to connect to a busy debug probe.

- Instead of ignoring SLEEP instructions when single-stepping, we now do "sleep walking", i.e., use the hardware breakpoint to wait for a wake-up after the SLEEP instruction.

- Integration tests now also work for non-Arduino MCUs.

## Release v0.16.3

- Refreshed svd and device files.
- Svd files are now distributed as part of `pyavrocd-util` folder.

## Release v0.16.2

- The assets files names now also contain the PyAvrOCD version number.
- For the ATmega128, the breakpoint mode is now hardware-only and cannot be changed.


## Release v0.16.0

- The tool files are now only distributed as assets in the GitHub release. This means for the Arduino board packages that the tools files needs to be sourced from a new place.

## Release v0.15.0

This is considered a pre-release in order to give people a chance to play around with PyAvrOCD. The following things have changed since the last release of dw-gdbserver:

- Support for JTAG debugging has been added.
- A number of command-line options have been added, and one option has been removed:
    -   `--debug-clock` for setting the JTAG clock frequency for debugging
    -   `--prog-clock` for setting the JTAG clock frequency for programming
    -   `--manage` in order to specify which fuses and lock bits should be managed by the GDB server
    -   and all `monitor` settings can now be used at the command-line, e.g., `--timers freeze`.
    -   Using the notation `@file.ext`, any arguments in the file `file.ext` will be spliced into  the command line. If the file `file.ext` does not exist, no error is raised.
    -   In addition, you can set options in the file `pyavrocd.options` that will override the options on the command line. The trick is that `@pyavrocd.options` is always implicitly added at the end.
    -   The option `-g`/`--gede` has been removed since the effect of this option can be achieved with the `-s` option.
- A few monitor commands have been added or modified:
    -   `atexit`: With this option, one can control whether the debugWIRE mode will be left when the debugging session is terminated.
    -   `erasebeforeload`: With this option, one can control whether flash memory is completely erased before a file is loaded.
     -   Some defaults have been adapted, e.g., `readbeforewrite` is only enabled for debugWIRE targets, because for other targets it is counter-productive.
- The breakpoint management has been redesigned and can now deal with multiple hardware breakpoints (as offered by the JTAG targets).
- Single-stepping has been reworked so that no hardware breakpoint is needed any longer.
- The problematic ATmega48 and 88 are now recognized before an attempt is made to switch them into debugWIRE mode. This helps to avoid "bricking" chips.
- The CI/CD has been enhanced so that we can now see a number of indicators in real-time.
- Executables are now generated on the GitHub hosts, which makes my life much easier.
-  The documentation now uses mkdocs and the readthedocs theme, which looks much better and is more readable, I believe.
