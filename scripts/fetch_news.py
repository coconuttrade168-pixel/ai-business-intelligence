
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

CATEGORIES = {
    "AI": "artificial intelligence OR generative AI",
    "Technology": "technology innovation gadgets software",
    "Finance": "financial markets economy stocks",
    "Crypto": "Bitcoin cryptocurrency blockchain",
    "Business": "business companies startups economy",
    "Science": "science research discoveries",
    "Psychology": "psychology human behavior neuroscience",
}

MAX_PER_CATEGORY = 15

def clean_text(value):
    value = unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()

def fetch_feed(category, query):
    encoded_query = urllib.parse.quote_plus(query)
    url = (
        "https://news.google.com/rss/search?q="
        + encoded_query
        + "&hl=en-US&gl=US&ceid=US:en"
    )

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 AIInformationFilter/1.0"}
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall(".//item")[:MAX_PER_CATEGORY]:
        title = clean_text(item.findtext("title"))
        link = (item.findtext("link") or "").strip()
        description = clean_text(item.findtext("description"))
        pub_date = item.findtext("pubDate") or ""

        source_element = item.find("source")
        source = (
            clean_text(source_element.text)
            if source_element is not None and source_element.text
            else "Google News"
        )

        published = ""
        try:
            published = parsedate_to_datetime(pub_date).astimezone(
                timezone.utc
            ).isoformat()
        except Exception:
            pass

        if title and link:
            articles.append({
                "title": title,
                "description": description[:500],
                "link": link,
                "source": source,
                "category": category,
                "published": published
            })

    return articles

def main():
    all_articles = []
    errors = []

    for category, query in CATEGORIES.items():
        try:
            results = fetch_feed(category, query)
            all_articles.extend(results)
            print(f"{category}: {len(results)} articles")
        except Exception as error:
            errors.append(f"{category}: {error}")
            print(f"ERROR {category}: {error}")

        time.sleep(2)

    # Remove duplicate links
    unique = {}
    for article in all_articles:
        unique[article["link"]] = article

    articles = list(unique.values())

    articles.sort(
        key=lambda x: x["published"],
        reverse=True
    )

    os.makedirs("data", exist_ok=True)

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(articles),
        "categories": list(CATEGORIES.keys()),
        "articles": articles,
        "errors": errors
    }

    with open("data/articles.json", "w", encoding="utf-8") as file:
        json.dump(output, file, ensure_ascii=False, indent=2)

    print(f"Total unique articles: {len(articles)}")

if __name__ == "__main__":
    main()
