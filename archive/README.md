# Local archive outside Git

The adjacent `TigerBox` workspace contains full device backups, root images, build trees, and failed trials. These files are deliberately outside this Git repository because they total tens of gigabytes and some contain device-specific userdata. Their paths below are relative to the parent workspace of this repository. Hashes are from the existing verified backup manifests or a local SHA-256 check; the complete images were not rehashed during repository creation.

| Device or artifact | Relative archive path | Bytes | SHA-256 | Scope |
| --- | --- | ---: | --- | --- |
| Green1 stock backup | `tigerbox-stock-2026-11-19-fe168895.Ca04Jj/mmcblk0.img` | 7,818,182,656 | `d8d6e5ee507c0daafab05912e433961dc554cce193a675666a46f3b9a994b555` | Complete eMMC user area before Linux experiments; CID ends `fe168895` |
| Original broken Android backup | `tigerbox-1231-custom-2026-11-19-b6ba88f9.qweAw5/mmcblk0.img` | 7,818,182,656 | `459169afe788ace4e8f6b63fe0111daa44d7e3a3a491c1da1e06c6562d7c878b` | Complete eMMC user area; CID ends `ba88f9` |
| Green1 factory signed U-Boot | `linux-6.18-ram-boot/evidence/sacrificial-stock-fe168895-2026-11-20/uboot-original-4m.img` | 4,194,304 | `1f224a6a88b81da472e835244ddf91c0f5089d82568fa144b1c1a41aee315483` | Recovery artifact for signed second stage |
| Green1 factory-only resource | `linux-6.18-ram-boot/evidence/lcd-diagnostics-2026-11-27/donor-fe168895/resource-factory-only-4m.img` | 4,194,304 | `29a6b75088ef14cca62ecdc0da633b10d6ebf054f114ae0cbe80540db22baf73` | Factory LCD tree and logo; a copy is also tracked under `boot/green1` to rebuild the tested resource |

The full [Green1 cold-boot investigation](../docs/green1-cold-boot.md) points to the archived trial details. This table identifies files; it is not a claim that a complete restore from the current auto-Linux state has been retested.
