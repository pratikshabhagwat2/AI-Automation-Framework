# AI Text Optimizer

A global AI text optimizer that works in any Windows application — WhatsApp Web, Slack, Gmail, VS Code, Notepad, anywhere you can type.

## How It Works

1. Select any text in any app
2. Press `Ctrl+Shift+Space`
3. A preview popup appears with the optimized text
4. Press **Enter** to accept and auto-paste, or **Esc** to reject

## Getting Started

### Step 1 — Install

Run the setup script to create a virtual environment and install all dependencies:

```bat
cd AI-Text_Optimizer && setup.bat
```

### Step 2 — Add your API key

Open `config.json` and replace `YOUR_ANTHROPIC_API_KEY_HERE` with your key from [console.anthropic.com](https://console.anthropic.com):

```json
{
  "api_key": "sk-ant-YOUR_KEY_HERE"
}
```

### Step 3 — Run

```bat
cd AI-Text_Optimizer && run.bat
```

The app starts silently in the system tray (purple "AI" icon). Right-click the tray icon to switch modes or quit.

### Step 4 — Use it

1. Select any text in any app (WhatsApp Web, Slack, Gmail, VS Code, Notepad...)
2. Press `Ctrl+Shift+Space`
3. Preview popup appears — original on left, optimized on right
4. Edit the optimized text if needed
5. Press **Enter** to paste it back, or **Esc** to cancel

---

## Optimization Modes

| Mode | What it does |
|------|-------------|
| Fix & Polish | Grammar, spelling, flow — same length |
| Shorten | Cuts by ~50%, keeps key info |
| Formalize | Professional business tone |
| Make Casual | Friendly, conversational tone |
| Bullet Points | Converts prose to bullet list |
| Expand | Adds detail and context |

Switch modes via the system tray right-click menu, or click a mode button in the popup.

---

## Config Options (`config.json`)

```json
{
  "api_key": "sk-ant-...",
  "model": "claude-haiku-4-5-20251001",
  "hotkey": "ctrl+shift+space",
  "default_mode": "polish",
  "max_tokens": 1024
}
```

| Key | Description |
|-----|-------------|
| `api_key` | Your Anthropic API key |
| `model` | Claude model to use (haiku = fastest) |
| `hotkey` | Global trigger hotkey |
| `default_mode` | Starting mode on launch |
| `max_tokens` | Max tokens in AI response |

---

## Project Structure

```
AI-Text_Optimizer/
├── main.py              # Entry point, hotkey listener, system tray
├── optimizer.py         # Claude API integration
├── clipboard_handler.py # Clipboard read/write + key simulation
├── popup.py             # Tkinter preview popup
├── tray_icon.py         # Generates tray icon with Pillow
├── modes.py             # Optimization mode definitions + prompts
├── config.json          # API key and settings
├── requirements.txt     # Python dependencies
├── setup.bat            # One-click setup
└── run.bat              # Launch script
```

---

## Requirements

- Windows 10/11
- Python 3.11+
- Anthropic API key
