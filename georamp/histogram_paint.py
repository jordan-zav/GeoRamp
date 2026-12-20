"""Paint the raster histogram, ramp breaks and statistical markers."""

import math

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor


def draw_histogram(painter, counts, values, minimum, maximum, language="es",
                   width=640, height=300, sigma_range=None, stat_markers=()):
    painter.fillRect(0, 0, width, height, QColor("white"))
    left, top, right, bottom = 78, 52, width - 35, height - 58
    plot_width, plot_height = max(1, right - left), max(1, bottom - top)
    peak = max(1, max(counts, default=0))
    es = language == "es"
    painter.setPen(QColor("#334155"))
    painter.drawText(left, 18, "Frecuencia (muestras)" if es else "Frequency (samples)")
    painter.fillRect(left, 29, 14, 10, QColor("#718096"))
    painter.drawText(left + 20, 39, "Histograma" if es else "Histogram")
    painter.setPen(QColor("#e53e3e"))
    painter.drawLine(left + 135, 29, left + 135, 41)
    painter.setPen(QColor("#334155"))
    painter.drawText(left + 144, 39, "Cortes de rampa" if es else "Ramp breaks")
    for tick in range(5):
        y = bottom - round(tick / 4 * plot_height)
        painter.setPen(QColor("#e2e8f0"))
        painter.drawLine(left, y, right, y)
        painter.setPen(QColor("#334155"))
        painter.drawText(2, y - 9, left - 10, 18, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                         f"{peak * tick / 4:,.0f}")
    bin_width = plot_width / max(1, len(counts))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#718096"))
    for i, count in enumerate(counts):
        bar_height = count / peak * plot_height
        painter.drawRect(left + round(i * bin_width), bottom - round(bar_height),
                         max(1, math.ceil(bin_width)), round(bar_height))
    if sigma_range:
        low, high, mean = sigma_range
        x1 = left + round((max(minimum, min(maximum, low)) - minimum) / (maximum - minimum) * plot_width)
        x2 = left + round((max(minimum, min(maximum, high)) - minimum) / (maximum - minimum) * plot_width)
        painter.fillRect(x1, top, max(0, x2 - x1), plot_height, QColor(34, 197, 94, 65))
        painter.setPen(QColor("#15803d"))
        for marker in (low, mean, high):
            if minimum <= marker <= maximum:
                mx = left + round((marker - minimum) / (maximum - minimum) * plot_width)
                painter.drawLine(mx, top, mx, bottom)
    painter.setPen(QColor(229, 62, 62, 110))
    for value in values:
        if minimum <= value <= maximum:
            x = left + round((value - minimum) / (maximum - minimum) * plot_width)
            painter.drawLine(x, top, x, bottom)
    labels_drawn = set()
    for marker, label, colour in stat_markers:
        painter.setPen(QColor(colour))
        if minimum <= marker <= maximum:
            mx = left + round((marker - minimum) / (maximum - minimum) * plot_width)
            painter.drawLine(mx, top, mx, bottom)
        if label not in labels_drawn:
            text = f"{label}: {marker:.6g}"
            if not minimum <= marker <= maximum:
                text += " *"
            painter.drawText(left + 8, top + 18 + len(labels_drawn) * 18, text)
            labels_drawn.add(label)
    painter.setPen(QColor("#334155"))
    painter.drawLine(left, top, left, bottom)
    painter.drawLine(left, bottom, right, bottom)
    ticks = max(2, min(6, plot_width // 110))
    for tick in range(ticks + 1):
        x = left + round(tick / ticks * plot_width)
        value = minimum + tick / ticks * (maximum - minimum)
        painter.drawLine(x, bottom, x, bottom + 5)
        painter.drawText(x - 48, bottom + 8, 96, 20, Qt.AlignmentFlag.AlignCenter, f"{value:.5g}")
    painter.drawText(left, height - 24, plot_width, 20, Qt.AlignmentFlag.AlignCenter,
                     "Valor del ráster (unidades de la banda)" if es
                     else "Raster value (band units)")
