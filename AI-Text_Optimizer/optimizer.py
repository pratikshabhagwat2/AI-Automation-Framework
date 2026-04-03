import json
import os
import anthropic
from modes import MODES


def load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    with open(config_path, "r") as f:
        return json.load(f)


def optimize_text(text: str, mode: str = "polish") -> str:
    """Send text to Claude API and return optimized version."""
    config = load_config()

    api_key = config.get("api_key", "")
    if not api_key or api_key == "YOUR_ANTHROPIC_API_KEY_HERE":
        raise ValueError(
            "API key not configured. Edit config.json and set your Anthropic API key."
        )

    mode_config = MODES.get(mode, MODES["polish"])

    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model=config.get("model", "claude-haiku-4-5-20251001"),
        max_tokens=config.get("max_tokens", 1024),
        messages=[
            {
                "role": "user",
                "content": f"{mode_config['prompt']}\n\nText:\n{text}",
            }
        ],
    )

    return message.content[0].text.strip()
