from zipfile import ZipFile

import pytest

from georamp.qml_import import read_qml
from scripts.plugin_bundle import extract_plugin_bundle


def test_qml_accepts_qgis_doctype_and_preserves_encoding(tmp_path):
    qml = tmp_path / "style.qml"
    data = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM">\n'
            '<qgis><label>Per\u00fa</label></qgis>').encode()
    qml.write_bytes(data)
    assert read_qml(qml) == data


@pytest.mark.parametrize(
    ("data", "error"),
    [(b"<qgis>", "no element found"),
     (b'<!DOCTYPE qgis [<!ENTITY label "test">]><qgis/>', "cannot declare XML entities")],
)
def test_qml_rejects_invalid_xml_and_entity_declarations(tmp_path, data, error):
    qml = tmp_path / "style.qml"
    qml.write_bytes(data)
    with pytest.raises(ValueError, match=error):
        read_qml(qml)


def test_bundle_checks_paths_before_creating_destination(tmp_path):
    bundle = tmp_path / "plugin.zip"
    with ZipFile(bundle, "w") as archive:
        archive.writestr("georamp/metadata.txt", "metadata")
        archive.writestr("georamp/__init__.py", "")
        archive.writestr("other/data.txt", "outside the plugin")
    destination = tmp_path / "plugins"
    with pytest.raises(ValueError, match="Unexpected GeoRamp bundle path"):
        extract_plugin_bundle(bundle, destination)
    assert not destination.exists()


def test_bundle_accepts_nested_files(tmp_path):
    bundle = tmp_path / "plugin.zip"
    with ZipFile(bundle, "w") as archive:
        archive.writestr("georamp/metadata.txt", "metadata")
        archive.writestr("georamp/__init__.py", "")
        archive.writestr("georamp/assets/test.txt", "data")
    destination = tmp_path / "plugins"
    extract_plugin_bundle(bundle, destination)
    assert (destination / "georamp/assets/test.txt").read_text() == "data"
