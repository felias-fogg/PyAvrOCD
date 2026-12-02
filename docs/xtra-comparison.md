# Comparison of open-source AVR GDB servers

There are a number of different [GDB servers for AVR MCUs](https://arduino-craft-corner.de/index.php/2026/02/10/pyavrocd-1-0-0-released/#what-are-alternatives-to-pyavrocd). However, there are only a few that provide broad coverage.  Below I compare [AVaRICE](https://github.com/avrdudes/avarice), [Bloom,](https://bloom.oscillate.io/download) and [PyAvrOCD](https://pyavrocd.io/) along different dimensions.

## Installation and Documentation

Ease of building and installation and support by documentation are subjective measures to a large degree. Nevertheless, one can roughly quantify how much support one gets in each case.

| Installation and Documentation | AVaRICE                                                      | Bloom                                                        | PyAvrOCD                                                     |
| ------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Building from source           | Medium: Follow workflow file (once you have figured that out) | Difficult: Too many dependencies (as stated by author)       | Easy: Python install using, e.g., PyPI, Poetry & PyInstaller |
| Installation                   | Easy to medium: Install from source or Homebrew and Linux packages | Easy: Download and install provided Debian or Pacman package | Easy: Implicit install through IDE, PyPI install, or binary download |
| Documentation                  | man pages only (October, 2018)                               | *Getting started* web pages with unrelated political messaging | Comprehensive *ReadTheDocs* web pages                        |

AVaRICE is the oldest AVR GDB server. Originally meant to address only Linux users, it can also be built for macOS and Linux, as demonstrated by the workflow files. Many Linux distributions and Homebrew provide packages that promise easy installs. At least under macOS, the package did not provide support for the modern debug probes that require a HIDAPI module. The documentation is quite sparse; it consists only of a man page and a few outdated documents.

Bloom provides ready-made binary packages for installation. However, the author states that building Bloom from source can be quite demanding because of the multitude of dependencies. The documentation is satisfactory, although one wishes to have a survey of some of the possible values for the YAML configuration file options sometimes. What I found personally annoying is the political messaging in the documentation.

PyAvrOCD is in contrast to the other two contenders programmed in Python, making it easy to provide it cross-platform. It is an easy to build and easy to install package. In addition, you can get it automatically installed when using debug-enhanced Arduino packages or PlatformIO platforms. Finally, documentation is also plentiful and easy to access via the ReadTheDocs web pages.

## Coverage

So, how much is covered by each of the systems? What platforms are required, which debug probes can be used, which debug interfaces are covered, and which types of MCUs are supported?

| Coverage         | AVaRICE                                                      | Bloom                                                        | PyAvrOCD                                                     |
| ---------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Platforms        | Linux, macOS, Windows                                        | Linux                                                        | Linux, macOS, Windows                                        |
| Debug probes     | 11<br>JTAG ICE, JTAGICE mkII, Dragon, JTAGICE3, Atmel-ICE, PowerDebugger EDBG, mEDBG, nEDBG, PICkit4(?), SNAP(?) | 8<br>JTAGICE3, Atmel-ICE, PowerDebugger, EDBG, mEDBG, nEDBG, PICkit4, SNAP | 13<br>JTAG ICE, JTAGICE mkII, Dragon, JTAGICE3, Atmel-ICE, PowerDebugger, EDBG, mEDBG, nEDBG, PICkit4, SNAP, dw-link, microUPDI |
| Debug interfaces | JTAG, debugWIRE, PDI                                         | JTAG, debugWIRE, PDI, UPDI                                   | JTAG, debugWIRE, UPDI                                        |
| MCUs             | classic ATmegas and ATtinys, Xmegas                          | classic ATmegas and ATtinys, Xmegas, modern ATmegas and ATtinys, AVR Dx devices | classic ATmegas and ATtinys, modern ATmegas and ATtinys, AVR Dx devices |

While Bloom is Linux-only, the other two are cross-platform. Bloom just covers the EDBG-based debug probes, while AVaRICE and PyAvrOCD also cover the older probes. PyAvrOCD also supports a few DIY probes, such as dw-link and microUPDI, whereby the latter is basically a probe using Microchip's mEDBG firmware.

When it comes to the number of supported debug interfaces and MCUs, all of the probes support debugWIRE and JTAG and all the classic MCUS. AVaRICE supports PDI and Xmega in addition, while PyAvrOCD goes for the modern AVR MCUs supporting the UPDI interface. Bloom is the clear winner since it covers all interfaces and MCUs.

## Implemented RSP Features

As stated in the [RSP specification](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Overview.html#Overview), a GDB server has to handle as a minimum six different commands: querying the stop reason, reading and writing the general registers, reading and writing memory cells, and continuing execution (`?`, `g`, `G`, `m`, `M`, `c`). However, to make it useful, at least single-stepping (`s`) and/or setting breakpoints (`Z0`/`z0`) should be added to this set. Further RSP commands are useful to make the interaction between GDB and the GDB server more useful and more efficient. Often, the question is not whether the command has been implemented, but how it has been done.

| RSP Feature                                                  | AVaRICE                                                      | Bloom⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀                                       | PyAvrOCD⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀                                      |
| ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| Extended mode (`!` )                                         | Yes, but the command is simply accepted without implementing the semantics. | ?                                                            | Yes, and implementing the semantics spelled out in the [GDB manual Section 20.1](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Connecting.html#Connecting). |
| Breakpoints (`z0`/`Z0`, `z1`/`Z1` )                          | Yes. Using step-over of Microchip's debug probes after hitting a breakpoint. This means usually no reflashing a software breakpoint after hitting a breakpoint. However, for debugWIRE targets, a software breakpoint at a double-word instruction is reflashed. | Yes, but reflashing a software breakpoint after each breakpoint hit. | Yes, and never reflashing a software breakpoint at a breakpoint hit. |
| Hardware watchpoints for JTAG targets (`z2`/`Z2`, `z3`/`Z3`, `z4`/`Z4` ) | Yes                                                          | No                                                           | Yes                                                          |
| Binary upload (`X`)                                          | No                                                           | No                                                           | Yes, in order to support GDB clients without `expat` support. Allowing binary uploads speeds up load operations when using a slow serial line. |
| Single-stepping (`s` or `vCont;s` )                          | Yes. If the GDB server is started with `--intr`, single steps are interrupt-protected. However, since this is handled by a 'repair' mechanism, it may fail in some corner cases. | Yes. But there is no way to protect single steps against interrupts. | Yes. And by default, single steps are protected against interrupts. In contrast to AVaRICE, this protection is safe, i.e., no confusion about the state can arise. Further, one can disable this mode using a `monitor` command. |
| Range-stepping (`vCont;r`)                                   | No. Line stepping with (perhaps implicit) loops can lead to a severe slow-down. Trying to stop such a run with Ctrl-C often leads to exiting the debug session because of Ctrl-C handling (see below). | ?                                                            | Yes. Hardware breakpoints are used to guard every exit point of a range. In addition, stepping-over actions by GDB are recognized and handled. So, in almost all cases, there is no observable slow-down. |
| Program flashing (`vFlashX`)                                 | Yes                                                          | Yes. Bloom implements delta-programming for UPDI and debugWIRE targets. At the second and later load, new contents is compared to the already loaded binary. | Yes. For UPDI and debugWIRE targets read-before-write minimizes flash wear and speeds up loading binaries. |
| `Ctrl-C` Asynchronous stop                                   | ?                                                            | ?                                                            | Yes, and the stop command is synchronized with the flow of commands so that stops are handled even under heavy single-step loads. |

## GDB Server Management

Ease of use of a GDB server is also dependent on how much the server helps you in setting up or exiting a debugging session. Does it check for code integrity? Is it able to recognize special MCU features and mitigate the associated problems? Does it provide support for integration into IDEs?

|                                                          | AVaRICE | Bloom | PyAvrOCD          |
| -------------------------------------------------------- | ------- | ----- | ----------------- |
| Managing debug-related fuses                             | No      | Yes   | Yes, fine-grained |
| I/O-register display/setting through monitor commands    | No      | Yes   | Yes               |
| `monitor exit` command                                   | No      | Yes   | Yes               |
| SVD support                                              | No      | Yes   | Yes               |
| Consistency checking of debug and compile-time target    | ?       | ?     | Yes               |
| Checking whether binary is outdated                      | ?       | ?     | Yes               |
| Handling of 4-page erasure (ATtiny 441/841/1634)         | ?       | ?     | Yes               |
| Distinguishing ATtiny 2313/2313A                         | ?       | ?     | Yes               |
| Recognition of ATmega48/88                               | ?       | ?     | Yes               |
| Recognition of stuck-at-one bits in PC (ATmega 329/3250) | ?       | ?     | Yes               |



## Speed

|                                   | AVaRICE | Bloom | PyAvrOCD |
| --------------------------------- | ------- | ----- | -------- |
| Load debugWIRE                    |         |       |          |
| Load JTAG                         |         |       |          |
| Load UPDI                         |         |       |          |
| One single instruction            |         |       |          |
| One line `_delay_ms(1)` step      |         |       |          |
| One line `function_call` step     |         |       |          |
| Hardware breakpoint set and break |         |       |          |
| Software breakpoint set and break |         |       |          |

## Limitations