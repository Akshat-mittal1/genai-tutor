"""Talks to the LLMs on Groq through LangChain and returns JSON."""
import json

from langchain_core.messages import HumanMessage, SystemMessage

from . import config
from .errors import TutorError


class GroqLLM:
    def __init__(self, api_key: str, main_model: str, checker_model: str):
        self.api_key = api_key
        self.models = {"main": main_model, "checker": checker_model}

    def _chat(self, role: str):
        from langchain_groq import ChatGroq
        model = self.models[role]
        extra = {"reasoning_effort": "low"} if "gpt-oss" in model else {}
        return ChatGroq(
            model=model,
            **extra,
            api_key=self.api_key,
            temperature=0.1 if role == "main" else 0.0,  # low = focused, less creative
            max_tokens=config.MAX_OUTPUT_TOKENS,
            max_retries=2,
            timeout=90,
            model_kwargs={"response_format": {"type": "json_object"}},
        )

    def json(self, role: str, system: str, user: str) -> dict:
        if not self.api_key:
            raise TutorError("Add your Groq API key in the sidebar first.")
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        for attempt in (1, 2):
            try:
                reply = self._chat(role).invoke(messages)
                return parse_json(reply.content)
            except ValueError as exc:                      # badly formed JSON
                if attempt == 2:
                    raise TutorError("The AI reply was incomplete. Try again, "
                                     "or choose a smaller request.") from exc
            except Exception as exc:
                if "json_validate_failed" in str(exc) and attempt == 1:
                    continue
                raise TutorError(explain_error(exc)) from exc
        raise TutorError("The AI did not reply. Try again.")


def parse_json(text) -> dict:
    text = str(text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("No JSON object in reply")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("Reply is not a JSON object")
    return data


def explain_error(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    name = type(exc).__name__
    if status == 401:
        return "Groq rejected the API key. Check it in the sidebar."
    if status == 429:
        return "Free AI limit reached. Wait one minute and try again."
    if status == 413:
        return "The request was too large for the free tier. Choose fewer pages or questions."
    if status in (400, 404) and "model" in str(exc).lower() and "json" not in str(exc).lower():
        return ("The AI model is unavailable. Check the current model names in your Groq "
                "console and update the .env file (see README).")
    if "Connection" in name or "Timeout" in name:
        return "Could not reach Groq. Check your internet connection."
    return f"The AI request failed ({name}). Please try again."
