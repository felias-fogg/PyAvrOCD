# Supported MCUs

This is the list of the AVR MCUs that are supposedly compatible with
PyAvrOCD. MCUs tested with PyAvrOCD are marked in bold.  Underlined MCUs are sitting on my desk and are waiting to be
tested. MCUs known not to work with PyAvrOCD are struck out. All other MCUs listed are most probably compatible because their
close cousins are. However, this assumption can be wrong, as I have experienced repeatedly.

MCUs marked with an asterisk are supported by the [simulator simavr](supported-simulator.md).

| MCU | Debug interface | Debug-capable Arduino package |
|-----|-----------------|-----------------|
| **AT90CAN32** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **AT90CAN64** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **AT90CAN128** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| AT90PWM1 | debugWIRE | – |
| <u>AT90PWM2B</u> | debugWIRE | – |
| AT90PWM3 | debugWIRE | – |
| AT90PWM3B | debugWIRE | – |
| <u>AT90PWM81</u> | debugWIRE | – |
| AT90PWM161 | debugWIRE | – |
| <u>AT90PWM216</u> | debugWIRE | – |
| AT90PWM316 | debugWIRE | – |
| AT90USB82 | debugWIRE | – |
| **AT90USB162**\* | debugWIRE | – |
| AT90USB646 | JTAG | – |
| AT90USB647 | JTAG | – |
| <u>AT90USB1286</u> | JTAG | – |
| AT90USB1287 | JTAG | – |
| <s>ATmega8</s>\* | – | [MiniCore](supporting-packages.md#minicore) |
| <s>ATmega8A</s> | – | [MiniCore](supporting-packages.md#minicore) |
| <u>ATmega8HVA</u> | debugWIRE | – |
| <u>ATmega8U2</u> | debugWIRE | – |
| **ATmega16**\*[^2] | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega16A**[^2] | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega16HVA | debugWIRE | – |
| <u>ATmega16HVB</u> | debugWIRE | – |
| ATmega16HVBrevB | debugWIRE | – |
| ATmega16M1\* | debugWIRE | – |
| ATmega16U2 | debugWIRE | – |
| ATmega16U4 | JTAG | – |
| ATmega32\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega32A** | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega32C1 | debugWIRE | – |
| ATmega32HVB | debugWIRE | – |
| ATmega32HVBrevB | debugWIRE | – |
| <u>ATmega32M1</u> | debugWIRE | – |
| <u>ATmega32U2</u> | debugWIRE | – |
| **ATmega32U4**\* | JTAG | [AvrDebugger](supporting-packages.md#avrdebugger) |
| **<s>ATmega48</s>**\*[^1] | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega48A** | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega48P**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega48PA**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega48PB** | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| ATmega64[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega64A**[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega64C1 | debugWIRE | – |
| ATmega64HVE2 | debugWIRE | – |
| <u>ATmega64M1</u>\* | debugWIRE | – |
| ATmega64RFR2 | JTAG | – |
| **<s>ATmega88</s>**\*[^1] | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega88A** | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega88P**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega88PA**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega88PB** | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| ATmega128\* | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega128A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega128RFA1\* | JTAG | – |
| ATmega128RFR2\* | JTAG | – |
| **ATmega162** | JTAG | [MajorCore](supporting-packages.md#majorcore) |
| ATmega164A | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega164P\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega164PA**\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega165A | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega165P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega165PA** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega168**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore), [AvrDebugger](supporting-packages.md#avrdebugger) |
| **ATmega168A** | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega168P**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega168PA**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega168PB** | debugWIRE | [MiniCore](supporting-packages.md#minicore), [XMiniCore](supporting-packages.md#xminicore) |
| ATmega169A | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega169P** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega169PA | JTAG | [MegaCore](supporting-packages.md#megacore) |
| <u>ATmega256RFR2</u> | JTAG | – |
| ATmega324A\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega324P**\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega324PA\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega324PB** | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega325 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega325A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega325P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega325PA | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega328**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore) |
| **ATmega328P**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore), [XMiniCore](supporting-packages.md#xminicore), [AvrDebugger](supporting-packages.md#avrdebugger) |
| **ATmega328PB**\* | debugWIRE | [MiniCore](supporting-packages.md#minicore), [XMiniCore](supporting-packages.md#xminicore) |
| ATmega329[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega329A[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega329P**[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega329PA[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega406 | JTAG | – |
| **ATmega640** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega644**\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega644A** | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega644P\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega644PA | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega644RFR2 | JTAG | – |
| ATmega645 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega645A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega645P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega649 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega649A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega649P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega808** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega809** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega1280**\* | JTAG | [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger) |
| **ATmega1281**\* | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega1284\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| **ATmega1284P**\* | JTAG | [MightyCore](supporting-packages.md#mightycore) |
| ATmega1284RFR2 | JTAG | – |
| **ATmega1608** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega1609** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega2560**\* | JTAG | [MegaCore](supporting-packages.md#megacore), [AvrDebugger](supporting-packages.md#avrdebugger) |
| **ATmega2561**\* | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega2564RFR2 | JTAG | – |
| **ATmega3208** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega3209** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| ATmega3250 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega3250A[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega3250P**[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega3250PA[^2] | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega3290 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega3290A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega3290P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega3290PA | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega4808** | UPDI | [MegaCoreX](supporting-packages.md#megacorex) |
| **ATmega4809** | UPDI | [MegaCoreX](supporting-packages.md#megacorex), [megaAvrDebugger](supporting-packages.md#megaavrdebugger) |
| ATmega6450 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega6450A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega6450P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega6490 | JTAG | [MegaCore](supporting-packages.md#megacore) |
| **ATmega6490A** | JTAG | [MegaCore](supporting-packages.md#megacore) |
| ATmega6490P | JTAG | [MegaCore](supporting-packages.md#megacore) |
| <s>ATmega8515</s> | – | [MajorCore](supporting-packages.md#majorcore) |
| <s>ATmega8535</s> | – | [MightyCore](supporting-packages.md#mightycore) |
| ATmegaS64M1 | debugWIRE | – |
| ATmegaS128 | JTAG | – |
| <s>ATtiny4</s> | – | – |
| <s>ATtiny5</s> | – | – |
| <s>ATtiny9</s> | – | – |
| <s>ATtiny10</s> | – | – |
| <s>ATtiny11</s> | – | – |
| <s>ATtiny12</s> | – | – |
| ATtiny13\* | debugWIRE | [MicroCore](supporting-packages.md#microcore) |
| **ATtiny13A**\* | debugWIRE | [MicroCore](supporting-packages.md#microcore) |
| <s>ATtiny15</s> | – | – |
| <s>ATtiny20</s> | – | – |
| **ATtiny24**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| ATtiny24A | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny25**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| <s>ATtiny26</s> | – | [TinyCore](supporting-packages.md#tinycore) |
| <s>ATtiny40</s> | – | – |
| **ATtiny43U** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| ATtiny44\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny44A** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny45**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny48** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny84**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny84A** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny85**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny87** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny88** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| <s>ATtiny102</s> | – | – |
| <s>ATtiny104</s> | – | – |
| **ATtiny167** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny202** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny204** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny212** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny214** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| ATtiny261 | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny261A** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny402** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny404** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny406** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny412** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny414** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny416** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| <u>ATtiny417</u> | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny424** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny426** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| <u>ATtiny427</u> | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny441** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| ATtiny461 | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny461A** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny804** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny806** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| ATtiny807 | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny814** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny816** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny817** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny824** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny826** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| <u>ATtiny827</u> | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny828** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny841** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| ATtiny861 | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny861A** | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny1604** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1606** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1607** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1614** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1616** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| <u>ATtiny1617</u> | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1624** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1626** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| <u>ATtiny1627</u> | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny1634**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny2313**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny2313A**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| **ATtiny3216** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny3217** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny3224** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny3226** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny3227** | UPDI | [megaTinyCore (debug-configured)](supporting-packages.md#megatinycore) |
| **ATtiny4313**\* | debugWIRE | [TinyCore](supporting-packages.md#tinycore), [ATTinyCore (debug-configured)](supporting-packages.md#attinycore) |
| AVR16DD14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16DD20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR16DD28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16DD32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16DU14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16DU20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR16DU28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16DU32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR16EA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16EA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16EA48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16EB14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16EB20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR16EB28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR16EB32** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR16LA14[^3] | UPDI | – |
| AVR16LA20[^3] | UPDI | – |
| AVR16LA28[^3] | UPDI | – |
| AVR16LA32[^3] | UPDI | – |
| **AVR32DA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DA28S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DA32S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DA48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DA48S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR32DB28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DB32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DB48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DD14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DD20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR32DD28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DD32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DU14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DU20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR32DU28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32DU32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR32EA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32EA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32EA48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32EB14 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32EB20 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR32EB28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32EB32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR32LA14[^3] | UPDI | – |
| AVR32LA20[^3] | UPDI | – |
| AVR32LA28[^3] | UPDI | – |
| AVR32LA32[^3] | UPDI | – |
| AVR32SD20[^3] | UPDI | – |
| AVR32SD28[^3] | UPDI | – |
| <u>AVR32SD32</u>[^3] | UPDI | – |
| **AVR64DA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA28S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA32S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA48S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA64 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DA64S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64DB28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DB32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DB48 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64DB64 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| <u>AVR64DD14</u> | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| <u>AVR64DD20</u> | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64DD28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64DD32** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64DU28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64DU32** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64EA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR64EA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR64EA48** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR128DA28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA28S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA32 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA32S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR128DA48** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA48S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA64 | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| AVR128DA64S | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR128DB28** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| <u>AVR128DB32</u> | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| **AVR128DB48** | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |
| <u>AVR128DB64</u> | UPDI | [DxCore (debug-configured)](supporting-packages.md#dxcore) |

[^1]: The ATmega48 and ATmega88 (without an A- or P-suffix) sitting on my desk suffer from the problem that they either cannot be switched to debugWIRE mode, or, if you are successful, they become unresponsive. I suspect that this applies to all chips labeled this way. Even chips recently purchased through an official distributor had these issues. For this reason, PyAvrOCD will identify these chips and refuse to handle them.
[^2]: The ATmega16(A), ATmega64(A), ATmega329(P)(A), and ATmega3250(P)(A) MCUs sitting on my desk (and bought through an official distributor) have a stuck-at-one-bit in the program counter. This may lead to problems when you use an unpatched version of AVR-GDB. In this case, backtraces are garbled, and line-stepping might not work as expected. Use the AVR-GDB version shipped with PyAvrOCD instead, which can also be downloaded from the [Releases page of my avr-gdb repo](https://github.com/felias-fogg/avr-gdb/releases/latest).
[^3]: The AVR LA- and SD-MCUs have not been tested yet at all.