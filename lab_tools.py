from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from correlation import delay_from_correlation, normalized_correlation, template_score
from fir import FILTER_TYPES, FIRSpec, apply_fir, design_fir, read_fir_spec
from operations import dense_signal
from reader import compare_signal, read_signal_from_file, write_signal_to_file


EOG_FIXTURES = Path(__file__).resolve().parent / "Lab7" / "Correlation Task Files" / "point3 Files"
TEXT_FILES = [("Text files", "*.txt"), ("All files", "*.*")]


class LabTools:
    def __init__(self, app):
        self.app = app
        self.root = app.root
        self.correlation_result = {}
        self.fir_results = {}
        self.coefficients = None

        menu = tk.Menu(self.root)
        correlation = tk.Menu(menu, tearoff=False)
        correlation.add_command(label="Plot normalized correlation", command=self.correlate)
        correlation.add_command(label="Estimate time delay", command=self.estimate_delay)
        correlation.add_command(label="Classify EOG signal", command=self.classify_eog)
        correlation.add_command(label="Compare correlation with reference", command=self.compare_correlation)
        menu.add_cascade(label="Lab 7", menu=correlation)

        filtering = tk.Menu(menu, tearoff=False)
        filtering.add_command(label="Enter filter specifications", command=self.design_manually)
        filtering.add_command(label="Open filter specifications", command=self.design_from_file)
        filtering.add_command(label="Save FIR coefficients", command=self.save_coefficients)
        filtering.add_command(label="Compare FIR coefficients with reference", command=self.compare_coefficients)
        filtering.add_command(label="Compare filtered signals with reference", command=self.compare_filtering)
        menu.add_cascade(label="Lab 8", menu=filtering)
        self.root.configure(menu=menu)

    def selected_signals(self):
        return [self.app.signals[index] for index in self.app.signal_list.curselection()]

    def correlation_for_selection(self):
        selected = self.selected_signals()
        if len(selected) != 2:
            raise ValueError("Select two indexed signals. The first loaded signal is the reference.")

        first, second = selected
        first_start, first_values = dense_signal((first["indices"], first["values"]))
        second_start, second_values = dense_signal((second["indices"], second["values"]))
        periodic = first["periodic"] and second["periodic"]
        values = normalized_correlation(first_values, second_values, periodic=periodic)
        start = second_start - first_start
        lags = list(range(start, start + len(values)))
        return lags, values

    def correlate(self):
        try:
            lags, values = self.correlation_for_selection()
        except ValueError as error:
            messagebox.showerror("Correlation", str(error), parent=self.root)
            return

        self.correlation_result = {"Normalized correlation": (lags, values)}
        self.app.display_signal(lags, values, "Normalized cross-correlation", x_label="Lag (samples)")

    def estimate_delay(self):
        try:
            lags, values = self.correlation_for_selection()
            frequency = simpledialog.askfloat(
                "Time delay", "Sampling frequency (Hz)", parent=self.root
            )
            if frequency is None:
                return
            delay = delay_from_correlation(lags, values, frequency)
        except ValueError as error:
            messagebox.showerror("Time delay", str(error), parent=self.root)
            return

        self.correlation_result = {"Normalized correlation": (lags, values)}
        self.app.display_signal(lags, values, f"Time delay: {delay:.6g} s", x_label="Lag (samples)")

    def classify_eog(self):
        filename = filedialog.askopenfilename(
            title="Select an EOG file with one sample per line",
            initialdir=EOG_FIXTURES / "Test Signals",
            filetypes=TEXT_FILES,
            parent=self.root,
        )
        if not filename:
            return

        try:
            samples = read_eog_samples(Path(filename))
            scores = {}
            for directory, label in (("Class 1", "Down (Class 1)"), ("Class 2", "Up (Class 2)")):
                templates = sorted((EOG_FIXTURES / directory).glob("*.txt"))
                if not templates:
                    raise ValueError(f"No training files found for {label}.")
                scores[label] = template_score(samples, (read_eog_samples(path) for path in templates))
        except (OSError, ValueError) as error:
            messagebox.showerror("EOG classification", str(error), parent=self.root)
            return

        match = max(scores, key=scores.get) if len(set(scores.values())) > 1 else "Tie"
        summary = "\n".join(f"{label}: {score:.6f}" for label, score in scores.items())
        messagebox.showinfo("EOG classification", f"{match}\n\n{summary}", parent=self.root)

    def design_manually(self):
        dialog = FIRDialog(self.root, title="FIR filter specifications")
        if dialog.result is not None:
            self.run_fir(dialog.result)

    def design_from_file(self):
        filename = filedialog.askopenfilename(
            title="Open filter specifications", filetypes=TEXT_FILES, parent=self.root
        )
        if not filename:
            return
        try:
            spec = read_fir_spec(filename)
        except (OSError, ValueError) as error:
            messagebox.showerror("FIR filtering", str(error), parent=self.root)
            return
        self.run_fir(spec)

    def run_fir(self, spec):
        selected = self.selected_signals()
        if len(selected) > 1:
            messagebox.showerror(
                "FIR filtering", "Select one signal to filter or clear the selection to design coefficients.",
                parent=self.root,
            )
            return

        try:
            indices, values, window = design_fir(spec)
            coefficients = (indices, values)
            results = {}
            if selected:
                signal = selected[0]
                output_indices, direct, fast = apply_fir((signal["indices"], signal["values"]), coefficients)
                results = {
                    "Direct convolution": (output_indices, direct),
                    "Frequency-domain convolution": (output_indices, fast),
                }
        except ValueError as error:
            messagebox.showerror("FIR filtering", str(error), parent=self.root)
            return

        self.coefficients = coefficients
        self.fir_results = results
        title = f"{spec.filter_type} FIR ({window}, {len(indices)} taps)"
        if selected:
            self.app.display_signal(output_indices, direct, title, fft_values=fast)
        else:
            self.app.display_signal(indices, values, title)

    def save_coefficients(self):
        if self.coefficients is None:
            messagebox.showwarning("FIR coefficients", "Design a filter first.", parent=self.root)
            return
        filename = filedialog.asksaveasfilename(
            title="Save FIR coefficients", defaultextension=".txt", filetypes=TEXT_FILES, parent=self.root
        )
        if filename:
            try:
                write_signal_to_file(filename, self.coefficients)
            except OSError as error:
                messagebox.showerror("FIR coefficients", str(error), parent=self.root)

    def compare_correlation(self):
        self.compare_results(self.correlation_result)

    def compare_coefficients(self):
        results = {"FIR coefficients": self.coefficients} if self.coefficients is not None else {}
        self.compare_results(results)

    def compare_filtering(self):
        self.compare_results(self.fir_results)

    def compare_results(self, results):
        if not results:
            messagebox.showwarning("Compare signal", "Generate this result first.", parent=self.root)
            return
        filename = filedialog.askopenfilename(
            title="Select expected signal", filetypes=TEXT_FILES, parent=self.root
        )
        if not filename:
            return
        try:
            expected = read_signal_from_file(filename)
        except (OSError, ValueError) as error:
            messagebox.showerror("Compare signal", str(error), parent=self.root)
            return

        lines = []
        all_passed = True
        for label, actual in results.items():
            passed = compare_signal(expected, actual)
            lines.append(f"{label}: {'Passed' if passed else 'Failed'}")
            all_passed = all_passed and passed
        show_result = messagebox.showinfo if all_passed else messagebox.showwarning
        show_result("Compare signal", "\n".join(lines), parent=self.root)


