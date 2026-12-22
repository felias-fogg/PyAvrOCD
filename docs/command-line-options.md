# Invoking PyAvrOCD

In a terminal window, you invoke PyAvrOCD as follows:

```
$ pyavrocd [options]
```

PyAvrOCD will then, in most cases, look for a debug probe, establish a connection to it, and wait for the GDB debugger to connect. You can influence its behavior with the command-line options shown below.

## Debug probe discovery

The basic rule for PyAvrOCD is that it will find and sign on to any compatible debug probe, as long as there is only one probe connected to the host.  If the probe is connected via a serial port, it has to be the only serial port on USB. In all other cases, you need to specify the `-u` or `-t` option. With `-t` or `--tool` you can restrict the discovery to a particular type of tool, e.g., `dwlink` or `atmelice`. With `-u` or `--usbsn` you can specify a suffix of either the USB serial number or the name of the serial port. Note that the USB serial number also works with serial ports.

Finally, a few words of caution. Under **Windows**, you may need to install the WinUSB driver using [Zadig](https://zadig.akeo.ie) in order to access the debug probes using USB bulk transfer (e.g., Dragon or JTAGICE mkII). If you run Windows on ARM, such devices may not be accessible. On **Linux**, [you need to install a udev rules file](install.md), and your user account must be allowed to access the serial port, typically by being a member of the `dialout` group.

## Command-line options

If you are using an IDE, then the IDE will invoke the GDB server. Nevertheless, the command-line options may be interesting to you because you may want to change some of them using a [configuration file](#providing-command-line-options-in-configuration-files).

| Option&nbsp;Name&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | Description                                                  |
| ------------------------------------------------------------ | ------------------------------------------------------------ |
| `--help`<br/> `-h`                                           | Gives help text and exits.                                   |
| `--webhelp`<br/>`-H`                                         | Opens web page with help text.                               |
| `--attach`<br/>`-a`                                          | Connect to the target without a `RESET`. This works only if the debugging mode has been activated in a previous session and not terminated when leaving the debugger. This means you need to have terminated the previous session with `monitor atexit stay` (default with debugWIRE). |
| `-c`                                                         | Command to set the gdb port (OpenOCD style), which is employed in the Arduino IDE 2 debugging interface. e.g., `-c "gdb_port 50000"`. This is an alternative to using the `--port` option. |
| `--comm-speed`<br>`-C`                                       | Communication speed for (U)PDI in kbps (default 750). Note that values that are too low may lead to erroneous behavior of the debugger. Safe values are apparently strictly higher than 400 kbps if the CPU clock is 16 MHz or higher. Use with care. This does not apply to SerialUPDI: here the option sets the baud rate in kbaud (default 115.2, allowed between 0.6 and 230.4), and lower values are safe. |
| `--device` <br>`-d`                                          | The MCU type of the target chip.  This option is mandatory. If a '?' mark is given, all supported MCUs are listed. |
| `--elf-file`<br>`-e`                                         | ELF file containing the executable to be debugged. If the file is specified, its recency will be checked (see `--outdated-elf`), debugging is refused if it was built for another MCU than the one given with `-d` (unless `--skip-signature-verification` is given), and it will be checked whether it has been compiled with the [`-mrelax` option](compilation-options.md#relax). If the latter is the case, debugging is refused because the line-numbering debug information is, in this case, completely distorted. |
| `--debug-clock`<br>`-D`                                      | JTAG clock frequency for debugging in kHz. This value should be less than a quarter of the MCU clock frequency. The default is min(2000, `F_CPU`/5000) in kHz. |
| `-f`                                                         | OpenOCD command line option with one argument that is used by the Arduino IDE 2 debugging interface. It is ignored by PyAvrOCD. |
| `--F_CPU`<br>`-F`                                            | Frequency of CPU clock (Hz). It is used to determine the default value for `--debug-clock` and will be passed to `simavr` if called. The default is 1,000,000 Hz. |
| `--interface`<br>`-i`                                        | Debugging interface to use. Should be one of `debugwire`, `jtag`, `pdi`, or `updi`. Only necessary if an MCU supports more than one interface or if one wants to see only the supported chips with a particular interface. |
| `--manage`<br/>`-m`                                          | Can be given multiple times and specifies which fuses should be managed by PyAvrOCD. Possible arguments are `all`, `none`, `bootrst`, `nobootrst`,  `dwen`, `nodwen`, `ocden`, `noocden`, `eesave`, `noeesave`, `lockbits`, `nolockbits`, `bootend`, `nobootend`, `oscfreq`, and `nooscfreq`. On UPDI targets, `bootend` sets BOOTEND/BOOTSIZE so that the application starts where the vector table of the program given with `--elf-file` is, and `oscfreq` selects the 16 or 20 MHz oscillator that `--F_CPU` requires (if given, and if it is one of the two). Later values in the command line override earlier ones. Any fuses not managed by PyAvrOCD need to be changed 'manually' before and/or after the GDB server is activated. The default for this option is `none`, i.e., all fuses have to be dealt with by the user. |
| `--port` <br>`-p`                                            | IP port on the local host to which GDB can connect. The default is 2000. |
| `--prog-clock`<br>`-P`                                       | JTAG programming clock frequency in kHz. This is limited only by the target MCU silicon, not by the actual MCU clock frequency used. The default is (a conservative) 1000 kHz. |
| `--start` <br>`-s`                                           | Program to start in the background, e.g., a debugging GUI, such as `gede`. If the program name is `nop`, then no program is started. If the program name is `simavr`, then instead of connecting to a debug probe, `simavr` is started with the specified port (`-p`), MCU (`-d`), and CPU frequency (`-F`). |
| `--tool`<br>`-t`                                             | Specifying the debug tool. Possible values are `atmelice`, `dragon`, `edbg`, `jtagice1`, `jtagice2`, `jtagice3`, `medbg`, `nedbg`, `pickit4`, `pickit5`, `pickit_basic`, `powerdebugger`, `snap`, `dwlink`, `serialupdi`. Use of this option is necessary only if more than one debugging tool is connected to the computer. If a '?' mark is given, all possible values are listed. |
| `--usbsn` <br>`-u`                                           | End of the USB serial number of the tool or, for a tool connected by a serial line (e.g., dw-link), end of the name of its serial port or of the serial number of the USB device behind it (e.g., a genuine Arduino Uno), e.g., `-u 8184` for an Atmel-ICE with the serial number J42700018184, or `-u usbmodem232102` (macOS), `-u ttyACM0` (Linux), `-u COM3` (Windows) for a serial port. Upper and lower case are not distinguished. This is only necessary if one has multiple debugging tools connected to the computer or, for a tool on a serial line, more than one USB serial port. |
| `--verbose` <br>`-v`                                         | Specify verbosity level. Possible values are `all`, `debug`, `info`, `warning`, `error`, or `critical`. The option value `all` means that, in addition to the `debug` output, all communication with GDB is logged. The default is `info`. |
| `--version` <br>`-V`                                         | Print PyAvrOCD version number and exit.                      |
| `--xarg`<br> `-x`                                            | Extra argument for `simavr`. Can be specified multiple times to pass multiple arguments. When you want to pass a simavr option, e.g., `--add-trace`, use the notation with an equal sign to avoid the interpretation of this option as a PyAvrOCD option: `--xarg=--add-trace`. |
| `--once`                                                     | The GDB server is terminated when GDB disconnects or detaches, even when GDB runs in `extended-remote` mode. |
| `--svdexport`                                                | Writes the SVD files of all supported MCUs into the given folder, e.g., for the peripheral view of an IDE, and exits. No `-d` option value required. |
| `--reboot-debugger`                                          | Will reboot the debugger before starting the debug session. Without `-d`, PyAvrOCD only reboots the debugger and terminates. This can take up to 10 seconds on a PICkit4. |
| `--mode`                                                     | `avr` switches a PICkit 4 or Snap in MPLAB mode to AVR mode and then starts the session; without `-d`, PyAvrOCD only switches. `mplab` switches a PICkit 4 or Snap in AVR mode back to MPLAB mode and exits. `keep` switches nothing. Works like avrdude's `-x mode=avr` and `-x mode=mplab`. Before a session, `avr` leaves the probes alone when a debug probe is ready already or `-t` names another one. |
| `--dw-link-baud`                                             | Communication speed for the serial line to dw-link, default is 115200 bps.  Possible values: 2400, 4800, 9600, 14400, 19200, 38400, 57600, 115200. If you use an xmini328P as the hardware debugger, then 57600 is the maximum acceptable speed. |
| `--memory-map-disable`                                       | This option, which does not take a value, will disable the usage of the XML memory map. This option is only there for testing purposes. |
| `--skip-signature-verification`                              | Do not perform chip signature verification, and do not check which MCU the ELF file was built for. This is another option for testing purposes. |
| `--power-cycle-command`                                      | Command that power-cycles the target, for instance by switching a laboratory supply off and on again. It is run through the shell whenever debugWIRE needs a power cycle and the debug probe cannot do it itself (only the mEDBG and dw-link on a dw-probe shield can). If it does not finish with exit status 0 within 60 seconds, you are asked to power-cycle as usual. An example for a Siglent SPD3303X on the network is `extras/powercycle/spd3303x.py` in the repository: `--power-cycle-command "python3 extras/powercycle/spd3303x.py supply 1"`. |
| `--outdated-elf`                                             | What to do when source files of the program have been changed after the ELF file given with `--elf-file` was built: `warn` (default) or `refuse` to start. |
| `--arduino-ide`                                              | Stands for the options that only make sense when the Arduino IDE 2 starts the GDB server, currently `--once --outdated-elf refuse --mode avr`. They take effect as if they stood in place of `--arduino-ide`, so an option given after it overrides them. |
| `--min-version`                                              | PyAvrOCD refuses to start if its version is lower than the one given, e.g., `--min-version 2.1`. Meant for IDE integrations that rely on a newer feature. |

Options PyAvrOCD does not know are not rejected: they are ignored, and an error message names them.

## Additional command-line options derived from monitor commands

You can also use the [monitor command options](monitor-commands.md) as command-line options when invoking PyAvrOCD. For example, you may specify `--verify enable,` which has the same effect as issuing the command `monitor verify enable` in the debugger after a connection to the GDB server has been established. One-character abbreviations for such option values are possible, and with the usual abbreviation rules for options, one can shorten this to `--veri e`.

## Providing command-line options in configuration files

If you place the string `@file.ext` on the command line, then arguments are read from `file.ext` and spliced into the command line. These arguments are read line by line.

<details>
<summary><b>Example</b></summary>
<p></p>
<p>
Let us assume, <code>file.ext</code> contains the following lines:
</p>
<pre>
<code class="language-bash hljs">--manage
eesave
--prog=3000
--to
atmelice
--veri=e</code>
</pre>
<p>
When you now invoke PyAvrOCD with <code>pyavrocd -d attiny13 -t dwlink @file.ext</code>, then this is expanded into
</p>
<pre>
<code class="language-bash hljs">$ pyavrocd -d attiny13 -t dwlink --manage eesave --prog=3000 --to atmelice --veri=e</code>
</pre>
<p>
With the usual abbreviation rules, the fact that the equal sign can simply be substituted by space,  and the rule that later arguments override earlier ones, this is equivalent to
</p>
<pre>
<code class="language-bash hljs">$ pyavrocd --device attiny13 --manage eesave --prog-clock 3000 --tool atmelice --verify enable</code>
</pre>
</details>
<p></p>

Note that implicitly `@pyavrocd.options` is added to the end of the command line. This means that even if you cannot change the command line that invokes PyAvrOCD, because, e.g., PyAvrOCD is invoked by an IDE, you still can specify arguments that have precedence by using the configuration file `pyavrocd.options`. This is, for instance, a way to communicate a `--tool` or -`-usbsn` option to PyAvroCD.
