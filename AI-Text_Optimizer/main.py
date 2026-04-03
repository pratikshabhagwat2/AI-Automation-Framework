"""
AI Text Optimizer — main entry point.

Hotkey (default: Ctrl+Shift+Space):
  1. Copies selected text
  2. Sends to Claude for optimization
  3. Shows a preview popup (accept / edit / reject)
  4. Pastes the accepted text back in place

System tray icon allows changing the active mode and quitting.
"""

import json
import os
import queue
import threading
import tkinter as tk

import keyboard
import pystray

from clipboard_handler import get_selected_text, paste_text, restore_clipboard
from modes import MODES
from optimizer import optimize_text
from popup import OptimizerPopup, show_error, show_loading
from tray_icon import make_tray_image


# ── Config ─────────────────────────────────────────────────────────────────────

def load_config() -> dict:
    path = os.path.join(os.path.dirname(__file__), "config.json")
    with open(path) as f:
        return json.load(f)


# ── Application state ──────────────────────────────────────────────────────────

task_queue: queue.Queue = queue.Queue()
active_mode: str = "polish"
root: tk.Tk | None = None
tray: pystray.Icon | None = None
_busy = False  # prevent overlapping triggers


# ── Hotkey handler (runs on keyboard listener thread) ─────────────────────────

def on_hotkey():
    global _busy
    if _busy:
        return
    _busy = True
    task_queue.put(("optimize", active_mode))


# ── Tkinter queue processor (runs on main thread) ─────────────────────────────

def process_queue():
    try:
        while True:
            item = task_queue.get_nowait()
            action = item[0]

            if action == "optimize":
                mode = item[1]
                _run_optimize(mode)

            elif action == "reoptimize":
                original_text, mode = item[1], item[2]
                _run_optimize(mode, original_text=original_text)

    except queue.Empty:
        pass

    if root:
        root.after(100, process_queue)


def _run_optimize(mode: str, original_text: str | None = None):
    """
    Orchestrates: copy → API call → popup → paste.
    Runs the API call on a background thread to keep UI responsive.
    """
    global _busy

    # Step 1: grab selected text (if not re-optimizing)
    previous_clipboard = ""
    if original_text is None:
        selected, previous_clipboard = get_selected_text()
        if not selected or not selected.strip():
            show_error("No text selected.\nSelect some text first, then press the hotkey.")
            _busy = False
            return
        original_text = selected

    # Step 2: show loading indicator
    loading_win = show_loading(f"Optimizing with '{MODES[mode]['label']}'...")

    def api_thread():
        try:
            result = optimize_text(original_text, mode)
            # Destroy loading FIRST so it doesn't block the popup
            task_queue.put(("destroy_loading", loading_win))
            task_queue.put(("show_popup", original_text, result, mode, previous_clipboard))
        except Exception as exc:
            # Extract a clean message (e.g. strip long tracebacks for API errors)
            msg = str(exc)
            if "credit balance is too low" in msg:
                msg = "Insufficient Anthropic credits.\nGo to console.anthropic.com/settings/billing to top up."
            elif "401" in msg or "invalid_api_key" in msg:
                msg = "Invalid API key.\nCheck the api_key in config.json."
            task_queue.put(("destroy_loading", loading_win))
            task_queue.put(("show_error", msg, previous_clipboard))

    threading.Thread(target=api_thread, daemon=True).start()

    # Register a one-time handler so the queue picks up the popup/error
    # after the loading window is destroyed
    _poll_for_popup(loading_win)


def _poll_for_popup(loading_win: tk.Toplevel):
    """Poll queue items that need the loading window to be processed."""
    global _busy

    try:
        while True:
            item = task_queue.get_nowait()
            action = item[0]

            if action == "destroy_loading":
                try:
                    item[1].destroy()
                except Exception:
                    pass

            elif action == "show_popup":
                _, original_text, optimized, mode, prev_clip = item
                _show_popup(original_text, optimized, mode, prev_clip)
                return

            elif action == "show_error":
                _, msg, prev_clip = item
                restore_clipboard(prev_clip)
                show_error(msg)
                _busy = False
                return

            else:
                # Put it back for the normal queue processor
                task_queue.put(item)
                break

    except queue.Empty:
        pass

    if root:
        root.after(80, lambda: _poll_for_popup(loading_win))


def _show_popup(
    original_text: str,
    optimized_text: str,
    mode: str,
    previous_clipboard: str,
):
    global _busy

    def on_accept(final_text: str):
        global _busy
        paste_text(final_text)
        _busy = False

    def on_reject():
        global _busy
        restore_clipboard(previous_clipboard)
        _busy = False

    def on_reoptimize(text: str, new_mode: str):
        task_queue.put(("reoptimize", text, new_mode))

    popup = OptimizerPopup(
        original_text=original_text,
        optimized_text=optimized_text,
        current_mode=mode,
        on_accept=on_accept,
        on_reject=on_reject,
        on_reoptimize=on_reoptimize,
    )
    popup.show()


# ── System tray setup ──────────────────────────────────────────────────────────

def build_tray_menu() -> pystray.Menu:
    def set_mode(m):
        def _set(_icon, _item):
            global active_mode
            active_mode = m
        return _set

    mode_items = [
        pystray.MenuItem(
            cfg["label"],
            set_mode(key),
            checked=lambda item, k=key: active_mode == k,
            radio=True,
        )
        for key, cfg in MODES.items()
    ]

    return pystray.Menu(
        pystray.MenuItem("AI Text Optimizer", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Mode", pystray.Menu(*mode_items)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", lambda _icon, _item: quit_app()),
    )


def quit_app():
    if tray:
        tray.stop()
    if root:
        root.quit()


def start_tray():
    global tray
    img  = make_tray_image(64)
    tray = pystray.Icon(
        "AI Optimizer",
        img,
        "AI Text Optimizer",
        menu=build_tray_menu(),
    )
    # HAS_MENU is required on Windows for right-click menu to appear
    tray.HAS_MENU = True
    tray.run()


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    global root, active_mode

    config      = load_config()
    active_mode = config.get("default_mode", "polish")
    hotkey      = config.get("hotkey", "ctrl+shift+space")

    # Hidden Tk root (required for Toplevel popups)
    root = tk.Tk()
    root.withdraw()
    root.title("AI Text Optimizer")

    # Start keyboard listener
    keyboard.add_hotkey(hotkey, on_hotkey)
    print(f"[AI Optimizer] Running — hotkey: {hotkey}")
    print("[AI Optimizer] Right-click the tray icon to change mode or quit.")

    # Start tray in background thread (pystray blocks its thread)
    tray_thread = threading.Thread(target=start_tray, daemon=True)
    tray_thread.start()

    # Start queue processor on main thread
    root.after(100, process_queue)

    # Main Tk event loop
    root.mainloop()


if __name__ == "__main__":
    main()
