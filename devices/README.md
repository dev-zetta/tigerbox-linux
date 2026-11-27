# Tested devices

This table is generated from [inventory.csv](inventory.csv) with `python3 tools/render_devices.py`. An eMMC CID identifies a unit only when read from that unit or from its CID-verified backup; a board revision requires a photo or direct inspection tied to the same unit. `Unknown` means a component or marking has not been identified, and `Unverified` means no qualifying test result is recorded. The `photo-v5-unlinked` row describes physical evidence and is deliberately not counted as a CID-identified device.

<!-- DEVICE_TABLE_START -->
| Device | Nickname | eMMC CID | PCB revision | SoC | DRAM | eMMC marking/name | LCD | Wi-Fi | Baseline | Linux 6.6 RAM | Linux 6.6 cold eMMC | Last checked | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| green1 | Green1 | 15010038475446345206f710fe168895 | unknown | RK3128 | unknown | 8GTF4R | 480x800 RGB; panel IC unknown | unknown | Stock Android 5.1.1 | USB shell; upright LCD; Armbian systemd PID1 | Armbian 26.2.1; upright LCD; USB shell; writable eMMC root | 2026-11-27 | [record](../docs/green1-armbian-boot.md) |
| original | Original | 150100384754463452063fefb6ba88f9 | unknown | RK3128 | unknown | 8GTF4R | unknown | unknown | Broken customized Android 5.1.1 | Unverified on 6.6 | Unverified | 2026-11-27 | [record](../archive/README.md) |
| stock-3a8865 | — | 1501003847544634520638f5f43a8865 | unknown | RK3128 | unknown | unknown | 480x800 RGB; panel IC unknown | unknown | Stock Android Recovery readable | USB shell and readable LCD | Unverified | 2026-11-27 | [record](../docs/stock-3a8865.md) |
| stock-e97e3 | Black1 | 15010038475446345206c14ff47e97e3 | unknown | RK3128 | 512 MiB physical; chip marking unknown | 8GTF4R | 480x800 RGB; panel IC unknown | unknown | Stock Android Recovery ADB; bottom light on; speakers audible | USB shell; backlit blank LCD; SPK silent | Direct eMMC Linux boot verified; automatic boot pending; no USB after latest reset | 2026-11-27 | [record](../docs/stock-e97e3.md) |
| photo-v5-unlinked | — | — | BTS84_V5_20200622 | RK3128 family | Micron D9PTK | Samsung KLM8G1GETF-B041 | unknown | unreadable IC by WiFi label | Photographed PCB not tied to a CID | Unverified | Unverified | 2026-11-19 | [record](../hardware/photos/v5/PCB-INVENTORY.md) |
| red1nc | Red1NC | 15010038475446345206de9c4852a773 | BTS84_V5_20200622 | RK3128 | not shown | 8GTF4R; Samsung KLM8G1GETF | 480x800 RGB; 26 MHz; panel IC unknown | Realtek 8189FTV marking; factory DT says rtl8189fs | Stock Recovery; SPKL piano loud and clear | USB shell; upright LCD; SPKL piano loud and clear; no eMMC writes | Unverified | 2026-11-27 | [record](../docs/red1nc.md) |
<!-- DEVICE_TABLE_END -->

The complete CID is retained so Green1 cannot be confused with the original broken-Android unit or the other stock tester when cables are swapped. The user-assigned nickname is Green1; other IDs are provisional archive labels. Update the row and its evidence in the same commit after each RAM, eMMC, display, or peripheral test. For 30+ units, add one row per actual CID and keep spare boards with no CID as separate unlinked evidence rows.
