from __future__ import annotations

import re
import unicodedata


# Arabic diacritics (harakat, tanwin, shadda, sukun), Qur'anic annotation marks and tatweel.
_DIACRITICS_RE = re.compile(
    "[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed\u0640]"
)
# \w (Unicode) keeps Arabic letters/digits while dropping Arabic punctuation such as ؟ ، ؛
# which live inside the U+0600-U+06FF block and would otherwise stick to tokens.
_NON_WORD_RE = re.compile(r"[^\w]+", re.UNICODE)
_ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

TRANSLATION_TABLE = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ة": "ه",
        "ى": "ي",
        "ؤ": "و",
        "ئ": "ي",
        "ء": "",
        "ﻻ": "لا",
        "ﻷ": "لا",
        "ﻹ": "لا",
        "ﻵ": "لا",
    }
)

# A compact list of high-frequency function words. Dialect spellings are included
# because users often mix Darja with Modern Standard Arabic.
STOPWORDS = {
    "في", "من", "الى", "على", "عن", "مع", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي",
    "الذين", "اللاتي", "ما", "ماذا", "من", "منذ", "حتى", "الى", "او", "و", "ثم", "بل",
    "لكن", "لکن", "ان", "انا", "انت", "هو", "هي", "هم", "هن", "نحن", "كان", "كانت",
    "يكون", "تكون", "قد", "لقد", "هل", "كيف", "اين", "متى", "لماذا", "كم", "اي", "ايه",
    "بين", "بعد", "قبل", "عند", "خلال", "حول", "دون", "غير", "كل", "بعض", "ايضا",
    "فقط", "جدا", "اكثر", "اقل", "مثل", "كما", "حيث", "اذا", "لو", "لان", "لكي", "كي",
    "به", "بها", "بهما", "بهم", "له", "لها", "لهم", "فيه", "فيها", "فيهم", "عنه",
    "عنها", "منه", "منها", "اليه", "اليها", "عليه", "عليها", "ذلك", "هناك", "هنا",
    "الان", "اليوم", "سنه", "عام", "حول", "ضمن", "خلال", "وفق", "بحسب", "حسب",
    # Darja / mixed spelling variants
    "واش", "شنو", "شكون", "وين", "فين", "كيفاش", "علاش", "ليش", "وقتاش", "شحال",
    "قداش", "هاذ", "هاذي", "هاذو", "هاد", "هادي", "راه", "راهي", "راني", "راها",
    "بزاف", "شوي", "غير", "تاع", "ديال", "د", "ف", "ب", "ل", "ك", "و", "يا",
    "نقدر", "نقوله", "قولي", "اعطيني", "عطيني", "معلومات", "معلومه", "اخبرني",
    "حدثني", "اشرح", "لي", "عرفني", "تعريف", "هي", "هو", "هما", "اللي", "لو",
    # Generic question words that add noise to bag-of-words retrieval. Ranking words
    # like أكبر/ثاني and أول are kept because they carry the intent of the question.
    "دور", "اهم", "اشهر", "مميزات", "ميزات", "خصائص", "تقع", "يقع", "حيث", "تقريبا",
}


def strip_diacritics(text: str) -> str:
    return _DIACRITICS_RE.sub("", text or "")


def normalize_arabic(text: str, *, fold_ta_marbuta: bool = True) -> str:
    """Normalize Arabic surface variants for matching while keeping word boundaries.

    Handles diacritics, tatweel, alef/yeh/hamza variants, Arabic-Indic digits,
    punctuation and repeated whitespace. This is the form indexed by BM25.
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = strip_diacritics(text)
    text = text.translate(_ARABIC_INDIC)
    table = TRANSLATION_TABLE
    if not fold_ta_marbuta:
        table = str.maketrans({k: v for k, v in {
            "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي", "ء": ""
        }.items()})
    text = text.translate(table)
    text = _NON_WORD_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def display_clean(text: str) -> str:
    """Light cleanup for quoted passages: remove diacritics/ tatweel, keep spelling."""
    text = strip_diacritics(text or "")
    text = text.replace("\u00a0", " ")
    return re.sub(r"[ \t]+", " ", text).strip()


def light_stem(token: str) -> str:
    """A conservative Arabic stemmer good enough for retrieval (not morphological analysis)."""
    if token == "مدن":
        return "مدين"
    if len(token) <= 3:
        return token
    if token.startswith("ال") and len(token) >= 5:
        token = token[2:]
    # Verbal nouns like استقلال/احتفال share a root with verbs استقلت/احتفلت.
    if len(token) >= 6 and (token.startswith("است") or token.startswith("احت")) and token.endswith("ال"):
        token = token[:-2]
    for suffix in ("يات", "ات", "ون", "ين", "ان", "ها", "هم", "هن", "كم", "نا", "يه", "ية"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            token = token[: -len(suffix)]
            break
    else:
        if token.endswith("ه") and len(token) >= 5:
            token = token[:-1]
        elif token.endswith("ي") and len(token) >= 5:
            token = token[:-1]
        elif token.endswith("ت") and len(token) >= 5:
            token = token[:-1]
    return token


def tokenize(text: str, *, remove_stopwords: bool = True, stem: bool = True) -> list[str]:
    normalized = normalize_arabic(text)
    tokens: list[str] = []
    for raw in normalized.split():
        if len(raw) < 2 and not raw.isdigit():
            continue
        if remove_stopwords and (raw in STOPWORDS or raw.lstrip("و") in STOPWORDS and len(raw) > 3):
            continue
        token = light_stem(raw) if stem else raw
        if remove_stopwords and token in STOPWORDS:
            continue
        if token in {"ه", "ي", "و", "ف", "ب", "ل", "ك", "د"}:
            continue
        tokens.append(token)
    return tokens


def lexical_tokens(text: str) -> list[str]:
    """Tokens without stemming, used for highlight/overlap heuristics."""
    return [t for t in normalize_arabic(text).split() if len(t) >= 2]


def content_terms(text: str) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for token in tokenize(text):
        if token not in seen:
            seen.add(token)
            result.append(token)
    return result


def split_sentences(text: str) -> list[str]:
    text = display_clean(text)
    if not text:
        return []
    parts = re.split(r"(?<=[.!؟?])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) >= 20]


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip("،,.;؛ ")
    return cut + suffix


def is_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    arabic = [c for c in letters if "\u0600" <= c <= "\u06ff"]
    return len(arabic) / len(letters) >= 0.5
