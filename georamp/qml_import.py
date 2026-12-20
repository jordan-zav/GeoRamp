"""Read QML without processing XML entity declarations."""

from xml.parsers import expat

_MAX_QML_BYTES = 32 * 1024 * 1024


def _reject_entity(*_args):
    raise ValueError("QML files cannot declare XML entities.")


def read_qml(path):
    """Return the original XML bytes after a bounded, entity-free parse."""
    with open(path, "rb") as source:
        data = source.read(_MAX_QML_BYTES + 1)
    if len(data) > _MAX_QML_BYTES:
        raise ValueError("QML file exceeds 32 MiB.")

    # QGIS writes an external DOCTYPE identifier. Expat leaves that subset
    # unloaded, and declarations in the internal subset are rejected.
    parser = expat.ParserCreate()
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.EntityDeclHandler = _reject_entity
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ValueError(str(error)) from error
    return data
