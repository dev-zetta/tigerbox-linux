# Red1NC PCB photo evidence

Red1NC is the user's disassembled TigerBox. The PCB and console JPEGs are byte-for-byte copies of the uploaded attachments; [SHA256-MANIFEST.tsv](SHA256-MANIFEST.tsv) records their sizes, hashes, and original paths. Android Recovery identified it by eMMC CID `15010038475446345206de9c4852a773`; the [device record](../../../docs/red1nc.md) contains that readback. It is distinct from Green1 and Black1, and the photos do not establish whether it is the same physical board as the earlier [unlinked V5 photo set](../v5/PCB-INVENTORY.md).

| Photos | Visible marking or connection | What the photo establishes | Limit |
| --- | --- | --- | --- |
| `15669.jpg`, `15670.jpg` | `BTS84_V5_20200622` | Red1NC main PCB revision V5 | Exact build date is a PCB design marking, not proof of unit manufacture date. |
| `15669.jpg`, `15674.jpg`, `15678.jpg` | Samsung `SEC 043`, `B041`, `KLM8G1GETF` | Samsung KLM8G1GETF eMMC package | The Recovery-reported eMMC name is `8GTF4R`; its CID and capacity are in the device record. |
| `15670.jpg` | Richtek `RK816B-1` | Power-management IC marking | Electrical configuration is unmeasured. |
| `15669.jpg`, `15674.jpg`, `15678.jpg` | Realtek `8189FTV` by `WiFi` silkscreen and antenna connector | Wi-Fi IC marking | Driver and board wiring are unverified. |
| `15671.jpg`, `15672.jpg` | SONiX `SN8F5702...SG` | SN8F5702-family microcontroller marking | Suffix is partly obscured; its firmware and role are unverified. |
| `15668.jpg`, `15671.jpg`, `15672.jpg` | `FM1751Q` appears beside 27.120 MHz crystal and `NFC` wires | Candidate NFC-controller marking | Exact suffix and electrical role need a sharper straight-on photo or a read of the factory device tree. |
| `15669.jpg`, `15670.jpg`, `15674.jpg`, `15676.jpg` | `BAT`, `LOGO`, `SPKL`, `SPKR` | Battery, logo-light, and left/right speaker connector labels | These labels do not identify the speaker amplifier or prove which power rail enables it. One speaker was later attached at SPKL for the factory playback test. |
| `15677.jpg`, `15676.jpg` | Beken `BK3266` beside 26 MHz crystal | Beken audio/Bluetooth controller marking | Its function on this board and any connection to the speaker amplifier remain unverified. |
| `15668.jpg`, `15671.jpg` | LCD ribbon and nearby support parts | LCD connection location | LCD panel IC, pinout, and timings are not shown. |

These images help narrow Wi-Fi, PMIC, and NFC research for a V5 board. They do **not** establish the amplifier part on Red1NC or the hardware revision of Green1 or Black1. To identify the speaker path, the most useful next evidence is a full, sharp photo of each PCB side and closeups of all ICs and traces near `SPKL` and `SPKR`, including any IC under a shield; a photo of the PCB revision and SoC marking in the same frame would tie the observations together. No soldering or probing is needed for those photos.

`15681.jpg` shows Red1NC's readable LCD during the RAM-only Linux 6.6 diagnostic. The expected `Unexpected eMMC CID` line records that the Green1-targeted initramfs refused to mount Red1NC's different eMMC root; it does not indicate a failed kernel boot. Green1's [console photos](../green1/README.md) show its separate full Armbian login prompt.

`15682.jpg` records the interrupted root transfer's `Could not mount Armbian read-write` failure. After the full Fastboot sparse transfer, `15692.jpg` records the ext4 online resize and journald boot, `15694.jpg` records the automatic root login, and `15695.jpg` and `15698.jpg` record the Armbian first-run password prompt. The [boot record](../../../docs/red1nc-armbian-boot-2026-11-28.md) distinguishes this successful manually triggered boot from unverified automatic cold boot and host USB access.

`15701.jpg` records a later manually triggered eMMC boot settling at the readable `rk3128-box login:` prompt. Its visible journald message says an uncleanly shut down journal was renamed and replaced. This photo does not prove the shared root password was installed or that Linux boots automatically on cold power-on.

`15702.jpg` shows the provisioned Armbian root mounting read/write and expanding online; `15703.jpg` shows automatic root login, and `15704.jpg` shows the Armbian 26.2.1 shell banner without the previous first-login password prompt. These photos do not reveal or verify the root password hash. `15705.jpg` shows the Armbian shell banner after a RAM-staged scanner located Red1NC's installed Linux resource and handed off to its embedded loader. The [boot record](../../../docs/red1nc-armbian-boot-2026-11-28.md) distinguishes these manual handoffs from the later failed direct-address autoboot hook and its byte-verified Fastboot recovery.

`15706.jpg` shows Red1NC's Armbian 26.2.1 root shell after the first one-time speaker-test image was flashed. The operator reported that its LCD test text appeared before the banner but no speaker sound was heard. The [speaker-test record](../../../docs/red1nc-armbian-audio-smoke-2026-11-28.md) distinguishes this Armbian observation from the earlier audible RAM diagnostic.

`15716.jpg` records the later Armbian root remount and online ext4 resize. `15719.jpg` shows automatic root login and `RED1NC ARMBIAN PIANO 1/3` on the LCD. `15720.jpg` shows `RED1NC AUDIO: aplay round 1 exited 0` above the Armbian banner. The operator heard no sound with both speakers connected. These photos prove userspace PCM playback completed its first round, not that the analog speaker path was active.

`15721.jpg` is a closer view of the third-image boot timestamps: the root filesystem starts online expansion near 43 seconds and finishes near 103 seconds. This explains about one minute of that first boot; it does not establish the cause of the remaining delay or the state of every service.

Red1NC's own [factory control DTB](../../factory-dt/red1nc-control.dtb) declares `wifi_chip_type = "rtl8189fs"`, while its photographed package reads `8189FTV`. Green1 and Black1's factory device trees use the same `rtl8189fs` string. The physical SDIO ID and firmware still need verification before Linux Wi-Fi support can be claimed. No Linux Wi-Fi boot on Red1NC has been tested.
