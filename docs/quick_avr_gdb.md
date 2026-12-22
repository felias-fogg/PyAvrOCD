# Quickstart Guide: AVR-GDB

This quickstart guide covers the steps necessary to integrate CLI debugging into  your existing workflow, assuming that the following ingredients are already in place and working:

1. The avr-gcc toolchain necessary to produce the binary in the form of an ELF file.
2. A target board with a [supported AVR MCU](supported-mcus.md) on it.
3. A [supported programmer/debugger](supported-debuggers.md) that is able to flash the binary onto the target.

If that all works, you are only a few steps away from debugging the program on the chip.

### OS dependent quirks

!!! info "Linux"
    Under Linux, users may need to add a few `udev` rules before they can use PyAvrOCD. Download [https://pyavrocd.io/99-edbg-debuggers.rules](https://pyavrocd.io/99-edbg-debuggers.rules), edit if you want, and copy to `/etc/udev/rules.d/`.

!!! info "Windows"
    Under Windows, it may be necessary to install the WinUSB driver using [Zadig](https://zadig.akeo.ie) when you want to employ a debug probe that uses the USB bulk transport mechanism (see section on [supported debug probes](supported-debuggers.md)).

!!! warning "macOS"
    On a Mac, files downloaded through a browser or from an email are marked as potentially dangerous, and the system may not allow them to be executed. In this case, use the command `xattr -r -d com.apple.quarantine FOLDER` in a terminal window to remove the extended attribute `com.apple.quarantine` from all the binary executables in FOLDER. After that, you can start the executables without a hitch.

### Step 1: Install GDB server from PyPI

If you are a Pythonist, then installing the GDB server is as easy as

```
pip install pyavrocd
```

My favorite way to install such packages is to use `pipx` instead. If you have not tried it yet, have a look at the [pipx installation page](https://pipx.pypa.io/latest/how-to/install-pipx.html).

### Setp 1 (alternative): Install GDB server as a binary package

Let us assume that you plan to install all the needed software into the folder `~/.local/bin`, which you might need to create. Then add `~/.local/bin` to your `PATH` variable. If you have installed PyAvrOCD before, you want to clean up before reinstalling.

 For **Windows** in PowerShell:

```bash
rm ~/.local/bin/pyavrocd*
```

For **macOS** and **Linux**:

```
rm -rf ~/.local/bin/pyavrocd*
```

Navigate to the following GitHub release page in your browser:

```url
https://github.com/felias-fogg/PyAvrOCD/releases/latest/
```

Then download `pyavrocd-*.tar.gz` for the appropriate platform into your `~/Downloads` folder, change into the destination folder `~/.local/bin`, and extract the tar archive:

```bash
cd ~/.local/bin
tar -xvzf ~/Downloads/pyavrocd-<platform>.tar.gz
```

 Move the server and its utility files to their destination and clean up:

```bash
mv tool/pyavrocd* .
rm tool/*
rmdir tool
```

### Step 2: Install other auxiliary software

In addition to the server, the GDB client for AVR is needed: **avr-gdb**. You may want to use the client installed on your platform, or you can download a patched, quite recent version and install it similarly to the way pyavrocd is installed. You can find it at:

```url
https://github.com/felias-fogg/avr-gdb/releases/latest/
```

If you are looking for a GUI tool that helps to manage fuses, then **GUIDude**, which builds on libavrdude, may be the tool you are looking for:

```url
https://github.com/felias-fogg/guidude/releases/latest/
```

Note that on macOS, you may have to remove the quarantine attribute as well.

### Step 3: Prepare the board

If the debug interface you will use is **debugWIRE** or **UPDI**, make sure that there are no capacitive or resistive loads on the RESET line or UPDI line, respectively. Also, no other devices should be connected to these lines.

If you are going to use **JTAG**, then all four JTAG lines should be free, i.e., not connected to anything. In addition, it is necessary to enable the `JTAGEN` fuse, which enables the use of the JTAG pins (and disables their ordinary uses). The factory default is that the JTAG pins are enabled, but this may vary with boards. Programming this fuse can only be done using the SPI interface.

### Step 4: Set the right fuses

For **debugWIRE**, the *debugWIRE-enable* fuse `DWEN` must be activated, and it is necessary to power-cycle the MCU afterward. For **JTAG**, the mentioned `JTAGEN` and the *on-chip-debugger* fuse `OCDEN` need to be activated. For **UPDI**, no such fuse settings are required.

Additionally, for **all debug interfaces**, the *bootloader reset vector*, the *EEPROM save*,  the *timer* fuses, and *lockbits* may need adjustments. The [section on fuse settings](fuse-preparation.md) provides an overview. The suggestion is to leave fuse management to PyAvrOCD by using the option `--manage all`, but only after you have understood what you are signing up to when using this option!

### Step 5: Compile the source for debugging

When compiling, make sure to set a few important compiler switches when creating a *debug build*:

- `-ggdb3` inserts debugging information into the ELF file that is necessary for source-level debugging.
- `-Og`: This is the optimization level to support debugging. When you use other optimization levels, the program structure can change in ways that make source-level debugging confusing.
- `-DDEBUG` defines the symbol `DEBUG`, which could be used to compile the source differently when debugging is activated.

There are a few options one should avoid:

- `-mrelax` is a linker switch that leads to serious distortion of the line number information.
- `-flto` activates link-time optimization, which should be avoided if possible. It strips away debugging information from objects and removes all global variables from the global scope of the debugger.

### Step 6: Start a debugging session

Before you start, make a note of the fuse setting, which you may want to restore after debugging. Similarly, make sure that you have a copy of the bootloader since it will probably be deleted.

Make sure that only one debug probe is connected to the host when you start the debugging session. Then, if you want to debug on an ATmega328P, start the session as follows:

```bash
pyavrocd --device atmega328p --manage all
```

More command-line options can be found in the section on [invoking the server](command-line-options.md).

The above command will start the GDB server:

```quote
[INFO] This is PyAvrOCD version 2.1.0
[INFO] Connected to MPLAB Snap ICD CMSIS-DAP, SN: 021038102RYN
[INFO] Starting GDB server
[INFO] Looking for device atmega328p
[INFO] Nvm instance created, iface: debugwire, HWBPs: 1, arch: avr8
[INFO] Managing fuses: bootrst, dwen, lockbits, eesave
[INFO] Listening on port 2000 for gdb connection
```

In another terminal window, you can now start a GDB session, providing the name of the ELF file as an argument. Note that initially, debugWIRE is not enabled and power-cycling is necessary:

```
$ avr-gdb cblink.elf
GNU gdb (GDB) 17.2.2
Copyright (C) 2025 Free Software Foundation, Inc.
...
Reading symbols from cblink.elf...
(gdb) target remote :2000
Remote debugging using :2000
0x00000000 in __vectors ()
(gdb) monitor debugwire
debugWIRE is disabled
(gdb) load
❌️ Error erasing flash with vFlashErase packet
(gdb) monitor debugwire enable
*** Please power-cycle the target system ***
*** Power-down recognized. Apply power again! ***
debugWIRE is enabled
(gdb) load
Loading section .text, size 0xf6 lma 0x0
Start address 0x00000000, load size 246
Transfer rate: 1 KB/sec, 246 bytes/write.
(gdb) list
26
27
28	int main(void) {
29
30	  // Init
31	  setBit(LED1_DDR, LED1);                      /* set LED pin for output */
32	  setBit(LED2_DDR, LED2);                      /* set LED pin for output */
33
34	  // Main loop
35	  while (1) {
(gdb)
36	    episode();
37	  }
38	  return 0;                                          /* end mainloop */
39	}
(gdb) b 36
Breakpoint 1 at 0xec: file cblink.c, line 36.
Note: automatically using hardware breakpoints for read-only addresses.
(gdb) continue
Continuing.

Breakpoint 1, main () at cblink.c:36
36	    episode();
(gdb) continue
Continuing.

Breakpoint 1, main () at cblink.c:36
36	    episode();
(gdb) step
episode () at cblink.c:17
17	  setBit(LED1_PORT, LED1);
(gdb) quit
A debugging session is active.

	Inferior 1 [Remote target] will be detached.

Quit anyway? (y or n) y
Detaching from program: /Users/nebel/GitHub/DEBUG/PyAvrOCD/tests/end-to-end/sketches/cblink/cblink.elf, Remote target
Ending remote debugging.
[Inferior 1 (Remote target) detached]
```

Note that after ending the debug session, debugWIRE mode is still activated. You need to deactivate it explicitly using `monitor debugwire disable` before leaving the GDB session.

A list of the most important GDB commands can be found in this [cheat sheet](https://darkdust.net/files/GDB%20Cheat%20Sheet.pdf). PyAvrOCD's monitor commands are listed in the [respective section](monitor-commands.md).

### Step 7: Start over or terminate the debugging session

You can now edit the source file and then start debugging again. This time, it is not necessary to activate debugWIRE. Note, however, that while debugWIRE mode is active, you cannot change any fuses or upload code using the ordinary SPI interface. For the other debug interfaces, things are simpler. You are always back to normal mode once you terminate the debug session.

### Step 8: Restore the original state of the target

Once debugging has been finished, you may need to restore the original state of the target board. Physically, this may involve resoldering a solder bridge or adding back a capacitor. In addition, you may want to restore the fuses to their state before you started debugging. And finally, you may want to reflash the bootloader.