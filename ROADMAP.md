# Roadmap

| Milestone | Current state | Acceptance check |
| --- | --- | --- |
| Native kernel boot | Green1 complete | Power-off to Linux with USB shell and upright LCD |
| Armbian root filesystem | eMMC block access cold-booted; [read-only RAM root probe](docs/green1-root-probe.md) built | Root mounts by stable identifier, login works on USB and LCD |
| Recovery and update path | RAM USBplug resource update and readback tested; restore pending | Enter a recovery mode from an auto-booting unit and restore a known image with readback |
| Board variants | V5 photo evidence; V3/V4 unverified | Link each physical silkscreen to a CID and record component/panel differences |
| Wi-Fi | Pending | Identify radio per revision, load firmware/driver, associate, transfer, and reconnect after reboot |
| Audio, buttons, touch | Pending | Test each peripheral on a named CID and revision |
| UI | Pending | Define display orientation, input flow, and power behavior; validate on hardware |
| Fleet image | Pending | Reproducible build, signed-stage compatibility, scripted install, and staged rollout across the 30+ units |
