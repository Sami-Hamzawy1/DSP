from dataclasses import dataclass
from itertools import pairwise
from math import ceil, inf
from pathlib import Path

import numpy as np
from numpy.fft import irfft, rfft

from operations import convolve_samples, dense_signal


# Each filter lists its gain at Nyquist and the signs of its passband edges.
# An edge sign also determines the cutoff shift by half a transition band.
FILTERS = {
    "low pass": (0.0, (1,)),
    "high pass": (1.0, (-1,)),
    "band pass": (0.0, (-1, 1)),
    "band stop": (1.0, (1, -1)),
}
FILTER_TYPES = tuple(name.capitalize() for name in FILTERS)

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
    lines = Path(filename).read_text(encoding="utf-8-sig").splitlines()
    fields = (line.split("=", 1) for line in lines if line.strip())
    settings = {name.strip().casefold(): value.strip() for name, value in fields}
    try:
        filter_type = settings["filtertype"]
        band_filter = filter_type.casefold().startswith("band ")
        return FIRSpec(
            filter_type,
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
    filter_rule = FILTERS.get(spec.filter_type.casefold())
    if filter_rule is None:
        raise ValueError("Choose a low-pass, high-pass, band-pass, or band-stop filter.")
    nyquist_gain, edge_signs = filter_rule

    sampling_frequency = spec.sampling_frequency
    transition = spec.transition_band
    if not (0 < sampling_frequency < inf and 0 < transition < inf):
        raise ValueError("Sampling frequency and transition width must be positive and finite.")
    if not 0 <= spec.attenuation <= WINDOWS[-1][0]:
        raise ValueError("The lab windows support attenuation from 0 to 74 dB.")

    nyquist = sampling_frequency / 2
    cutoffs = (spec.cutoff, spec.upper_cutoff) if len(edge_signs) == 2 else (spec.cutoff,)
    if None in cutoffs or not ordered_cutoffs(cutoffs, nyquist):
        raise ValueError("Enter cutoffs in increasing order between zero and the Nyquist frequency.")
    edges = [cutoff + sign * transition / 2 for cutoff, sign in zip(cutoffs, edge_signs)]
    if not ordered_cutoffs(edges, nyquist):
        raise ValueError("Adjusted cutoffs must be in increasing order between zero and Nyquist.")

    _, factor, window = next(row for row in WINDOWS if spec.attenuation <= row[0])
    half_length = ceil(factor * sampling_frequency / transition) // 2
    indices = np.arange(-half_length, half_length + 1)  # Include zero for an odd tap count.
    ideal_response = nyquist_gain * (indices == 0)
    for edge, sign in zip(edges, edge_signs):
        cutoff = edge / sampling_frequency
        ideal_response += sign * 2 * cutoff * np.sinc(2 * cutoff * indices)
    taps = ideal_response * window_values(indices, window)
    return indices.tolist(), taps.tolist(), window


def ordered_cutoffs(cutoffs, nyquist):
    return all(left < right for left, right in pairwise((0, *cutoffs, nyquist)))


def window_values(indices, window):
    if window == "Rectangular":
        return 1.0
    if window == "Blackman":
        return np.blackman(len(indices))
    weight = 0.5 if window == "Hanning" else 0.54
    return weight + (1 - weight) * np.cos(2 * np.pi * indices / len(indices))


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
