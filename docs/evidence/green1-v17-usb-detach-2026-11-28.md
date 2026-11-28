# Green1 v17 normal boot USB observation, 2026-11-28

The operator powered Green1 on normally with USB attached, without holding RESET. The LCD reached the Armbian login or root shell. The host's kernel log recorded Linux USB gadget `0525:a4a7` on port `1-1` at 12:47:34 local time, including `/dev/ttyACM0` and manufacturer string `Linux 6.6.89-tigerbox-armbian-audio-v17 with 10180000.usb`; it recorded a disconnect at 12:47:35. Green1 did not reappear in USB sysfs after Armbian reached the LCD. The operator unplugged and reconnected only the USB cable while Green1 remained powered and at Armbian; the host recorded no new USB enumeration. This establishes a transient gadget on this boot, not a persistent host shell. Green1's eMMC CID was not read during this boot, so the unit identity is based on the operator's identification and the matching v17 gadget string; no live Armbian journal, critical chain, or audio register sample was obtained.

```text
Nov 28 12:47:34 gmax-rig1 kernel: usb 1-1: New USB device found, idVendor=0525, idProduct=a4a7, bcdDevice= 6.06
Nov 28 12:47:34 gmax-rig1 kernel: usb 1-1: Manufacturer: Linux 6.6.89-tigerbox-armbian-audio-v17 with 10180000.usb
Nov 28 12:47:34 gmax-rig1 kernel: cdc_acm 1-1:2.0: ttyACM0: USB ACM device
Nov 28 12:47:35 gmax-rig1 kernel: usb 1-1: USB disconnect, device number 90
```
