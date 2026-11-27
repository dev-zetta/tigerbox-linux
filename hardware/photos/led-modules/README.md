# TigerBox light assemblies

The [first user-supplied photo](15648.jpg) shows two separate two-wire light assemblies. The user identifies the larger diffused panel as the front-logo light and the smaller board as the bottom light. The power button has a third assembly with three LEDs, which is not shown in this photo. These are physical assemblies, not LCD display panels. Neither photo has been tied to an eMMC CID or PCB revision, so do not assign the pictured modules to a specific inventory row solely from the image.

The [second photo](15649.jpg) shows the bottom light's four visible LED packages on a small board marked `LED_V2_20180801`; its red and black two-wire lead enters a connector on a daughter board, which connects to the main board through a red ribbon cable. This is the path described by the user. The photo does not reveal which ribbon conductors carry the LED-controller outputs.

The copied `15648.jpg` is byte-for-byte identical to `.codex-attachments/616488a9-129c-428d-a054-f8dfad3c4f5b/e694b5f7-3c94-4d60-a54b-be130f069771/15648.jpg`: 151,421 bytes, SHA-256 `c3c5f547632bcc794dcb466eb62ab569b5547f5448976630b6bec44776ae1ee9`. The copied `15649.jpg` is byte-for-byte identical to `.codex-attachments/ad7ea629-aa60-487c-b0ac-aabc1539c72c/e2522b56-44a7-448f-9ed0-2fdcc58853cc/15649.jpg`: SHA-256 `8797c2d65b67e3296df6c2c0fc9290cb655e63cd77fd8b063363e8cfcf7d583c`.

The factory Green1 device tree names three GPIO LED lines and an SN3199 LED controller on I²C2 at address `0x64`. The exact output channel reaching the bottom board remains to be identified by a live test.
