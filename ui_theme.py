from tkinter import font, ttk


BACKGROUND = "#10191f"
PANEL = "#19262e"
FIELD = "#111c23"
BORDER = "#364951"
TEXT = "#f1f6f7"
MUTED = "#b2c4ca"
ACCENT = "#8ce7cc"
ACCENT_HOVER = "#b0f4e0"
ACCENT_TEXT = "#112b24"
BUTTON = "#263840"
BUTTON_HOVER = "#344c56"
SELECTION = "#245749"
GRID = "#283a43"
SECOND_SERIES = "#ffc887"


def configure_theme(root):
    root.configure(background=BACKGROUND)
    root.option_add("*Toplevel.background", PANEL)
    root.option_add("*Frame.background", PANEL)
    root.option_add("*Label.background", PANEL)
    root.option_add("*Label.foreground", TEXT)
    root.option_add("*Entry.background", FIELD)
    root.option_add("*Entry.foreground", TEXT)
    root.option_add("*Entry.insertBackground", ACCENT)
    root.option_add("*Listbox.background", FIELD)
    root.option_add("*Listbox.foreground", TEXT)
    root.option_add("*Listbox.selectBackground", SELECTION)
    root.option_add("*Listbox.selectForeground", TEXT)

    family = font.nametofont("TkDefaultFont", root=root).actual("family")
    body = (family, 13)
    strong = (family, 13, "bold")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=body, background=PANEL, foreground=TEXT)
    style.configure("TFrame", background=PANEL)
    style.configure("Page.TFrame", background=BACKGROUND)
    style.configure(
        "Panel.TFrame", background=PANEL, borderwidth=1, relief="solid",
        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
    )
    style.configure("TLabel", background=PANEL, foreground=TEXT, font=body)
    style.configure("Title.TLabel", background=BACKGROUND, font=(family, 28, "bold"))
    style.configure("Heading.TLabel", font=(family, 16, "bold"))
    style.configure("Muted.TLabel", foreground=MUTED)

    style.configure(
        "TButton", font=strong, background=BUTTON, foreground=TEXT,
        bordercolor=BORDER, lightcolor=BUTTON, darkcolor=BUTTON, padding=(12, 8),
        relief="flat", focusthickness=1, focuscolor=ACCENT,
    )
    style.map("TButton", background=[("pressed", SELECTION), ("active", BUTTON_HOVER)])
    style.configure(
        "Accent.TButton", background=ACCENT, foreground=ACCENT_TEXT, bordercolor=ACCENT,
        lightcolor=ACCENT, darkcolor=ACCENT, focuscolor=ACCENT_TEXT,
    )
    style.map("Accent.TButton", background=[("pressed", ACCENT), ("active", ACCENT_HOVER)])

    for control in ("TEntry", "TCombobox"):
        style.configure(
            control, fieldbackground=FIELD, background=BUTTON, foreground=TEXT,
            insertcolor=ACCENT, selectbackground=SELECTION, selectforeground=TEXT,
            arrowcolor=ACCENT, bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD,
            padding=(8, 7),
        )
        style.map(control, bordercolor=[("focus", ACCENT)])
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)])

    style.configure(
        "TNotebook", background=PANEL, borderwidth=0, tabmargins=(0, 0, 0, 0),
        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
    )
    style.configure(
        "TNotebook.Tab", padding=(13, 10), background=FIELD, foreground=MUTED,
        borderwidth=1, bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD, font=strong,
    )
    style.map(
        "TNotebook.Tab", background=[("selected", PANEL), ("active", BUTTON)],
        foreground=[("selected", ACCENT), ("active", TEXT)],
        lightcolor=[("selected", PANEL), ("!selected", FIELD)],
        darkcolor=[("selected", PANEL), ("!selected", FIELD)],
        padding=[("selected", (13, 10)), ("!selected", (13, 10))],
    )

    style.configure(
        "Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT, rowheight=32,
        bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD, borderwidth=1, relief="flat",
    )
    style.map("Treeview", background=[("selected", SELECTION)], foreground=[("selected", TEXT)])
    style.configure(
        "Treeview.Heading", background=BUTTON, foreground=MUTED, relief="flat",
        font=strong, padding=(8, 7), bordercolor=BORDER, lightcolor=BUTTON, darkcolor=BUTTON,
    )
    style.map("Treeview.Heading", background=[("active", BUTTON)])
    style.configure(
        "Vertical.TScrollbar", background=BUTTON_HOVER, troughcolor=FIELD,
        bordercolor=FIELD, lightcolor=BUTTON_HOVER, darkcolor=BUTTON_HOVER, arrowcolor=MUTED,
    )
