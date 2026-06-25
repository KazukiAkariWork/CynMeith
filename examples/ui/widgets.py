import tkinter as tk


APP_BG = "#12151a"
PANEL_BG = "#1c222a"
PANEL_BORDER = "#313b46"
TEXT = "#f4efe6"
MUTED_TEXT = "#aeb7c2"
BUTTON_BG = "#2b333d"
BUTTON_ACTIVE_BG = "#374351"
ACCENT_BG = "#d9a441"
ACCENT_ACTIVE_BG = "#efbd58"
ACCENT_TEXT = "#19150d"
DISABLED_BG = "#20262e"
DISABLED_TEXT = "#6e7782"


def style_button(
    button: tk.Button,
    bg: str = BUTTON_BG,
    active_bg: str = BUTTON_ACTIVE_BG,
    fg: str = TEXT,
) -> None:
    button.config(
        bg=bg,
        activebackground=active_bg,
        fg=fg,
        activeforeground=fg,
        disabledforeground=DISABLED_TEXT,
        relief="flat",
        bd=0,
        padx=14,
        pady=8,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
    )
    button.bind("<Enter>", lambda _event: button.config(bg=active_bg))
    button.bind("<Leave>", lambda _event: button.config(bg=bg))


class ControlBar(tk.Frame):
    def __init__(self, master: tk.Misc, on_undo, on_redo, on_reset, on_menu=None):
        super().__init__(master, bg=APP_BG)

        self.undo_button = tk.Button(self, text="Undo", command=on_undo)
        style_button(self.undo_button)
        self.undo_button.pack(side="left", padx=5)

        self.redo_button = tk.Button(self, text="Redo", command=on_redo)
        style_button(self.redo_button)
        self.redo_button.pack(side="left", padx=5)

        self.reset_button = tk.Button(self, text="Reset", command=on_reset)
        style_button(self.reset_button)
        self.reset_button.pack(side="left", padx=5)

        self.menu_button: tk.Button | None = None
        if on_menu is not None:
            self.menu_button = tk.Button(self, text="Menu", command=on_menu)
            style_button(self.menu_button)
            self.menu_button.pack(side="right", padx=5)


class StatusBar(tk.Frame):
    def __init__(self, master: tk.Misc, initial_text: str):
        super().__init__(
            master,
            bg=PANEL_BG,
            highlightbackground=PANEL_BORDER,
            highlightthickness=1,
        )
        self.text_var = tk.StringVar(value=initial_text)
        tk.Label(
            self,
            textvariable=self.text_var,
            anchor="w",
            bg=PANEL_BG,
            fg=TEXT,
            padx=14,
            pady=10,
            font=("Segoe UI", 10),
            wraplength=620,
            justify="left",
        ).pack(fill="x")

    def set(self, text: str) -> None:
        self.text_var.set(text)
