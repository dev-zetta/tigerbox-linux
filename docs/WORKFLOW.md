# Project workflow

For device recovery and flashing, follow the [current runbook](DEVICE-RECOVERY-RUNBOOK.md) before the dated experiment records. It requires a measured reason for each physical restart, one bounded fresh-connection attempt, and a stop when the transport or readback fails. The dated records preserve the evidence and may describe states that have since changed.

Add a row to `devices/inventory.csv` when a unit is first identified, using its complete eMMC CID only after a live read or an existing CID-verified backup. Record the PCB silkscreen revision only after a photo or direct inspection ties it to that same unit. Run `python3 tools/render_devices.py` to regenerate the Markdown table and `python3 tools/render_devices.py --check` before committing.

Keep source, small tested boot artifacts, exact configuration files, hashes, and concise host/device logs in Git. Keep full eMMC images, root filesystems, build directories, and experimental raw dumps in the adjacent archive workspace; update [archive/README.md](../archive/README.md) with the path, size, checksum, and device ID. Preserve failed candidates in the archive instead of replacing their evidence.

For each device test, record the baseline CID, current artifact hashes, exact write range, readback method, USB mode, screen result, and whether the observation came from a RAM launch, software reboot, or full power cycle. A new board revision starts with an inventory and read-only comparison before reusing Green1's DTB or boot image. Treat LCD panel selection, Wi-Fi chip, power control, and eMMC wiring as revision-specific until measured.

Commit small, reviewable checkpoints with the observed result in the message. Keep a source change, build result, RAM test, eMMC write/readback, and cold boot as distinct evidence gates. Update the device table in the commit that changes a unit's tested status.