class FIRDialog(simpledialog.Dialog):
    def body(self, parent):
        ttk.Label(parent, text="Select one loaded signal to filter or clear the selection to design coefficients.").grid(
            row=0, column=0, columnspan=2, padx=8, pady=8, sticky="w"
        )
        ttk.Label(parent, text="Filter type").grid(row=1, column=0, padx=8, sticky="w")
        self.filter_type = ttk.Combobox(parent, values=FILTER_TYPES, state="readonly")
        self.filter_type.current(0)
        self.filter_type.grid(row=1, column=1, padx=8, pady=3, sticky="ew")

        self.fields = []
        labels = (
            "Sampling frequency (Hz)",
            "Stopband attenuation (dB)",
            "Transition width (Hz)",
            "Cutoff or lower cutoff (Hz)",
            "Upper cutoff for band filters (Hz)",
        )
        for row, label in enumerate(labels, start=2):
            ttk.Label(parent, text=label).grid(row=row, column=0, padx=8, sticky="w")
            entry = ttk.Entry(parent)
            entry.grid(row=row, column=1, padx=8, pady=3, sticky="ew")
            self.fields.append(entry)
        return self.filter_type

    def validate(self):
        filter_type = self.filter_type.get()
        frequency, attenuation, transition, cutoff, upper = (entry.get() for entry in self.fields)
        try:
            self.result = FIRSpec(
                filter_type, float(frequency), float(attenuation), float(transition), float(cutoff),
                float(upper) if filter_type.startswith("Band ") else None,
            )
        except ValueError:
            messagebox.showerror("FIR specifications", "Enter a number for each required field.", parent=self)
            return False
        return True


def read_eog_samples(path):
    return [float(token) for token in path.read_text(encoding="utf-8-sig").split()]
