from dataclasses import dataclass
from fractions import Fraction
from math import isclose
from pathlib import Path

from correlation import classify_templates, correlate_signals, delay_from_correlation
from fir import apply_fir, design_fir, read_fir_spec
from reader import (
    EOG_FIXTURES,
    LAB7_FIXTURES,
    compare_signal,
    read_eog_samples,
    read_eog_templates,
    read_indexed_signal,
    read_signal_from_file,
)


FIR_CASES = Path(__file__).resolve().parent / "Lab8" / "FIR test cases"
FIR_REFERENCES = (
    "LPFCoefficients.txt", "ecg_low_pass_filtered.txt",
    "HPFCoefficients.txt", "ecg_high_pass_filtered.txt",
    "BPFCoefficients.txt", "ecg_band_pass_filtered.txt",
    "BSFCoefficients.txt", "ecg_band_stop_filtered.txt",
)


@dataclass(frozen=True)
class Result:
    name: str
    passed: bool | None
    detail: str = ""


def check_correlation_fixture():
    folder = LAB7_FIXTURES / "Point1 Correlation"
    first = read_indexed_signal(folder / "Corr_input signal1.txt")
    second = read_indexed_signal(folder / "Corr_input signal2.txt")
    expected = read_signal_from_file(folder / "CorrOutput.txt")
    return Result("Normalized correlation", compare_signal(expected, correlate_signals(first, second)))


def check_delay_fixture():
    folder = LAB7_FIXTURES / "Point2 Time analysis"
    first = read_indexed_signal(folder / "TD_input signal1.txt")
    second = read_indexed_signal(folder / "TD_input signal2.txt")
    frequency, expected = [
        float(Fraction(line.split("=", 1)[-1].strip()))
        for line in (folder / "Fs and expected output.txt").read_text().splitlines()
        if line.strip()
    ]
    lags, values = correlate_signals(first, second)
    delay = delay_from_correlation(lags, values, frequency)
    return Result("Time delay", isclose(delay, expected), f"{delay:g} s, expected {expected:g} s")


def check_eog_fixtures():
    classes = read_eog_templates()
    mismatches = []
    total = 0
    for expected, recordings in classes.items():
        for path, samples in recordings.items():
            # A labeled sample is held out of its own training set.
            training = {
                label: [values for file, values in examples.items() if file != path]
                for label, examples in classes.items()
            }
            predicted, _ = classify_templates(samples, training)
            if predicted != expected:
                mismatches.append(path.name)
            total += 1

    detail = f"{total - len(mismatches)}/{total} correct with one sample held out at a time"
    if mismatches:
        detail += f". Misclassified: {', '.join(mismatches)}"
    results = [Result("EOG labeled samples", not mismatches, detail)]
    training = {label: examples.values() for label, examples in classes.items()}
    for filename in ("Test1.txt", "Test2.txt"):
        try:
            samples = read_eog_samples(EOG_FIXTURES / "Test Signals" / filename)
            prediction, _ = classify_templates(samples, training)
            results.append(Result(f"{filename} prediction", None, prediction))
        except (OSError, ValueError) as error:
            results.append(Result(f"{filename} prediction", False, str(error)))
    return results


def run_lab7_tests():
    results = []
    for name, check in (("Normalized correlation", check_correlation_fixture), ("Time delay", check_delay_fixture)):
        try:
            results.append(check())
        except (OSError, ValueError) as error:
            results.append(Result(name, False, str(error)))
    try:
        results.extend(check_eog_fixtures())
    except (OSError, ValueError) as error:
        results.append(Result("EOG labeled samples", False, str(error)))
    return results


def run_lab8_tests():
    results = []
    for number, reference in enumerate(FIR_REFERENCES, start=1):
        name = f"Case {number}"
        folder = FIR_CASES / f"Testcase {number}"
        try:
            spec = read_fir_spec(folder / "Filter Specifications.txt")
            indices, taps, _ = design_fir(spec)
            expected = read_signal_from_file(folder / reference)
            if number % 2:
                passed = compare_signal(expected, (indices, taps))
                result = Result(name, passed, f"{spec.filter_type} coefficients")
            else:
                signal = read_signal_from_file(folder / "ecg400.txt")
                output_indices, direct, fft = apply_fir(signal, (indices, taps))
                direct_ok = compare_signal(expected, (output_indices, direct))
                fft_ok = compare_signal(expected, (output_indices, fft))
                detail = f"direct {'pass' if direct_ok else 'fail'}, FFT {'pass' if fft_ok else 'fail'}"
                result = Result(name, direct_ok and fft_ok, f"{spec.filter_type} · {detail}")
        except (OSError, ValueError) as error:
            result = Result(name, False, str(error))
        results.append(result)
    return results


def format_results(results):
    checks = [result.passed for result in results if result.passed is not None]
    lines = [f"{sum(checks)}/{len(checks)} checks passed."]
    for result in results:
        status = {True: "PASS", False: "FAIL", None: "INFO"}[result.passed]
        detail = f" — {result.detail}" if result.detail else ""
        lines.append(f"{status} · {result.name}{detail}")
    return "\n".join(lines)


if __name__ == "__main__":
    lab7 = run_lab7_tests()
    lab8 = run_lab8_tests()
    print("Lab 7\n" + format_results(lab7))
    print("\nLab 8\n" + format_results(lab8))
    raise SystemExit(any(result.passed is False for result in lab7 + lab8))
