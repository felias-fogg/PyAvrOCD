# Changelog

## 2.4.0

- **Changed:**
  - `--comm-speed` (`-C`) takes decimal values. For the Microchip debug probes, it is still an upper limit in kbps (default 750); for SerialUPDI, it is the baud rate in kbaud (default 115.2, allowed 0.6 to 230.4).
- **Added:**
  - SerialUPDI adapters as debug probes for UPDI MCUs. Without `-t`, the only serial port is taken for a UPDI target when no probe is on USB, as it is taken for dw-link (debugWIRE) and the JTAGICE mkI (JTAG); with more than one, `-u` names it. Based on the on-chip debugger knowledge of avr-absurd (MIT license). Tested with ATtiny1616, ATtiny3226, ATmega4808, AVR128DA28, AVR128DB28, AVR64DD28, AVR64DU28, AVR64EA28, and AVR16EB28.
  - A warning at the start of a debugging session on AVR SD and AVR LA MCUs, which have not been tested yet.

## 2.3.0

- **Changed:**
  - `--svdexport` and `--outdated-elf` are no longer listed by `--help`. Both still work; they are meant for the IDE integration (`--arduino-ide` sets `--outdated-elf refuse`).
- **Added:**
  - Experimental support for MPLAB PICkit 5 and MPLAB Basic using the alternative CMSIS-DAP v2 firmware.
  - `--mode avr|mplab` and `monitor mode [avr|mplab]` switch a PICkit 4 or Snap between MPLAB mode and AVR mode, as avrdude's `-x mode=avr|mplab` does. With `--mode avr`, the session starts after the switch.
  - `keep` as a value of `--debugwire` and `--mode` (and of the monitor commands, where it changes nothing), so that an option given later on the command line can undo an earlier one, e.g., one implied by `--arduino-ide`.
  - Python 3.15, now that hidapi 0.16.0 has wheels for it, also for Windows.
- **Fixed:**
  - "Address already in use" when a debug session was started while the previous PyAvrOCD was still ending, which after a failure can take seconds. The ending server now frees the GDB port first, and a starting one waits up to 15 s for the port.
  - AVR Dragon: after a session with Microchip Studio, the Dragon hung at the next power cycle of the target until it was replugged. PyAvrOCD now sets the probe's reset behavior after sign-off explicitly instead of relying on its power-up default, which Studio changes and the Dragon keeps.
  - When PyAvrOCD ended before GDB had connected, it still cleaned up the debug session on the target. On JTAG, this entered and left programming mode on an interface that had never been activated, which locked up a PICkit 4 with the CMSIS-DAP v2 firmware. Now only a session that has started is stopped.

## 2.2.0 (03-Dec-2026)

- **Changed:**
  - The SVD files travel as one archive in the package; the device files no longer carry the SVD data. The executable shrinks from 11.7 to 4.7 MB.
  - Bitfields whose bits are not contiguous (e.g., WDP in WDTCSR) are split into contiguous pieces in the SVD files (WDP2_0, WDP3) instead of overlapping other bitfields.
- **Added:**
  - `--svdexport <folder>` and `monitor svdexport <folder>` write the SVD files of all MCUs into a folder, e.g., for an IDE. The PyPI installation now has them, too.
- **Fixed:**
  - JTAG with MPLAB Snap (and presumably PICkit 4): the session end no longer hangs or ends fatally when a software breakpoint is still in flash.
  - Hanging debug probes no longer block PyAvrOCD. After 10 s it reports "The debug probe stopped responding" and ends the session.

## 2.1.0 (26-Nov-2026)

- **Changed:**
  - `--arduino-ide` now also stands for `--outdated-elf refuse` (see below).
  - `-m all` now includes the new fuse options `bootend` and `oscfreq`.
  - When the Arduino IDE starts PyAvrOCD with dw-link, the server listens after 0.7 s instead of 5.3 s. It used to wait 5 s for a JTAGICE mkII or AVR Dragon.
  - Single-stepping is faster: about 12 ms per step instead of 20 ms (84 instead of 50 steps per second, measured on an AVR64DD32 with nEDBG). Log calls no longer read the PC for their arguments when debug logging is off.
- **Added:**
  - On JTAG targets, watchpoints, also called data breakpoints, are now supported. Either one 2-byte or two 1-byte variables. They eat into the set of available hardware breakpoints.
  - New option `--outdated-elf warn|refuse` (default: `warn`). If source files named in the ELF file's line tables have changed after the ELF file was built, PyAvrOCD warns or refuses to start. The Arduino IDE debugs the binary of the last *Verify* or *Upload* and does not compile when *Debug* is clicked.
  - If the ELF file is specified, then the target mentioned in the ELF file is compared with the device specified by the `--device` option. If there is a mismatch, debugging is refused.
  - New fuse options `-m bootend` and `-m oscfreq` for UPDI targets (tinyAVR 0/1/2, megaAVR 0, AVR Dx, Ex, Sx; `oscfreq` also Lx):
    - `bootend` sets BOOTEND or BOOTSIZE so that the application section starts where the vector table of the program given with `--elf-file` is.
    - `oscfreq` selects the 16 or the 20 MHz oscillator (FREQSEL or OSCHFFRQ in OSCCFG) that `--F_CPU` requires, if `-F` is given and the frequency can be derived from only one of the two. For 2 MHz, which both give, and for tuned, overclocked or external clocks, the fuse is left as it is.
    - A fuse is written only if its value differs; the other bits of the fuse byte are kept.
  - The device files carry `bootend_base`/`bootend_unit` and `oscfreq_base`/`oscfreq_mask`/`oscfreq_16mhz`/`oscfreq_20mhz`, generated from the ATDF files by `harvest.py` (the BOOTEND/BOOTSIZE unit from the data sheets).
