"""Settings: AI models, size limits, trusted websites and API keys."""
import os
from pathlib import Path

from dotenv import load_dotenv, set_key

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

DEFAULT_MAIN_MODEL = "openai/gpt-oss-120b"    # writes answers, summaries, quizzes
DEFAULT_CHECKER_MODEL = "openai/gpt-oss-20b"  # fact-checks them (has its own free limit)

# Size limits keep each request inside the free tier's tokens-per-minute cap.
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
NOTE_CHUNKS = 4
WEB_RESULTS = 4
WEB_TEXT_LIMIT = 1200
SUMMARY_CHAR_LIMIT = 10_000
MAX_OUTPUT_TOKENS = 2500

# Web results from these sites are listed first.
TRUSTED_DOMAINS = (
    ".edu", ".ac.in", ".ac.uk", ".gov", "wikipedia.org", "arxiv.org",
    "ibm.com", "aws.amazon.com", "cloud.google.com", "developers.google.com",
    "research.google", "microsoft.com", "huggingface.co", "pytorch.org",
    "tensorflow.org", "langchain.com", "openai.com", "nvidia.com",
    "geeksforgeeks.org", "d2l.ai", "deeplearningbook.org",
)

# User-generated or video sites that are left out of web search.
BLOCKED_DOMAINS = [
    "reddit.com", "quora.com", "facebook.com", "instagram.com",
    "pinterest.com", "tiktok.com", "x.com", "youtube.com",
]


def load_keys() -> None:
    load_dotenv(ENV_FILE, override=False)


def get_setting(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def save_key(name: str, value: str) -> None:
    """Save a key to the local .env file and use it immediately."""
    value = value.strip().strip('"').strip("'")
    ENV_FILE.touch(exist_ok=True)
    set_key(str(ENV_FILE), name, value)
    os.environ[name] = value
