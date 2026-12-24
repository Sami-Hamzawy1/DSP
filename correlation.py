from math import hypot, isfinite
from statistics import mean


def normalized_correlation(first, second, periodic):
    """Return correlation at nonnegative sample offsets, as in Lab 7."""
    if not first or not second:
        raise ValueError("Correlation requires two nonempty signals.")
    if periodic and len(first) != len(second):
        raise ValueError("Periodic signals must have the same number of samples.")

    scale = hypot(*first) * hypot(*second)
    if not isfinite(scale) or scale == 0:
        raise ValueError("Correlation requires finite, nonzero signal energy.")

    result = []
    for lag in range(len(second)):
        shifted = second[lag:]
        if periodic:
            shifted += second[:lag]
        result.append(sum(x * y for x, y in zip(first, shifted)) / scale)
    return result


def delay_from_correlation(lags, correlation, sampling_frequency):
    if not isfinite(sampling_frequency) or sampling_frequency <= 0:
        raise ValueError("Sampling frequency must be positive and finite.")
    peak = max(range(len(correlation)), key=lambda index: abs(correlation[index]))
    return lags[peak] / sampling_frequency


def template_score(samples, templates):
    """Average the largest normalized correlation for each training signal."""
    return mean(
        max(normalized_correlation(template, samples, periodic=True))
        for template in templates
    )
