# Red1NC PCB photo evidence

Red1NC is the user's working, disassembled TigerBox. These five JPEGs are byte-for-byte copies of the uploaded attachments; [SHA256-MANIFEST.tsv](SHA256-MANIFEST.tsv) records their sizes, hashes, and original paths. Red1NC has not been connected or identified by eMMC CID in this record. It is distinct from Green1 and Black1, and the photos do not establish whether it is the same physical board as the earlier [unlinked V5 photo set](../v5/PCB-INVENTORY.md).

| Photos | Visible marking or connection | What the photo establishes | Limit |
| --- | --- | --- | --- |
| `15669.jpg`, `15670.jpg` | `BTS84_V5_20200622` | Red1NC main PCB revision V5 | Exact build date is a PCB design marking, not proof of unit manufacture date. |
| `15669.jpg` | Samsung `SEC 043`, `B041`, `KLM8G1GETF` | Samsung KLM8G1GETF eMMC package | Capacity and CID have not been read on Red1NC. |
| `15670.jpg` | Richtek `RK816B-1` | Power-management IC marking | Electrical configuration is unmeasured. |
| `15669.jpg` | Realtek `8189FTV` by `WiFi` silkscreen and antenna connector | Wi-Fi IC marking | Driver and board wiring are unverified. |
| `15671.jpg`, `15672.jpg` | SONiX `SN8F5702...SG` | SN8F5702-family microcontroller marking | Suffix is partly obscured; its firmware and role are unverified. |
| `15668.jpg`, `15671.jpg`, `15672.jpg` | `FM1751Q` appears beside 27.120 MHz crystal and `NFC` wires | Candidate NFC-controller marking | Exact suffix and electrical role need a sharper straight-on photo or a read of the factory device tree. |
| `15669.jpg`, `15670.jpg` | `BAT`, `LOGO`, `SPKL`, `SPKR` | Battery, logo-light, and left/right speaker connector labels | These labels do not identify the speaker amplifier or prove which power rail enables it. |
| `15671.jpg`, `15669.jpg` | Beken logo, short package code partly legible | Another controller near eMMC and Wi-Fi area | Exact part marking is not reliable enough to assign here. |
| `15668.jpg`, `15671.jpg` | LCD ribbon and nearby support parts | LCD connection location | LCD panel IC, pinout, and timings are not shown. |

These images help narrow Wi-Fi, PMIC, and NFC research for a V5 board. They do **not** establish the amplifier part on Red1NC or the hardware revision of Green1 or Black1. To identify the speaker path, the most useful next evidence is a full, sharp photo of each PCB side and closeups of all ICs and traces near `SPKL` and `SPKR`, including any IC under a shield; a photo of the PCB revision and SoC marking in the same frame would tie the observations together. No soldering or probing is needed for those photos.

Green1 and Black1's saved factory device trees declare `wifi_chip_type = "rtl8189fs"`, while Red1NC's photographed package reads `8189FTV`. Red1NC's own factory device tree has not yet been read, so the package marking is a reason to verify its exact SDIO ID and firmware before reusing either unit's Wi-Fi configuration. No Linux Wi-Fi boot on Red1NC has been tested.
