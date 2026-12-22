# Quickstart Guides: Arduino IDE 2

Since PyAvrOCD is integrated into the Arduino IDE 2, it is pretty easy to start debugging. Below, you will find four quickstart guides to start embedded debugging in the Arduino IDE 2 using the following hardware:

- [Curiosity Nano board](#quickstart-curiosity-nano),

- [ATmega328P XPlained Mini board](#quickstart-atmega328p-xplained-mini),
- [dw-link debugger and an Arduino Uno R3](#quickstart-dw-link-arduino-uno), and
- [SNAP debugger and an ATtiny85 on a breadboard](#quickstart-snap-attiny85).

Note a few OS dependent quirks.

!!! info "Linux"
    Under Linux, users may need to add a few `udev` rules before they can use PyAvrOCD. Download [https://pyavrocd.io/99-edbg-debuggers.rules](https://pyavrocd.io/99-edbg-debuggers.rules), edit if you want, and copy to `/etc/udev/rules.d/`.

!!! info "Windows"
    Under Windows, it may be necessary to install the WinUSB driver using [Zadig](https://zadig.akeo.ie) when you want to employ a debug probe that uses the USB bulk transport mechanism (see section on [supported debug probes](supported-debuggers.md)).

------

{!quick_curiosity_nano.md!}

------

{!quick_arduino_xmini.md!}

------

{!quick_arduino_uno.md!}

------

{!quick_arduino_attiny.md!}