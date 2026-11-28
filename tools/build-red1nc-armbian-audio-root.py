#!/usr/bin/env python3
"""Prepare a private, one-time Armbian speaker-test root image for Red1NC."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "tmp/fleet/armbian-root-2g-provisioned.img"
SOURCE_SHA256 = "c93db66dd7ba7a552d9ec5d5010f001d35e565cc9dae694eb82fc01a0b473746"
OUTPUT = REPO / "tmp/red1nc/armbian-root-2g-audio-smoke-v3.img"
MANIFEST = REPO / "tmp/red1nc/armbian-root-2g-audio-smoke-v3.json"
FILES = {
    REPO / "tools/red1nc-armbian-audio-smoke.sh": "/usr/local/sbin/red1nc-armbian-audio-smoke",
    REPO / "tools/red1nc-armbian-audio-smoke.service": "/etc/systemd/system/red1nc-armbian-audio-smoke.service",
    REPO / "assets/diagnostic-audio/Emotional_piano.wav": "/usr/local/share/tigerbox/Emotional_piano.wav",
}


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def debugfs(image, commands, writable=False):
    with tempfile.NamedTemporaryFile(mode="w", prefix="red1nc-debugfs-", delete=False) as file:
        file.write("\n".join(commands) + "\n")
        batch = Path(file.name)
    try:
        args = ["debugfs"] + (["-w"] if writable else []) + ["-f", str(batch), str(image)]
        result = subprocess.run(args, capture_output=True, text=True, check=True)
        if any(word in result.stderr.lower() for word in ("error", "not found", "no such", "already exists")):
            raise RuntimeError(f"debugfs failed: {result.stderr}")
        return result.stdout
    finally:
        batch.unlink()


def main():
    if OUTPUT.exists() or MANIFEST.exists():
        raise RuntimeError("Refusing to overwrite an existing audio-test image or manifest")
    if SOURCE.stat().st_size != 2_147_483_648 or sha256(SOURCE) != SOURCE_SHA256:
        raise RuntimeError("Provisioned Armbian source image differs from the pinned image")
    if SOURCE.stat().st_mode & 0o077:
        raise RuntimeError("Provisioned source image is not private")
    if sha256(REPO / "assets/diagnostic-audio/Emotional_piano.wav") != "9661f81d37c59f230b324b830ab68c0482336af3ec117c92e73108ffb4095f15":
        raise RuntimeError("Diagnostic piano file differs from the recorded test")
    if "--autologin root" not in subprocess.run(
        ["debugfs", "-R", "cat /etc/systemd/system/getty@.service.d/override.conf", str(SOURCE)],
        capture_output=True, text=True, check=True,
    ).stdout:
        raise RuntimeError("Armbian source does not provide tty1 automatic root login")

    OUTPUT.touch(mode=0o600, exist_ok=False)
    try:
        shutil.copyfile(SOURCE, OUTPUT)
        commands = [
            "mkdir /usr/local/share/tigerbox",
            "mkdir /var/lib/tigerbox",
        ]
        commands += [f"write {source} {target}" for source, target in FILES.items()]
        commands += [
            "sif /usr/local/sbin/red1nc-armbian-audio-smoke mode 0100755",
            "symlink /etc/systemd/system/multi-user.target.wants/red1nc-armbian-audio-smoke.service ../red1nc-armbian-audio-smoke.service",
        ]
        debugfs(OUTPUT, commands, writable=True)
        with tempfile.TemporaryDirectory(prefix="red1nc-audio-verify-") as tempdir:
            for source, target in FILES.items():
                exported = Path(tempdir) / source.name
                debugfs(OUTPUT, [f"dump {target} {exported}"])
                if exported.read_bytes() != source.read_bytes():
                    raise RuntimeError(f"Image file failed readback: {target}")
        stat = subprocess.run(["debugfs", "-R", "stat /etc/systemd/system/multi-user.target.wants/red1nc-armbian-audio-smoke.service", str(OUTPUT)], capture_output=True, text=True, check=True)
        if "Type: symlink" not in stat.stdout:
            raise RuntimeError("Audio service enable symlink missing")
        stat = subprocess.run(["debugfs", "-R", "stat /usr/local/sbin/red1nc-armbian-audio-smoke", str(OUTPUT)], capture_output=True, text=True, check=True)
        if "Mode:  0755" not in stat.stdout:
            raise RuntimeError("Audio test script is not executable")
        check = subprocess.run(["e2fsck", "-fn", str(OUTPUT)], capture_output=True, text=True)
        if check.returncode:
            raise RuntimeError(f"Audio root image failed e2fsck -fn: {check.returncode}")
        manifest = {
            "device": "Red1NC",
            "source_sha256": SOURCE_SHA256,
            "image_sha256": sha256(OUTPUT),
            "image_bytes": OUTPUT.stat().st_size,
            "files": {target: sha256(source) for source, target in FILES.items()},
            "auto_root_login": True,
            "one_time_audio_service": True,
            "ext4_check": "e2fsck -fn clean",
        }
        MANIFEST.touch(mode=0o600, exist_ok=False)
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
        print(json.dumps(manifest, indent=2))
    except BaseException:
        OUTPUT.unlink(missing_ok=True)
        MANIFEST.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"ERROR: {error}")
