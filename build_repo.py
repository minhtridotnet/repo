#!/usr/bin/env python3
"""Build the flat APT indexes and the Cydia depiction catalog."""

import argparse
import bz2
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import NamedTemporaryFile
import time
from urllib.parse import quote
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parent
BASE_URL = "https://minhtridotnet.github.io/repo/"
REPO_NAME = "minhtridotnet's repo"
ARCHITECTURES = ("iphoneos-arm", "iphoneos-arm64")
PACKAGE_ID = re.compile(r"[a-z0-9][a-z0-9+.-]+")
CONTROL_FIELD = re.compile(r"([!-9;-~]+):[ \t]*(.*)")
CHECKSUMS = (("MD5sum", "md5"), ("SHA1", "sha1"), ("SHA256", "sha256"))
INDEX_FIELDS = {"filename", "size", "depiction", "md5sum", "sha1", "sha256"}
CONTROL_MEMBERS = {
    "control.tar", "control.tar.gz", "control.tar.xz", "control.tar.bz2",
    "control.tar.lzma", "control.tar.zst",
}


def control_archive(deb):
    if not deb.startswith(b"!<arch>\n"):
        raise ValueError("invalid Debian archive header")

    offset = 8
    control = None
    has_data = False
    while offset < len(deb):
        header = deb[offset:offset + 60]
        name = header[:16].decode("ascii").strip().rstrip("/")
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("invalid Debian archive member header")
        size = int(header[48:58])
        start = offset + 60
        end = start + size
        first_member = offset == 8
        offset = end + size % 2
        if size < 0 or offset > len(deb):
            raise ValueError("truncated Debian archive member")
        if first_member and (name != "debian-binary" or deb[start:end] != b"2.0\n"):
            raise ValueError("expected a Debian 2.0 archive")
        if name in CONTROL_MEMBERS:
            if control is not None:
                raise ValueError("multiple control archives")
            control = (name, deb[start:end])
        if name == "data.tar" or name.startswith("data.tar."):
            has_data = True

    if control is None or not has_data:
        raise ValueError("missing control or data archive")
    return control


def read_control(deb):
    name, archive_bytes = control_archive(deb)
    try:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:*") as archive:
            for entry in archive:
                if entry.name in ("control", "./control") and entry.isfile():
                    return archive.extractfile(entry).read().decode("utf-8")
    except tarfile.ReadError:
        if name != "control.tar.zst":
            raise
        # Python before 3.14 can use a zstd-capable system tar, including Windows bsdtar.
        for entry_name in ("./control", "control"):
            result = subprocess.run(
                ["tar", "-xOf", "-", "--", entry_name],
                input=archive_bytes, capture_output=True, check=False,
            )
            if result.returncode == 0 and result.stdout:
                return result.stdout.decode("utf-8")
        raise ValueError("could not read control.tar.zst with system tar")
    raise ValueError("missing control file")


def parse_control(control):
    control = control.replace("\r\n", "\n")
    if "\r" in control or "\0" in control:
        raise ValueError("invalid character in Debian control file")
    fields = {}
    key = None
    for line in control.strip("\n").split("\n"):
        if key and line.startswith((" ", "\t")):
            name, value = fields[key]
            fields[key] = (name, value + "\n" + line)
            continue
        match = CONTROL_FIELD.fullmatch(line)
        if match is None:
            raise ValueError("expected one Debian control stanza")
        name, value = match.groups()
        key = name.lower()
        if key in fields:
            raise ValueError(f"duplicate control field {name}")
        fields[key] = (name, value)
    return fields


def digest(data, algorithm):
    return hashlib.new(algorithm, data, usedforsecurity=False).hexdigest()


def package_stanza(path):
    try:
        deb = path.read_bytes()
        fields = parse_control(read_control(deb))
        package_id, version, architecture = (
            fields[key][1] for key in ("package", "version", "architecture")
        )
        if not PACKAGE_ID.fullmatch(package_id):
            raise ValueError(f"invalid Package field {package_id!r}")
        if not version or any(character.isspace() for character in version):
            raise ValueError(f"invalid Version field {version!r}")
        if architecture not in (*ARCHITECTURES, "all"):
            raise ValueError(f"unsupported Architecture field {architecture!r}")
        if any(character in path.name for character in "\r\n"):
            raise ValueError("line break in package filename")
    except (EOFError, KeyError, OSError, tarfile.TarError, ValueError) as error:
        raise ValueError(f"{path.relative_to(ROOT)}: {error}") from error

    lines = [f"{name}: {value}" for key, (name, value) in fields.items()
             if key not in INDEX_FIELDS]
    lines.extend([
        f"Filename: {path.relative_to(ROOT).as_posix()}",
        f"Size: {len(deb)}",
        f"Depiction: {BASE_URL}depictions/?p={quote(package_id, safe='')}",
    ])
    lines.extend(f"{field}: {digest(deb, algorithm)}" for field, algorithm in CHECKSUMS)
    return (package_id, version, architecture), "\n".join(lines) + "\n\n"


