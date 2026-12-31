"""Compact agent payloads without splitting structured JSON or discarding source IDs."""
import json


def clip(text: str, limit: int) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= limit:
        return text
    if limit <= 3:
        return ""
    return encoded[:limit - 3].decode("utf-8", errors="ignore") + "…"


def brief_sources(sources: list[dict], snippet_bytes: int = 300) -> list[dict]:
    # The report UI / database still receives full source objects, including URLs.
    return [{"id": s["id"], "title": clip(s.get("title", ""), 130),
             "snippet": clip(s.get("snippet", ""), snippet_bytes)} for s in sources]


def fit_payload(user: str, limit: int) -> str:
    """Conservative byte budget, not a model-specific token count.

    Preserve valid JSON and all source IDs. Retain more of the goal, draft,
    and report than of supporting snippets when a payload must be shortened.
    """
    if len(user.encode("utf-8")) <= limit:
        return user
    try:
        data = json.loads(user)
    except ValueError:
        return clip(user, limit)
    if not isinstance(data, dict):
        return clip(user, limit)

    def trim(value, cap, key=""):
        if isinstance(value, dict):
            return {k: trim(v, cap, k) for k, v in value.items()}
        if isinstance(value, list):
            return [trim(v, cap, key) for v in value]
        if isinstance(value, str):
            if key == "id":
                return value
            factor = 4 if key in {"report", "previous_draft"} else 3 if key == "goal" else 1
            return clip(value, cap * factor)
        return value

    for cap in (1600, 1200, 900, 700, 500, 350, 240, 160, 100, 64, 32, 16):
        compact = trim(data, cap)
        compact["context_compacted"] = True
        result = json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
        if len(result.encode("utf-8")) <= limit:
            return result
    raise ValueError("Structured context cannot fit the request budget.")
