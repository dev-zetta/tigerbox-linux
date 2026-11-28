# Failed Red1NC Fastboot RAM copy experiment

This directory retains the source of an unsuccessful 2026-11-28 diagnostic. It is evidence, not an installation or recovery method. Do not run `red1nc-ram-diagnostic-v17.py` on a device.

Red1NC was identified in signed U-Boot Fastboot by serial `ciRj397QhipnJX4ow8apQd`. The first 1 MiB staged kernel chunk returned Fastboot `OKAY`, but `oem ucmd go 0x65bf0000` timed out after 30 seconds. The Fastboot USB device continued enumerating briefly without answering `getvar product`; a host USB reset then detached it. The LCD remained at the TigerBox logo after the preceding direct `bootm` attempt. No Linux USB console appeared. These observations do not prove which instruction or memory access stalled.

No eMMC write was requested by this diagnostic. It must not be used to infer that the saved automatic boot environment works or that the root password has been set. The next test is a true cold power-on with no RESET button and observation of LCD and USB.
