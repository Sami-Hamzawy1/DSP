from dataclasses import dataclass
from math import ceil, cos, isfinite, pi, sin, tau

from numpy.fft import irfft, rfft

from operations import convolve_samples, dense_signal


FILTER_TYPES = ("Low pass", "High pass", "Band pass", "Band stop")

# Maximum stopband attenuation, transition-width factor, and window name.
WINDOWS = (
    (21, 0.9, "Rectangular"),
    (44, 3.1, "Hanning"),
    (53, 3.3, "Hamming"),
    (74, 5.5, "Blackman"),
)


@dataclass(frozen=True)
class FIRSpec:
    filter_type: str
    sampling_frequency: float
    attenuation: float
    transition_band: float
    cutoff: float
    upper_cutoff: float | None = None


def read_fir_spec(filename):
    settings = {}
    with open(filename, encoding="utf-8-sig") as file:
        for line in file:
            if line.strip():
                name, value = line.split("=", 1)
                settings[name.strip().casefold()] = value.strip()

    try:
        band_filter = settings["filtertype"].casefold().startswith("band ")
        return FIRSpec(
            settings["filtertype"],
            float(settings["fs"]),
            float(settings["stopbandattenuation"]),
            float(settings["transitionband"]),
            float(settings["f1" if band_filter else "fc"]),
            float(settings["f2"]) if band_filter else None,
        )
    except KeyError as error:
        raise ValueError(f"Missing filter specification {error.args[0]}.") from error


def design_fir(spec):
    """Return centered FIR indices, coefficients, and the chosen window."""
    filter_type = spec.filter_type.casefold()
    if filter_type not in {name.casefold() for name in FILTER_TYPES}:
        raise ValueError("Choose a low-pass, high-pass, band-pass, or band-stop filter.")
    if not all(
        isfinite(value) and value > 0
        for value in (spec.sampling_frequency, spec.transition_band, spec.cutoff)
    ):
        raise ValueError("Sampling frequency, transition width, and cutoff must be positive and finite.")
    if not isfinite(spec.attenuation) or not 0 <= spec.attenuation <= WINDOWS[-1][0]:
        raise ValueError("The lab windows support attenuation from 0 to 74 dB.")

    half_transition = spec.transition_band / 2
    if filter_type in ("low pass", "band stop"):
        lower = spec.cutoff + half_transition
    else:
        lower = spec.cutoff - half_transition

    edges = [lower]
    if filter_type.startswith("band "):
        if spec.upper_cutoff is None or not isfinite(spec.upper_cutoff):
            raise ValueError("Enter a finite upper cutoff for the band filter.")
        if spec.upper_cutoff <= spec.cutoff:
            raise ValueError("The upper cutoff must exceed the lower cutoff.")
        adjustment = half_transition if filter_type == "band pass" else -half_transition
        edges.append(spec.upper_cutoff + adjustment)

    nyquist = spec.sampling_frequency / 2
    original_upper = spec.upper_cutoff if len(edges) == 2 else spec.cutoff
    if original_upper >= nyquist or any(not 0 < edge < nyquist for edge in edges):
        raise ValueError("Cutoffs and adjusted band edges must lie below Nyquist and above zero.")
    if len(edges) == 2 and edges[0] >= edges[1]:
        raise ValueError("The transition width leaves no band between the adjusted cutoffs.")

    _, factor, window = next(row for row in WINDOWS if spec.attenuation <= row[0])
    length = ceil(factor * spec.sampling_frequency / spec.transition_band)
    if length % 2 == 0:
        length += 1
    half_length = length // 2

    normalized_edges = [frequency / spec.sampling_frequency for frequency in edges]
    half = [
        ideal_response(index, normalized_edges, filter_type) * window_value(index, length, window)
        for index in range(half_length + 1)
    ]
    return list(range(-half_length, half_length + 1)), half[:0:-1] + half, window


def ideal_response(index, edges, filter_type):
    def low_pass(cutoff):
        return sin(tau * cutoff * index) / (pi * index) if index else 2 * cutoff

    response = low_pass(edges[0])
    if len(edges) == 2:
        response = low_pass(edges[1]) - response
    if filter_type in ("high pass", "band stop"):
        response = (1 if index == 0 else 0) - response
    return response


def window_value(index, length, window):
    if index == 0 or window == "Rectangular":
        return 1.0
    if window == "Blackman":
        angle = tau * index / (length - 1)
        return 0.42 + 0.5 * cos(angle) + 0.08 * cos(2 * angle)
    angle = tau * index / length
    if window == "Hanning":
        return 0.5 + 0.5 * cos(angle)
    return 0.54 + 0.46 * cos(angle)


def apply_fir(signal, kernel):
    """Return full linear convolution using both the direct and FFT methods."""
    signal_start, signal_values = dense_signal(signal)
    kernel_start, kernel_values = dense_signal(kernel)
    start = signal_start + kernel_start

    direct = convolve_samples(signal_values, kernel_values)
    length = len(direct)
    # Pad both transforms to the full linear length to prevent circular wraparound.
    product = rfft(signal_values, n=length) * rfft(kernel_values, n=length)
    transformed = irfft(product, n=length).tolist()
    return list(range(start, start + length)), direct, transformed
