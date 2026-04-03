import time
import keyboard
import pyperclip


def get_selected_text() -> tuple[str, str]:
    """
    Simulate Ctrl+C to copy selected text.
    Returns (selected_text, previous_clipboard_content).
    """
    # Save what was already on the clipboard
    try:
        previous = pyperclip.paste()
    except Exception:
        previous = ""

    # Clear clipboard so we can detect if Ctrl+C worked
    pyperclip.copy("")
    time.sleep(0.05)

    # Release all modifier keys that may still be held from the hotkey,
    # then wait for the OS to register the releases before sending Ctrl+C.
    for key in ("ctrl", "shift", "space", "alt"):
        try:
            keyboard.release(key)
        except Exception:
            pass
    time.sleep(0.15)

    # Simulate Ctrl+C and wait for the OS to populate the clipboard
    keyboard.send("ctrl+c")
    time.sleep(0.35)

    # Read what was copied
    selected = pyperclip.paste()

    return selected, previous


def paste_text(text: str) -> None:
    """Write text to clipboard and simulate Ctrl+V to paste it."""
    pyperclip.copy(text)
    time.sleep(0.1)
    keyboard.send("ctrl+v")


def restore_clipboard(content: str) -> None:
    """Restore the clipboard to its previous content."""
    try:
        pyperclip.copy(content)
    except Exception:
        pass
