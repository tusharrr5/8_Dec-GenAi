from typing import Any, Dict, List, Optional
from google import genai
from google.genai import types
from google.genai.errors import APIError

from app.config.settings import app_config
from app.prompts.tutor_prompt import SYSTEM_INSTRUCTION


class TutorClient:
    """Wrapper around the Google Gemini SDK for tutor queries."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or app_config.GEMINI_API_KEY
        if not self.api_key:
            raise ValueError("Gemini API key is required but not provided.")
        self.client = genai.Client(api_key=self.api_key)

    def ask_model(self, question: str, chat_history: Optional[List[Dict[str, str]]] = None) -> str:
        """Send a user question and optional conversation history to Gemini.

        Args:
            question: The student's input text.
            chat_history: Prior turns as dicts with 'role' and 'text' keys.

        Returns:
            Raw text output from the selected model.
        """
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        message_list = []

        # Include only the most recent turns to keep context focused
        if chat_history:
            window = chat_history[-app_config.MAX_HISTORY_TURNS:]
            for turn in window:
                speaker = turn.get("role", "user")
                body = turn.get("text", "")
                if body:
                    message_list.append(
                        types.Content(
                            role=speaker,
                            parts=[types.Part.from_text(text=body)]
                        )
                    )

        message_list.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=question.strip())]
            )
        )

        gen_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,  # Keep answers deterministic and concise
            max_output_tokens=350,
        )

        candidate_models = [app_config.DEFAULT_MODEL, "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]
        # Remove duplicates while preserving priority order
        ordered_models = []
        for model_id in candidate_models:
            if model_id not in ordered_models:
                ordered_models.append(model_id)

        last_err = None
        for model_id in ordered_models:
            try:
                reply = self.client.models.generate_content(
                    model=model_id,
                    contents=message_list,
                    config=gen_config,
                )
                if reply and reply.text:
                    return reply.text
            except APIError as exc:
                err_text = str(exc)
                last_err = exc
                # Retry with fallback model on transient capacity or rate-limit errors
                if "503" in err_text or "UNAVAILABLE" in err_text or "429" in err_text or "RESOURCE_EXHAUSTED" in err_text:
                    continue
                elif "API_KEY_INVALID" in err_text or "400" in err_text or "INVALID_ARGUMENT" in err_text:
                    raise RuntimeError("Invalid Gemini API Key provided. Please check your .env settings.") from exc
                else:
                    raise RuntimeError(f"Gemini API Error: {err_text}") from exc
            except Exception as exc:
                last_err = exc
                continue

        if last_err:
            err_text = str(last_err)
            if "503" in err_text or "UNAVAILABLE" in err_text:
                raise RuntimeError("Gemini servers are currently experiencing high demand (503). Please try submitting your question again in a few seconds.") from last_err
            raise RuntimeError(f"Gemini API Error: {err_text}") from last_err

        return "Could not generate an answer."