- **Fixed:**
  - dw-link: after a single step from a location with a software breakpoint, GDB could be shown the registers from before the step, and a register written at the breakpoint could be lost. The register cache is now written back before the instruction is executed in the debugger.
  - Programs built for a UPDI chip whose BOOTEND/BOOTSIZE fuse did not match where the program is linked (e.g., MegaCoreX without bootloader on an Arduino Uno WiFi Rev2 that had been uploaded to with the official megaAVR core) ran until the first interrupt and then hung. With `-m bootend`, which the Arduino cores enable through `-m all`, the fuse is set accordingly (issue #21).

## 2.0.0 (16-Nov-2026)

- **Changed**:
  - This release introduces a breaking change. The dw-link debugger is now expected to speak a variant of the JTAGICE mkII (AVR067) protocol, instead of GDB RSP. This means working with dw-link is now more consistent because the entire debugging logic is handled by PyAvrOCD.
  - Probe discovery has been adapted.
  - Unknown options are now tolerated and marked as an error in the log.
  - The **SVD** folder has been moved from pyavrocd-utils to the root folder of the tools package.
- **Added:**
  - PyAvrOCD can now speak with the AVR Dragon, AVR JTAGICE mkII, and AVR JTAG ICE (the very first one)
  - New option: `--power-cycle-command` for specifying a command to power cycle externally (mainly for running the e2e tests) and
  - New option:`--min-version` which checks that PyAvrOCD has at least this version (mainly for use in IDEs)
  - New option: `--arduino-ide` that splices in all options necessary for the Arduino IDE 2 (including those to be added in the future).
- **Fixed:**
  - When single-stepping on UPDI targets after setting the PC explicitly to a location with a software breakpoint works now.
  - Terminating signals (SIGTERM and SIGINT) will not any longer interrupt transactions of the probe.

## 1.7.0 (12-Oct-2026)

- **Fixed:**
     - The stand-alone `pyavrocd` archives for Linux carried only the executable and could not start. The packing script removed `pyavrocd-util`, which was right while *staticx* turned the build into a single file, but since 1.6.0 the Linux builds are `onedir` and need that directory.
     - The SVD files were missing from the Linux packages, so the peripheral register view of the IDE had nothing to read there. They are now part of every package.
- **Changed:**
     - The binaries ask less of the system again. Linux x86_64 and aarch64 require GLIBC 2.35 instead of 2.38, which covers Debian 12, Ubuntu 22.04 and Raspberry Pi OS bookworm once more; macOS arm64 requires 11.0 and Intel macOS 10.15, instead of 14 in both cases. For macOS this took building *libusb* from source in the workflow, because a Homebrew bottle is built for the runner's own macOS and raised the deployment target of the whole bundle.
     - What a build demands of the system is now measured from the binaries themselves during the release workflow, compared against a ceiling that fails the build if it is exceeded, and written into the `package.json` of the Arduino tool package as `systemBaseline`.
     - The Linux binaries are stripped, which takes some 15 MB off each 64-bit package.
     - Every release now runs a real debug session on each platform -- avr-gdb through PyAvrOCD into simavr, including `load`, a breakpoint and reading a variable -- instead of only starting the binary once.
     - The i686 Linux client is built by the release workflow in a 32-bit Debian container instead of a local virtual machine.
     - simavr is now built for 32-bit Windows as well, because the old Java-based Arduino IDE downloads the 32-bit package whatever the machine. The simavr archives also no longer carry their development files, which saves about 3.7 MB per package.
     - The device descriptions now state where their data comes from and under which license. Dependencies are declared in groups, so installing the server no longer pulls in the documentation generator and the linting tools.

## 1.6.1 (23-Sep-2026)

- **Fixed:**
     - On UPDI targets, a chip erase deleted the EEPROM although EESAVE was managed. On these MCUs, EESAVE is active high (1 = EEPROM is retained) and a fuse value only takes effect after a reset, which is now taken care of. Since the debug-enabled cores start PyAvrOCD with `--manage all`, this hit everybody who enabled `monitor erasebeforeload`.
     - The test for a dirty program counter on ATmega48 and ATmega88 erases the chip twice and thereby deleted the EEPROM. If EESAVE is managed, it is now programmed temporarily for the duration of the test.
     - Writing the 16-bit registers `ADC0.WINLT` and `ADC0.WINHT` with `monitor ioregister` lost the low byte on the modern AVRs. In contrast to all other peripherals, a write to the high byte of these registers transfers the TEMP register into the low byte, even when the write comes from the debugger (see the notes in `docs/UPDI-notes.md`).
     - The error message about a value that does not fit into an I/O register field said "cannot be store".
- **Changed:**
     - The end-to-end test specification now covers the modern MCUs and boards, and `rune2e.py` checks that every clock frequency a device offers is described by its core.
     - Unit test coverage is now at 91%, with `monitor.py` and `xavr8target.py` fully covered.

## 1.6.0 (21-Sep-2026)

- **Fixed:**
     - Using *staticx* on PyAvrOCD did more harm than good. In fact, PyAvrOCD generated under Ubuntu 24.04 did crash under Ubuntu 26.04 when using staticx, but worked perfectly without it. For this reason, it has been removed from the build process.
     - Extended remote mode has now been implemented as specified in the GDB documentation (see https://pyavrocd.io/persistent/).
- **Added:**
     - New option `--once`: Even when in extended remote mode, terminate on `disconnect` or `detach`.
- **Changed:**
     - The e2e test suite has been refactored to use multiple YAML files instead of Python files with dict declarations.

## 1.5.8 (06-August-2026)

- **Fixed**:
     - When using dw-link, the annoying `[ERROR] None` message before disconnecting has been eliminated.
     - avr-gdb 17.2.1 has been replaced by avr-gdb 17.2.2, which does not crash on Ubuntu 24.04 anymore. The problem was most probably caused because 17.2.1 was cross-compiled on Ubuntu 22.04.

## 1.5.7 (04-August-2026)

- **Changed:**

     - The option `--reboot-tool` can now be given without specifying an MCU, which implies that after the reboot PyAvrOCD will immediately terminate.
     - Handling of extra arguments for simavr has changed. Now each single part has to be passed as one extra argument (see example in 'Supported Debuggers and Simulators'). For this reason, the option is now called `--xarg` and not `--xargs`.
     - All Linux PyAvrOCD binaries are now created as `onefile` and, with the help of the *staticx* Python script, are turned into static executables, avoiding (hopefully) library versioning problems. Windows and macOS are still `onedir` because Windows thinks onefile apps are a virus and macOS applies quarantine attributes to libs embedded in a zip file.
     - Binaries for ARM32 are also now generated by the CI workflow (arm6l and statically linked).
     - Calling simavr from Python has been changed to avoid using the shell (which might create problems) and to pipe the output to the debug UI.

     **Added**:

     - PyAvrOCD, simavr, and AVR-GDB binaries for i686-linux have been added.

### 1.5.6 (27-July-2026)

- **Added**:
  - Moved to (patched version) of AVR-GDB 17.2.1, which fixes the incompatibility with non-memory-map clients such as dw-link
  - Binaries for ARM32 have been added (using my Raspi 3)
  -  `monitor exit`: Disconnects from the debug tool, but leaves the connection open and exits after 1 second, so that GDB can close the connection; even if not, the GDB server will eventually exit anyway.

- **Fixed**:
  - Caught the strange error `KeyError(4)` from mEDBG when no target is connected. Now ending the session gracefully with an EndOfSession exception so that the debug probe is not blocked.


### 1.5.5 (07-July-2026)

- **Changed**:
     - Simavr version 1.8

### 1.5.4 (02-July-2026)

- **Added:**
     - PlatformIO manifest
     - `monitor disconnect` command, which disconnects from the debug tool (before we get shut down by the IDE)
- **Fixed:**
     - If pyavrocd is called with `--debugwire disable` on a non-debugWIRE target, the program is now terminated instead of waiting for a connection.


### 1.5.3

- was an experimental pre-release

### 1.5.2 (21-June-2026)

- **Added:**
     - If the io-reg expression in an `monitor ioregister` command denotes a unique bitfield, then the potentional values and their description are printed if present in the SVD file.

### 1.5.1 (01-June-2026)

- **Added:**
     - New monitor command `ioregister`. If one additional argument is given, it will be matched against the I/O register names (using wildcard matching), and the matched registers and their values will be printed. If a unique register is addressed, then the bitfields (if any) are printed as well. If the expression matches a unique bitfield in a register, this will be printed. If two arguments are given, then the second should be an integer value, which is stored in the unique register or bitfield referred to by the first argument.
     - The addsvd.py utility has been added in `deviceinfo`. This utility reads an SVD file and adds it as a Python data structure to the corresponding device file in `deviceinfo.devices`.  This has to be called after harvest.py.
- **Changed:**
     -  `sram_masked_read` and `sram_masked_write` are moved to xavrdebug, so that they can be used in the monitor command.
- **Fixed:**
     - Read/write masking did not work because the ronly/wonly lists were set before the `device_info` was read.

### 1.5.0 (30-May-2026)

- was yanked since the announced functionality did not work


### 1.4.0 (23-May-2026)

- **Goal reached:**
     - All e2e tests work on the AVR Dx/Ex CNANO boards and the DIP chips. There were 2 glitches (see test-problems.md, which seem not to be mine, though).

- **Added**:
     - Support for the Dx and Ex series was added (SVD, device files).
- **Fixed:**
     - Now we check for `-mrelax` in every line recorded by a producer in the ELF file in order not to miss any of those. Before, only those lines with 'GNU C' in them were tested.


### 1.3.2 (19-May-2026)

- **Fixed:**
     - You can now debug sketches on UPDI targets when a bootloader has been installed (but this bootloader will be cleared).
     - A 'blank' page with all 0xFF can now overwrite an existing page, making it possible to load a sketch written for a UPDI bootloader and delete the bootloader, as mentioned in the case above.


### 1.3.1 (19-May-2026)

- **Added:**
     - New command-line option `--elf-file`. The specified ELF file is checked for having been compiled with `-mrelax`. If so, debugging is refused.


### 1.3.0 (09-May-2026)

- **Added:**
     - Support for the modern ATtiny series 0, 1, 2
- **Fixed:**
     - Added some wait interval of 0.5 seconds (minimum that worked was 0.3) after a switch to debug mode that followed clearing lockbits (and memory).  Otherwise, an `AVR8_FAILURE_PDI_TIMEOUT: PDI physical timed out` was thrown.

### 1.2.3 (07-May-2026)

- **Fixed:**
     - The option `--comm-speed` does now have a default value of 750 kbps. The user supplied value is only an upper limit and should be used with care. Apparently, anything strictly above 1/40 of the MCU clock is safe. Values that are too low can lead to breakpoint and single-step skidding!
- **Changed:**
     - Default value for F_CPU is again 1 MHz.
     - Documentation for `--F_CPU` and -`-comm-speed` has been adapted.

- **Removed:**
     - Setting AVR8_OPT_RUN_TIMERS has been removed from `setup_debug_session` for UPDI targets, because timers are always frozen when stopped.

### 1.2.2

- Has been yanked because the correction of the default value of the UPDI communication speed was wrong.

### 1.2.1 (05-May-2026)

- **Added:**
     - Speedup of range stepping by recognizing step-over commands. The recognition is a bit tricky based on a behavior pattern of the RSP commands. This means that we do not single-step any longer into functions. This speeds up all one-line loops with function calls immensely!
- **Fixed:**
     - JTAG targets: Breakpoints were not removed at exit because the change to debug mode led to a silent error
     - JTAG targets: MCUs were held in RESET when OCDEN is unprogrammed because programming mode was never left. It will now, meaning that detaching from OCD throws an error (which is caught).
     - All targets: MCUs were held in stop mode when exiting because the CPU was stopped before breakpoint cleaning. Now the CPU is resumed after breakpoints have been cleared.
     - The temporary hardware breakpoint management got confused when 0 temporary breakpoints (for range stepping) were requested leading to very slow range stepping afterwards. This has been fixed.
     - Hardware breakpoints will not survive a RESET, which had been ignored. So, all hardware breakpoints are now deallocated when GDB requests a breakpoint removal. This makes sure that they are always set again before starting program execution.
     - Because of an ATmega808 sample, the wait interval after writing to USER_ROW had to be extended to 70 ms.
- **Changed**:
     - The default MCU clock frequency is now 8 MHz. This gives us a default UPDI communication speed of 450 kHz, which is safe for ordinary cases. It had turned out that 400 kHz on 20 MHz MCUs is **too slow**, leading to single-step and breakpoint skidding.


### 1.2.0 (20-Apr-2026)

- **Fixed:**
     - In `set_one_register_handler` in `handler.py`, there were two errors when setting a single register. First, there was no conversion to strings, and second, the register numbers can be a single hex digits.
     - Now, `sram_masked_read` and `sram_masked_write` will read from registers/write to registers when the address is < `iooffset`. This means that for targets with general registers in the SRAM area below `iooffset` (i.e., 0x20), there is a consistent source and destination for memory transfers created by the debugger.
     - EEPROM read/write works now after deleting the erroneous subtraction of the EEPROM segment start address in `eeprom_read/write` in the memory module.
     - USER_ROW write works now correctly after eliminating the page-alignment in the `write` method of  `XNvmAccessProviderCmsisDapUpdi`, *and* a short wait of 20 ms was introduced in `usig_write` in `XAvrDebugger`.
     - The monitor option `erasebeforeload` behaved strangely. All possible `None` values in `set_default_state` in `Monitor` are now normalized to `bool` in order to avoid the problem of testing them later for True and False.
     - Computation of bad_pc_mask had to change in `_check_stuck_at_one_pc` (`XAvrDebugger`) in order to account for flash memory sizes that are different from powers of two.
     - The PC mask computation had to change in avr-gdb as well. Now it is version 17.1.4.
     - Attaching to a running MCU did not work for JTAG targets. Had to disable the `_manage_fuses` method in this case.
- **Added:**
     - UPDI functionality
     - Erasing a locked MCU (is different from doing it for dw or JTAG)
     - New option `-C` / `--comm-speed` meant for UPDI and PDI communication speed.
     - New attributes in `XAvrDebugger`: `_sregaddr`, `_iooffset`, `_nolock`
     - Since `activate_physical` in case of UPDI does not return a device id which contains the signature bytes, we use the special method `read_device_id()` from `nvmupdi` inside `_activate_interface`. This should have been handled either in the avr8target class or the nvm class!
     - Since for UPDI targets, registers are not the first 32 SRAM bytes for UPDI, register reading is now performed by reading the entire register file once into a cache and then accessing single registers from the cache in `XAvrDebugger`
     - Updates are also written to this cache, which, if changed, will be written back immediately before a run or step on EDBG level is performed (also in `XAvrDebugger`)
     - New methods in `XAvrDebugger`: `register_read` and `register_write`
     - USER_ROW read/write
     - `Timers run` is not a possible option for (U)PDI targets anymore.
- **Changed:**
     - Only the relevant fuses are checked in `_manage_fuses`
     - Instead of a constant SREGADDR and using 0x20 as a constant (when addressing I/Os), there now methods `get_sregaddr()` and `get_iooffset()` in `XAvrDebugger`
     - In `_filter_unsafe_instruction` and `_sim_two_word_instr`, implicit (target address < `_iooffset`) and in the register read/write methods in `GdbHandler`, register reads and writes are now made explicit.
     - In `xnvmmegajtag` and `xnvmupdi`, `erase_chip` has been restructured concerning `EESAVE`.
     - Default for `erasebeforeload`: disabled for dw and updi, enabled for jtag
     - Default for `readbeforewrite`: enabled for dw and updi, disabled for jtag

### 1.1.2 (10-Feb-2026)

- **Fixed:**
     - Recognition of ATtiny48/88 did not work as advertised, but now it does again.

### 1.1.1 (09-Feb-2026)

- **Fixed:**
     - The included avr-gdb executables for macOS still contained  non-system dynamically linked libraries. This has been remedied by uninstalling some homwbrew packages on the GitHub runners before building GDB.

### 1.1.0 (07-Feb-2026)

- **Fixed:**
     - Adaptation of `--debugwire` handling in dwlink.py
     - Added "https://" to `webbrowse`r call so that webhelp (option `-H`) works with Python versions <3.14
     - avr-gdb 17.1.1 had a strange bug resulting from my patch to mask out non-zero bits, which resulted in the fact that you could not inspect SRAM anymore. In version 17.1.2, masking is strictly restricted to the point when return addresses are fetched from the stack.
- **Added:**
     - Added option `--attach`: Try to reattach to an MCU that is in debug mode. This will automatically set `onlywhenloaded` to `disable`.
     - Added option `--skip-signature-verification`: Only for internal purposes
     - Added type annotations for the PyAvrOCD package and checked everything with mypy
     - Distinguishing ATiny2313 from ATtiny2313A by probing GIMSK. This is necessary because the OCD register addresses differ and may otherwise lead to strange errors.
     - Added many entries to the list of possible alternative chip signatures that the Microchip MCUs sometimes use.
- **Changed:**
     - `stop_debugging` in `XAvrDebug` will now also stop the debugging process for debugWIRE (it used to be `dw_disable`)
     - The `atexit` monitor command now has the options `leave` and `stay`,  and applies to all targets. This has become necessary because of the `--attach` option. For debugWIRE, the default is `stay`, for all others `leave`.
     - `start_debugging` reorganised so that for JTAG targets one does not necessarily have to switch to prog_mode.
     - `_post_processing_after_start` has been renamed to `_manage_fuses`. It will only be called if `OCDEN` is not activated, which one notes when `avr.protocol.stop` fails
- **Removed:**
     - `dw_disable` in `XAvrDebug` has been removed
     - Termination code in all classes fixed: `__del__` is not used any longer



### 1.0.0 (24-Jan-2026)

- Final e2e test on ATmega162 successful
- In general, the system appears very stable, so it is time to declare that the system has reached production level

### 0.22.0 (22-Jan-2026)

- **Goal reached:**
     - The e2e tests are now successful on all MCUs I have on my desk, which covers almost all ATTinyCore, MiniCore, MightyCore, MegaCore, and MajorCore MCUs. It is soon time to publish v1.0.0! But before we do that, PyAvrOCD will be tested as part of Mighty-/Mega-/MajorCore (also on different platforms).
- **Fixed:**
     - The change in 0.21.0 to deactivate and activate the physical led to problems when running the e2e tests on the combination ATmega2560 and Atmel-ICE. After a while, the chip did not respond any more over JTAG. For this reason, I changed that back. PICkit4 and ATmega32 now work like a charm! So, I have no idea what caused the initial problem.
     - Unused PC bits are now masked inside xavrdebug.
     - The option value for `monitor load` is changed from `noinitialload` to its default value when the MCU needs to be erased before debugging can start.
     - Two fixes in avr-gdb:
          - Unused bits in return addresses are masked out in GDB
          - When local variables on the stack used between more then 63 but less than 256 bytes, backtracing failed
- **Removed:**
     - The special case method `_check_atmega16` is not needed anymore.
     - The monitor option `NoXML`has been removed because we have now the CLI option `--memory-map-disable` .
     - The `reset` call during initialization in `_check_stuck_at_one_pc` has been removed. This means that in principle one could re-attach.
- **Changed:**
     - The option value `onlycaching`has been changed to `noinitialload`.
     - The stuck-at-1 PC bit routine has been simplified because of a fix submitted to GDB. Unused bits in return addresses are now masked out in GDB.
- **Added**:
     - Non-zero unused PC bit are now stored in `dbg.bad_pc_bit_mask` .
     - This bit is added when setting hardware breakpoints in `xavrdebug` and when calling `run_to` in `xavrdebug`. The complement is used to mask out the bit in `program_counter_read` in `xavrdebug`.
     - New CLI option `--memory-map-disable` for testing purposes.
     - The patched avr-gdb 1.17 version is now made available through my  GitHub repo avr-gdb.



### 0.21.0 (07-Jan-2026)

- **Fixed:**
     - After the change to the timer mode (0.20.0), it became necessary to change the timer monitor command so that no reset is issued when one only queries the state. In addition, one will now also get a message that the MCU has been reset when timer mode is changed.
     - The LiveTests had a problem when single-stepping: The status register was queried before the MCU had stopped (although _wait_for_break had returned). This happened only for the JTAGICE3, PowerDebugger, and Atmel-ICE. Changing in _wait_for_break to polling (`use_events_for_run_stop_state = False`) mitigated the problem.
     - For the combination PICkit4 and ATmega32, it is necessary to 'deactivate' and 'activate the physical' when switching between debug and program mode.  So, this is now done in general.
     - It was also necessary to introduce some decoupling time between running the test scripts when using PICkit4: 2.5 secs
     - In dw-link in the `connection_lost` method, the os._exit(0) call will now always be made, terminating the entire process when the serial connection is lost.
     - In server.py, in the `__del__` method, the `time.sleep(0.5)` will only be done on non-Windows machines because Windows chokes on this call.
     - An annoying error message about `Nonetype` not having the attribute `mon` when shutting down has been eliminated in the same `__del__` method.
- **Added:**
     - A new field in the `monitor info`  describing the connected debugger.
     - The manual now contains a link to a udev rules file that can be downloaded and installed.
     - Now the option `--debugwire` can also be used. The option `enable` will silently invoke `monitor debugwire enable` after the connection to GDB is established. The option `disable` will try to disable debugwire mode and exit immediately (without waiting for a connection to GDB). The new xavrdebugger method `cold_dw_disable` does this.
     - New CLI option `--reboot-debugger`. Will reboot before a connection is established. Note that this can take up to 10 seconds (PICkit4).
- **Changed:**
     - `stop_debugging` runs gracefully (not spitting out error messages) when debugging is stopped.
     - The error message about udev rules is now only given when a debugger is connected via USB, but cannot be reached as a HID device.
     - Instead of referring to an installation command, the Linux user is asked to download a rule file that needs to be installed manually.
     - Refactored `startup` to simplify the logic and to make testing easier.
- **Removed**:
     - The option `--install-udev-rules` has been removed. I trust that Linux users are able to download and install a udev rules file manually, and they probably feel much more confident when doing it this way.
     - Method `poll_gdb_input` has been removed because it is not used anywhere. The original purpose is now served by synchronising Ctrl-C with the command flow in the RSP server.




### 0.20.0 (27-Dec-2025):

- **Changed**:
     - We now allow Python 3.14 since the hidapi package has apparently been built under Windows.
     - CI workflows use Python 3.14
     - In CI workflow `release.yml`, we run pyavrocd with `-V` and `-d ? -t ?`
     - The initial single step in range stepping has been eliminated because GDB oversteps breakpoints using a single-step command anyway.
     - In the manual, the quickstart guides for each IDE have been joined.
     - The protocol for switching between debug mode and programming has been simplified. Simply attach/detach for debugging mode and enter_progmode/leave_progmode for programming mode. I have no idea why I did not try this in the first place.

- **Fixed**:

  - After loading and after changing the timer mode, a new AVR8 method called `reactivate` is called. This method deactivates and reactivates the physical in order to set the timer mode (I have no idea why this is necessary, but it works).
  - In order to set the initial value for timer mode according to the command-line argument, a further parameter for XAvrDebugger is defined (`timers_run`), which is used when calling the `setup_debug_session` method in `xavr8target.py`.
  - CTRL-C is now brought into synchronization with the packet flow in order to allow interruption of heavy single-stepping. Works perfectly.
  - When accessing the DWDR in simulating a two-word instruction, an INVALID ADDRESS error was raised. This is nothing that is likely to happen ever, but it is now caught, an error is logged, and debugging can continue.

- **Added**:

     - New method `reactivate`  in `xavr8target` (for each target).

     - New integration sketches: `range_dw.ino`, `range_jtag.ino`, `sleepwalk.ino`, `break.c`
     - New header file in integration directory: `irqpin.h`
     -


### 0.19.0 (17-Dec-2025)

- **Changed**:
     - PyAvrOCD from this version on requires that dw-link attach the version number to its initial response string 'dw-link' with a version >= 6.0.0. This is required so that one can be sure that the 'manage' requests from PyAcrOCD (e.g., `nodwen`) are indeed honored by dw-link.

- **Added**:
  - The `dwlink` module sends all provided monitor value arguments as qRcmd packets to dw-link.

  - The `dwlink` module sends all non-managed fuses to dw-link.

  - New (hidden) command line option: `--dw-link-baud`. It can be used to specify a different baud value for communication with dw-link.

- **Removed**:
     - `device` files with a debugging interface other than debugWIRE and JTAG only.
     - The `monitor speed` command (for dw-link use only) has been removed. One can still recompile dw-link with a higher communication speed limit.
     - The Arduino AVR Boards core fork has been removed from the list of 'debug-enabled' cores in order to avoid confusion for people who use both, and also to avoid unclear support relationships. Functionality is not affected because there are always other cores that can take the role, e.g., MiniCore, MegaCore, and ATTinyCore. The only uncovered MCU is the 32U4, for which a separate core will be created.
     - The methods `_eesave_set_and_save` and `_eesave_restore` have been removed from the class `XAvrDebugger`. Their use in order to protect EEPROM content when doing a chip erase in order to clear the lockbits was unfortunately useless. When lockbits are set, you cannot change fuses!
     - The 's', 'S', 'c', and 'C' packets have been removed from GdbHandler because the 'vCont' packets fill this place.



### 0.18.1 (02-Dec-2025)

- **Fixed:**
     - Unfortunately, Windows command lines cannot be parsed with the Python module `shlex`, which led to the problem that `simavr` could not be started under Windows. Now, the `-s` option expects the path to a program (without any arguments). If extra arguments to `simavr` are necessary, one has to use the new `-x` option.
     - On Linux, the simavr executables use dynamic libraries. They have now been added. This also means that the path to access the executable had to be adapted.
     - Not `simavr.protocol` but `simavr.upload.protocol` needs to be set to a strange name to signal the user that `Simulator (simavr)` is not a regular programmer.

### 0.18.0 (30-Nov-2025)

- **Added:**
     - `simavr` has been added to the binary tools. With that, one can now start the simulator by using the "virtual programmer" simavr when starting the debugging process. This looks strange but it appeared to be the only straightforward way of starting simavr without using `pyavrcod.options`. Using `pyavrocd.options` still works and can be used to start simavr with extra arguments.

### 0.17.1 (24-Nov-2025)

- **Added:**
     - More unit tests
     - 32-bit Windows version (meaning, we do not have to explain that one
          has to re-install when working on a 64-bit Windows system, sigh!)

### 0.17.0 (20-Nov-2025)

- **Added:**
     - Support for `simavr` (needs to be built from source or downloaded from PIO repo) and an explanation of how to use it in the documentation: Simply use the `-s` option with `simavr` as the program name. In this case, no connection to a hardware debug probe is made, and simavr is invoked. After termination of simavr, PyAvrOCD is also immediately terminated.
     - New option `-F` for the F_CPU value. Needed for simavr and as a default value for `-D`.
     - New unit tests: Borrow HWBP0 and -F option
     - Meaningful error message in `_activate_interface` when debugWIRE could not be entered despite seemingly successful power-cycling.
- **Changed:**
     - Increased sleep time after powering up from 0.1 to  0.2 seconds.
     - Changed name for no program in `-s` option from `noop` to `nop`.

### 0.16.5 (05-Nov-2025)

- **Fixed:**
     - The SVD files contained FUSEs and LOCKBITs, but not SP and SREG. For some reason, a wrong version of atdf2svd was invoked, and the option value was misspelled. Perhaps there should be a unit test here as well.
     - It could happen that when lazy loading (with X-records), another record is received before the timeout in the server loop calls for finalizing the load operation. Now, we catch that by checking whether a non-X record is received while lazy loading.
- **Added:**
     - The command `monitor load onlycache` will disable flashing when loading. It is useful when one can use ordinary programming for debugWIRE targets, e.g., when using the Xplained-Mini boards. This will disable flashing in the `flash_pages` method. The switch is disabled after the initial load and changed to read-before-write.
     - Three debug-enabled cores:
          - ArduinoCore-avr-debug-enabled: the usual classic Arduino boards,
          - ATTinyCore-debug-enabled (2.0.0-dev): all classic ATtinys with the brand-new core
          - avr-xminis-debug-enabled: Looks like a debug-enabled core of the ATmel Xplained core, but it is really MiniCore stripped down, making working with it very easy.
     - A remark in the installation guide on how to make binaries on macOS executable when they have been downloaded with a browser.

- **Changed**:
     - Handling of the 'timeout' record (`_set_binary_memory_finalize`) is now moved inside the try/except construct in order to be able to catch exceptions. In other words, it is now a 'normal' command.
     - Added `switch_to_debmode` and `switch_to_progmode` to xavrdebug.py so that we are not forced to call `self.dbg.device.avr.switch_to...`.


### 0.16.4 (02-Nov-2025)

- **Fixed:**
     - On an ATmega328P XPlained Mini, I sometimes got errors when activating the physical interface: "AVR8_FAILURE_CLOCK_ERROR: Failure when increasing communication clock rate". If this error occurs, we now simply retry. This appears to work smoothly.
     - Captured "Cannot open HID" exception when trying to connect to a busy debug probe in main.py
- **Added:**
     - Added 'borrow_hwbp0' in hardwarebp.py: Borrow the temporary HWBP. If HWBP0 is not used, used only by range-stepping, or one can move the HWBP to another slot, we simply return  None (and the HWBP0 can be used implicitly using run_to). Otherwise, we return the address of the blocking BP, which then has to be changed into a SWBP in order to free HWBP0.
     - 'Sleep walking' in breakandexec.py: Instead of skipping a SLEEP instruction when single-stepping, we now place a hardware breakpoint after the SLEEP instruction, which is 'borrowed' (see above).
     - Added the possibility in the integration tests to compile pure C/C++ programs that do not depend on the Arduino framework.
     - Added tags for scripts and MCUs. All MCU tags must be mentioned in the list of script tags for the test to be included.
     - Added a keyword $SUCCESS_IF for test scripts in order to terminate a test prematurely (when something is not implemented) based on the output of the previous command.
     - New integration test: cblink (a C program implementing a blinky).
     - New integration test: measure (a C++ program to measure supply voltage).
     - Added timers script (used to be part of monitor script)

- **Changed:**
     - In the `platform.txt`  files, I changed from setting a temporary breakpoint in `setup` to breaking just after starting `main`. The main reason is that setup is not always defined, sometimes it is ambiguous, and when one tries to disambiguating by mentioning the source file, then it is again wrong when optimization for debug is disabled. Finally, when debugging on USB-MCUs, the enumeration times out. So, in summary, it seems more robust to stop in main, although the user may not have seen that before.
     - Refactored the integration tests. Now we have two modules and the test driver.  Everything is now in the `integration` folder below `tests`.
     - Changed monitor script so that it can now be used for non-Arduino targets as well.
     - Changed 'hardware debugger' to 'debug probe' in the documentation, which seems to be the more common term.

- **Removed:**
     - Removed paragraph about "Single-stepping SLEEP instructions" in the limitations doc.



### 0.16.3 (15-Oct-2025)

- **Fixed:**
   - SVD and device files freshly generated, now with read-only registers
   - During startup, we handle now situations with more than one connected tool and requiring the connection to a third one. It used to fail silently after trying to connect to dw-link. Now, a critical error message is printed without trying to connect to dw-link.
- **Changed:**
   - The `svd` folder is now located in pyavrocd-util.

### 0.16.2 (13-Oct-2025)

- **Fixed:**
  - In livetests.py:
       - Some internal data structures were referenced, which had changed (hardware breakpoint structures). Now tests work again.
  - In integration_tests.py:
       - Because JTAG MCUs have four instead of one hardware breakpoints, the breakpoint integration test did not work. Now we have an extra test for JTAG MCUs.
       - Because we use the original Arduino platform for compiling the ATmega32U4 sketch, we needed to lower the amount of flash used by PROGMEM.
       - On the ATmega32U4, the location specification 'setup' (for setting the initial temporary breakpoint) is ambiguous. For this reason, we have to specify 'blink.ino:setup'. This should be done in general in the all board.txt file for the Arduino!
       - Along the same line, in the oop_script, `list setup` led to a long output and waited for interaction. Here oop.ino:setup helped as well.
       - In the isr_script, for the ATmega32U4, we stop one step earlier already in the interrupt dispatch table. However, fortunately, the string `__vectors` appears also after the additional `next` command. So, I only had to delete the word `in`  in order to make it a test for JTAG and debugWIRE targets alike.
  - In xnvmmegajtag.py
        - In `read` and `write`, the wrong EEPROM memory mode was selected when in debugging mode.

- **Added:**
  - For ATmega128(a), the breakpoint mode is now hardware-only and cannot be changed.

- **Changed**:
  - The release assets now contain the PyAvrOCD version number.

### 0.16.1 (07-Oct-2025)

- **Fixed:**
  - The folders pyavrocd-util were empty and therefore not included in commits. For this reason, the packer script ignored them and the dummy 32-bit archives were not produced. Now these folders contain a copy of the read.me file and are uploaded as well.

### 0.16.0 (07-Oct-2025)

- **Changed:**
  - It turned out that the binary files are too big for the gh-pages. At least, they disappeared after a while. For this reason, the binary executables are now all distributed using GitHub's release mechanism, which permits arbitrarily large files. This means that the archives in the releases have to respect the structure of being in the `tools` directory. And it also implies that the 'stub' archives for the 32-bit architectures should be included. The workflow has been adapted.

### 0.15.0 (06-Oct-2025)

- This is the first 'official' pre-release with a somewhat working CI/CD workflow.

### 0.14.3 (04-Oct-2025)

- **Added:**
  - New tests:
    - test_xnvmmegaavrjtag.py
    - new tests in test_xavrdebugger.py
- **Removed**:
  - `start`/`stop` have been removed from the xmvm* modules because this is handled by xavrdebugger in `start_debugging` and `stop_debugging,` and was not used anyway.

### 0.14.2 (02-Oct-2025)

- **Added:**
  - New tests:
    - test_dwlink.py
    - test_main.py
  - CI on GitHub: PyLint and PyTest with automatic deployment of CI badges.
- **Changed:**
  - All console output of dwlink now goes to `stdout`. Before, there was a mix of `stdout` and `stderr`. With that, all console output of pyavrocd is now going to `stdout`.
  - Moved a few files and the `atdf` folder into extras and integrated `pytest.ini` and `.pylintrc` into `pyproject.toml`.

### 0.14.1 (30-Sep-2025)

- **Added:**
  - Tests for HardwareBP
  - Additional tests for BreakAndExec, because of the new single-stepping method:
    - test\_breakandexec\_classify.py
    - test\_breakandexec\_filter.py

- **Changed:**
  - Signal changed for not enough breakpoints: SIGABRT -> SIGSYS. This means SIGABRT is now only used for Fatal Error.
  - Signal changed for "executable not loaded": SIGILL -> SIGSEGV. This means that SIGILL is now used exclusively for instructions, from which we cannot continue.

### 0.14.0 (28-Sep-2025)

- **Fixed:**
  - Using the temporary HWBP for safe single-stepping had the problem that one might miss a BP in an interrupt routine. Accounting for that by reassigning the HWBP to a SWBP had the implication that one increases flash wear and makes safe single-stepping impossible when running with HWBP-only under dW. For this reason, filter_safe_instructions has been introduced (see below), and single-stepping using the HWBP has been removed (see below).
- **Added:**
  - `ronly_registers` have been added in the device files.
  - `sram_masked_write` writes only to unmasked bates (i.e., those that are not read-only).
  - New class HardwareBP that allows us to manage hardware breakpoints in a similar way as software breakpoints, i.e., by using the break address only.
  - New method filter_unsafe_instructions: Identifies instructions that modify or read SREG and simulates them. This does not include PUSH/POP and CALL/RET/RETI
  - Check for trouble in single-stepping: If the stack pointer is below SRAM_START, and a stack operation is attempted, then stop execution with a SIGBUS signal, which will be caught on the GdbHandler level.
  - If SRAM > 64k or architecture != avr8, a fatal error is raised in filter_unsafe_instructions.This is mainly a reminder to myself.
  - Entries in the readthedocs documentation: Limitations, Contributing, Code of Conduct.
- **Changed:**
  - `update_breakpoints` has been changed significantly (and is much smaller now). Now, only the most recently introduced breakpoint that has no SW/HW BP allocated yet will allocate the temporary HWBP 0. This is forced by unallocating HWBP 0 (the respective BP will later allocate an SWBP)
  - All internal methods in BreakAndExec have been prefixed with an underscore.
  - `RspServer` got its own module `server`
  - `HardwareBP` got its own module `hardwarebp`
- **Removed:**
  - Safe stepping using the temporary HWBP.


### 0.13.5 (15-Sep-2025)

- **Added:**
  - Installed mkdocs in order to provide a nice UI for the documentation.
  - `eesave` and `noeesave` are now values for the `--manage` option. If the EESAVE fuse is managed, EEPROM will be preserved when chip erase operations are necessary.
  - Setting EESAVE temporarily has been added to `_check_atmega48_and_88`  in xavrdebugger.py.
  - Made note in the documentation that some install methods are not yet implemented.
- **Changed:**
  - The official name and the GitHub repo name have changed to PyAvrOCD. This does not make it easier to pronounce, but it shows better what it is about.


### 0.13.4 (12-Sep-2025)

- **Added:**
  - A somewhat convoluted procedure for recognizing the bad apples among the ATmega48/88 has been added to xavrdebug.py. ATmega48 and 88 with stuck-at-1 bits in their program counter (and other issues) are now identified before the DWEN fuse is programmed. This means that they will not be bricked!
- **Removed:**
  - The option `--allow-potentially-bricking-actions` has been removed because it is not needed any longer.

### 0.13.3 (11-Sep-2025)

- **Fixed:**
  - livetests.py: Also cater now for the case that sram_start can be 0x200. Until then, only the cases 0x60 and 0x100 were considered, which broke the step test.
  - isr.ino: In this test sketch, a lot of interrupts are raised that may stop the printing process, a problem that came up before. I increased the waiting time and increased the communication speed so that the test could be passed. I had this before!
  - breakandexec.py: sim_two_words needed to be adapted so that it can be used for interrupt-safe single-stepping. The isr.ino test works now, but the implementation should be tested in the upper part of memory (maybe a special LiveTest?).
  - main.py: Now, a CTRL-C will stop the server so that we terminate with an error code.
  - xavrdebug.py: A special test for ATmega16 has been introduced for testing whether it is a non-A version, which has a stuck-at-1-bit. Interestingly, this only shows when looking at return addresses on the stack, but not when reading the PC through the debugger.
- **Added:**
  - A `sim2word_jmphigh.ino` test sketch that checks whether single-stepping (by simulation) over two-word instructions works even in the high part of flash memory
  - A `fuses.ino` test sketch has been added to the integration tests, testing fuses, lockbits, and signature loading.
  - Added test "(the pagetoflash is not blank or memory has not been erased before loading)" before programming a flash page and before verifying it. This speeds up the  `sim2word_jmphigh.ino`  test sketch.


### 0.13.2 (07-Sep-2025)

- **Fixed:**
  - nvmmegajtag.py: EEPROM is saved when JTAG 'chip erase' is performed. This is done by temporarily programming the `EESAVE` fuse. Without it, one could not load the EEPROM in an ELF file when `EESAVE` was not programmed.
  - memory.py: For fuses and lock bits, an error log message is printed when trying to access these memory areas. However, we fail silently, i.e., loading will nevertheless be successful. This kind of handling of these areas will avoid problems during debugging (by fuse or lock bits), but it will nonetheless allow debugging programs that contain such data.
- **Added:**
  - When adding #include <signature.h> to your file, the signature of the MCU you provided at compilation time is added to the ELF file. The GDB server compares this to the device specified when starting the server, and loading will fail if there is a mismatch.
  - harvest.py: `eesave_base` and `_mask` is harvested.
  - `eeprom.ino` sketch has been added to the test suite.
  - The `ledsignal.h` header has been added to the test suite that provides blinking/error signaling in a uniform way. This needs to be added by a soft link to every sketch that wants to use it.


### 0.13.1 (04-Sep-2025)

- **Fixed:**
  - memory.py: In `flash_pages`, flash page reading before writing is only done when requested and we do not have erase-before-load!
  - memory.py: In `flash_pages`, the test on a blank page before flash page erase is only done when the page has actually been read.
  - memory.py: `eeprom_read` and `eeprom_write` moved from avrdebugger to memory.py because only at this place do we know whether we are in programming or debugging mode. And this is important to pass that on to the read/write routines in the nvm modules so that they can pick the right memory type.
  - xnvmmegaavrjtag.py: `erase_page` did not have the progmode parameter and did not switch between progmode and debmode.
  - xnvmmegaavrjtag.py: Added missing `erase_chip` method.
  - handler.py: `self.bp.cleanup_breakpoints` has been moved from `_vflash_done_handler` to `_vflash_erase_handler`.
  - handler.py: In `_vflash_erase_handler` the chip `erase` has been added (provided `is_erase_before_load` is True)
  - test_memory.py: Added `self.mem.mon.is_read_before_write.return_value = True` and `self.mem.mon.is_erase_before_load.return_value = False` to `test_flash_pages...`.
  - test_gdbhandler.py: Imported `options` function from `main.py` and used that to pass the `args` argument to GdbHandler.
  - test_xavrdebugger.py: Added the two new clock parameters to the class creation call.
  - test_monitorcommand.py: Imported `options` as above; wrong test with empty second string in `dispatch`.
  - livetests.py: In `_live_test_load` a "virtual timeout" via `self.handler.dispatch(None, None)`  had to be added so that the simulated load will be terminated with flashing the last pending record (see `lazy_loading` added in 0.9.6).
  - livetests.py: Four tests cannot be run on JTAG megaAVRs because reading from flash in debugging mode filters out the breakpoints.

- **Added:**
  - Now you can use one-character abbreviations of the option values for the monitor options on the command line, e.g., `--timers f` instead of `--timers freeze`. Since you can abbreviate command-line options anyway, `--ti f` also works.
- **Changed:**
  - The response from `monitor reset` when the debugger is not active has been changed to "Debugger is not enabled".


### 0.13.0 (26-Aug-2025)

- **Fixed:**
  - The Arduino IDE 2 was killing the server using SIGTERM without giving it a chance to clean up. Unfortunately, catching the signal did not help because the tool was apparently already disconnected somehow. We now capture both the SIGTERM signal and a disconnect from GDB, setting `self._terminate` to `True`, which ends the loop in the `server` method of `RspServer` and provides us a chance to terminate the GDB server cleanly.
  - Address translation in memory.py assumed that all addresses have only 16 bits and that all digits before the 16-bit address are a memory segment identifier. That does not work with flash memory larger than 64k, though. So, this has been adapted. All addresses not starting with an '8' are taken literally. The '8' addresses are SRAM, EEPROM, etc.
- **Added:**
  - New option `-P`/`--prog-clock` for setting the JTAG programming clock frequency in kHz.
  - New option `-D`/`--debug-clock` for setting the JTAG debugging clock frequency in kHz (should be at most a quarter of the MCU clock frequency).
  - These two options are now set in the MightyCore/MegaCore board files according to the MCU speed.
  - Two new monitor options: `monitor atexit leavedebugwire` and `monitor atexit stayindebugwire`, where the second is the default. The first one is useful when one has an embedded debugger.
  - Two new monitor options: `monitor erasebeforeload enable` and `disable`. The first one is the default; however, it does not affect debugWIRE targets, because we can only erase page by page. Disabling it might be helpful for MightyCore and MegaCore in order to protect the bootloader, which offers some functionality.
  - All monitor commands that change state can now be used as command-line options. For example, one can specify `--timers=freeze` on the command line.
  - We now also accept the `-f` option and ignore everything about it. This option is not shown in the 'usage' text (because it is suppressed).
  - In order to safeguard the user against debugging non-A ATmega48/88, pyavrocd refuses to debug any such non-A/P device. If an A-device (e.g., ATmega88A) is specified, a warning message is given that it is necessary to specify `--allow-potentially-bricking-actions` on the command line or in the `pyavrocd.options` file.  The option itself is not displayed in the help text since it would clutter the help text too much.
- **Changed:**
  - `monitor onlyloaded` was changed to `monitor onlywhenloaded`
  - Since we now also deal with the `-f` option needed for the openOCD invocation by cortex-debug, we no longer tolerate unknown options.
  - Because printing the possible choices for option values looked very ugly, the help text now states that the choices can be asked for by using a '?'.  The help text looks very tidy now.
- **Removed:**
     - The `-g/--gede` option has been removed because `-s` also gives its functionality.
     - The `-M/--monitor` option has been removed because now all state-changing monitor commands can be used as command-line options.


### 0.12.0 (26-Aug-2025)

- **Added:**
  - `-M`/`--monitor` command line option can now be used to set monitor default option in the command line, e.g., `-M v:e` will enable verification after load.
  - With a @-prefix to a file name, one can now request to read further command-line options from a file. If the file does not exist, the @-argument is simply ignored. This can, for example, be used to override options set by the IDE when a fixed name, such as `debug.opt`, is used.
  - A new method in `handler` for telling the user that power-down has been sensed, and a new parameter in power cycle methods to pass this message method down to where it will be called.

### 0.11.1 (21-Aug-2025)

- **Fixed:**
  - ATmega88 and ATmega48 (without P or A suffix) act very strangely (and we are not talking about non-genuine chips here!):
    - The DWEN fuse of ATmega48 cannot be programmed through the SPI module of pyedbglib.
    - If one does that with avrdude, the chip cannot be accessed anymore from avrdude, although programming the fuse alone should not pose a problem.
    - One cannot recover with the debugWIRE recovery method of avrdude, which usually simply disables debugWIRE.
    - If the fuse can be changed, as in the case of ATmega88, one cannot unprogram the fuse after having noticed that the chip has a stuck-at-1-bit in the program counter. Again, even avrdude fails.
    - The only recovery methods for both chips are through dw-link or high-voltage programming.
    - For these reasons, debugging these chips is refused by pyavrocd (except when the dw-link debugger is used).
    - Note: This will require a change in MiniCore (distinguish between the A and the non-A chips)

  - The existing tests had to be adapted to the refactored code.
    - test_breakandexec: everything OK
    - test_debugwire: needs to be redesigned and integrated into test_xavrdebugger
    - test_gdbhandler: test_send_power_cycle_*** moved to test_xavrdebugger, added programming_mode as attribute to mock object self.gh.mem.
    - test_memory: test_memory_map - adapted, test_readmem_sram_masked_register -- value for programming_mode needs to be False !
    - test_monitorcommand: _timersfreeze is now False, _verify is now False, _fastload has been renamed to _read_before_write, remains True for debugWIRE
    - test_xavr8target: osccal register; fixed in source - not sram address, but 'ioreg' address
    - test_xavrdebug:
      - had to remove `setup_config` from `__init__` in xnvmdebugwire. This is now done in `start_debugging` in xavrdebug!
      - New tests for: start_debugging, stop_debugging, _post_process_afetr_start,


### 0.11.0 (21-Aug-2025)

- **Fixed:**
  - The root cause of the annoying problem noted in version 0.10.0 has now been found, and a kludge to solve the issue has been implemented. SNAP and PICkit4 simply do not implement the protocol as described in the EDBG manual. For this reason, `switch_to_progmode` and `switch_to_debmode` have been implemented for the device-specific parts of `avr8target`, which uses a restart of the debugging session: `detach`/`deactivate_physical`/`activate_physical`/`enter_progmode` when switching to programming mode. This is followed by `leave_progmode`, if one wants to enter debugging mode. In the debugWIRE specific part, these are simply no-ops.
  - debugWIRE loading did not work any longer because the `prog_mode` argument in the read nvm method was not present. Now it has been added.

- **Added:**

  - `erase_page` and `erase_chip` in the nvm classes. If they cannot be effective, they return False.
  - Extensive warning messages concerning fuse management.

- **Changed**:

  - Flash programming has been adapted to the new regime

  - New monitor default value: *Verify after load* is now off, because it significantly slows down JTAG loading.

  - New monitor default value:  *read-before-write* is now the default only for debugWIRE. For JTAG, it is a real slowdown.

  - New monitor default value: Timers now run freely when execution is stopped because that is the more natural thing for an embedded system.


### 0.10.1 (17-Aug-2025)

- **Fixed:**
  - Since megaAVRs make a difference between FLASH_PAGE (during programming) and SPM (during debugging), I added an optional parameter to the read routines in avrdebugger and nvmmegajtag `prog_mode`. While flashing the program, it is true; otherwise, it is false. Seems to do the trick.

### 0.10.0 (15-Aug-2025)

- **Fixed:**
  - One can now enter debugging even when OCDEN was not set. This is now done when connecting.
- **Added:**
  - Option value `all` for `-v` if the full RSP communication should be displayed during debugging.
  - New option `-f`/`--fuse`, which can be used to specify which fuses shall be managed by the GDB server. So, if you want to have automated changes of DWEN, OCDEN, BOOTRST, and automatic clearance of the lockbits, you need to specify `-f all`.
- **Changed:**
  - Reorganized the initialization process completely. Now all of it takes place in `XAvrDebugger`. All classes have `init` methods that set up the data structure, but do not contain code to initialize anything in the debugging tool (or such code is not inherited). The `start_debugging` method in `XAvrDebugger` does all the heavy lifting (including calls to special code for debugWIRE and JTAG/Mega).

- **Note:**
  - Memory type for access to flash is not set to MEMTYPE_SPM as it should be
  - While the Atmel debugger all work, SNAP and PICkit4 choke. There is some problem with memory access, I believe.


### 0.9.7 (12-Aug-2025)

- **Added:**
  - The first part of integrating JTAG in xmvmegaavrjtag.py (basically the stuff I added for debugwire), xavr8target.py, jtagtarget.py (first steps and starting and stopping JTAG), and in xavrdebugger.py is working. I can now enter debugging mode on an Xplained324pb board!
  - Added code to revert to debugging mode while flashing a program, enabling the erasure of a single page when using the read-before-write strategy. It turns out that this strategy is now no longer dominant, so defaults should probably be dependent on the debugging interface.
  - New memory areas and methods to access them have been integrated.

### 0.9.6 (10-Aug-2025)

- **Added:**
  - The attribute `lazy_loading` is added to the class `Memory`. It will be set to `True` by the first X-record concerning flash memory, and it is used to leave excess memory unprogrammed in each step (in `flash_pages`). If, in the end, the server times out not receiving any new records, then it will send an empty packet to the handler, which will be taken as an indication that now flashing should be finalised, i.e., setting `lazy_loading` to `False` again, calling `flash_pages` a last time, and disabling prog mode. This provides a reasonable solution for loading executables in clients without XML support.

### 0.9.5 (10-Aug-2025)

- **Added:**
  - Some dynamic info messages when flashing large files

### 0.9.4 (09-Aug-2025)

- **Fixed:**
  - Binary load with X-records broke when a ':' appeared in the binary string. This showed only when the GDB version did not support XML (usually Windows GDB clients).
  - With the large receive buffer of 16k, the binary load did not work because of the GDB timeouts. For this reason, the buffer was scaled back to 1k. Loading when expat is present is as fast as before. But without it, it is less than optimal because a large number of pages have to be written twice. Maybe one should use the same strategy as in dw-link.
- **Added:**
  - `enter_/leave_prog_mode` in `flash_pages` in class `Memory`
  - constant `RECEIVE_BUFFER` in handler.py
  - some info messages concerning housekeeping/attaching/activating
  - try/exception in stop_debugging
  - local loggers in xavr8target and xnvmdebugwire
- **Changed**:
  - Logger names have been adapted to Python naming
  - Renamed `AvrGdbRspServer` to `RspServer`

### 0.9.3 (09-Aug-2025)

- **Added**:
  - `self.dbg.housekeeper.end_session` in disable in class DebugWIRE
    in the end. I am not sure whether this helps, but it is the right
    way to do! One now has only to protect the calls in
    `stop_debugging`
  - `self.spidevice.isp.enter_progmode()` before reading `device_id`
    in `enable`
  -  `self.dbg.housekeeper.start_session()` after
       read_target_voltage because this function explicitly ends a
       session
  - Methods in XAVR8Target for handling JTAG. They look very similar
      to the debugwire ones. Maybe refactoring later?
- **Changed:**
	- Changed pylint rules globally and removed a number of pylint exceptions from the sources
  - Split up the main function
- **Removed**:
	- Check whether there is a connection to the OCD in set/clear
    breakpoint. This test muddied the water since the real error
    message "not connected to OCD" by `continue` or `step` was not printed
  - Clear software_breakpoints in `__del__` of server removed because this is done in `stop_debugging` anyways.

### 0.9.2 (08-Aug-2025)

- **Fixed:**
  - Fixed all broken unit tests

- **Added:**
  - Ran tests on ATmega168PB and, unsurprisingly, the chip does not present any problem



### 0.9.1 (08-Aug-2025)

- **Fixed:**
  - Omissions and errors patched in ATDF files (read README in the atdf folder)

- **Added:**

  - Added option "-i", "--interface" for choosing the debug interface
  - Checking whether the device is compatible with the interface
  - New argument and state variable for XAvrDebugger class: iface
  - New attribute for `GdbHandler`: `_debugger_active`, which will be true if the debugger has been activated (and not deactivated yet).
  - New internal method in `GdbHandler`: `_debugger_is_active()`. Will issue error messages and return False if the debugger is not (yet) active.
  - New internal method in `GdbHandler`: `_send_execution_result_signal(signal)`. Will send a signal when `signal` variable is not none.
  - A reset call after dw on and off
  - Argument to `MonitorCommand`: `iface`
  - Check in `_mon_debugwire` for the right interface
  - Return interface on `monitor info` and give information on whether OCD connection has been established.
  - Added an analysis of the `ocd-rw` attribute usage to the ATDF folder: `OCD-access.md`
  - Added baseAddress patch to `gensvd.py` so that now all registers can be addressed by the GCC addressing scheme in the SVD file.
  - Added a patch to extend the description of a register in the SVD file when it is marked as `ocd-rw=""`.

- **Changed:**
  - Changed the names of the atdf folders to `mega-<version>` and `tiny-<version>` and included them in the repo. In addition added `tiny` and `mega` soft links (so that patches are independent of the concrete version)
  - Refactored pyavrocd.py: all classes now have their own module


### 0.9.0 (27-Jul-2025)

- **Added:**

  - dw-gdbserver version 2.3.2 code from other repo
  - Exception handling for initialising the debugger and the RSP server objects (graceful exit)

  - Device description `atmega328pb.py`
  - New modular documentation about JTAG and UPDI interfaces in addition to debugWIRE
  - Class diagram sketch

- **Changed:**
  - Replaced all occurrences of "dw-gdbserver" and "dwgdbserver" with "pyavrocd".
  - Some cosmetic changes in xnvmdebugwire.py, pyavrocd.py
- **Removed:**
  - Removed argument `user_interaction_callback` from `start` method in `XNvmAccessProviderCmsisDapDebugwire` (because pylint complained about it).
  - Removed arguments `no_hw_dbg_error` and `no_backend_error` to  `AvrGdbRspServer` (and further down in this class) because the server will have been stopped before if one of those turned out to be true. The crucial "libusb" and "udev" information is provided by critical server messages anyway.

### Initial commit (03-Jul-2025)
