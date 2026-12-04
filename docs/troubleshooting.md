# Troubleshooting

If things do not go according to plan, a first good step is to have a look at the logging output of PyAvrOCD. In the Arduino IDE, you have to select the `gdb-server` console in order to see it. If you spot a log entry marked `[CRITICAL]`, it may tell you already what went wrong.

In general, one can distinguish between problems that prohibit the start of the GDB server and problems appearing while debugging.

## Debugging does not start

For most of the error messages, it should be obvious what to do. However, there are a few messages that look cryptic, and/or a solution is not apparent.

### `Apple could not verify “...” is free of malware that may harm your Mac or compromise your privacy.`

This is an error message you may get under macOS as a popup message. It happens when you download non-notarized executables with a browser or from e-mail, which sets a particular extended attribute. You can remove this extended attribute from the file `FILE` as follows. Afterward, macOS will start these executables without any problems.


```bash
$ xattr -d com.apple.quarantine FILE
```

### `OpenOCD: GDB Server Quit Unexpectedly. See gdb-server output for more details.`

This message appears as a popup message inside Arduino IDE 2. Select the gdb-server console in order to see what has happened. As mentioned above, the log messages marked `[CRITICAL]` will give you a clue as to what went wrong.

### `SERVER CONSOLE DEBUG: onBackendConnect: gdb-server session closed` immediately after session start

This message is *not an error message* of the Arduino IDE 2, but it will be printed when the debug session has come to an end.

