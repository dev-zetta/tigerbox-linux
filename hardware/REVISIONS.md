# PCB revisions

| Marking | Evidence | Known hardware | Compatibility status |
| --- | --- | --- | --- |
| V3 | User recalls this revision; no linked board evidence yet | Unknown | Not tested |
| V4 | User recalls this revision; no linked board evidence yet | Unknown | Not tested |
| `BTS84_V5_20200622` | [13 original photos](photos/v5/PCB-INVENTORY.md) | RK3128 family, Micron-marked DRAM, Samsung `KLM8G1GETF-B041` eMMC, RK816-series PMIC, BK3266, SONIX SN8F5702SG, ANT8823; see photo inventory for confidence and limits | Not linked to a CID; Linux boot compatibility on this physical PCB is not yet established |

The older [TigerBox reverse-engineering repository](https://github.com/tigerbox-reverse-engineering/tigerbox) documents a board with Samsung RAM, while the photographed V5 board has Micron-marked packages. That is a real component difference in the available evidence; it does not yet prove which revision or units use each memory part. The Green1, original, and stock test CIDs have no photographed silkscreen association, so their revision stays `unknown` in the [device table](../devices/README.md).

The [Green1 and Black1 factory resource comparison](../docs/evidence/green1-black1-hardware-audio.md) confirms the same configured SoC, PMIC family, internal audio codec, speaker-control pins, and SN3199 light controller, but different LCD pixel-clock and battery settings. The physical amplifier part on either unit remains unverified. Keep their device-tree profiles distinct until a CID-linked PCB photo or hardware measurement identifies each board revision.

The [separate light-assembly photos](photos/led-modules/README.md) record the larger front-logo panel and smaller bottom board as two-wire modules. A second photo shows the bottom board's two-wire lead entering a daughter board, which connects to the main board by red ribbon cable. The power button has a third three-LED assembly according to the user. These photographs have no proven link to Green1's CID or a board revision; verify physical LED routing on each revision before applying Green1's GPIO or SN3199 mapping.

For the next unit, photograph both PCB sides with a legible revision marking, record the eMMC CID from that same physical unit, and capture the LCD panel selection and Wi-Fi chip marking before selecting a device tree. Do not infer the PCB revision from an ARM CPU revision number or the Android `ro.revision` property.
