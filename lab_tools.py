import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from correlation import classify_templates, correlate_signals, delay_from_correlation
from fir import FILTER_TYPES, FIRSpec, apply_fir, design_fir, read_fir_spec
from lab_tests import format_results, run_lab7_tests, run_lab8_tests
from reader import (
    EOG_FIXTURES,
    compare_signal,
    read_eog_samples,
    read_eog_templates,
    read_signal_from_file,
    write_signal_to_file,
)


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

    def correlation_for_selection(self):
        selected = self.app.selected_signals()
        if len(selected) != 2:
            raise ValueError("Select two indexed signals. The first loaded signal is the reference.")

        first, second = selected
        return correlate_signals(
            (first["indices"], first["values"], first["periodic"]),
            (second["indices"], second["values"], second["periodic"]),
        )

    def estimate_delay(self):
        self.correlate(with_delay=True)

    def correlate(self, *, with_delay=False):
        title = "Normalized cross-correlation"
        try:
            lags, values = self.correlation_for_selection()
            if with_delay:
                frequency = FrequencyDialog(self.root, "Time delay", "Estimate delay").show()
                if frequency is None:
                    return
                delay = delay_from_correlation(lags, values, frequency)
                title = f"Time delay: {delay:.6g} s"
        except ValueError as error:
            messagebox.showerror("Time delay" if with_delay else "Correlation", str(error), parent=self.root)
            return

        self.correlation_result = {"Normalized correlation": (lags, values)}
        self.app.display_signal(lags, values, title, x_label="Lag (samples)")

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
            samples = read_eog_samples(filename)
            templates = {label: examples.values() for label, examples in read_eog_templates().items()}
            match, scores = classify_templates(samples, templates)
        except (OSError, ValueError) as error:
            messagebox.showerror("EOG classification", str(error), parent=self.root)
            return

        summary = "\n".join(f"{label}: {score:.6f}" for label, score in scores.items())
        messagebox.showinfo("EOG classification", f"{match}\n\n{summary}", parent=self.root)

    def test_lab7(self):
        self.show_test_results("Lab 7 tests", run_lab7_tests())

    def test_lab8(self):
        self.show_test_results("Lab 8 tests", run_lab8_tests())

    def show_test_results(self, title, results):
        failed = any(result.passed is False for result in results)
        show = messagebox.showwarning if failed else messagebox.showinfo
        show(title, format_results(results), parent=self.root)

    def design_manually(self):
        spec = FIRDialog(self.root, "FIR filter specifications", "Design filter").show()
        if spec is not None:
            self.run_fir(spec)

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
        selected = self.app.selected_signals()
        if len(selected) > 1:
            messagebox.showerror(
                "FIR filtering", "Select one signal to filter or clear the selection to design coefficients.",
                parent=self.root,
            )
            return

        try:
            indices, values, window = design_fir(spec)
            coefficients = (indices, values)
            plot_indices, plot_values = coefficients
            fast = None
            results = {}
            if selected:
                signal = selected[0]
                plot_indices, plot_values, fast = apply_fir((signal["indices"], signal["values"]), coefficients)
                results = {
                    "Direct convolution": (plot_indices, plot_values),
                    "Frequency-domain convolution": (plot_indices, fast),
                }
        except ValueError as error:
            messagebox.showerror("FIR filtering", str(error), parent=self.root)
            return

        self.coefficients = coefficients
        self.fir_results = results
        title = f"{spec.filter_type} FIR ({window}, {len(indices)} taps)"
        self.app.display_signal(plot_indices, plot_values, title, fft_values=fast)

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

        checks = {label: compare_signal(expected, actual) for label, actual in results.items()}
        summary = "\n".join(f"{label}: {'Passed' if passed else 'Failed'}" for label, passed in checks.items())
        show_result = messagebox.showinfo if all(checks.values()) else messagebox.showwarning
        show_result("Compare signal", summary, parent=self.root)


class LabDialog(tk.Toplevel):
    def __init__(self, parent, title, action):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent)
        self.resizable(False, False)
        self.result = None
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", self.submit)

        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text=title, style="Heading.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12),
        )
        self.initial_focus = self.build_fields(body)
        buttons = ttk.Frame(self, padding=(18, 0, 18, 16))
        buttons.pack(fill="x")
        ttk.Button(buttons, text=action, style="Accent.TButton", command=self.submit).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(0, 8))

    def show(self):
        self.tk.call("tk::PlaceWindow", self, "widget", self.master)
        if not self.winfo_viewable():
            self.wait_visibility()
        self.grab_set()
        self.initial_focus.focus_set()
        self.wait_window()
        return self.result

    def submit(self, _event=None):
        try:
            self.result = self.read_result()
        except ValueError as error:
            messagebox.showerror(self.title(), str(error), parent=self)
            return
        self.destroy()


class FrequencyDialog(LabDialog):
    def build_fields(self, parent):
        ttk.Label(parent, text="Sampling frequency (Hz)").grid(row=1, column=0, sticky="w", padx=(0, 16))
        self.frequency = ttk.Entry(parent, width=12)
        self.frequency.grid(row=1, column=1, sticky="ew")
        return self.frequency

    def read_result(self):
        try:
            return float(self.frequency.get())
        except ValueError as error:
            raise ValueError("Enter a numeric sampling frequency in hertz.") from error


class FIRDialog(LabDialog):
    def build_fields(self, parent):
        ttk.Label(
            parent, text="Select one loaded signal to filter, or clear the selection to design coefficients.",
            style="Muted.TLabel", wraplength=380,
        ).grid(row=1, column=0, columnspan=2, pady=(0, 12), sticky="w")
        ttk.Label(parent, text="Filter type").grid(row=2, column=0, padx=(0, 16), sticky="w")
        self.filter_type = ttk.Combobox(parent, values=FILTER_TYPES, state="readonly", width=15)
        self.filter_type.current(0)
        self.filter_type.grid(row=2, column=1, pady=4, sticky="ew")

        self.fields = []
        labels = (
            "Sampling frequency (Hz)",
            "Stopband attenuation (dB)",
            "Transition width (Hz)",
            "Cutoff or lower cutoff (Hz)",
            "Upper cutoff for band filters (Hz)",
        )
        for row, label in enumerate(labels, start=3):
            ttk.Label(parent, text=label).grid(row=row, column=0, padx=(0, 16), sticky="w")
            entry = ttk.Entry(parent, width=15)
            entry.grid(row=row, column=1, pady=4, sticky="ew")
            self.fields.append(entry)
        return self.filter_type

    def read_result(self):
        filter_type = self.filter_type.get()
        frequency, attenuation, transition, cutoff, upper = (entry.get() for entry in self.fields)
        try:
            return FIRSpec(
                filter_type, float(frequency), float(attenuation), float(transition), float(cutoff),
                float(upper) if filter_type.startswith("Band ") else None,
            )
        except ValueError as error:
            raise ValueError("Enter a number for each required field.") from error
