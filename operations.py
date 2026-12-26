def add_signals(signals):
    result = {}

    for indices, values in signals:
        for index, value in zip(indices, values):
            result[index] = result.get(index, 0) + value

    indices = sorted(result)
    return indices, [result[index] for index in indices]


def multiply_signal(indices, values, constant):
    return indices.copy(), [value * constant for value in values]


def subtract_signals(signal1, signal2):
    indices, values = signal2
    return add_signals([signal1, (indices, (-value for value in values))])

def shift_signal(indices, values, k):
    return [index - k for index in indices], values.copy()


def fold_signal(indices, values):
    reflected = sorted((-index, value) for index, value in zip(indices, values))
    return [index for index, _ in reflected], [value for _, value in reflected]


def dense_signal(signal):
    """Return the first index and consecutive samples, filling gaps with zero."""
    indices, values = signal
    if not indices or len(indices) != len(values):
        raise ValueError("A signal must have at least one indexed sample.")
    if len(indices) != len(set(indices)):
        raise ValueError("Signal indices must be unique.")

    first_index = min(indices)
    samples = [0.0] * (max(indices) - first_index + 1)
    for index, value in zip(indices, values):
        samples[index - first_index] = value
    return first_index, samples


def convolve_samples(first, second):
    """Compute full linear convolution of two consecutive sample sequences."""
    result = [0.0] * (len(first) + len(second) - 1)
    for first_index, first_value in enumerate(first):
        for second_index, second_value in enumerate(second):
            result[first_index + second_index] += first_value * second_value
    return result
