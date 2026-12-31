import json
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from groq import Groq, APIConnectionError, APIStatusError

from app.config import settings
from app.context import fit_payload


class AgentError(RuntimeError):
    pass


def retry_delay(header, attempt):
    """Groq Retry-After may be a duration in seconds or an HTTP date."""
    if header:
        try:
            return max(1, float(header))
        except (TypeError, ValueError):
            try:
                return max(1, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return min(60, 20 * (attempt + 1))


class LLM:
    """Bound input size, output budget and retries across every agent."""

    def __init__(self):
        self.calls = 0
        self.client = None
        self.on_retry = lambda message: None
        if not settings.demo:
            if not settings.groq_key:
                raise AgentError("Groq API key missing. Configure GROQ_API_KEY or enable demo mode.")
            self.client = Groq(api_key=settings.groq_key, timeout=45, max_retries=0)

    def close(self):
        if self.client:
            self.client.close()

    def chat(self, system: str, user: str, max_tokens: int = 1200, json_mode: bool = False) -> str:
        if not self.client:
            raise AgentError("Live AI is unavailable in demo mode.")
        # Conservative defaults to leave headroom for request framing and reasoning.
        budget = 6000
        output = min(max_tokens, 1500)
        reductions = transient_retries = 0
        for attempt in range(5):
            try:
                bounded_user = fit_payload(user, budget - len(system.encode("utf-8")))
            except ValueError:
                raise AgentError("The research context is too large. Try a narrower goal.") from None
            self.calls += 1
            try:
                args = {"model": settings.model, "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": bounded_user}
                ], "max_completion_tokens": output, "temperature": 0.3}
                if settings.model in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}:
                    args["reasoning_effort"] = "low"
                if json_mode:
                    args["response_format"] = {"type": "json_object"}
                result = self.client.chat.completions.create(**args)
                choice = result.choices[0]
                content = choice.message.content or ""
                if not content.strip():
                    raise AgentError("The model returned no visible answer. Try a narrower goal or another available model.")
                if choice.finish_reason == "length":
                    raise AgentError("The model reached its output budget before finishing. Please request a shorter report.")
                return content.strip()
            except APIStatusError as exc:
                code = exc.status_code
                if code == 413:
                    if reductions >= 2 or attempt == 4:
                        raise AgentError("Groq request is still too large (HTTP 413) after two automatic reductions. Check your Groq model/account limits or narrow the goal.") from None
                    reductions += 1
                    budget = (4000, 2800)[reductions - 1]
                    output = min(output, (1000, 700)[reductions - 1])
                    self.on_retry("Groq request too large; reducing context and retrying.")
                    continue
                if code in {401, 403}:
                    raise AgentError("Groq rejected the API credentials or model permissions.") from None
                if code not in {429, 500, 502, 503, 504}:
                    raise AgentError(f"Groq rejected the request (HTTP {code}). Check the configured model.") from None
                if transient_retries >= 2 or attempt == 4:
                    raise AgentError("Groq is rate-limited or temporarily unavailable. Try again later.") from None
                if code == 429:
                    wait = retry_delay(exc.response.headers.get("Retry-After"), transient_retries)
                    if wait > 65:
                        raise AgentError("Groq rate limit requires a longer wait. Check your account limits and try again later.") from None
                    self.on_retry(f"Groq rate limit reached; waiting {round(wait)} seconds before retrying.")
                else:
                    wait = 2 ** (transient_retries + 1)
                    self.on_retry("Groq service temporarily unavailable; retrying.")
                transient_retries += 1
                time.sleep(wait)
            except APIConnectionError:
                if transient_retries >= 2 or attempt == 4:
                    raise AgentError("Could not connect to Groq. Check your internet connection.") from None
                self.on_retry("Connection to Groq interrupted; retrying.")
                time.sleep(2 ** (transient_retries + 1))
                transient_retries += 1
        raise AgentError("The AI service could not complete the request.")

    def json(self, system: str, user: str, max_tokens: int = 1200) -> dict:
        raw = self.chat(system, user, max_tokens, json_mode=True)
        try:
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise ValueError()
            return obj
        except (ValueError, TypeError):
            raise AgentError("The model returned invalid structured data. Please retry.") from None
