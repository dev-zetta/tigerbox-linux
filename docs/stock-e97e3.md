# Stock LED reference unit ending e97e3

Android Recovery ADB identified this separate TigerBox by eMMC CID `15010038475446345206c14ff47e97e3`, eMMC name `8GTF4R`, and `/proc/cpuinfo` hardware `Rockchip RK3128`. Its PCB revision, DRAM marking, and LCD panel have not been tied to a photo. The user observed that the small bottom light was on while this unit was in Recovery.

The Recovery root filesystem is RAM backed; the only mounted eMMC filesystem was `/metadata`. A previously saved static ARM Recovery shell and BusyBox were copied into Recovery RAM to perform read-only inspection. The factory kernel exposed `2-0064` on I²C2, bound to the `sn3199` driver, with a `led_debug` sysfs attribute that read `1`. Its live `sdb-gpio` device-tree cells were `0x4e 0x15 0x01`, matching the earlier factory resource tree and resolving to GPIO3 pin 21. No LED registers or eMMC sectors were written on this unit.

The [factory LED analysis](evidence/stock-e97e3-music-light.txt) relates these observations to the stock app and kernel. The hardware link between the SN3199 controller and the bottom assembly is strongly supported by the stock app's music-light control path and the simultaneous observed state, but exact output wiring still needs a controlled Green1 test.
