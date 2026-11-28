#!/usr/bin/env python3
"""Build a private Armbian root image with the fleet root password preset."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "tmp/red1nc/armbian-root-2g.img"
SOURCE_SHA256 = "53461641fcafd1645620d07f2954f83f0b2a9b55acd1102e074d38095b2de163"
OUTPUT = REPO / "tmp/fleet/armbian-root-2g-provisioned.img"
PASSWORD_FILE = REPO.parent / ".private/green1-root-password"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def debugfs(image, command):
    result = subprocess.run(["debugfs", "-R", command, str(image)], capture_output=True, text=True)
    if result.returncode or "error" in result.stderr.lower():
        raise RuntimeError(f"debugfs failed during {command.split()[0]}")
    return result.stdout


def main():
    if SOURCE.stat().st_size != 2_147_483_648 or sha256(SOURCE) != SOURCE_SHA256:
        raise RuntimeError("Source root image is not the verified 2 GiB Armbian image")
    if PASSWORD_FILE.stat().st_mode & 0o777 != 0o600:
        raise RuntimeError("Private password file must have mode 0600")
    password = PASSWORD_FILE.read_bytes().rstrip(b"\n")
    if not 16 <= len(password) <= 128 or any(byte in password for byte in b":\r\n\0"):
        raise RuntimeError("Private password file has an unsupported format")
    if OUTPUT.exists():
        raise RuntimeError("Refusing to overwrite an existing provisioned image")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    OUTPUT.parent.chmod(0o700)
    with tempfile.TemporaryDirectory(prefix="tigerbox-root-provision-") as dirname:
        work = Path(dirname)
        old = work / "shadow-before"
        new = work / "shadow-after"
        debugfs(SOURCE, f"dump /etc/shadow {old}")
        lines = old.read_bytes().splitlines(keepends=True)
        roots = [index for index, line in enumerate(lines) if line.startswith(b"root:")]
        if len(roots) != 1 or not debugfs(SOURCE, "stat /root/.not_logged_in_yet").startswith("Inode:"):
            raise RuntimeError("Source root account or Armbian first-login marker is unexpected")
        result = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password + b"\n", capture_output=True, check=True)
        hashed = result.stdout.strip()
        if not hashed.startswith(b"$6$") or b":" in hashed or b"\n" in hashed:
            raise RuntimeError("Password hash generation failed")
        fields = lines[roots[0]].rstrip(b"\n").split(b":")
        if len(fields) != 9:
            raise RuntimeError("Unexpected /etc/shadow root record")
        fields[1] = hashed
        lines[roots[0]] = b":".join(fields) + b"\n"
        new.write_bytes(b"".join(lines))
        new.chmod(0o600)
        try:
            OUTPUT.touch(mode=0o600, exist_ok=False)
            shutil.copyfile(SOURCE, OUTPUT)
            commands = "\n".join((
                "rm /etc/shadow",
                f"write {new} /etc/shadow",
                "sif /etc/shadow mode 0100640",
                "sif /etc/shadow uid 0",
                "sif /etc/shadow gid 42",
                "rm /root/.not_logged_in_yet",
            )) + "\n"
            batch = work / "debugfs-commands"
            batch.write_text(commands)
            result = subprocess.run(["debugfs", "-w", "-f", str(batch), str(OUTPUT)], capture_output=True, text=True)
            if result.returncode or any(word in result.stderr.lower() for word in ("error", "not found", "no such")):
                raise RuntimeError("debugfs root provisioning failed")
            exported = work / "shadow-verified"
            debugfs(OUTPUT, f"dump /etc/shadow {exported}")
            if exported.read_bytes() != new.read_bytes():
                raise RuntimeError("Provisioned /etc/shadow did not read back exactly")
            stat = debugfs(OUTPUT, "stat /etc/shadow")
            if "Mode:  0640" not in stat or "User:     0   Group:    42" not in stat:
                raise RuntimeError("Provisioned /etc/shadow permissions are wrong")
            marker = subprocess.run(["debugfs", "-R", "stat /root/.not_logged_in_yet", str(OUTPUT)], capture_output=True, text=True)
            if "not found" not in marker.stderr.lower():
                raise RuntimeError("Armbian first-login marker remains")
            check = subprocess.run(["e2fsck", "-fn", str(OUTPUT)], capture_output=True, text=True)
            if check.returncode != 0:
                raise RuntimeError(f"Provisioned ext4 image failed read-only e2fsck (status {check.returncode})")
            manifest = {
                "source_sha256": SOURCE_SHA256,
                "output_sha256": sha256(OUTPUT),
                "output_bytes": OUTPUT.stat().st_size,
                "root_password_source": "private Green1 fleet password file",
                "root_password_algorithm": "sha512crypt",
                "armbian_first_login_marker_removed": True,
                "ext4_read_only_check": "passed",
            }
            manifest_path = OUTPUT.parent / "armbian-root-2g-provisioned.json"
            manifest_path.touch(mode=0o600, exist_ok=True)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
            print(json.dumps(manifest, indent=2))
        except BaseException:
            OUTPUT.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"ERROR: {exc}")
