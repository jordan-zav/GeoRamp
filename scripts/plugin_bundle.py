"""Extract a local GeoRamp test bundle into a new plugin directory."""

import re
from pathlib import PureWindowsPath
from shutil import copyfileobj
from zipfile import ZipFile

_MAX_BUNDLE_BYTES = 32 * 1024 * 1024


def extract_plugin_bundle(bundle, destination):
    with ZipFile(bundle) as archive:
        files = []
        seen = set()
        total_size = 0
        for entry in archive.infolist():
            parts = entry.orig_filename.removesuffix("/").split("/")
            if parts[0] != "georamp" or any(
                not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part)
                or part.endswith(".")
                or PureWindowsPath(part).is_reserved()
                for part in parts
            ):
                raise ValueError(f"Unexpected GeoRamp bundle path: {entry.orig_filename!r}")
            if entry.is_dir():
                continue
            if len(parts) < 2:
                raise ValueError("GeoRamp bundle entries must be inside georamp/.")
            key = tuple(part.lower() for part in parts)
            if key in seen:
                raise ValueError(f"Duplicate GeoRamp bundle path: {entry.orig_filename!r}")
            seen.add(key)
            total_size += entry.file_size
            files.append((entry, parts))

        if total_size > _MAX_BUNDLE_BYTES:
            raise ValueError("Uncompressed GeoRamp bundle exceeds 32 MiB.")
        if ("georamp", "metadata.txt") not in seen or ("georamp", "__init__.py") not in seen:
            raise ValueError("GeoRamp bundle is missing its metadata or entry point.")

        destination.mkdir(parents=True)
        for entry, parts in files:
            target = destination.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, target.open("xb") as output:
                copyfileobj(source, output)
