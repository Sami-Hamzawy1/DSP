def add_signals(signals):


    result = {}

    for indices, values in signals:
        for index, value in zip(indices, values):
            result[index] = result.get(index, 0) + value

    sorted_indices = sorted(result.keys())
    sorted_values = [result[index] for index in sorted_indices]

    return sorted_indices, sorted_values


def multiply_signal(indices, values, constant):


    new_values = [value * constant for value in values]

    return indices.copy(), new_values


def subtract_signals(signal1, signal2):


    indices1, values1 = signal1
    indices2, values2 = signal2

    result = {}

    for index, value in zip(indices1, values1):
        result[index] = result.get(index, 0) + value

    for index, value in zip(indices2, values2):
        result[index] = result.get(index, 0) - value

    sorted_indices = sorted(result.keys())
    sorted_values = [result[index] for index in sorted_indices]

    return sorted_indices, sorted_values

def shift_signal(indices, values, k):

    new_indices = [index - k for index in indices]

    return new_indices, values.copy()


def fold_signal(indices, values):


    new_indices = [-index for index in indices]

    paired = list(zip(new_indices, values))
    paired.sort()

    new_indices = [item[0] for item in paired]
    new_values = [item[1] for item in paired]

    return new_indices, new_values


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
