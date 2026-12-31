from urllib.parse import urlsplit

import httpx

from app.config import settings


def safe_url(value):
    try:
        u = urlsplit(str(value))
        return str(value) if u.scheme in {"http", "https"} and u.hostname and not u.username and not u.password else ""
    except ValueError:
        return ""


def search(query: str) -> list[dict]:
    """Get short evidence snippets only; never fetch arbitrary document URLs."""
    if not settings.tavily_key or settings.demo:
        return []
    with httpx.Client(timeout=20) as client:
        response = client.post("https://api.tavily.com/search",
                               headers={"Authorization": f"Bearer {settings.tavily_key}"},
                               json={"query": query[:350], "search_depth": "basic", "max_results": 3,
                                     "include_answer": False, "include_raw_content": False})
        response.raise_for_status()
        data = response.json()
    items = []
    for row in data.get("results", [])[:3]:
        url = safe_url(row.get("url"))
        if url:
            items.append({"title": str(row.get("title", "Source"))[:180],
                          "url": url[:1200], "snippet": str(row.get("content", ""))[:1300]})
    return items
