"""Export numeric colour tables and store named presets without QGIS or Qt."""

import json
import math
import tempfile
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

TABLE_EXTENSIONS = (".clr", ".cpt", ".tbl", ".zon")


def _cpt_colour(rgba):
    red, green, blue, alpha = rgba
    rgb = f"{red}/{green}/{blue}"
    return rgb if alpha == 255 else f"{rgb}@{(255 - alpha) / 255 * 100:.8g}"


def colour_table_text(extension, values, colours, *, edges=None, labels=None):
    """Serialize stops, or discrete classes with ascending upper bounds and edges."""
    extension = extension.lower()
    if extension not in TABLE_EXTENSIONS:
        raise ValueError(f"Unsupported colour table format: {extension}")
    values, colours = list(values), [tuple(rgba) for rgba in colours]
    labels = [str(value) for value in values] if labels is None else list(labels)
    if not values or len(values) != len(colours) or len(values) != len(labels):
        raise ValueError("Values, colours and labels must have matching nonzero lengths.")
    if any(not math.isfinite(value) for value in values) or any(
        left > right for left, right in pairwise(values)
    ):
        raise ValueError("Colour table values must be finite and nondecreasing.")
    if any(len(rgba) != 4 or any(type(c) is not int or not 0 <= c <= 255 for c in rgba)
           for rgba in colours):
        raise ValueError("Use four integer RGBA channels from 0 to 255.")
    labels = [" ".join(str(label).splitlines()) for label in labels]
    if edges is not None:
        edges = list(edges)
        if (len(edges) != len(values) + 1 or not math.isfinite(edges[0])
                or edges[0] > values[0] or edges[1:] != values):
            raise ValueError("Discrete edges must contain a lower bound and all upper bounds.")

    if extension == ".cpt":
        lines = ["# COLOR_MODEL = RGB"]
        if edges is not None:
            for left, right, rgba, label in zip(edges, values, colours, labels):
                if left < right:
                    colour = _cpt_colour(rgba)
                    lines.append(f"{left:.17g} {colour} {right:.17g} {colour} ;{label}")
        else:
            for (left, left_rgba), (right, right_rgba) in pairwise(zip(values, colours)):
                if left < right:
                    lines.append(f"{left:.17g} {_cpt_colour(left_rgba)} "
                                 f"{right:.17g} {_cpt_colour(right_rgba)}")
        if len(lines) == 1:
            raise ValueError("CPT requires at least one nonzero interval.")
        lines.extend((f"B {_cpt_colour(colours[0])}", f"F {_cpt_colour(colours[-1])}", "N 0/0/0@100"))
    elif extension == ".clr":
        lines = []
        for i, (value, (r, g, b, a), label) in enumerate(zip(values, colours, labels)):
            if edges is not None:
                # Add the start of each class so GDAL's linear interpolation
                # changes colour only between adjacent representable doubles.
                start = edges[0] if i == 0 else math.nextafter(values[i - 1], math.inf)
                if start > value:
                    continue
                if start < value:
                    lines.append(f"{start:.17g} {r} {g} {b} {a} {label}")
            lines.append(f"{value:.17g} {r} {g} {b} {a} {label}")
    elif extension == ".tbl":
        lines = [f"{value:.17g},{r},{g},{b}" for value, (r, g, b, _) in zip(values, colours)]
    else:
        lines = ["{ zone red grn blu}"]
        lines.extend(f"{value:.17g} {r} {g} {b}" for value, (r, g, b, _) in zip(values, colours))
    return "\n".join(lines) + "\n"


def export_colour_table(path, values, colours, **options):
    path = Path(path)
    content = colour_table_text(path.suffix, values, colours, **options)
    path.write_text(content, encoding="ascii" if path.suffix.lower() == ".zon" else "utf-8")


class PresetStore:
    """Store one self-contained, versioned JSON document per named preset."""

    def __init__(self, directory):
        self.directory = Path(directory)

    def _path(self, name):
        name = name.strip()
        if not name:
            raise ValueError("A preset name is required.")
        identifier = sha256(name.encode("utf-8")).hexdigest()
        return self.directory / f"preset-{identifier}.json"

    @staticmethod
    def _read(path):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(payload, dict) or payload.get("format") != "georamp-preset"
                or payload.get("version") != 1 or not isinstance(payload.get("name"), str)
                or not isinstance(payload.get("settings"), dict)):
            raise ValueError(f"Invalid GeoRamp preset: {path.name}")
        return payload

    def save(self, name, settings, *, overwrite=False):
        if not isinstance(settings, dict):
            raise TypeError("Preset settings must be a dictionary.")
        path = self._path(name)
        document = json.dumps(
            {"format": "georamp-preset", "version": 1, "name": name.strip(), "settings": settings},
            allow_nan=False, ensure_ascii=False, indent=2,
        )
        self.directory.mkdir(parents=True, exist_ok=True)
        if not overwrite:
            target = path.open("x", encoding="utf-8")
            try:
                with target:
                    target.write(document + "\n")
            except OSError:
                path.unlink(missing_ok=True)
                raise
            return
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.directory, delete=False,
        ) as target:
            temporary = Path(target.name)
            try:
                target.write(document + "\n")
            except OSError:
                target.close()
                temporary.unlink(missing_ok=True)
                raise
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def load(self, name):
        return self._read(self._path(name))["settings"]

    def list(self):
        names = [self._read(path)["name"] for path in self.directory.glob("preset-*.json")]
        return sorted(names, key=str.casefold)

    def delete(self, name):
        self._path(name).unlink()
