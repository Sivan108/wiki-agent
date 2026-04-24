import requests
from typing import List, Dict

WIKI_API = "https://en.wikipedia.org/w/api.php"

HEADERS = {
    "User-Agent": "WikiAgentDemo/1.0 (Interview prep project; contact: sivan.naidoo@aicatalyststudio.co.za)"
}


def search_wikipedia(query: str, limit: int = 5) -> List[Dict]:
    params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "srlimit": limit,
        "format": "json",
    }
    response = requests.get(WIKI_API, params=params, headers=HEADERS, timeout=20)
    response.raise_for_status()
    data = response.json()
    return data.get("query", {}).get("search", [])


def get_page_extract(title: str) -> Dict:
    params = {
        "action": "query",
        "prop": "extracts",
        "titles": title,
        "explaintext": 1,
        "exintro": 0,
        "format": "json",
    }
    response = requests.get(WIKI_API, params=params, headers=HEADERS, timeout=20)
    response.raise_for_status()
    data = response.json()

    pages = data.get("query", {}).get("pages", {})
    page = next(iter(pages.values()), {})
    return {
        "title": page.get("title", title),
        "extract": page.get("extract", ""),
        "url": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}",
    }