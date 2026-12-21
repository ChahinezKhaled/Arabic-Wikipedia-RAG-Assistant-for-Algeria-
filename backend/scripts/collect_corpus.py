#!/usr/bin/env python3
"""Collect Arabic Wikipedia articles about Algeria through the MediaWiki API.

The script first requests a curated list of seed articles, then fills the corpus
with search-discovered articles that pass a simple relevance filter (mentioning
Algeria at least twice). Every article keeps its canonical Wikipedia URL so the
chat interface can attribute answers, as required by CC BY-SA.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

try:
    from app.arabic import normalize_arabic
except ImportError:  # running as `python scripts/collect_corpus.py` from backend/
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.arabic import normalize_arabic


API_URL = os.getenv("WIKI_API_URL", "https://ar.wikipedia.org/w/api.php")
USER_AGENT = os.getenv(
    "WIKI_USER_AGENT",
    "AlgeriaRAG/1.0 (educational university project; contact: developer@example.org)",
)
LICENSE = "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)"

# Curated seed titles span history, geography, culture, cities, politics, people,
# heritage and economy. MediaWiki redirects resolve alternative spellings.
SEED_TITLES: list[str] = [
    "الجزائر", "تاريخ الجزائر", "جغرافيا الجزائر", "اقتصاد الجزائر",
    "سياسة الجزائر", "الجزائر (مدينة)", "ولايات الجزائر", "التعليم في الجزائر",
    "الصحة في الجزائر", "النقل في الجزائر", "السياحة في الجزائر", "البيئة في الجزائر",
    "نوميديا", "ماسينيسا", "يوغرطة", "صيفاقس",
    "موريطنية القيصرية", "الفتح الإسلامي للمغرب", "رستميون", "حماديون",
    "قلعة بني حماد", "بنو زيان", "المغرب الأوسط", "الدولة الموحدية",
    "إيالة الجزائر", "الجزائر (المستعمرة الفرنسية)", "ثورة التحرير الجزائرية", "اتفاقيات إيفيان",
    "عيد استقلال الجزائر", "حرب الرمال", "العشرية السوداء في الجزائر", "الحراك الشعبي (الجزائر)",
    "عبد القادر الجزائري", "فاطمة نسومر", "مصالي الحاج", "محمد بلوزداد",
    "فرحات عباس", "العربي بن مهيدي", "ديدوش مراد", "زيغود يوسف",
    "كريم بلقاسم", "عميروش آيت حمودة", "حسين آيت أحمد", "أحمد بن بلة",
    "هواري بومدين", "محمد بوضياف", "الشاذلي بن جديد", "عبد العزيز بوتفليقة",
    "عبد المجيد تبون", "عبد الحميد بن باديس", "جمعية العلماء المسلمين الجزائريين", "مالك بن نبي",
    "مولود فرعون", "مولود معمري", "كاتب ياسين", "الطاهر وطار",
    "أحلام مستغانمي", "آسيا جبار", "محمد ديب", "عبد الرحمان الثعالبي",
    "وهران", "قسنطينة", "عنابة", "باتنة",
    "بجاية", "تلمسان", "تيارت", "ورقلة",
    "غرداية", "تمنراست", "جانت", "الأغواط",
    "مستغانم", "سطيف", "سكيكدة", "البليدة",
    "الشلف", "جيجل", "بسكرة", "الوادي (الجزائر)",
    "أدرار", "تيبازة", "شرشال", "تندوف",
    "إليزي", "برج بوعريريج", "معسكر (مدينة)", "سيدي بلعباس",
    "قالمة", "سوق أهراس", "تبسة", "خنشلة",
    "أم البواقي", "عين تموشنت", "غليزان", "تيسمسيلت",
    "الجلفة", "المدية", "تيزي وزو", "البويرة",
    "ميلة", "وادي ميزاب", "بني مزاب", "منطقة القبائل",
    "الشاوية (مجموعة إثنية)", "طوارق", "الصحراء الكبرى", "الصحراء الجزائرية",
    "الأطلس التلي", "الأطلس الصحراوي", "الهضاب العليا", "جبال هقار",
    "طاسيلي ناجر", "الحظيرة الثقافية للأهقار", "الحظيرة الثقافية طاسيلي ناجر", "تاهات",
    "شط ملغيغ", "العرق الشرقي الكبير", "العرق الغربي الكبير", "مطبخ جزائري",
    "كسكس", "شخشوخة", "رشتة", "موسيقى الجزائر",
    "راي (موسيقى)", "مالوف", "شعبي جزائري (موسيقى)", "دينار جزائري",
    "لباس تقليدي جزائري", "قفطان", "حيك", "أمازيغ",
    "لغات أمازيغية", "تيفيناغ", "لهجة جزائرية", "الإسلام في الجزائر",
    "المسيحية في الجزائر", "علم الجزائر", "قسما", "تقويم أمازيغي",
    "الزواج في الجزائر", "سينما جزائرية", "أدب الجزائر", "قصبة الجزائر",
    "تيمقاد", "جميلة (مدينة أثرية)", "جامع كتشاوة", "جامع الجزائر",
    "مقام الشهيد", "المتحف الوطني للفنون الجميلة (الجزائر)", "سوناطراك", "الزراعة في الجزائر",
    "النفط في الجزائر", "الطريق السيار شرق-غرب (الجزائر)", "مترو الجزائر العاصمة", "ترامواي الجزائر",
    "مطار هواري بومدين الدولي", "ميناء الجزائر", "ميناء وهران", "الخطوط الجوية الجزائرية",
    "الطاقة في الجزائر", "المياه في الجزائر", "الصيد البحري في الجزائر", "رئيس الجزائر",
    "حكومة الجزائر", "البرلمان الجزائري", "المجلس الشعبي الوطني", "دستور الجزائر",
    "جبهة التحرير الوطني (الجزائر)", "جبهة القوى الاشتراكية", "حركة مجتمع السلم", "العلاقات الجزائرية المغربية",
    "الصحراء الغربية", "جامعة الدول العربية", "الاتحاد الإفريقي", "حركة عدم الانحياز",
    "جامعة الجزائر", "جامعة هواري بومدين للعلوم والتكنولوجيا", "منتخب الجزائر لكرة القدم", "الرابطة الجزائرية المحترفة الأولى",
    "مولودية الجزائر", "اتحاد الجزائر", "شبيبة القبائل", "وفاق سطيف",
    "رياض محرز", "رابح ماجر", "لخضر بلومي", "زين الدين زيدان",
    "إسلام سليماني", "ياسين براهيمي", "بغداد بونجاح", "ملعب نيلسون مانديلا (الجزائر)",
    "ملعب 5 جويلية 1962", "التركيبة السكانية في الجزائر",
]

SEARCH_QUERIES: list[str] = [
    "تاريخ الجزائر", "الثورة التحريرية الجزائرية", "مدن الجزائر", "ولايات الجزائر",
    "جغرافيا الجزائر", "جبال الجزائر", "ثقافة الجزائر", "المطبخ الجزائري",
    "أكلات جزائرية تقليدية", "موسيقى جزائرية", "أدب جزائري", "شخصيات جزائرية",
    "رؤساء الجزائر", "اقتصاد الجزائر", "شركات جزائرية", "سوناطراك",
    "السياحة في الجزائر", "مواقع أثرية في الجزائر", "تراث الجزائر", "رياضة في الجزائر",
    "كرة القدم في الجزائر", "الأمازيغ في الجزائر", "التاريخ الإسلامي في الجزائر", "دول تاريخية في الجزائر",
    "مدن أثرية جزائرية", "الصحراء الجزائرية", "الثقافة الأمازيغية", "الحرب الجزائرية",
    "الاستعمار الفرنسي في الجزائر", "المدن الساحلية الجزائرية", "الثورة الجزائرية 1954", "قادة الثورة الجزائرية",
    "العمارة في الجزائر", "اللهجات الجزائرية", "المجتمع الجزائري",
]

_REFERENCE_HEADING_RE = re.compile(
    r"\n(?:==+\s*)?(?:المراجع|مراجع|المصادر|وصلات خارجية|روابط خارجية|اقرأ أيضا|انظر أيضا|ملاحظات|الهوامش|المزيد من القراءة)(?:\s*==+)?\s*\n"
)
_ZERO_WIDTH_RE = re.compile("[\u200b\u200c\u200d\u200e\u200f\ufeff]")


def clean_extract(text: str, max_chars: int) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = _ZERO_WIDTH_RE.sub("", text)
    match = _REFERENCE_HEADING_RE.search(text, pos=min(600, len(text) // 3))
    if match:
        text = text[: match.start()]
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line.startswith("^ "):
            continue
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > max_chars:
        cut = text[:max_chars].rsplit("\n", 1)[0].rsplit(" ", 1)[0].rstrip("،,.;؛ ")
        text = cut + "…"
    return text


def _api_get(client: httpx.Client, params: dict[str, Any], *, retries: int = 4) -> dict[str, Any]:
    base = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5"}
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = client.get(API_URL, params={**base, **params})
            if response.status_code == 429:
                wait = float(response.headers.get("Retry-After", "5"))
                time.sleep(min(wait, 30))
                continue
            if response.status_code == 403:
                raise RuntimeError(
                    "MediaWiki rejected the request (HTTP 403). Set WIKI_USER_AGENT to a descriptive "
                    "user agent that includes a contact URL or e-mail, as required by Wikimedia policy."
                )
            response.raise_for_status()
            payload = response.json()
            if "error" in payload:
                code = payload["error"].get("code", "")
                if code == "maxlag":
                    time.sleep(2 + attempt * 2)
                    continue
                raise RuntimeError(f"MediaWiki API error: {payload['error'].get('info', code)}")
            return payload
        except (httpx.TransportError, httpx.TimeoutException) as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"MediaWiki request failed after {retries} attempts: {last_error}")


def search_titles(client: httpx.Client, query: str, limit: int = 8) -> list[str]:
    payload = _api_get(
        client,
        {
            "list": "search",
            "srsearch": query,
            "srlimit": str(limit),
            "srnamespace": "0",
            "srinfo": "totalhits",
        },
    )
    return [item["title"] for item in payload.get("query", {}).get("search", [])]


def fetch_article(client: httpx.Client, title: str, max_chars: int) -> dict[str, Any] | None:
    payload = _api_get(
        client,
        {
            "titles": title,
            "redirects": "1",
            "prop": "extracts|info|pageprops|pageimages",
            "explaintext": "1",
            "inprop": "url",
            "piprop": "thumbnail",
            "pithumbsize": "800",
            "lllimit": "1",
        },
    )
    pages = payload.get("query", {}).get("pages", [])
    if not pages:
        return None
    page = pages[0]
    if page.get("missing") or page.get("invalid"):
        return None
    props = page.get("pageprops") or {}
    if "disambiguation" in props:
        return None
    extract = page.get("extract") or ""
    if len(extract) < 300:
        return None
    thumbnail = (page.get("thumbnail") or {}).get("source")
    if thumbnail:
        thumbnail = thumbnail.split("?")[0]
    return {
        "pageid": page.get("pageid"),
        "title": page.get("title", title),
        "url": page.get("fullurl") or f"https://ar.wikipedia.org/wiki/{title.replace(' ', '_')}",
        "content": clean_extract(extract, max_chars=max_chars),
        "thumbnail": thumbnail,
        "wikibase_item": props.get("wikibase_item"),
        "raw_length": len(extract),
    }


def is_relevant(article: dict[str, Any], *, strict: bool = True) -> bool:
    content = article.get("content", "")
    if len(content) < 350:
        return False
    normalized = normalize_arabic(f"{article.get('title', '')} {content}")
    # normalize_arabic folds hamza-on-yeh (ئ) to yeh, so "الجزائر" becomes "الجزاير".
    mentions = normalized.count("جزاير")
    if strict:
        return mentions >= 2
    return mentions >= 1


def collect_corpus(
    output_path: Path,
    *,
    max_articles: int = 200,
    max_chars: int = 16000,
    delay: float = 0.08,
    timeout: float = 30.0,
    search_limit: int = 8,
) -> dict[str, Any]:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    articles: list[dict[str, Any]] = []
    seen_pageids: set[int] = set()
    skipped = {"missing": 0, "short": 0, "irrelevant": 0, "disambiguation": 0}
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as client:
        # Request a random-ish order while keeping the breadth of every section.
        for seed_index, title in enumerate(SEED_TITLES):
            if len(articles) >= max_articles:
                break
            try:
                article = fetch_article(client, title, max_chars)
            except Exception as exc:  # keep collecting even if one title fails
                print(f"[warn] seed #{seed_index + 1} failed: {exc}", flush=True)
                time.sleep(1.0)
                continue
            if article is None:
                skipped["missing"] += 1
                time.sleep(delay)
                continue
            pageid = article.get("pageid")
            if pageid in seen_pageids:
                time.sleep(delay)
                continue
            if not is_relevant(article, strict=False):
                skipped["irrelevant"] += 1
                time.sleep(delay)
                continue
            article["discovery"] = f"seed:{seed_index + 1}"
            article["fetched_at"] = fetched_at
            pageid = article["pageid"]
            seen_pageids.add(pageid)
            articles.append(article)
            if len(articles) % 20 == 0:
                print(f"[collect] {len(articles)} articles saved", flush=True)
            time.sleep(delay)

        for query in SEARCH_QUERIES:
            if len(articles) >= max_articles:
                break
            try:
                titles = search_titles(client, query, limit=search_limit)
            except Exception as exc:
                print(f"[warn] search failed for {query!r}: {exc}", flush=True)
                time.sleep(1.0)
                continue
            time.sleep(delay)
            for title in titles:
                if len(articles) >= max_articles:
                    break
                if any(a["title"] == title for a in articles):
                    continue
                try:
                    article = fetch_article(client, title, max_chars)
                except Exception as exc:
                    print(f"[warn] fetch failed for {title!r}: {exc}", flush=True)
                    time.sleep(1.0)
                    continue
                time.sleep(delay)
                if article is None:
                    skipped["missing"] += 1
                    continue
                if article.get("pageid") in seen_pageids:
                    continue
                if not is_relevant(article, strict=True):
                    skipped["irrelevant"] += 1
                    continue
                article["discovery"] = f"search:{query}"
                article["fetched_at"] = fetched_at
                seen_pageids.add(article["pageid"])
                articles.append(article)
                if len(articles) % 20 == 0:
                    print(f"[collect] {len(articles)} articles saved", flush=True)

    payload = {
        "meta": {
            "title": "Arabic Wikipedia corpus about Algeria",
            "source": "https://ar.wikipedia.org",
            "license": LICENSE,
            "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
            "attribution": (
                "Article text is sourced from Arabic Wikipedia and reused under CC BY-SA 4.0. "
                "Each article keeps its canonical URL so answers can link back to the original."
            ),
            "fetched_at": fetched_at,
            "article_count": len(articles),
            "selection": (
                "Curated seed titles plus MediaWiki search results mentioning Algeria at least twice; "
                "disambiguation pages and stubs are excluded."
            ),
            "skipped": skipped,
        },
        "articles": articles,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Download Arabic Wikipedia articles about Algeria")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "articles.json")
    parser.add_argument("--max-articles", type=int, default=200)
    parser.add_argument("--max-chars", type=int, default=16000)
    parser.add_argument("--delay", type=float, default=0.08)
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--max-seeds", type=int, default=0, help="Optional cap on seed titles (debugging)")
    args = parser.parse_args()

    if args.max_seeds > 0:
        SEED_TITLES[:] = SEED_TITLES[: args.max_seeds]
        SEARCH_QUERIES.clear()

    for attempt in range(2):
        payload = collect_corpus(
            args.output,
            max_articles=args.max_articles,
            max_chars=args.max_chars,
            delay=args.delay,
            timeout=args.timeout,
        )
        meta = payload["meta"]
        print(
            f"[done] {meta['article_count']} articles -> {args.output} "
            f"(skipped {meta['skipped']})",
            flush=True,
        )
        if meta["article_count"] >= 40:
            break
        if attempt == 0 and meta["article_count"] < 40:
            print("[warn] too few articles, retrying once...", flush=True)
            time.sleep(3)
        else:
            raise SystemExit("Corpus collection produced too few articles; check connectivity and WIKI_USER_AGENT.")


if __name__ == "__main__":
    main()
