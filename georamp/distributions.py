import math
from itertools import accumulate, pairwise
from statistics import NormalDist


def _message(translate, key, fallback):
    return translate(key) if translate else fallback


def calculate_values(positions, method, minimum, maximum, mean=0, stddev=1,
                     counts=None, sigma=2, shift_log=False, translate=None, *,
                     pivot_enabled=False, pivot_value=0.0, pivot_mode="symmetric",
                     linthresh=None, gamma=1.0):
    """Return data values at the requested ramp positions."""
    low, high, pivot = pivot_bounds(
        minimum, maximum, pivot_enabled, pivot_value, pivot_mode, translate
    )
    centre = pivot_value if pivot_enabled else 0.0
    if method == "symlog":
        if linthresh is not None and not math.isfinite(linthresh):
            raise ValueError(_message(translate, "invalid_linthresh", "Invalid linear threshold."))
        linthresh = _symlog_threshold(low, high, centre, linthresh)
    if method == "gamma" and (not math.isfinite(gamma) or gamma <= 0):
        raise ValueError(_message(translate, "invalid_gamma", "Gamma must be positive."))

    def breaks(positions, left, right):
        if pivot is not None and method == "equal_area":
            return _bounded_histogram_quantiles(
                positions, left, right, minimum, maximum, counts, translate
            )
        if pivot is not None and method == "normal":
            if not math.isfinite(mean) or not math.isfinite(stddev) or stddev <= 0:
                raise ValueError(_message(translate, "invalid_stddev", "Invalid standard deviation."))
            normal = NormalDist(mean, stddev)
            lower = normal.cdf(max(left, mean - sigma * stddev))
            upper = normal.cdf(min(right, mean + sigma * stddev))
            if lower < upper:
                values = []
                for p in positions:
                    probability = lower + p * (upper - lower)
                    if p <= 0 or probability <= 0:
                        values.append(left)
                    elif p >= 1 or probability >= 1:
                        values.append(right)
                    else:
                        values.append(min(right, max(left, normal.inv_cdf(probability))))
                return values
            return _values(positions, "linear", left, right)
        return _values(positions, method, left, right, mean, stddev, counts, sigma,
                       shift_log, translate, centre, linthresh, gamma, low)

    if pivot is None:
        return breaks(positions, low, high)
    positions = list(positions)
    left = iter(breaks([2 * p for p in positions if p < 0.5], low, pivot))
    right = iter(breaks([2 * p - 1 for p in positions if p > 0.5], pivot, high))
    return [next(left) if p < 0.5 else next(right) if p > 0.5 else pivot for p in positions]


def pivot_bounds(minimum, maximum, enabled=False, value=0.0, mode="symmetric", translate=None):
    if not math.isfinite(maximum - minimum) or maximum <= minimum:
        raise ValueError(_message(translate, "invalid_range", "El rango de datos no es válido."))
    if not enabled:
        return minimum, maximum, None
    if not math.isfinite(value) or mode not in ("symmetric", "asymmetric"):
        raise ValueError(_message(translate, "invalid_pivot", "Invalid pivot."))
    if mode == "symmetric":
        radius = max(abs(minimum - value), abs(maximum - value))
        minimum, maximum = value - radius, value + radius
        if not math.isfinite(maximum - minimum):
            raise ValueError(_message(translate, "invalid_range", "El rango de datos no es válido."))
    return minimum, maximum, value if minimum < value < maximum else None


def _values(positions, method, minimum, maximum, mean=0, stddev=1, counts=None,
            sigma=2, shift_log=False, translate=None, centre=0, linthresh=None, gamma=1,
            log_minimum=None):
    if method == "gamma":
        return [_lerp(minimum, maximum, p ** gamma) for p in positions]
    if method == "symlog":
        return _symlog_values(positions, minimum, maximum, centre, linthresh)
    if method == "linear":
        return [_lerp(minimum, maximum, p) for p in positions]
    if method == "normal":
        if not math.isfinite(mean) or not math.isfinite(stddev) or stddev <= 0:
            raise ValueError(_message(translate, "invalid_stddev", "La desviación estándar no es válida."))
        normal = NormalDist()
        low, high = normal.cdf(-sigma), normal.cdf(sigma)
        return [
            min(maximum, max(minimum, mean + stddev * normal.inv_cdf(low + p * (high - low))))
            for p in positions
        ]
    if method == "log_linear":
        offset = 0
        if log_minimum <= 0:
            if not shift_log:
                raise ValueError(_message(
                    translate, "log_positive_required",
                    "Log-Linear requiere datos positivos. Activa el desplazamiento para ceros/negativos."
                ))
            offset = -log_minimum
        if log_minimum <= 0:
            low, high = math.log1p(minimum + offset), math.log1p(maximum + offset)
            return [
                minimum if p == 0 else maximum if p == 1 else
                math.expm1(_lerp(low, high, p)) - offset for p in positions
            ]
        low, high = math.log(minimum), math.log(maximum)
        return [
            minimum if p == 0 else maximum if p == 1 else
            math.exp(_lerp(low, high, p)) for p in positions
        ]
    if method != "equal_area":
        raise ValueError(_message(translate, "unknown_distribution", "Distribución desconocida."))
    return histogram_quantiles(
        positions, minimum, maximum, [] if counts is None else counts, translate
    )


def _lerp(left, right, position):
    return right if position == 1 else left + position * (right - left)


