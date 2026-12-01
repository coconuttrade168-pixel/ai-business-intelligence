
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


# ==========================================
# 1. 新聞分類
# ==========================================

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


# ==========================================
# 2. 重要性關鍵詞
# 數字代表每個關鍵詞的加分
# ==========================================

CATEGORY_KEYWORDS = {

    "AI": {
        "OpenAI": 10,
        "Anthropic": 10,
        "artificial intelligence": 5,
        "generative AI": 6,
        "AI model": 6,
        "large language model": 7,
        "machine learning": 4,
        "AI regulation": 8,
        "AI safety": 7,
        "AI breakthrough": 10,
        "robotics": 5,
        "autonomous": 5,
    },

    "Technology": {
        "semiconductor": 8,
        "chip": 5,
        "NVIDIA": 8,
        "Apple": 5,
        "Microsoft": 5,
        "Google": 5,
        "cybersecurity": 8,
        "data breach": 10,
        "quantum computing": 8,
        "breakthrough": 7,
        "new technology": 5,
        "innovation": 4,
    },

    "Finance": {
        "Federal Reserve": 10,
        "interest rate": 8,
        "inflation": 7,
        "recession": 9,
        "stock market crash": 10,
        "market crash": 10,
        "S&P 500": 6,
        "Nasdaq": 6,
        "earnings": 5,
        "bankruptcy": 9,
        "unemployment": 7,
        "GDP": 7,
    },

    "Crypto": {
        "Bitcoin": 7,
        "Ethereum": 6,
        "ETF": 7,
        "SEC": 8,
        "regulation": 7,
        "crypto crash": 10,
        "bull market": 6,
        "bear market": 6,
        "hack": 9,
        "exploit": 9,
        "institutional adoption": 8,
        "blockchain": 4,
        "stablecoin": 6,
    },

    "Business": {
        "acquisition": 8,
        "merger": 8,
        "bankruptcy": 9,
        "layoffs": 8,
        "IPO": 8,
        "startup": 4,
        "funding": 5,
        "billion": 7,
        "revenue": 5,
        "profit": 5,
        "lawsuit": 7,
        "expansion": 5,
    },

    "Science": {
        "scientific breakthrough": 10,
        "discovery": 7,
        "clinical trial": 8,
        "research breakthrough": 9,
        "NASA": 6,
        "space exploration": 7,
        "climate change": 6,
        "cancer research": 8,
        "quantum": 6,
        "new species": 5,
        "experiment": 4,
    },

    "Psychology": {
        "mental health": 7,
        "neuroscience": 7,
        "brain research": 8,
        "human behavior": 5,
        "psychological study": 7,
        "clinical study": 7,
        "depression": 6,
        "anxiety": 5,
        "memory": 4,
        "cognitive": 5,
        "scientific study": 5,
    },
}


# 所有分類通用的重要事件關鍵詞

GLOBAL_KEYWORDS = {
    "breaking": 8,
    "crisis": 9,
    "major announcement": 8,
    "record high": 7,
    "record low": 7,
    "historic": 7,
    "lawsuit": 6,
    "ban": 7,
    "investigation": 7,
    "warning": 5,
    "emergency": 9,
    "scandal": 7,
    "collapse": 9,
    "billion": 5,
    "trillion": 7,
}


# ==========================================
# 3. 清理文字
# ==========================================

def clean_text(value):
    value = unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


# ==========================================
# 4. 計算新聞重要性
# ==========================================

