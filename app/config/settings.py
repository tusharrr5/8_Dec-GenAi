import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if available
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
dotenv_file = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=dotenv_file)


class AppConfig:
    """Central configuration loader for the tutor application."""

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    DEFAULT_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    MAX_HISTORY_TURNS: int = 4  # Retain only the most recent dialogue turns

    @classmethod
    def check_environment(cls) -> tuple[bool, str]:
        """Verify that required API credentials are present.

        Returns a (ok, message) tuple.
        """
        if not cls.GEMINI_API_KEY or cls.GEMINI_API_KEY.strip() == "":
            return False, "GEMINI_API_KEY environment variable is missing or empty. Please set it in your .env file."
        return True, ""


app_config = AppConfig()
