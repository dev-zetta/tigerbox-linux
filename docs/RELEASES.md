# Experimental Green1 image

This is a draft release package for the Green1 TigerBox identified by eMMC CID `15010038475446345206f710fe168895`. Its current Linux 6.6.89 image cold boots through Green1's factory-signed U-Boot and provides USB and upright LCD consoles. It starts a diagnostic initramfs shell; it does not yet mount the Armbian root filesystem, and it is not qualified for other TigerBox board revisions or the wider device fleet.

The package includes the tested resource image, kernel uImage, DTB, configuration, device inventory, and cold-boot record. Check the archive SHA-256 and the individual hashes in `boot/green1/green1-resource-stub-layout.json` before use. A GitHub Actions check confirms file consistency and rebuilds the resource byte for byte; it does not replace a new physical boot test. Review the draft and the factory-derived contents before publishing any release.
