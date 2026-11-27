# TigerBox Touch 1231 PCB photo evidence

The 13 user-uploaded JPEGs in this directory are byte-for-byte copies of the chat attachments. `SHA256-MANIFEST.tsv` records each original attachment path, byte count, and SHA-256. This is a photographic inventory of the board marked `BTS84_V5_20200622`; its physical identity relative to the saved eMMC backups has not been established.

## Visible integrated circuits and modules

| Location and photos | Visible marking | Identification | Confidence and limit |
| --- | --- | --- | --- |
| Large square at center of component side, `15403.jpg`, `15413.jpg` | Rockchip marking partially visible | RK3128 application processor | High from the saved recovery's `rk312x` identity, working RK3128 RAM boot, and the older-board wiki; the exact package suffix is unreadable in these photographs. |
| Two rectangular packages above the SoC, `15403.jpg`, `15413.jpg`, `15414.jpg` | Micron logo; `D9PTK` appears on one or both packages | External DRAM, exact part and density not decoded | High for memory role from placement and routed bus, medium for the short package code. The older wiki lists Samsung DRAM instead, so its part number does not apply to these photographed packages. |
| Large package below the SoC, `15405.jpg`, `15406.jpg` | `SEC`, `B041`, `KLM8G1GETF` visible | Samsung KLM8G1GETF-B041 8 GB eMMC | High, consistent with the backed-up roughly 8 GB eMMC user area and Samsung family datasheet. |
| Square IC amid power inductors and battery connector, `15404.jpg` | Rockchip `RK816-1` appears on package | RK816-series power management IC | High for family and function; suffix should be rechecked under better lighting. |
| 28-pin IC near eMMC and 26 MHz crystal, `15407.jpg`, `15405.jpg` | `BK3266` | Beken Bluetooth audio SoC | High from visible marking and the older-board wiki. |
| 16-pin IC near loudspeaker wiring, `15410.jpg`, `15414.jpg` | `ANT8823`, `YD2044` | ChipSourceTek ANT8823 audio power amplifier | High from marking and manufacturer's product page; `YD2044` is treated as a secondary package code. |
| 16-pin IC near flex/epoxy assembly, `15408.jpg`, `15413.jpg` | `SONIX SN8F5702SG` | SONiX SN8F5702-series 8051 microcontroller | High for family; its particular task on this board is unverified. |
| Small IC by the `WiFi` silkscreen, RF connector and 26 MHz crystal, `15406.jpg`, `15405.jpg` | Not reliably legible | Wi-Fi radio or companion device, exact part unknown | Location suggests RF role, but electrical function and exact marking are unverified. |
| Small square IC on reverse near the lower right test-pad group, `15411.jpg` | Not legible | Unknown IC | No identification from these photos. |
| Small unmarked packages in the power section, `15404.jpg`, `15413.jpg` | Not legible | Regulators, switches, or support ICs, exact functions unknown | Do not assign part numbers from board placement alone. |
| Flex and black encapsulant assembly, `15408.jpg`, `15409.jpg`, `15414.jpg` | No readable IC marking | Attached module with obscured circuitry | The older wiki lists an NFC module, but these photos alone do not establish which obscured assembly provides NFC. |

## Older revision documentation checked

The public [TigerBox reverse-engineering repository](https://github.com/tigerbox-reverse-engineering/tigerbox) was checked at commit `644c738d295ab26bdf97991ac8115d4a02e98a81`. Its [Hardware Overview](https://github.com/tigerbox-reverse-engineering/tigerbox/wiki/Hardware-Overview) identifies RK3128, BK3266, Samsung K4B2G1646F-BYMA RAM, 8 GB eMMC and an NFC module on the older board. The Samsung RAM marking differs from the two Micron-marked packages in these photos. The repository's `docs/` directory has RK3128, BK3266 and Samsung RAM PDF datasheets and no documented signing-key or secure-boot remedy.

The older [UART guide](https://github.com/tigerbox-reverse-engineering/tigerbox/wiki/UART-ADB-Root) documents a 3.3 V, 115200-baud console and identifies TX, RX and a separate ground pad in `pics/Backside-UART.jpg`. That image's pad and surrounding component geometry match the **right-hand TX/RX pair** in this board's `15417.jpg`; the left-hand pair has a different context and its purpose remains unknown. The guide is useful evidence for the likely boot-console pads, but the voltage and ground on this specific revision still require measurement before attaching an adapter.

Manufacturer references: [Samsung eMMC family datasheet](https://dfsales.com/storage/product/specsheets/2007301503_Samsung-KLM8G1GETF-B041.pdf), [ChipSourceTek ANT8823](https://en.chipsourcetek.com/Audio-Chip/2024.html), [SONiX SN8F5702 series](https://www.sonix.com.tw/webapi/fl200008/SN8F570213_V3.1_EN.pdf).
