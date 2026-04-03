import tkinter as tk
from tkinter import font as tkfont
from typing import Callable
from modes import MODES

# ── Theme ──────────────────────────────────────────────────────────────────────
BG        = "#1e1e2e"
SURFACE   = "#2a2a3e"
ACCENT    = "#7c3aed"       # purple
ACCENT_HO = "#6d28d9"
SUCCESS   = "#22c55e"
DANGER    = "#ef4444"
TEXT      = "#e2e8f0"
SUBTEXT   = "#94a3b8"
BORDER    = "#3f3f5a"


class OptimizerPopup:
    """
    Preview popup that shows original vs optimised text and lets the user
    accept, reject, or re-optimise with a different mode.
    """

    def __init__(
        self,
        original_text: str,
        optimized_text: str,
        current_mode: str,
        on_accept: Callable[[str], None],
        on_reject: Callable[[], None],
        on_reoptimize: Callable[[str, str], None],  # (text, mode) -> None
    ):
        self.original_text  = original_text
        self.optimized_text = optimized_text
        self.current_mode   = current_mode
        self.on_accept      = on_accept
        self.on_reject      = on_reject
        self.on_reoptimize  = on_reoptimize

        self._build()

    # ── Build UI ───────────────────────────────────────────────────────────────

    def _build(self):
        self.root = tk.Toplevel()
        self.root.title("AI Text Optimizer")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self._reject)

        # Center on screen
        w, h = 780, 520
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x  = (sw - w) // 2
        y  = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        mono = tkfont.Font(family="Consolas", size=10)
        body = tkfont.Font(family="Segoe UI",  size=10)
        bold = tkfont.Font(family="Segoe UI",  size=10, weight="bold")
        head = tkfont.Font(family="Segoe UI",  size=13, weight="bold")

        # ── Header ──
        hdr = tk.Frame(self.root, bg=SURFACE, pady=10, padx=16)
        hdr.pack(fill="x")

        tk.Label(hdr, text="AI Text Optimizer", bg=SURFACE, fg=TEXT,
                 font=head).pack(side="left")

        char_diff = len(self.optimized_text) - len(self.original_text)
        sign      = "+" if char_diff >= 0 else ""
        diff_col  = SUCCESS if char_diff <= 0 else "#f59e0b"
        tk.Label(
            hdr,
            text=f"{sign}{char_diff} chars",
            bg=SURFACE, fg=diff_col, font=body,
        ).pack(side="right")

        # ── Mode bar ──
        mode_bar = tk.Frame(self.root, bg=BG, pady=6, padx=16)
        mode_bar.pack(fill="x")

        tk.Label(mode_bar, text="Mode:", bg=BG, fg=SUBTEXT,
                 font=body).pack(side="left", padx=(0, 8))

        for key, cfg in MODES.items():
            active = key == self.current_mode
            btn = tk.Button(
                mode_bar,
                text=cfg["label"],
                bg=ACCENT if active else SURFACE,
                fg=TEXT,
                activebackground=ACCENT_HO,
                activeforeground=TEXT,
                relief="flat",
                padx=10, pady=4,
                font=bold if active else body,
                cursor="hand2",
                command=lambda k=key: self._switch_mode(k),
            )
            btn.pack(side="left", padx=3)

        # ── Text panels ──
        panels = tk.Frame(self.root, bg=BG)
        panels.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        panels.columnconfigure(0, weight=1)
        panels.columnconfigure(1, weight=1)
        panels.rowconfigure(1, weight=1)

        # Labels
        tk.Label(panels, text="Original", bg=BG, fg=SUBTEXT,
                 font=body).grid(row=0, column=0, sticky="w", pady=(4, 2))
        tk.Label(panels, text="Optimized", bg=BG, fg=SUBTEXT,
                 font=body).grid(row=0, column=1, sticky="w", pady=(4, 2), padx=(8, 0))

        # Original text box (read-only)
        orig_frame = tk.Frame(panels, bg=SURFACE, bd=1, relief="flat",
                               highlightbackground=BORDER, highlightthickness=1)
        orig_frame.grid(row=1, column=0, sticky="nsew")

        self.orig_box = tk.Text(
            orig_frame, bg=SURFACE, fg=SUBTEXT, font=mono,
            wrap="word", relief="flat", padx=8, pady=8,
            state="normal",
        )
        self.orig_box.insert("1.0", self.original_text)
        self.orig_box.configure(state="disabled")
        self.orig_box.pack(fill="both", expand=True)

        # Optimized text box (editable)
        opt_frame = tk.Frame(panels, bg=SURFACE, bd=1, relief="flat",
                              highlightbackground=ACCENT, highlightthickness=1)
        opt_frame.grid(row=1, column=1, sticky="nsew", padx=(8, 0))

        self.opt_box = tk.Text(
            opt_frame, bg=SURFACE, fg=TEXT, font=mono,
            wrap="word", relief="flat", padx=8, pady=8,
            insertbackground=TEXT,
        )
        self.opt_box.insert("1.0", self.optimized_text)
        self.opt_box.pack(fill="both", expand=True)

        # ── Footer buttons ──
        footer = tk.Frame(self.root, bg=BG, pady=10, padx=16)
        footer.pack(fill="x")

        tk.Button(
            footer,
            text="Accept  (Enter)",
            bg=SUCCESS, fg="#fff",
            activebackground="#16a34a", activeforeground="#fff",
            relief="flat", padx=18, pady=8, font=bold,
            cursor="hand2",
            command=self._accept,
        ).pack(side="right", padx=(6, 0))

        tk.Button(
            footer,
            text="Reject  (Esc)",
            bg=DANGER, fg="#fff",
            activebackground="#dc2626", activeforeground="#fff",
            relief="flat", padx=18, pady=8, font=bold,
            cursor="hand2",
            command=self._reject,
        ).pack(side="right")

        tk.Label(
            footer,
            text="Edit the optimized text before accepting.",
            bg=BG, fg=SUBTEXT, font=body,
        ).pack(side="left")

        # Keyboard shortcuts
        self.root.bind("<Return>", lambda _: self._accept())
        self.root.bind("<Escape>", lambda _: self._reject())

    # ── Actions ────────────────────────────────────────────────────────────────

    def _accept(self):
        final_text = self.opt_box.get("1.0", "end-1c")
        self.root.destroy()
        self.on_accept(final_text)

    def _reject(self):
        self.root.destroy()
        self.on_reject()

    def _switch_mode(self, mode: str):
        self.root.destroy()
        self.on_reoptimize(self.original_text, mode)

    def show(self):
        self.root.focus_force()
        self.opt_box.focus_set()


def show_loading(message: str = "Optimizing...") -> tk.Toplevel:
    """Show a small loading indicator. Returns the window so caller can destroy it."""
    win = tk.Toplevel()
    win.title("")
    win.configure(bg=SURFACE)
    win.overrideredirect(True)
    win.attributes("-topmost", True)

    w, h = 260, 60
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    body = tkfont.Font(family="Segoe UI", size=11)
    tk.Label(win, text=f"  {message}", bg=SURFACE, fg=TEXT,
             font=body, anchor="w").pack(fill="both", expand=True, padx=12)

    win.update()
    return win


def show_error(message: str) -> None:
    """Show a small error toast."""
    win = tk.Toplevel()
    win.title("Error")
    win.configure(bg="#2d1b1b")
    win.attributes("-topmost", True)

    w, h = 400, 80
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    body = tkfont.Font(family="Segoe UI", size=10)
    tk.Label(win, text=message, bg="#2d1b1b", fg="#fca5a5",
             font=body, wraplength=370, justify="left").pack(padx=14, pady=14)

    win.after(4000, win.destroy)
    win.update()
