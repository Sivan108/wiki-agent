import requests
from bs4 import BeautifulSoup
from typing import Dict
from functools import lru_cache
import re

HEADERS = {
    "User-Agent": "WikiAgentDemo/1.0 (Interview project)"
}


def clean_text(text: str) -> str:
    text = re.sub(r'\s+', ' ', text)
    junk_patterns = [
        r'Jump to content',
        r'Skip to main content',
        r'Advertisement',
        r'Cookie(s)?',
        r'Privacy Policy',
        r'Terms of Use',
        r'All rights reserved',
    ]
    for pattern in junk_patterns:
        text = re.sub(pattern, ' ', text, flags=re.IGNORECASE)

    return " ".join(text.split()).strip()


@lru_cache(maxsize=256)
def fetch_page_text(url: str) -> Dict:
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")

        for tag in soup([
            "script", "style", "noscript", "header", "footer", "nav",
            "aside", "form", "button", "svg"
        ]):
            tag.decompose()

        # Prefer paragraphs for cleaner evidence
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        text = " ".join(paragraphs)

        if not text:
            text = soup.get_text(separator=" ", strip=True)

        text = clean_text(text)

        return {
            "url": url,
            "text": text[:4000],
        }

    except Exception as e:
        return {
            "url": url,
            "text": "",
            "error": str(e),
        }