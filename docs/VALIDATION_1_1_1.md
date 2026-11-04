# GeoRamp 1.1.1 validation

The QGIS report for 1.1.0 listed two E731 findings and 72 unscoped enum accesses.
Both assigned lambdas were replaced with named functions. All 72 enum accesses
were migrated to their scoped forms. QAction now resolves from QtGui in Qt6 and
falls back to QtWidgets in Qt5, preserving the declared QGIS 3.34 minimum.

The existing tests plus three regression checks pass: 24 Python tests in total.
They cover the numerical stretch/curve functions, metadata, unscoped enum
regressions, E731 assignments and both QAction import locations.

The isolated widget check used the existing PySide6 binding with Qt 6.11.0 and
the offscreen platform. It resolved 134 actual Qt attribute accesses in the
plugin source and exercised histogram painting, double-click point insertion,
keyboard movement, exact-edit requests, deletion and QAction construction.
Only qgis.PyQt was bridged to that binding. QGIS core APIs were not emulated or
executed in this check. This is a Qt6 widget verification, not certification of
the complete plugin under QGIS 4.

The QGIS 3.44.12 runtime validation for the original workflow features remains
documented in [the 1.1.0 report](VALIDATION_1_1_0.md). No additional full QGIS
runtime was available in this environment for the 1.1.1 checks. The declared
QGIS version range is retained. Publication in the QGIS repository requires
uploading the new ZIP and its own scan/review; the previous 1.1.0 scan does not
change when the GitHub release is updated.

Reproduce the checks with Python and the project development dependencies:

    python -B -m pytest tests
    python -B scripts/check_qt6_widgets.py

The second command requires an existing PyQt6 or PySide6 binding and runs
offscreen. GitHub Actions runs the same Qt6 widget check as a separate job.
