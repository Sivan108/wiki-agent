import os
import requests
from dotenv import load_dotenv
from pathlib import Path
from typing import List, Dict
from functools import lru_cache

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

BRAVE_API_KEY = os.getenv("BRAVE_API_KEY")
BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"


@lru_cache(maxsize=128)
def brave_web_search(query: str, count: int = 2) -> List[Dict]:
    try:
        if not BRAVE_API_KEY:
            raise ValueError("BRAVE_API_KEY not found")

        headers = {
            "X-Subscription-Token": BRAVE_API_KEY,
            "Accept": "application/json",
        }

        params = {
            "q": query,
            "count": count,
        }

        response = requests.get(
            BRAVE_WEB_SEARCH_URL,
            headers=headers,
            params=params,
            timeout=15,
        )

        if response.status_code != 200:
            print("Brave API error:", response.text)
            return []

        data = response.json()
        results = data.get("web", {}).get("results", [])

        cleaned = []
        for item in results:
            cleaned.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "description": item.get("description", ""),
            })

        return cleaned

    except Exception as e:
        print("Search error:", str(e))
        return []  