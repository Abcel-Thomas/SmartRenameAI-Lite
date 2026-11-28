"""Small shared client for the local Ollama chat API."""

import json
import urllib.request

from config import OLLAMA_URL


def chat_json(model: str, system: str, user: str, image_b64: str | None = None) -> dict:
    """Send a non-streaming chat request and return its JSON response."""
    message = {"role": "user", "content": user}
    if image_b64:
        message["images"] = [image_b64]

    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": system},
            message,
        ],
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(request, timeout=600) as response:
        content = json.loads(response.read())["message"]["content"]

    try:
        result = json.loads(content)
        return result if isinstance(result, dict) else {"raw": content}
    except json.JSONDecodeError:
        return {"raw": content}