def calculate_score(article):

    title = article.get("title", "")
    description = article.get("description", "")
    category = article.get("category", "")

    title_text = title.lower()
    description_text = description.lower()

    score = 10
    reasons = []

    # --------------------------------------
    # A. 分類關鍵詞評分
    # 標題命中比簡介命中更重要
    # --------------------------------------

    keywords = CATEGORY_KEYWORDS.get(category, {})

    for keyword, points in keywords.items():

        word = keyword.lower()
        matched = False

        if word in title_text:
            score += points * 2
            reasons.append(f"標題命中：{keyword}")
            matched = True

        elif word in description_text:
            score += points
            reasons.append(f"內容提及：{keyword}")
            matched = True

    # --------------------------------------
    # B. 通用重要事件評分
    # --------------------------------------

    for keyword, points in GLOBAL_KEYWORDS.items():

        word = keyword.lower()

        if word in title_text:
            score += points
            reasons.append(f"重要事件：{keyword}")

        elif word in description_text:
            score += max(1, points // 2)
            reasons.append(f"事件訊號：{keyword}")

    # --------------------------------------
    # C. 新聞發布時間加分
    # --------------------------------------

    freshness_bonus = 0
    published = article.get("published", "")

    try:
        published_time = datetime.fromisoformat(
            published.replace("Z", "+00:00")
        )

        now = datetime.now(timezone.utc)

        age_hours = (
            now - published_time.astimezone(timezone.utc)
        ).total_seconds() / 3600

        if 0 <= age_hours <= 6:
            freshness_bonus = 20
            reasons.append("最近 6 小時發布")

        elif age_hours <= 24:
            freshness_bonus = 15
            reasons.append("最近 24 小時發布")

        elif age_hours <= 72:
            freshness_bonus = 10
            reasons.append("最近 3 天發布")

        elif age_hours <= 168:
            freshness_bonus = 5
            reasons.append("最近 7 天發布")

    except Exception:
        pass

    score += freshness_bonus

    # --------------------------------------
    # D. 限制分數在 0 至 100
    # --------------------------------------

    score = min(100, max(0, score))

    # --------------------------------------
    # E. 重要程度分類
    # --------------------------------------

    if score >= 70:
        importance = "high"

    elif score >= 40:
        importance = "medium"

    else:
        importance = "low"

    if not reasons:
        reasons.append("沒有命中目前設定的重要事件關鍵詞")

    return {
        "score": score,
        "importance_level": importance,
        "score_reasons": reasons
    }


# ==========================================
# 5. 取得 Google News RSS
# ==========================================

def fetch_feed(category, query):

    encoded_query = urllib.parse.quote_plus(query)

    url = (
        "https://news.google.com/rss/search?q="
        + encoded_query
        + "&hl=en-US&gl=US&ceid=US:en"
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 AIInformationFilter/1.0"
        }
    )

    with urllib.request.urlopen(request, timeout=25) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    articles = []

    for item in root.findall(".//item")[:MAX_PER_CATEGORY]:

        title = clean_text(item.findtext("title"))

        link = (item.findtext("link") or "").strip()

        description = clean_text(
            item.findtext("description")
        )

        pub_date = item.findtext("pubDate") or ""

        source_element = item.find("source")

        source = (
            clean_text(source_element.text)
            if source_element is not None and source_element.text
            else "Google News"
        )

        published = ""

        try:
            published = parsedate_to_datetime(
                pub_date
            ).astimezone(timezone.utc).isoformat()

        except Exception:
            pass

        if title and link:

            article = {
                "title": title,
                "description": description[:500],
                "link": link,
                "source": source,
                "category": category,
                "published": published
            }

            # 新增：新聞重要性評分
            article.update(calculate_score(article))

            articles.append(article)

    return articles


# ==========================================
# 6. 主程式
# ==========================================

def main():

    all_articles = []
    errors = []

    for category, query in CATEGORIES.items():

        try:

            results = fetch_feed(category, query)

            all_articles.extend(results)

            print(
                f"{category}: {len(results)} articles"
            )

        except Exception as error:

            errors.append(f"{category}: {error}")

            print(
                f"ERROR {category}: {error}"
            )

        time.sleep(2)

    # --------------------------------------
    # 移除重複新聞
    # --------------------------------------

    unique = {}

    for article in all_articles:
        unique[article["link"]] = article

    articles = list(unique.values())

    # --------------------------------------
    # 依發布時間排序
    # 暫時保留原本排序方式
    # --------------------------------------

    articles.sort(
        key=lambda x: x["published"],
        reverse=True
    )

    # --------------------------------------
    # 建立 JSON
    # --------------------------------------

    os.makedirs("data", exist_ok=True)

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(articles),
        "categories": list(CATEGORIES.keys()),
        "articles": articles,
        "errors": errors
    }

    with open(
        "data/articles.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=2
        )

    # --------------------------------------
    # 顯示統計結果
    # --------------------------------------

    high_count = sum(
        1 for article in articles
        if article["importance_level"] == "high"
    )

    medium_count = sum(
        1 for article in articles
        if article["importance_level"] == "medium"
    )

    low_count = sum(
        1 for article in articles
        if article["importance_level"] == "low"
    )

    print("--------------------------------")
    print(f"Total unique articles: {len(articles)}")
    print(f"High importance: {high_count}")
    print(f"Medium importance: {medium_count}")
    print(f"Low importance: {low_count}")
    print("--------------------------------")


if __name__ == "__main__":
    main()
