import json
import re
from typing import Any, Dict, Optional, Tuple, Union


class OutputFormatter:
    """Utility for classifying and normalizing raw model replies into text or JSON cards."""

    @staticmethod
    def format_reply(raw_reply: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        """Inspect a raw model string and extract structured JSON if present.

        Returns:
            ('text', {'content': ...}) for plain-text replies, or
            ('json', dict) when a valid card payload is detected.
        """
        if not raw_reply or not raw_reply.strip():
            return "text", {"content": "No response returned."}

        trimmed = raw_reply.strip()

        # Strip optional markdown code fences around JSON
        fenced_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", trimmed, re.DOTALL)
        if fenced_match:
            candidate = fenced_match.group(1)
        elif trimmed.startswith("{") and trimmed.endswith("}"):
            candidate = trimmed
        else:
            candidate = None

        if candidate:
            try:
                payload = json.loads(candidate)
                if isinstance(payload, dict) and "type" in payload:
                    return "json", payload
            except (json.JSONDecodeError, ValueError):
                pass

        # Fall back to single-line plain text
        normalized_text = " ".join(trimmed.split())
        return "text", {"content": normalized_text}
