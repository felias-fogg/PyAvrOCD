# Supported boards

Almost all boards equipped with one of the [supported chips](supported-mcus.md) can be used in one way or another. Tested boards are marked in boldface, and those known not to work are struck out. The ones that are underlined are sitting on my desk and are waiting to be tested. If no supporting hardware package is mentioned, then there is no support through an Arduino package yet, but PyAvrOCD nevertheless supports debugging the chip. For supported boards that have been tested, possible board modifications and other information are mentioned.


## Microchip boards

Most of the supported Microchip boards have an embedded debugger on board, which makes it easy to work with. You do not have to modify the boards physically or change fuses. When working with debugWIRE targets, the power cycling is done automatically.

- **ATmega328P** **Xplained Mini**:  [XMiniCore](supporting-packages.md#xminicore); onboard debugger, no physical modifications or fuse settings necessary,  power-cycling is automatic.
- **ATmega168PB** **Xplained Mini**: [XMiniCore](supporting-packages.md#xminicore); onboard debugger, no physical modifications or fuse settings necessary,  power-cycling is automatic.
- **ATmega328PB** **Xplained Mini**: [XMiniCore](supporting-packages.md#xminicore); onboard debugger, no physical modifications or fuse settings necessary,  power-cycling is automatic.
- **ATmega324PB Xplained Pro:** [MightyCore](supporting-packages.md#mightycore); onboard debugger, serial I/O is routed via `Serial1` instead of `Serial`; the LED is connected to digital pin 23. No physical modifications or fuse settings necessary.
- <u>AT90USBKEY2 (AT90USB1287)</u>
- <u>ATmega256RFR2 Xplained Pro</u>
- **AVR Butterfly (ATmega169)**: [MegaCore](supporting-packages.md#megacore)
- **MEGA-1284P Xplained**: [MightyCore](supporting-packages.md#mightycore); no onboard debugger, but a UART-USB bridge; LED0 (`LED_BUILTIN`) and switch SW0 are on PB0; serial I/O is routed via `Serial1`; the onboard crystal has a clock frequency of 11.05 MHz.
- **ATmega4809 Curiosity Nano**: [MegaCoreX](supporting-packages.md#megacorex); onboard debugger; choose the `48 pin standard` pinout; serial I/O is routed via `Serial3`; the LED is connected to PF5 (digital pin 39); the programmer you have to choose is `Curiosity Nano`.
- **ATtiny416 Xplained Nano**:  [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is PB5 (`LED_BUILTIN`); button is PB4; serial I/O through the debug interface works, provided you swap the pins: `Serial1.swap(1)`. Programmer is `Xplained Mini`. [Note that the mEDBG debugger might get stuck when debugging starts while the board outputs over the serial line through the debugger](troubleshooting.md#the-debug-probe-stopped-responding).
- ATtiny817 Xplained Pro: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger
- **ATtiny817 Xplained Mini**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is connected to PC0 (`LED_BUILTIN`); button is on PC5; programmer should be `Xplained Mini`; serial I/O through the debug interface works. [Note that the mEDBG debugger might get stuck when debugging starts while the board outputs over the serial line through the debugger](troubleshooting.md#the-debug-probe-stopped-responding).
- **ATtiny1607 Curiosity Nano**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is connected to PB7 (`LED_BUILTIN`); button is on PC4; programmer should be `Curiosity Nano`; serial I/O through the debug interface works.
- ATtiny1627 Curiosity Nano: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is connected to PB7 (`LED_BUILTIN`); button is on PC4; programmer should be `Curiosity Nano`;
- **ATtiny3217 Curiosity Nano**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is connected to PB7 (`LED_BUILTIN`); button is on PC4; programmer should be `Curiosity Nano`; serial I/O through the debug interface works.
- **ATtiny3227 Curiosity Nano**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore); onboard debugger; LED is connected to PB7 (`LED_BUILTIN`); button is on PC4; programmer should be `Curiosity Nano`; serial I/O through the debug interface works.
- **AVR128DA48 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PC6 (pin 20); button is on PC7 (pin 21); programmer should be `Curiosity Nano`; serial I/O is routed via `Serial1` instead of `Serial` through the debug interface.
- **AVR128DB48 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PB3 (pin 11); button is on PB2 (pin 10); serial I/O is routed via `Serial3` instead of `Serial` through the debug interface.
- **AVR64DD32 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PF5 (pin 25); button is on PF6 (pin 26, `RESET`); programmer should be `Curiosity Nano`; serial I/O through the debug interface is routed via `Serial`, however, you need to swap the I/O pins using `Serial.swap(3)`.
- **AVR64DU32 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PF2 (pin 22); button is on PF6 (pin 26, `RESET`); programmer should be `Curiosity Nano`; serial I/O is routed via `Serial1` instead of `Serial` through the debug interface, and in addition, you need to swap the pins: `Serial1.swap(2)`.
- **AVR64EA48 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PB3 (pin 11); button is on PB2 (pin 10); programmer should be `Curiosity Nano`; serial I/O is routed via `Serial1` instead of `Serial` through the debug interface.
- **AVR16EB32 Curiosity Nano**: [DxCore (debug-configured)](supporting-packages.md#dxcore); onboard debugger; LED is connected to PF5 (pin 25); button is on PF6 (pin 26, `RESET`); programmer should be `Curiosity Nano`; serial I/O through the debug interface is routed via `Serial`, however, you need to swap the I/O pins using `Serial.swap(4)`.

## Arduino boards

- Arduino Yún:  [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- **Arduino UNO R3**:   [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger); [the `RESET EN` solder bridge needs to be cut](board-preparation.md#preparing-a-debugwire-target)
- Arduino UNO Mini:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); remove capacitor `C3`
- Arduino Duemilanove:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); `RESET EN` needs to be cut
- Arduino Diecimila:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); [remove 100nF capacitor](https://awtfy.com/2010/02/21/modify-an-arduino-for-debugwire/)
- Arduino Nano:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger); [100 nF cap and 1kΩ resistor needs to be removed](board-preparation.md#arduino-nano-and-clones)
- **Arduino Mega**: [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger); JTAG pins are A4-A7; use [this board adapter](https://github.com/felias-fogg/PyAvrOCD/tree/main/pcbs/arduino-jtag); `RESET EN` does not need to be opened
- **Arduino Mega 2560:** [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger); JTAG pins are A4-A7, use [this board adapter](https://github.com/felias-fogg/PyAvrOCD/tree/main/pcbs/arduino-jtag); `RESET EN` does not need to be opened
- Arduino Mega ADK: [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger)  (Mega 2560)
- **Arduino Leonardo**:  [AvrDebugger](supporting-packages.md#avrdebugger); JTAG pins are A0-A3, use [this board adapter](https://github.com/felias-fogg/PyAvrOCD/tree/main/pcbs/arduino-jtag)
- Arduino Leonardo ETH: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- **Arduino Micro:** [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- <s>Arduino Esplora</s>: JTAG pins are not accessible
- Arduino Mini: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO) (if Mini 05); do not connect the DTR pin of the FTDI header
- Arduino Ethernet: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); do not connect the DTR pin of the FTDI header
- <u>Arduino Fio</u>:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); do not connect the DTR pin of the FTDI header, and do not connect an XBee
- Arduino BT:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); remove capacitor `C1` (which you do not have to resolder after debugging)
- <s>LilyPad Arduino USB</s>: JTAG pins are not accessible
- <u>LilyPad Arduino</u>:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); do not connect the DTR pin of the FTDI header
- <u>Arduino Pro</u>:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger); do not connect the DTR pin of the FTDI header
- <u>Arduino Pro Mini</u>:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger); do not connect the DTR pin of the FTDI header
- Arduino NG (ATmega168):  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (Pro Mini, 168, 5V); no modifications necessary
- <s>Arduino NG (ATmega8)</s>: no debugging interface
- Arduino Robot Control: JTAG pins are in use for other purposes
- Arduino Robot Motor: JTAG pins are in use for other purposes
- <u>Arduino Gemma</u>: [TinyCore](supporting-packages.md#tinycore); RESET pad on backside
- <s>Adafruit Circuit Playground 32u4</s>: JTAG pins are in use for other purposes and are not accessible.
- Arduino Yún Mini:  [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- Arduino Industrial 101: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- Arduino Linino One: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- Arduino UNO WiFi (Rev 1):  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger)  (UNO); cut `RESET EN` solder bridge
- **Arduino Uno WiFi (Rev 2)**: [MegaCoreX](supporting-packages.md#megacorex), [megaAvrDebugger](supporting-packages.md#megaavrdebugger); board has an onboard debugger; the recommended pinout is `Uno Wifi`; serial I/O is via `Serial`; `LED_BUILTIN` is digital pin 25 (PD6); there is no bootloader support because you can load via the onboard debugger/programmer `microUPDI/Uno WiFi`. [Note that the mEDBG debugger might get stuck when debugging starts while the board outputs over the serial line through the debugger](troubleshooting.md#the-debug-probe-stopped-responding).
- **Arduino Nano Every:** [MegaCoreX](supporting-packages.md#megacorex), [megaAvrDebugger](supporting-packages.md#megaavrdebugger); [UPDI pad on the backside](board-preparation.md#preparing-a-updi-target); the only pinout is `Nano Every`; serial I/O is routed via `Serial`; `LED_BUILTIN` is digital pin 13 (PE2); there is no bootloader support because you can load via the onboard programmer `JTAG2UPDI`

## Sparkfun boards

- RedBoard (ATmega328P): [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); remove `C8`
- Pro Micro 3.3V (ATmega32U4)
- **Pro Micro 5V (ATmega32U4)**: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- Fio v3
- Qduino Mini (ATmega32U4): [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- Mega Pro 3.3V: [MegaCore](supporting-packages.md#megacore)
- Mega Pro 5V: [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger) (Mega 2560)
- <u>Serial-7-Segment-Display</u> (ATmega328P): [MiniCore](supporting-packages.md#minicore); do not make a connection to DTR
- ATmega128RFA1 Development Board
- <s>LilyPad USB Plus</s>:  JTAG pins are not accessible
- Digital Sandbox (ATmega328P): [MiniCore](supporting-packages.md#minicore)
- <s>Microview (ATmega328P)</s>: The SPI pins are not exposed

## Adafruit boards

- <s>Flora (ATmega32U4)</s>: JTAG pins are not accessible
- Feather 32U4: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- Feather 328P: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO)
- Gemma (ATtiny85):  [TinyCore](supporting-packages.md#tinycore); RESET pad on backside
- Trinket 3.3V (ATtiny85): [TinyCore](supporting-packages.md#tinycore)
- Trinket 5V (ATtiny85): [TinyCore](supporting-packages.md#tinycore)
- Metro (ATmega328P):  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); cut `RESET EN` solder bridge
- Metro Mini V2:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); you have to figure out which cap to remove
- <s>Circuit Playground Classic (ATmega32U4)</s>: JTAG pins are not exposed and used for different purposes
- **Pro Trinket 5V/16MHz (USB):** [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO)
- Pro Trinket 3V/12MHz (USB): [MiniCore](supporting-packages.md#minicore)
- **Pro Trinket 5V/16MHz (FTDI)**: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO)
- Pro Trinket 3V/12MHz (FTDI): [MiniCore](supporting-packages.md#minicore)
- ItsyBitsy 32u4 (3V)
- **ItsyBitsy 32u4 (5V)**: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- Bluefruit Micro
- ATmega32u4 Breakout Board: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- **SEESAW Breakout ATtiny817**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore)
- **SEESAW Breakout ATtiny1616**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore)

## Olimex boards

- Olimex-328: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO)
- Olimex-32u4: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo); JTAG pins are A0-A3
- Olimexino-85: [TinyCore](supporting-packages.md#tinycore)
- <s>eduArdu</s>: JTAG pins are not accessible
- Olimex-Nano: [MiniCore](supporting-packages.md#minicore)
- Olimexino-2560: [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger)
- **AVR-CAN (AT90CAN128)**: [MegaCore](supporting-packages.md#megacore)
- AVR-GSM (ATMega32): [MightyCore](supporting-packages.md#mightycore)
- AVR-IO-M16 (ATmega16): [MightyCore](supporting-packages.md#mightycore)
- **AVR-MT128 (ATmega128)**: [MegaCore](supporting-packages.md#megacore)
- AVR-USB-STK (AT90USB162)
- **AVR-USB-162 (AT90USB162)**

## Seeed Studio boards

- Seeeduino V3.0: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); switch M_RST_AUTO to manual
- <u>Seeeduino v4</u>:  [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); remove `C14` and RESET LED (next to RESET button)
- <u>Stalker</u>: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); do not connect DTR
- Seeeduino Lotus: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) (UNO); remove `C6` and RESET LED (next to RESET button)
- Seeeduino Lite: [AvrDebugger](supporting-packages.md#avrdebugger) (Leonardo)
- Seeeduino Nano: [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger), `C6` needs to be removed
- Seeeduino Mega: [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger), JTAG pins: A4-A7

## Azduino boards by Spence Konde

- **ATtiny841 dev. board**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny1634 dev. board**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny88 breakout board (assembled)**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny828 breakout board (assembled)**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny167 dev. board**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny43 dev. board**: [TinyCore](supporting-packages.md#tinycore)

- **ATtiny3217 breakout board (assembled)**: [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore)

## Miscellaneous boards

- <u>MH-ET LIVE (ATtiny88)</u>: [TinyCore](supporting-packages.md#tinycore)
- <s>Digispark (ATtiny85)</s>: RESET pin is set to be a GPIO; HV programming needed before the board can be debugged
- <u>Digispark Pro (ATtiny167)</u>: [TinyCore](supporting-packages.md#tinycore)
- <u>Pololu A-Star 328PB Micro</u>: [MiniCore](supporting-packages.md#minicore)
- **Thinary Nano Every (ATmega4808)**: [MegaCoreX](supporting-packages.md#megacorex); the only supported pinout is `Nano 4808`; serial I/O via `Serial`; `LED_BUILTIN` is digital pin 9 (PA7); no bootloader support because there is a `JTAG2UPDI` programmer on board
