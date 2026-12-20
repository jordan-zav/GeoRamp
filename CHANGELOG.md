# Changelog

## 1.3.0 - QGIS 4 compatibility and import security (2026-12-20)

- Declare support from QGIS 3.34 through 4.x and Qt6.
- Resolve geometry, layer filter, Processing and shader enums across QGIS bindings.
- Validate QML and colour-table imports. Validate archive paths before test extraction.
- Run Bandit in CI and fail on medium and high severity findings.
- Move palette helpers and histogram painting into separate modules.

## 1.2.0 — Scientific precision, visual UX and QGIS Processing (2026-12-08)

- Diverging pivot / zero-centered anchoring (symmetric and asymmetric modes) for
  signed geophysical and elevation-difference rasters.
- New SymLog (symmetric logarithmic) and Gamma (power-law) distributions.
- Shared multi-layer scale with combined histogram and per-band NoData handling.
- Configurable legend formatting (decimals, scientific notation, units and
  discrete range labels) persisted in QML custom properties.
- Colour-table export to CLR, CPT, TBL and ZON formats plus JSON user presets.
- Color Vision Deficiency (Deuteranopia, Protanopia, Tritanopia) and luminance
  preview modes with perceptual metadata in the ramp gallery (preview-only).
- Integrated directional sun-shading (companion Multiply hillshade layer with
  azimuth, altitude, Z-factor, opacity and multidirectional toggle).
- Optional left/right dockable panel mode (`QDockWidget`) persisted in QGIS
  settings.
- QGIS Processing provider (`georamp:apply_style` and `georamp:apply_recipe`)
  backed by a pure-Python JSON recipe schema (`georamp-recipe` v1).
- CI improvements: Qt6 offscreen system libraries and Ruff lint gate.

## 1.1.1 — Qt6 compatibility and scanner fixes (2026-11-04)

- Migrate all 72 unscoped Qt/QGIS enum uses reported by the plugin checker.
- Resolve QAction from QtGui on Qt6 and QtWidgets on Qt5.
- Replace the two assigned lambdas reported by E731 with named functions.
- Add regression guards for unscoped enums and assigned lambdas, plus Qt6
  offscreen widget checks for histogram painting and control-point interaction.
- Keep the existing QGIS version range; these checks do not certify a full
  QGIS 4 runtime.

## 1.1.0 — Extent stretches and editable transfer curves (2026-11-04)

- Statistics from the whole raster, a fixed map-canvas extent, a following
  canvas extent, or a custom/drawn rectangle; per-layer CRS transformation.
- Histogram overlay of the rendered input-to-colour transfer on a separate
  percentage axis, with editable monotone control points, min/max handles,
  exact numeric entry, deletion and keyboard movement.
- Continuous manual curves include palette-stop crossings for exact shader
  interpolation; discrete rendering uses inverse-transfer upper bounds.
- Portable curve/extent metadata in QML custom properties; native shader
  colours remain usable in QGIS without GeoRamp.
- Source and user-defined NoData rules retained in statistics and preview.
- Applied layers follow canvas changes independently of the dialog, with
  per-layer styles, explicit stop controls and cancellation of outdated jobs.
- Polygon layers, selections, holes and drawn polygons define actual sample
  masks; masked areas and editable curves survive QML round trips.
- Visible Windows QGIS desktop review uses a public Terrain Tiles elevation
  tile in addition to synthetic GUI tests; original raster hashes are preserved.
- Scrollable settings keep polygon controls accessible in shorter windows.
- Installable QGIS plugin ZIP distributed through the GitHub v1.1.0 release.

## 1.0.0 — Primera versión para publicación

- Selección multicapa alfabética, por arrastre y por grupos de QGIS.
- Visor en tiempo real vinculado a la primera capa seleccionada.
- Galería de rampas adaptable a la altura de la ventana.
- Histograma con dibujo directo, coordenadas del cursor, media, mediana y moda aproximada.
- Cobertura observada de muestras dentro de media ± n desviaciones estándar.
- Saturación de valores extremos al usar percentiles y zonas discretas.

## Historial de desarrollo interno

Los números siguientes corresponden a compilaciones internas anteriores al
reinicio de numeración para la primera publicación 1.0.0.

## 1.5.0 - 2026-09-19

- Selección multicapa alfabética mediante arrastre, Ctrl o Shift.
- Vista alternativa que reproduce la jerarquía del Administrador de capas de QGIS.
- Selección de grupos para incluir todos sus rásteres descendientes.

## 1.4.2 - 2026-08-25

- Muestreo determinista de 512 por 512 compartido con la extensión de VS Code.
- Estadísticas, percentiles e histogramas reproducibles entre ambos plugins.

## 1.4.1 - 2026-08-25

- Selector desplegable sustituido por una galería permanente y filtrable de rampas.
- Indicador independiente para la rampa activa y su muestra de color.

## 1.4.0 - 2026-08-25

- Botones nativos para minimizar y maximizar la ventana.
- Muestra gráfica de colores para cada opción del selector de rampas.
- Modo de aplicación múltiple con selección de capas y procesamiento independiente.

## 1.3.0 - 2026-08-25

- Visor ráster integrado en la ventana de configuración.
- Actualización inmediata de rampas, distribución, intervalos y representación.
- Recálculo diferido y cancelable al cambiar banda, límites o percentiles.
- Navegación del visor mediante desplazamiento y rueda del ratón.

## 1.2.2 - 2026-08-25

- Casilla de leyenda compacta con ayuda integrada y cambio seguro a representación continua.

## 1.2.1 - 2026-08-25

- Interfaz de configuración reorganizada en dos columnas para pantallas con poca altura.

## 1.2.0 - 2026-08-25

- Veintisiete rampas integradas para datos geofísicos, científicos y topográficos.
- Mensajes de validación del motor localizados según el idioma de la interfaz.
- Nombres internos de rampas independientes del español y el inglés.
- Recorte por percentiles y exclusión segura de NoData, NaN e infinitos.
- Procesamiento en segundo plano con progreso y cancelación.
- Buscador, categorías, persistencia de tablas importadas e intercambio QML.

## 1.1.0 - 2026-08-14

- Interfaz en español e inglés.
- Configuración persistente de rampas y distribuciones.
- Empaquetado del plugin sin archivos de caché.

## 1.0.0 - 2026-08-14

- Primera versión pública del plugin.
