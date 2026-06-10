"""Send the daily 'gm' / 'ge' question to Claude and push the answer to your phone via ntfy.

Usage:
    python debrief.py morning   # asks "gm"
    python debrief.py evening   # asks "ge"
    python debrief.py           # picks morning before 13:00 UTC, evening after

Environment variables:
    ANTHROPIC_API_KEY  - Claude API key (required)
    NTFY_TOPIC         - ntfy.sh topic your phone is subscribed to (required)
    NTFY_SERVER        - ntfy server, defaults to https://ntfy.sh
"""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import requests

NTFY_MAX_BODY = 3800  # ntfy messages above ~4 KB get converted to attachments

MODES = {
    "morning": {
        "question": "gm",
        "title": "Morning debrief ready",
        "tags": "sunrise",
    },
    "evening": {
        "question": "ge",
        "title": "Evening review ready",
        "tags": "crescent_moon",
    },
}


def pick_mode() -> str:
    if len(sys.argv) > 1 and sys.argv[1] in MODES:
        return sys.argv[1]
    return "morning" if datetime.now(timezone.utc).hour < 13 else "evening"


def ask_claude(question: str) -> str:
    instructions = (Path(__file__).parent / "instructions.md").read_text(encoding="utf-8")
    client = anthropic.Anthropic()
    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=instructions,
        messages=[{"role": "user", "content": question}],
    ) as stream:
        response = stream.get_final_message()
    return "\n".join(block.text for block in response.content if block.type == "text").strip()

def push_notification(mode: str, body: str) -> None:
    topic = os.environ["NTFY_TOPIC"]
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    if len(body) > NTFY_MAX_BODY:
        body = body[:NTFY_MAX_BODY] + "\n[...]"
    resp = requests.post(
        f"{server}/{topic}",
        data=body.encode("utf-8"),
        headers={
            "Title": MODES[mode]["title"],
            "Tags": MODES[mode]["tags"],
            "Click": "https://claude.ai/new?q=" + MODES[mode]["question"],
        },
        timeout=30,
    )
    resp.raise_for_status()


def main() -> None:
    mode = pick_mode()
    answer = ask_claude(MODES[mode]["question"])
    push_notification(mode, answer)
    print(f"Sent {mode} notification ({len(answer)} chars).")


if __name__ == "__main__":
    main()