def _symlog_threshold(minimum, maximum, centre, threshold):
    if threshold is None or threshold <= 0:
        radius = max(abs(minimum - centre), abs(maximum - centre))
        return radius * 0.01 or radius
    return threshold


# Base 10 and linscale=1, matching Matplotlib's default SymLogNorm.
SYMLOG_LINEAR_SCALE = 1 / (1 - 0.1)


def _symlog_transform(distance, threshold):
    magnitude = abs(distance)
    scaled = (magnitude / threshold * SYMLOG_LINEAR_SCALE if magnitude <= threshold else
              SYMLOG_LINEAR_SCALE + math.log10(magnitude) - math.log10(threshold))
    return math.copysign(scaled, distance)


def _symlog_values(positions, minimum, maximum, centre, threshold):
    low = _symlog_transform(minimum - centre, threshold)
    high = _symlog_transform(maximum - centre, threshold)
    if low == high:
        return [_lerp(minimum, maximum, p) for p in positions]
    values = []
    for p in positions:
        scaled = _lerp(low, high, p)
        if scaled <= low:
            values.append(minimum)
        elif scaled >= high:
            values.append(maximum)
        else:
            magnitude = abs(scaled)
            distance = (magnitude / SYMLOG_LINEAR_SCALE * threshold
                        if magnitude <= SYMLOG_LINEAR_SCALE else
                        10 ** (math.log10(threshold) + magnitude - SYMLOG_LINEAR_SCALE))
            values.append(min(maximum, max(minimum, centre + math.copysign(distance, scaled))))
    return values


def symlog_transition_positions(minimum, maximum, centre=0.0, threshold=None, anchor=None):
    """Ramp positions at the centre and both ends of the linear Symlog segment."""
    threshold = _symlog_threshold(minimum, maximum, centre, threshold)
    low = _symlog_transform(minimum - centre, threshold)
    high = _symlog_transform(maximum - centre, threshold)
    positions = []
    for value in (centre - threshold, centre, centre + threshold):
        if minimum < value < maximum and low < high:
            scaled = _symlog_transform(value - centre, threshold)
            if anchor is None:
                positions.append((scaled - low) / (high - low))
            elif scaled <= 0:
                positions.append(0.5 * (1 - scaled / low))
            else:
                positions.append(0.5 * (1 + scaled / high))
    return positions


def sampled_histogram(values, minimum, maximum, bins):
    counts = [0] * bins
    span = maximum - minimum
    if math.isfinite(span) and span > 0:
        for value in values:
            if minimum <= value <= maximum:
                index = min(bins - 1, int((value - minimum) / span * bins))
                counts[index] += 1
    return counts


def histogram_counts_in_edges(counts, minimum, maximum, edges):
    """Integrate a uniform density within each original histogram bin."""
    cumulative = [0, *accumulate(counts)]
    bins = len(counts)

    def mass(value):
        position = (value - minimum) / (maximum - minimum) * bins
        if position <= 0:
            return 0
        if position >= bins:
            return cumulative[-1]
        index = int(position)
        return cumulative[index] + (position - index) * counts[index]

    return [right - left for left, right in pairwise(map(mass, edges))]


def _bounded_histogram_quantiles(positions, left, right, minimum, maximum, counts, translate):
    if counts is None or sum(counts) <= 0:
        raise ValueError(_message(translate, "histogram_failed", "No se pudo calcular el histograma."))
    width = (maximum - minimum) / len(counts)
    edges = [left]
    edges.extend(edge for i in range(len(counts) + 1)
                 if left < (edge := minimum + width * i) < right)
    edges.append(right)
    weights = histogram_counts_in_edges(counts, minimum, maximum, edges)
    if sum(weights) <= 0:
        return _values(positions, "linear", left, right)
    return _quantiles(positions, edges, weights)


def histogram_quantiles(positions, minimum, maximum, counts, translate=None):
    total = sum(counts)
    if not len(counts) or total <= 0:
        raise ValueError(_message(translate, "histogram_failed", "No se pudo calcular el histograma."))
    edges = [minimum + i / len(counts) * (maximum - minimum) for i in range(len(counts))]
    return _quantiles(positions, [*edges, maximum], counts)


def _quantiles(positions, edges, counts):
    total = sum(counts)
    values = []
    for p in positions:
        if p <= 0:
            values.append(edges[0])
            continue
        if p >= 1:
            values.append(edges[-1])
            continue
        target, cumulative, index = p * total, 0, 0
        while index < len(counts) - 1 and cumulative + counts[index] < target:
            cumulative += counts[index]
            index += 1
        within = (target - cumulative) / counts[index] if counts[index] else 0.5
        values.append(edges[index] + min(1, max(0, within)) * (edges[index + 1] - edges[index]))
    return values


def percentile_range(counts, minimum, maximum, low_percentile, high_percentile,
                     translate=None):
    if not 0 <= low_percentile < high_percentile <= 100:
        raise ValueError(_message(
            translate, "invalid_percentiles",
            "Los percentiles deben cumplir 0 ≤ inferior < superior ≤ 100."
        ))
    low, high = histogram_quantiles(
        [low_percentile / 100, high_percentile / 100],
        minimum, maximum, counts, translate,
    )
    if not math.isfinite(low) or not math.isfinite(high) or high <= low:
        raise ValueError(_message(
            translate, "invalid_percentile_range",
            "El rango calculado por percentiles no es válido."
        ))
    return low, high
