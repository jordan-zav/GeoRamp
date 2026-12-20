# Validación de GeoRamp 1.3.0

Validación local del 20 de diciembre de 2026 en Windows. El ZIP declara QGIS
3.34 como mínimo, 4.99 como máximo y compatibilidad con Qt6. Los dos smokes
usan el mismo ZIP, un perfil aislado por ejecución, Qt fuera de pantalla y
rásteres sintéticos.

| Comprobación | Resultado |
| --- | --- |
| Ruff, ruff check . | 0 diagnósticos |
| Python, python -B -m pytest | 212 de 212 pruebas pasaron |
| Bandit 1.9.4, con y sin el filtro -ll | 0 hallazgos activos en cada ejecución |
| Qt6, python -B scripts/check_qt6_widgets.py | 7 de 7 controles y 164 referencias Qt verificadas con PySide6 6.11.0 |
| python scripts/package_plugin.py | ZIP de 801 664 bytes con 30 entradas verificadas contra el código |
| QGIS 3.44.12 Solothurn, Qt 5.15.13 | 16 de 16 bloques, salida 0 |
| QGIS 4.4.1 Auckland, Qt 6.11.3 | 16 de 16 bloques, salida 0 |

Los smokes cubren máscaras poligonales, transformación de CRS, seguimiento
del lienzo, edición de curvas, QML, NoData, escala compartida, sombreado,
panel acoplable, registro de los dos algoritmos de Processing y descarga del
complemento durante una tarea. Una ejecución adicional en QGIS 4 también
probó la importación QML desde el diálogo y ejecutó apply_recipe con una
salida QML. La fuente ráster mantuvo su SHA-256.

## Seguridad

El escaneo inicial detectó 40 avisos bajos, 0 medios y 0 altos. El control
del ZIP del script de revisión utilizaba una aserción que Python podía
omitir en modo optimizado. El extractor valida las rutas y el tamaño antes
de escribir en una carpeta nueva. Los 39 avisos restantes se justificaron
en sus líneas. Son 37 aserciones de scripts de prueba que rechazan el modo
optimizado y dos avisos sobre el lanzamiento explícito de un ejecutable
local de QGIS.

La revisión manual añadió límites de tamaño y validación a la importación
de QML y paletas. Se conservan la declaración de tipo de documento que
escribe QGIS y las paletas válidas. La importación rechaza declaraciones de
entidades XML y valores numéricos no finitos. La integración continua ejecuta
Bandit y falla ante hallazgos medios o altos.

## Ajustes durante los smokes

- En QGIS 4, PyQt6 rechazó alias como Qt.LeftButton en el guion de prueba.
  Se sustituyeron por enums con ámbito.
- El muestreo compartido en QGIS 4 falló al consultar NoData después de leer
  el bloque. La captura de ese metadato pasó a realizarse antes del muestreo.
- En QGIS 3, los intentos con la ejecución adicional de la receta y la
  importación mediante el diálogo llegaron a completar las comprobaciones,
  pero el proceso registró Windows fatal exception: access violation al
  cerrar. El smoke común conserva la ronda QML nativa y valida los dos
  algoritmos y el tipo de entrada ráster en el registro. Con ese guion,
  los procesos de ambos QGIS terminaron con código 0.

Ruff, pytest, Bandit y la revisión de widgets se ejecutaron antes de los
ajustes surgidos en los smokes. Tras ajustar el muestreo se reconstruyó el
ZIP y los dos motores se comprobaron con ese archivo. QGIS 3.34 se cubre
mediante pruebas del fallback de enums. La validación real se limita a las
dos instalaciones indicadas. No se realizó una revisión interactiva de
escritorio ni una instalación desde el catálogo de complementos.

## Artefacto

SHA-256 del ZIP

a98dd1baf675faa3e62becbbdbe6ab858a643315a1f0022fd995d7fe4cd90728
