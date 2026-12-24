def read_signal_from_file(filename):
    indices, values, _ = read_indexed_signal(filename)
    return indices, values


def read_indexed_signal(filename):
    indices = []
    values = []
    with open(filename, encoding="utf-8-sig") as file:
        file.readline()
        periodic = file.readline().strip() == "1"
        count = int(file.readline().strip())

        for _ in range(count):
            parts = file.readline().split()
            if len(parts) < 2:
                raise ValueError("The signal has fewer sample rows than its header declares.")
            indices.append(int(parts[0]))
            values.append(float(parts[1]))

    return indices, values, periodic


def write_signal_to_file(filename, signal):
    indices, values = signal
    with open(filename, "w", encoding="utf-8") as file:
        file.write(f"0\n0\n{len(indices)}\n")
        for index, value in zip(indices, values):
            file.write(f"{index} {value:.17g}\n")


def compare_signal(expected, actual, tolerance=0.01):
    expected_indices, expected_values = expected
    actual_indices, actual_values = actual
    if expected_indices != actual_indices or len(expected_values) != len(actual_values):
        return False
    return all(
        abs(reference - value) < tolerance
        for reference, value in zip(expected_values, actual_values)
    )
