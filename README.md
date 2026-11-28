# TigerBox Linux

This repository tracks the TigerBox Touch 1231 Linux port, tested hardware, boot sources, and compact evidence. Green1 cold booted Armbian 26.2.1 on Linux 6.6.89 from its eMMC through factory-signed U-Boot, with a USB shell, readable upright LCD text, and a writable ext4 root. The v12 image also cold booted and exposed three factory-derived GPIO LED channels. A v14 SN3199 controller image booted and exposed nine more LED channels; the small bottom light later reacted to audio in a live test. See [the Armbian boot record](docs/green1-armbian-boot.md), [the first-login and service record](docs/green1-first-login-services.md), and [the earlier diagnostic boot record](docs/green1-emmc-diagnostic.md) for exact artifacts and limits.

The [device inventory](devices/README.md) is keyed by eMMC CID, with a separate row for a photographed V5 board that has not been matched to a CID. The [revision matrix](hardware/REVISIONS.md) records confirmed differences and leaves V3/V4 details open until a board is inspected. [Photos and chip inventory](hardware/photos/v5/PCB-INVENTORY.md) preserve the original V5 evidence.

The [boot directory](boot/green1/) contains the original verified resource, [the earlier eMMC-access image](boot/green1/emmc-access/README.md), and the [v11](boot/green1/armbian-v11/README.md), [v12](boot/green1/armbian-v12/README.md), and [v14](boot/green1/armbian-v14/README.md) Armbian images, with their kernels, DTBs, manifests, and signed-U-Boot handoff sources. The [kernel directory](kernel/README.md) records the exact upstream commit, configurations, and build recipe. Full raw eMMC backups, the Armbian root filesystem image, full build trees, and failed intermediate artifacts remain in the adjacent archive workspace; [archive checksums](archive/README.md) identify them without importing tens of gigabytes into Git.

GitHub Actions [validates the device table and tested artifacts](.github/workflows/validate.yml) on pushes and pull requests. A version tag triggers an [unpublished draft release](.github/workflows/draft-release.yml) for review; no tag or release is created by ordinary commits. The release notes limit the current package to Green1's experimental Armbian image.

## Current status

| Area | Status | Evidence or next gate |
| --- | --- | --- |
| Signed boot chain | Green1 cold boots Linux 6.6.89 and Armbian 26.2.1 from eMMC | [Armbian cold boot record](docs/green1-armbian-boot.md) |
| LCD console | Readable and upright after cold boot | 480×800 scanout with console rotation 1; [operator photo](docs/evidence/green1-armbian-v11-banner-lcd.jpg) |
| USB console | Working CDC ACM diagnostic shell on Green1 | [Cold-boot capture](docs/evidence/green1-armbian-v11-cold-boot.txt) |
| eMMC access | Writable ext4 root mounted from `/dev/mmcblk0p2` | [CID, partition, and image readback](docs/evidence/green1-armbian-v11-cold-boot.txt) |
| Armbian userspace | v11 systemd PID 1, `multi-user.target` and `graphical.target` active, persistent journal; no failed units after live service fixes | [Service capture](docs/evidence/green1-armbian-v11-services.txt) and [service fixes](docs/green1-first-login-services.md) |
| LEDs and time | v12 GPIO LED channels and v14 SN3199 controller booted; Green1's bottom light reacted to audio, but its individual channel mapping remains unconfirmed; Chrony active, NTP unsynchronized without network; host UTC saved with fake-hwclock | [First-login and service record](docs/green1-first-login-services.md) and [SN3199 factory evidence](docs/evidence/green1-sn3199-factory.txt) |
| Wi-Fi, touch, UI | Not yet qualified for this Linux image | Track each feature per board revision and CID |
| Audio | Green1 v17 headphones played; its speakers remained silent. Red1NC played the same WAV loudly through SPKL under the Green1 v17 kernel in RAM. Black1's speakers played under stock Recovery but remained silent under Linux. | [Matched speaker comparison](docs/evidence/green1-red1nc-speaker-comparison-2026-11-27.md) |

Black1 and Red1NC are experimental units and are not currently in a verified normal cold-boot state. Red1NC has reached Armbian login through an explicit eMMC loader handoff; its automatic boot and stable USB console remain unresolved. Start with the [working recovery and flashing runbook](docs/DEVICE-RECOVERY-RUNBOOK.md), then consult the [current Red1NC checkpoint](docs/red1nc-armbian-boot-2026-11-28.md) and [incident chronology](docs/black1-red1nc-incident-2026-11-28.md). Do not reuse an old write recipe on another unit without its CID, sector map, and raw readback path.

## Working rule

Every hardware result is tied to a CID or an explicitly unlinked physical board, an exact artifact hash, and the kind of test performed. A build or emulator check is recorded separately from a physical RAM boot, warm eMMC boot, or cold power-on. Source and documentation changes are committed here; large device images stay in the archive with checksums. See [workflow](docs/WORKFLOW.md).

The GitHub repository is private because this tree includes factory-derived Green1 firmware and device photos. Review those contents and choose a license before making the repository or any release public.
