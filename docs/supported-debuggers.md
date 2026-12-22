# Supported debug probes

PyAvrOCD provides access to AVR OCDs by means of Microchip's debug probes. In addition, it also supports some DIY debug probes.

## Debug probes using the USB HID protocol

The following debug probes use the human interface device protocol (HID) and can be used without installing any drivers:


* **[MPLAB PICkit 4 In-Circuit Debugger](https://www.microchip.com/en-us/development-tool/pg164140)** ([when in 'AVR mode'](#switching-to-avr-mode)),
* **[MPLAB Snap In-Circuit Debugger](https://www.microchip.com/en-us/development-tool/pg164100)** ([when in 'AVR mode'](#switching-to-avr-mode)),
* [**Atmel-ICE**](https://www.microchip.com/en-us/development-tool/atatmel-ice),
* **[Power Debugger](https://www.microchip.com/en-us/development-tool/atpowerdebugger)**,
* [**JTAGICE3**](https://www.microchip.com/en-us/development-tool/atjtagice3) (firmware version 3.0 or newer),

* [**EDBG**](http://content.alexandria.atmel.com/webhelp/GUID-43D69EB5-28C5-4F23-97B7-43CD3961DC33-en-US-3/index.html?GUID-180AB3C3-775A-482F-961D-D9862473CD85) - on-board debuggers on Xplained Pro/Ultra boards,
* [**mEDBG**](https://onlinedocs.microchip.com/oxy/GUID-FC2A0384-AC9D-45B4-951E-5C0DEFE8B2E9-en-US-5/GUID-4063E88C-69CE-4393-ABBF-46E406D92BD3.html) - on-board debuggers on Xplained Mini/Nano boards,
* [**nEDBG**](https://onlinedocs.microchip.com/oxy/GUID-B4A268FD-55AC-4EA1-A026-5F06B0F3D18E-en-US-1/index.html) - on-board debuggers on Curiosity Nano boards (can also be used stand-alone to debug other UPDI targets),
* [**microUPDI**](https://github.com/MCUdude/microUPDI) - a DIY debugger for UPDI targets based on the mEDBG firmware. It does not work on the Dx-/Ex-/Sx-series chips. And in order to debug on 0-series ATmegas, you need the most recent firmware 1.19.57, which you get from the [microUPDIcore](https://github.com/MCUdude/microUPDIcore) repo. Note that you can use the firmware on any ATmega32U4 development board without additional hardware if you do not need any level-shifting for the serial line.

## Debug probes using USB bulk transfer

In addition, the following probes are supported, which rely on the USB bulk transfer mechanism:


* **[AVR Dragon](https://www.microchip.com/en-us/development-tool/atavrdragon)** (firmware version 7.0 or newer),
* [**AVR JTAGICE mkII**](https://www.microchip.com/en-us/development-tool/atjtagice2) (firmware version 7.0 or newer).
* [**MPLAB PICkit 5**](https://www.microchip.com/en-us/development-tool/PG164150) ([experimentally supported by CMSIS-DAP v2 firmware](#cmsis-dap-firmware))
* [**MPLAB PICkit Basic**](https://www.microchip.com/en-us/development-tool/PG164110) ([experimentally supported by CMSIS-DAP v2 firmware](#cmsis-dap-firmware))

Note that under Windows, you may have to install the WinUSB driver using [Zadig](https://zadig.akeo.ie).

## Debug probes using a serial line

Finally, there are debug probes that use the serial line:


* **[dw-link](https://felias-fogg.github.io/dw-link)** (firmware version 7 or newer) - DIY debugger running on an Arduino UNO R3 , which uses a variant of the JTAGICE mkII protocol (only debugWIRE is supported),
* **AVR JTAG ICE** (JTAGICE mkI) and its clones - JTAG only, for the MCUs it was made for: ATmega16(A), ATmega32(A), ATmega64(A), ATmega128(A), ATmega162, ATmega169(A), and AT90CAN128. Only hardware breakpoints (at most four) can be used, and single-stepping is slow. Tested with a clone reporting firmware version 0x80.
* **SerialUPDI** - a USB-UART adapter whose TX line is connected to UPDI through a Schottky diode and whose RX line is connected to UPDI directly, UPDI targets only. It is used without further ado if no other debug probe is connected and it is the only serial port; otherwise, select it with `-t serialupdi` and `-u`. The debugging part is based on what [avr-absurd](https://github.com/feline-felicity/avr-absurd) found out about the on-chip debugger. Tested with an ATtiny1616, ATtiny3226, ATmega4808, AVR128DA28, AVR128DB28, AVR64DD28, AVR64DU28, AVR64EA28, and AVR16EB28.

  Note for tinyAVR 0/1/2 and megaAVR 0: for debugging, the UPDI clock is set to 16 MHz, because with the default 4 MHz, a single step executes two instructions as soon as the MCU runs faster than about 5 MHz. The datasheets recommend a UPDI clock above 4 MHz only if the brown-out detector is set to its highest level (4.2 V), which a 3.3 V system cannot use. Debugging a 3.3 V tinyAVR therefore runs the UPDI outside the datasheet's recommendation. It worked without problems on an ATtiny1616 at 3.3 V.

  **Warning about high-voltage adapters** such as Adafruit's *UPDI Friend with High Voltage*: these put a 12 V pulse on the UPDI line every time the serial port is opened, and PyAvrOCD opens it at least once per session. Only tinyAVR 0/1/2, where UPDI shares its pin with RESET, are made to take this pulse. On all other UPDI MCUs, it ends up on a pin not designed for it, so use an adapter without the high-voltage function for them.

## Switching to AVR mode

Note that Snap and PICkit4 need to be switched to 'AVR mode' before they can be used with PyAvrOCD. PyAvrOCD does this itself when started with `--mode avr`:

```
pyavrocd --mode avr
```

With `-d` and the other options of a debug session, the session starts right after the switch. In the Arduino IDE 2, such a switch will be initiated by default. `--mode mplab` switches the probe back to MPLAB mode. You can also initiate such a switch back to 'MPLAB' mode by using the monitor command `monitor mode mplab`.

Alternatively, you can use avrdude (>= Version 7.3):

```
avrdude -c snap_isp -Pusb -xmode=avr
```

With PICkit4, it is similar:

```
avrdude -c pickit4_isp -Pusb -xmode=avr
```

In both cases, you can check whether you were successful by typing the same command again. If you get the message that the debugger is still in 'MPLAB' mode, the firmware of the debug probe is ancient, and you need to [flash new firmware first using MPLAB X](https://arduino-craft-corner.de/index.php/2025/04/16/snap-debugging-for-the-masses/#appendix-installing-a-recent-firmware-version).

If you want to switch back to 'MPLAB' mode, you can use the same command with the option `-xmode=mplab`.

## CMSIS-DAP firmware

*Experimental.* Microchip's newer probes can run a CMSIS-DAP v2 firmware instead of their native one, which MPLAB X uses. With it, they speak the same protocol as the Atmel-ICE, over USB bulk transfer, and PyAvrOCD supports them on debugWIRE, JTAG, and UPDI, provided the firmware is at least the following version:

| Probe              | Firmware |
| ------------------ | -------- |
| MPLAB PICkit 5     | 1.4.3    |
| MPLAB PICkit Basic | 1.3.54   |
| MPLAB Snap         | 1.3.3    |
| MPLAB PICkit 4     | 1.3.45   |

For now, these versions are preview images that are provided in [pymcuprog issue #61](https://github.com/microchip-pic-avr-tools/pymcuprog/issues/61#issuecomment-7486715214). Microchip's switcher [pycmsisdapswitcher](https://pypi.org/project/pycmsisdapswitcher/) can install such an image:

```
pycmsisdapswitcher --target <target> --appsource <fw-file>
```

where `<target>`  is one of  `pickitbasic`, `snap`, `pickit5`, `pickit4`, and `<fw-file>` is the path to the extracted HEX file.

Without specifying the `<fw-file>`, it installs the firmware from Microchip's tool packs, which is too old for AVR targets.

You can also use pycmsisdapswitcher to bring a probe back to its native firmware:

```
pycmsisdapswitcher --target <target> --fwtype mplab
```

The Snap and the PICkit 4 do not need the CMSIS-DAP v2 firmware: [AVR mode](#switching-to-avr-mode) is the established way to use them. Note that currently avrdude cannot communicate with any of these probes while they run the CMSIS-DAP v2 firmware.
