from math import hypot, isfinite
from statistics import mean

from operations import dense_signal


def correlate_signals(first, second):
    first_indices, first_samples, first_periodic = first
    second_indices, second_samples, second_periodic = second
    first_start, first_values = dense_signal((first_indices, first_samples))
    second_start, second_values = dense_signal((second_indices, second_samples))
    values = normalized_correlation(first_values, second_values, first_periodic and second_periodic)
    start = second_start - first_start
    return list(range(start, start + len(values))), values


def normalized_correlation(first, second, periodic):
    """Return correlation at nonnegative sample offsets, as in Lab 7."""
    if periodic and len(first) != len(second):
        raise ValueError("Periodic signals must have the same number of samples.")

    scale = hypot(*first) * hypot(*second)
    if not isfinite(scale) or scale == 0:
        raise ValueError("Use two nonempty signals with finite, nonzero energy.")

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
    """Average each template's peak correlation after removing the signal baselines."""
    samples = center_samples(samples)
    return mean(
        max(normalized_correlation(center_samples(template), samples, periodic=True))
        for template in templates
    )


def center_samples(samples):
    baseline = mean(samples)
    return [value - baseline for value in samples]


def classify_templates(samples, classes):
    scores = {label: template_score(samples, templates) for label, templates in classes.items()}
    match = "Tie" if len(set(scores.values())) == 1 else max(scores, key=scores.get)
    return match, scores
