# Quickstart Guides: PlatformIO

The following three quickstart guides provide an easy entrance into the wonderful land of debugging programs running on an AVR MCU using PlatformIO.

Note thbe following OS quirks.

!!! info "Linux"
    Under Linux, users may need to add a few `udev` rules before they can use PyAvrOCD. Download [https://pyavrocd.io/99-edbg-debuggers.rules](https://pyavrocd.io/99-edbg-debuggers.rules), edit if you want, and copy to `/etc/udev/rules.d/`.

!!! info "Windows"
    Under Windows, it may be necessary to install the WinUSB driver using [Zadig](https://zadig.akeo.ie) when you want to employ a debug probe that uses the USB bulk transport mechanism (see section on [supported debug probes](supported-debuggers.md)).

------

{!quick_pio_xmini.md!}

------

{!quick_pio_atmega1284.md!}

------

{!quick_pio_attiny.md!}