def depiction_catalog(package_ids):
    repo = ET.Element("repo")
    packages = ET.SubElement(repo, "packages")
    for package_id in sorted(package_ids):
        directory = ROOT / "depictions" / package_id
        info_path = directory / "info.xml"
        changelog_path = directory / "changelog.xml"
        info = ET.parse(info_path).getroot()
        if (info.tag != "package" or info.findtext("id") != package_id
                or not info.findtext("name", "").strip()
                or not info.findtext("version", "").strip()):
            raise ValueError(f"{info_path.relative_to(ROOT)} needs a matching id, name and version")
        if ET.parse(changelog_path).getroot().tag != "changelog":
            raise ValueError(f"{changelog_path.relative_to(ROOT)} needs a changelog root element")

        package = ET.SubElement(packages, "package")
        ET.SubElement(package, "id").text = package_id
        ET.SubElement(package, "name").text = info.findtext("name").strip()
        icon = ROOT / "icons" / f"{package_id}.png"
        if icon.is_file():
            ET.SubElement(package, "icon").text = icon.relative_to(ROOT).as_posix()
    ET.indent(repo, space="  ")
    return ET.tostring(repo, encoding="utf-8", xml_declaration=True) + b"\n"


def release_file(indexes):
    lines = [
        f"Origin: {REPO_NAME}",
        f"Label: {REPO_NAME}",
        "Suite: stable",
        "Version: 1.0",
        "Codename: ios",
        f"Architectures: {' '.join(ARCHITECTURES)}",
        "Components: main",
        f"Description: {REPO_NAME}",
    ]
    for (field, algorithm) in CHECKSUMS:
        lines.append("MD5Sum:" if field == "MD5sum" else field + ":")
        lines.extend(
            f" {digest(data, algorithm)} {len(data):>8} {name}"
            for name, data in indexes.items()
        )
    return ("\n".join(lines) + "\n").encode("utf-8")


def input_files():
    return sorted(path for path in (ROOT / "debs").glob("*.deb") if path.is_file())


def snapshot(debs):
    assets = sorted((ROOT / "depictions").glob("*/*.xml"))
    assets.extend(sorted((ROOT / "icons").glob("*.png")))
    result = {}
    for path in debs + assets:
        stat = path.stat()
        result[path] = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    return result


def build(debs, before):
    stanzas = []
    identities = set()
    for path in debs:
        identity, stanza = package_stanza(path)
        if identity in identities:
            raise ValueError(f"{path.relative_to(ROOT)}: duplicate package, version and architecture")
        identities.add(identity)
        stanzas.append(stanza)

    catalog = depiction_catalog({identity[0] for identity in identities})
    packages = "".join(stanzas).encode("utf-8")
    indexes = {
        "Packages": packages,
        "Packages.bz2": bz2.compress(packages),
        "Packages.gz": gzip.compress(packages, mtime=0),
    }
    outputs = {**indexes, "repo.xml": catalog, "Release": release_file(indexes)}
    if snapshot(input_files()) != before:
        raise ValueError("repository inputs changed during the build")

    staged = []
    try:
        for name, data in outputs.items():
            destination = ROOT / name
            if destination.exists() and destination.read_bytes() == data:
                continue
            with NamedTemporaryFile(dir=ROOT, prefix=f".{name}.", delete=False) as temporary:
                staged.append((Path(temporary.name), destination))
                temporary.write(data)
        for temporary, destination in staged:
            os.replace(temporary, destination)
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)

    print(f"Indexed {len(stanzas)} .deb file(s).", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="rebuild when repo inputs change")
    args = parser.parse_args()
    last_build = None
    last_error = None
    try:
        while True:
            try:
                debs = input_files()
                current = snapshot(debs)
                if current != last_build:
                    build(debs, current)
                    last_build = current
                last_error = None
            except (OSError, ValueError, ET.ParseError) as error:
                message = f"Build failed: {error}"
                if message != last_error:
                    print(message, file=sys.stderr, flush=True)
                last_error = message
                if not args.watch:
                    return 1
            if not args.watch:
                return 0
            time.sleep(1)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
