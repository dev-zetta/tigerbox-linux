# TigerBox Linux

This repository tracks the TigerBox Touch 1231 Linux port, tested hardware, boot sources, and compact evidence. The first hardware milestone is Linux 6.6.89 booting from Green1's eMMC through its factory-signed U-Boot, with a USB shell and readable upright LCD console after a full power-off. See [the Green1 boot record](docs/green1-cold-boot.md) for what was tested and what remains incomplete.

The [device inventory](devices/README.md) is keyed by eMMC CID, with a separate row for a photographed V5 board that has not been matched to a CID. The [revision matrix](hardware/REVISIONS.md) records confirmed differences and leaves V3/V4 details open until a board is inspected. [Photos and chip inventory](hardware/photos/v5/PCB-INVENTORY.md) preserve the original V5 evidence.

The [boot directory](boot/green1/) contains the tested resource image, kernel uImage, DTB, manifest, and sources for the signed-U-Boot handoff. The [kernel directory](kernel/README.md) records the exact upstream commit, the tested configuration and DTB, and the remaining rebuild qualification. Large raw eMMC backups, the Armbian root image, full build trees, and failed intermediate artifacts remain in the adjacent archive workspace; [archive checksums](archive/README.md) identify them without importing tens of gigabytes into Git.

GitHub Actions [validates the device table and tested artifacts](.github/workflows/validate.yml) on pushes and pull requests. A version tag triggers an [unpublished draft release](.github/workflows/draft-release.yml) for review; no tag or release is created by ordinary commits. The release notes explicitly limit the current package to Green1's diagnostic image.

## Current status

| Area | Status | Evidence or next gate |
| --- | --- | --- |
| Signed boot chain | Green1 cold boots Linux 6.6.89 from eMMC | [Cold boot record](docs/green1-cold-boot.md) |
| LCD console | Readable and upright on Green1 | 480×800 scanout with console rotation 1; operator confirmed after cold boot |
| USB console | Working CDC ACM shell on Green1 | [Cold boot capture](boot/green1/green1-cold-emmc-boot-console.txt) |
| Armbian userspace | Root filesystem is on eMMC but is not mounted by this image | [RAM eMMC diagnostic](docs/green1-emmc-diagnostic.md) is built; validate it on Green1 before a cold-boot update |
| Wi-Fi, audio, touch, UI | Not yet qualified for this Linux image | Track each feature per board revision and CID |

## Working rule

Every hardware result is tied to a CID or an explicitly unlinked physical board, an exact artifact hash, and the kind of test performed. A build or emulator check is recorded separately from a physical RAM boot, warm eMMC boot, or cold power-on. Source and documentation changes are committed here; large device images stay in the archive with checksums. See [workflow](docs/WORKFLOW.md).

The GitHub repository is private because this tree includes factory-derived Green1 firmware and device photos. Review those contents and choose a license before making the repository or any release public.