If, however, this message is printed immediately after starting debugging below the invocation line of pyavrocd, then it is an indication that PyAvrOCD could not be started. You may want to fall back on [installing the package with pip or pipx](install.md#pypi). It is then possible to copy the binary `pyacrocd` and the utility folder `pyavrocd-util` installed under ~/.local/bin/ to any place where you need them: see the invocation line of pyavrocd in the `gdb-server` console.

If the above message appears after pyavrocd has been started and two or three log lines with an [INFO] marker have been output, then it is an indication that the installed AVR-GDB is not compatible with your platform. Perhaps you can find a compatible AVR-GDB version using your package manager under Linux or using Homebrew when working on  Mac. Another source for Linux and Windows AVR-GDB binaries is [Zak's repository](https://github.com/ZakKemble/avr-gcc-build). It should be possible to copy the new executable to the place where the Arduino IDE 2 expects it, which is the same place where pyavrocd is located (see the invocation line in the `gdb-server` console).

### `No compatible tool discovered`

This could mean that no debug tool is connected, that you specified an incompatible debug probe using the `--tool` option, that the serial line the tool is attached to is busy, or that [you have not yet installed the necessary udev rules under Linux](install.md).

### `More than one compatible tool`

Disconnect all debug probes except for the one you want to use or use the `--tool` or `--usbsn` option to specify the probe to be used. If you are using an IDE, you can use a [configuration file](command-line-options.md#providing-command-line-options-in-configuration-files) to do that.

### `More than one serial port`

If you intend to use dw-link or another serial-port-based debug probe, only one USB serial port can be connected to the host, or you have to specify the port of the probe using the `-u` or `--usbsn` option. If you are using an IDE, you can use a [configuration file](command-line-options.md#providing-command-line-options-in-configuration-files) to do that.

### `No dw-link (version 7 or later) answers on ...`

The serial port named in the message does not belong to a dw-link with version 7 or later. Most likely, the Arduino still runs dw-link 6 or older, which PyAvrOCD 2.0 and later cannot talk to. To update, install the library `dw-link` with the Arduino Library Manager and upload its example sketch `dw-link`, or flash `dw-link.hex` from the [dw-link releases page](https://github.com/felias-fogg/dw-link/releases). It could also be that the board runs a different sketch, or that the `--usbsn` option names the wrong serial port.

### `[Errno 48] Address already in use`

This error can happen after the GDB server was terminated before the debugger. If you are working in a CLI environment, you can start PyAvrOCD with a different port using the `--port` option and tell GDB about the port when connecting with the `target remote` command. However, waiting a few minutes will also resolve the problem.

### `ISP programming failed. Wrong connection or wrong MCU?`

This error message is displayed when, on a debugWIRE target, the DWEN fuse cannot be set because ISP/SPI programming cannot be initiated. It could be a wiring problem, which, in my experience, is the most likely reason. The next likely reason is that it is a wrong MCU. It could also mean that the MCU is not accessible anymore by ISP programming, which can have [many possible causes](limitations.md#debugwire-can-brick-mcus).

### `Debug session not started: debugWIRE not activated by power-cycling. Parasitic power supply?`

DebugWIRE was not activated despite (automatic) power-cycling. Perhaps there is a [parasitic power supply](https://arduino-craft-corner.de/index.php/2022/03/15/parasitic-power-supply/) problem? This happens in particular on Xplained-Mini boards since the board power is not switched when an automatic power cycle is performed. A cure can be to power the application circuit connected to the board through the `IOREF` pin instead of using the `5V`  or `3.3V` pin. If this is not possible, consult the [README file](https://github.com/felias-fogg/XMiniCore#powering-external-circuitry) of XMiniCore.

### `The debug probe stopped responding`

PyAvrOCD waited in vain for an answer from the debug probe. Unplug the probe, or the board with the on-board debugger, and plug it in again. With an mEDBG on a UPDI target, the most likely cause is that the target sends serial output to an open serial monitor while the debug session starts, e.g., right after plugging in or uploading: close the serial monitor before starting the debugger, or wait until the program is quiet.

## Problems while debugging

### Code executes slower or faster than expected

Note that PyAvrOCD by itself does not set any timing-related fuses (`CKDIV8` on classic chips or `FREQSEL` on modern chips). This means before debugging, you need to run `Burn Bootloader` in the Arduino IDE 2 after selecting the right clock settings, or you have to set the timing-related fuses to their desired values by other means.

### Loading code and/or debugging feels sluggish

When using *debugWIRE*, the communication speed is severely limited from the beginning. With Atmel-ICE, the upload speed is roughly one kByte/sec; with the Xplained-Mini boards, it is 0.3 kBytes/sec.  Using the `readbeforewrite` option (which is the default), subsequent uploads may be faster. If the MCU clock frequency is lower than 16 MHz, the upload speed is even slower, and below a clock frequency of 1 MHz, it is no fun at all. Similarly, debugging operations are also somewhat slow.

With *JTAG* and *UPDI* targets, this problem should not happen. For JTAG, the default speed is 1 MHz for programming (`--prog-clock`) and 200 kHz for debugging (`--debug-clock`). However, you can request higher values when starting PyAvrOCD. Programming speed is only limited by the MCU's maximal frequency (and the wiring). Debugging speed should be no more than a quarter of the actual clock frequency of the target MCU. UPDI communication speed is set to 750 kb/s by default (`--comm-speed`). On Dx and Ex series chips, speeds up to 1800 kb/s are possible.  [Refrain from setting speed to 400 kb/s or less](#no-stop).

### The debugger does not stop at a line with a set breakpoint

This happens when the line marked to be stopped at does not contain any machine code. The problem gets worse when the switch `Optimize for Debugging` in the Arduino IDE 2 is not activated or, if you are working in a CLI environment, you did not use the `-Og` compiler option.

<a id=no-stop></a>

### The debugger does not stop at all although only a single-step was requested or it definitely should have stopped at the next breakpoint.

Such behavior could be caused the UPDI communication speed being too slow. I experienced breakpoint and single-step skidding when the UPDI communication speed was too low, e.g., 400 kbps or less when the MCU ran at 16 MHz. And this may lead to missing a breakpoint or stepping too far. Another possible cause is the [`-mrelax` optimization](compilation-options.md#critical-optimization-options) option (see below). Or it might be the [*single-stepping takes forever*](#single-stepping-takes-forever) syndrome.

### The debugger seems to be confused about the line where it stopped

If the debugger stopped at a line, but from other evidence it is clear that the program flow is somewhere else, it could be that the [`-mrelax` optimization](compilation-options.md#critical-optimization-options) option had been used, which distorts the line numbering information. Compile and link without this option!

### When single-stepping, execution jumps around

Probably the one of the reasons mentioned above (no `-Og` option set, `-mrelax` set, or UPDI communication speed too low).

### Single-stepping takes forever

You requested a single step, and the debugger seems to take forever to complete this single step. There are a few possible causes. First, when single-stepping a SLEEP instruction, the MCU will go into sleep mode. Second, [single-steping a source code line that contains an (implicit) loop](limitations.md#single-stepping-lines-containing-loops) can lead to a severe slowdown.  Third, this could also be caused by the phenomenon mentioned above (low UPDI communication speed leading to single-step skidding). Fourth, it could be caused by the `-mrelax` option (see above).

In all cases, simply stop with Ctrl-C (or the equivalent on the IDE level), set a breakpoint where you want to stop next, and continue execution (instead of single-stepping).

### Variables cannot be accessed in the debugger

Again, this might be because you forgot to activate the optimization option for debugging. Or, it can be that the compiler has optimized away your variable. If you really are in need to inspect and maybe change the variable. you can declare it as `volatile`. Then it will always be visible when in scope. However, handling of it is rather inefficient.

### Global variables are not listed in the `Global variables` section

The LTO linker optimization does that to you. However, you still can inspect variables by hovering over them or requesting to display them in the `Watch` pane. You can set the value of variables by using the `set var <variable>=<value>` GDB command, which you can type in the last line of the `Debug Console` window.

### The values of a local variable cannot be changed, or a wrong value is displayed in the debugger

This [happened to me recently](https://gist.github.com/felias-fogg/8f4e1fdb3be14a598467842b03a3aef9). The culprit is avr-gcc (version 7.3.0 as distributed with the Arduino IDE). The only way around it is mentioned above. Declare the variable as `volatile`.

### Backtraces are distorted

This sometimes happens when AVR-GDB is not able to figure out the stack frame. I am working on it.

## Problems after Debugging

### After debugging, the MCU does not seem to execute the stored program, but acts funny

Usually, after having finished debugging, the MCU is released, and the uploaded program will continue to execute. However, if the [debugging session has ended abruptly](limitations.md#unsafe-exits-from-debugging), e.g., by disconnecting power, the debugger did not get a chance to replace the software breakpoints with the original instructions. In this case, the MCU may act strangely. The cure is to simply reflash the MCU.

### After debugging, it is impossible to flash a new program using a programmer

 When you deal with a debugWIRE target, note that the debugWIRE mode is only left when the command `monitor debugwire disable` has been typed into the GDB command line before ending the debug session. When you are still in debugWIRE mode, you cannot use SPI programming! You first need to [exit debugwire mode](limitations.md#exit-debugwire-mode). Note also that debugging a debugWIRE target can have [adverse effects](limitations.md#debugwire-can-brick-mcus).

It is also possible that you locked yourself out by setting the wrong fuses (this applies to JTAG and UPDI targets as well).

### After debugging, it is impossible to upload a new program using the bootloader.

Usually, the bootloader is erased before debugging starts. As stated in [the section on restoring your target board after debugging](restore-original-state.md), you may have to reflash the bootloader and set some fuses after debugging.

### The AVR Dragon or JTAGICE mkII no longer responds, or debugging fails, after the target was power-cycled

Unplug it and plug it in again. To avoid it, end PyAvrOCD before you power-cycle the target, as Microchip Studio also asks.

## Signals and error messages

{!signals_and_errors.md!}

## Internal and fatal dw-link errors

When using the dw-link debug probe, internal errors are reported directly by the dw-link firmware. If the LED blinks furiously (0.1 seconds on/ 0.1 seconds off), then the debug server has hit an unrecoverable error, and it is probably necessary to restart it by power-cycling. An error message will be shown in the PyAvrOCD log or when you use the `monitor info` command.

## Reporting bugs

If the problematic behavior you have encountered looks like a bug, please send an issue report as described in the [section on contributing](contributing.md#reporting-an-issue).
