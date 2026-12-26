from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from lab_tools import LabTools, TEXT_FILES
from operations import add_signals, fold_signal, multiply_signal, shift_signal, subtract_signals
from reader import read_indexed_signal
import ui_theme as theme


PROJECT_DIR = Path(__file__).resolve().parent


class DSPApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Digital Signal Processing")
        self.root.minsize(960, 620)
        self.is_mac = self.root.tk.call("tk", "windowingsystem") == "aqua"

        self.signals = []
        self.lab_tools = LabTools(self)
        theme.configure_theme(self.root)
        self.create_gui()
        self.position_window()
        if self.is_mac:
            # Aqua can move newly mapped windows on multi-display setups.
            self.root.after(150, self.position_window)

    def position_window(self):
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = min(1180, screen_width - 40)
        height = min(780, screen_height - 100)
        left = (screen_width - width) // 2
        top = (screen_height - height) // 2
        self.root.geometry(f"{width}x{height}+{left}+{top}")

    def create_gui(self):
        page = ttk.Frame(self.root, padding=24, style="Page.TFrame")
        page.pack(fill="both", expand=True)

        header = ttk.Frame(page, style="Page.TFrame")
        header.pack(fill="x", pady=(0, 20))
        mark = tk.Canvas(header, width=40, height=40, background=theme.SELECTION, highlightthickness=0)
        mark.create_line(6, 21, 12, 21, 16, 12, 22, 29, 27, 16, 30, 21, 34, 21,
                         fill=theme.ACCENT, width=2, capstyle="round", joinstyle="round")
        mark.pack(side="left", padx=(0, 13))
        ttk.Label(header, text="Signal Studio", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="+  Load signals…", style="Accent.TButton",
                   command=self.load_signal).pack(side="right")

        content = ttk.Frame(page, style="Page.TFrame")
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=0, minsize=308)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)

        self.build_signal_library(content)
        workspace = ttk.Frame(content, style="Page.TFrame")
        workspace.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(0, weight=1)
        self.build_plot(workspace)
        self.build_operations(workspace)
        shortcut = "<Command-o>" if self.is_mac else "<Control-o>"
        self.root.bind(shortcut, lambda _event: self.load_signal())

    def build_signal_library(self, parent):
        panel = ttk.Frame(parent, width=308, padding=16, style="Panel.TFrame")
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_propagate(False)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)

        heading = ttk.Frame(panel)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        ttk.Label(heading, text="Signals", style="Heading.TLabel").pack(side="left")
        self.signal_count = ttk.Label(heading, text="0 loaded", style="Muted.TLabel")
        self.signal_count.pack(side="right")

        files = ttk.Frame(panel)
        files.grid(row=1, column=0, sticky="nsew")
        files.columnconfigure(0, weight=1)
        files.rowconfigure(0, weight=1)
        self.signal_tree = ttk.Treeview(
            files, columns=("samples",), show="tree headings", selectmode="extended", height=8,
        )
        self.signal_tree.heading("#0", text="Name", anchor="w")
        self.signal_tree.heading("samples", text="Samples", anchor="center")
        self.signal_tree.column("#0", width=155, minwidth=135)
        self.signal_tree.column("samples", width=89, anchor="center", stretch=False)
        self.signal_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(files, orient="vertical", command=self.signal_tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")

        def update_scrollbar(first, last):
            scrollbar.set(first, last)
            if float(first) == 0 and float(last) == 1:
                scrollbar.grid_remove()
            else:
                scrollbar.grid()

        self.signal_tree.configure(yscrollcommand=update_scrollbar)
        self.signal_tree.bind("<<TreeviewSelect>>", self.selection_changed)

        shortcut = "⌘-click" if self.is_mac else "Ctrl-click"
        ttk.Label(panel, text=f"{shortcut} to select multiple signals.", style="Muted.TLabel", wraplength=260).grid(
            row=2, column=0, sticky="w", pady=(12, 10),
        )
        actions = ttk.Frame(panel)
        actions.grid(row=3, column=0, sticky="ew")
        actions.columnconfigure((0, 1), weight=1)
        ttk.Button(actions, text="Plot signal", width=0, command=self.display_selected_signal).grid(
            row=0, column=0, sticky="ew", padx=(0, 5),
        )
        ttk.Button(actions, text="Clear selection", width=0, command=self.clear_selection).grid(
            row=0, column=1, sticky="ew",
        )

    def build_plot(self, parent):
        panel = ttk.Frame(parent, padding=(16, 13, 16, 10), style="Panel.TFrame")
        panel.grid(row=0, column=0, sticky="nsew")
        heading = ttk.Frame(panel)
        heading.pack(fill="x", pady=(0, 8))
        self.plot_details = ttk.Label(heading, style="Muted.TLabel")
        self.plot_details.pack(side="right", padx=(10, 0))
        self.plot_title = ttk.Label(heading, text="Signal plot", style="Heading.TLabel")
        self.plot_title.pack(side="left", fill="x", expand=True)
        heading.bind("<Configure>", self.size_plot_title)

        self.figure = Figure(figsize=(6.2, 3.3), dpi=100, facecolor=theme.PANEL, layout="constrained")
        self.axes = self.figure.add_subplot()
        self.canvas = FigureCanvasTkAgg(self.figure, master=panel)
        canvas_widget = self.canvas.get_tk_widget()
        canvas_widget.configure(background=theme.PANEL, highlightthickness=0)
        canvas_widget.pack(fill="both", expand=True)

        self.style_axes()
        self.axes.set_xticks(range(0, 13, 2))
        self.axes.set_yticks(range(-2, 3))
        self.axes.tick_params(bottom=False, left=False, labelbottom=False, labelleft=False)
        self.axes.set_xlim(0, 12)
        self.axes.set_ylim(-2, 2)
        self.axes.text(
            0.5, 0.5, "Load a signal to start plotting", transform=self.axes.transAxes,
            ha="center", va="center", fontsize=14, color=theme.TEXT,
            bbox={"facecolor": theme.FIELD, "edgecolor": "none", "pad": 9},
        )
        self.canvas.draw_idle()

    def size_plot_title(self, event):
        self.plot_title.configure(wraplength=max(140, event.width - self.plot_details.winfo_reqwidth() - 12))

    def style_axes(self):
        self.axes.set_facecolor(theme.FIELD)
        self.axes.set_axisbelow(True)
        self.axes.grid(color=theme.GRID, linewidth=0.8)
        for spine in self.axes.spines.values():
            spine.set_color(theme.BORDER)
        self.axes.tick_params(colors=theme.MUTED, labelsize=10, bottom=True, left=True,
                              labelbottom=True, labelleft=True, length=4)
        self.axes.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=9))
        self.axes.yaxis.set_major_locator(MaxNLocator(nbins=5))

    def build_operations(self, parent):
        tabs = ttk.Notebook(parent)
        tabs.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        tabs.enable_traversal()

        correlation = ttk.Frame(tabs, padding=14)
        tabs.add(correlation, text="Lab 7 · Correlation")
        self.add_actions(correlation, (
            ("Plot correlation", self.lab_tools.correlate),
            ("Estimate delay…", self.lab_tools.estimate_delay),
            ("Classify EOG…", self.lab_tools.classify_eog),
            ("Compare correlation…", self.lab_tools.compare_correlation),
            ("Run Lab 7 tests", self.lab_tools.test_lab7),
        ))

        filtering = ttk.Frame(tabs, padding=14)
        tabs.add(filtering, text="Lab 8 · FIR filters")
        self.add_actions(filtering, (
            ("Enter specs…", self.lab_tools.design_manually),
            ("Open specs file…", self.lab_tools.design_from_file),
            ("Save coefficients…", self.lab_tools.save_coefficients),
            ("Compare taps…", self.lab_tools.compare_coefficients),
            ("Compare output…", self.lab_tools.compare_filtering),
            ("Run Lab 8 tests", self.lab_tools.test_lab8),
        ))

        transforms = ttk.Frame(tabs, padding=14)
        tabs.add(transforms, text="Signal operations")
        self.add_actions(transforms, (
            ("Add signals", self.add_selected_signals),
            ("Subtract signals", self.subtract_selected_signals),
            ("Fold signal", self.fold_selected_signal),
        ))
        self.constant_entry = self.add_parameter(
            transforms, 0, "Factor", "1", "Scale", self.multiply_selected_signal,
        )
        self.shift_entry = self.add_parameter(transforms, 1, "Shift k", "0", "Shift", self.shift_selected_signal)

    def add_actions(self, panel, actions):
        panel.columnconfigure((0, 1, 2), weight=1, uniform="action")
        for index, (label, action) in enumerate(actions):
            row, column = divmod(index, 3)
            ttk.Button(panel, text=label, command=action).grid(
                row=row, column=column, sticky="ew", padx=(0, 8 if column < 2 else 0), pady=(0, 8),
            )

    def add_parameter(self, panel, column, label, value, button, command):
        controls = ttk.Frame(panel)
        controls.grid(row=1, column=column, sticky="ew", padx=(0, 8), pady=(0, 8))
        ttk.Label(controls, text=label, style="Muted.TLabel").pack(side="left", padx=(0, 7))
        entry = ttk.Entry(controls, width=5)
        entry.insert(0, value)
        entry.pack(side="left", padx=(0, 6))
        ttk.Button(controls, text=button, command=command).pack(side="left", fill="x", expand=True)
        return entry

    def load_signal(self):
        filenames = filedialog.askopenfilenames(
            title="Load signal files", initialdir=PROJECT_DIR / "signals", filetypes=TEXT_FILES, parent=self.root,
        )
        self.load_signal_files(filenames)

    def load_signal_files(self, filenames):
        loaded = []
        for filename in filenames:
            name = Path(filename).name
            try:
                indices, values, periodic = read_indexed_signal(filename)
                if not indices:
                    raise ValueError("A signal file needs at least one sample.")
            except (OSError, ValueError) as error:
                messagebox.showerror("Load signal", f"Could not read {name}.\n\n{error}", parent=self.root)
                continue

            item = str(len(self.signals))
            self.signals.append({"name": name, "indices": indices, "values": values, "periodic": periodic})
            self.signal_tree.insert("", "end", iid=item, text=name, values=(len(values),))
            loaded.append(item)

        if loaded:
            self.signal_count.configure(text=f"{len(self.signals)} loaded")
            self.signal_tree.selection_set(loaded)
            self.signal_tree.see(loaded[-1])

    def selected_signals(self):
        selected = set(self.signal_tree.selection())
        return [self.signals[int(item)] for item in self.signal_tree.get_children() if item in selected]

    def clear_selection(self):
        self.signal_tree.selection_remove(self.signal_tree.selection())

    def selection_changed(self, _event):
        selected = self.selected_signals()
        if len(selected) == 1:
            signal = selected[0]
            self.display_signal(signal["indices"], signal["values"], signal["name"])

    def display_signal(self, indices, values, title, *, x_label="Sample index", fft_values=None):
        self.plot_title.configure(text=title)
        self.plot_details.configure(text=f"{len(values):,} samples")
        self.axes.clear()
        self.style_axes()
        if fft_values is None:
            markers, stems, baseline = self.axes.stem(indices, values)
            markers.set(color=theme.ACCENT, markersize=4)
            stems.set(color=theme.ACCENT, linewidth=1.15, alpha=0.78)
            baseline.set(color=theme.BORDER, linewidth=0.9)
        else:
            self.axes.plot(indices, values, color=theme.ACCENT, linewidth=2.4, label="Direct")
            self.axes.plot(indices, fft_values, "--", color=theme.SECOND_SERIES, linewidth=1.35,
                           label="Frequency domain")
            self.axes.legend(loc="upper right", facecolor=theme.FIELD, edgecolor=theme.BORDER,
                             labelcolor=theme.TEXT, framealpha=1, fontsize=10)

        self.axes.set_xlabel(x_label, color=theme.MUTED, labelpad=8)
        self.axes.set_ylabel("Amplitude", color=theme.MUTED, labelpad=8)
        self.canvas.draw_idle()

    def require_selection(self, count, *, at_least=False):
        selected = self.selected_signals()
        valid_selection = len(selected) >= count if at_least else len(selected) == count
        if valid_selection:
            return selected
        quantity = "at least" if at_least else "exactly"
        noun = "signal" if count == 1 else "signals"
        messagebox.showwarning("Signal selection", f"Select {quantity} {count} {noun}.", parent=self.root)
        return []

    def display_selected_signal(self):
        selected = self.require_selection(1)
        if selected:
            signal = selected[0]
            self.display_signal(signal["indices"], signal["values"], signal["name"])

    def add_selected_signals(self):
        selected = self.require_selection(2, at_least=True)
        if selected:
            indices, values = add_signals([(signal["indices"], signal["values"]) for signal in selected])
            self.display_signal(indices, values, "Addition result")

    def subtract_selected_signals(self):
        selected = self.require_selection(2)
        if selected:
            first, second = selected
            indices, values = subtract_signals((first["indices"], first["values"]),
                                               (second["indices"], second["values"]))
            self.display_signal(indices, values, "Subtraction result")

    def multiply_selected_signal(self):
        selected = self.require_selection(1)
        if not selected:
            return
        try:
            constant = float(self.constant_entry.get())
        except ValueError:
            messagebox.showerror("Amplitude scaling", "Enter a numeric factor.", parent=self.root)
            return
        signal = selected[0]
        indices, values = multiply_signal(signal["indices"], signal["values"], constant)
        self.display_signal(indices, values, f"Amplitude scaling × {constant:g}")

    def shift_selected_signal(self):
        selected = self.require_selection(1)
        if not selected:
            return
        try:
            shift = int(self.shift_entry.get())
        except ValueError:
            messagebox.showerror("Shift signal", "Enter an integer shift.", parent=self.root)
            return
        signal = selected[0]
        indices, values = shift_signal(signal["indices"], signal["values"], shift)
        self.display_signal(indices, values, f"Shifted signal (k = {shift})")

    def fold_selected_signal(self):
        selected = self.require_selection(1)
        if selected:
            signal = selected[0]
            indices, values = fold_signal(signal["indices"], signal["values"])
            self.display_signal(indices, values, "Folded signal x(−n)")


if __name__ == "__main__":
    root = tk.Tk()
    app = DSPApp(root)
    root.mainloop()
