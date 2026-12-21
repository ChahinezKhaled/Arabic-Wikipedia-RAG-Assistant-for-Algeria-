from __future__ import annotations

import re
import unicodedata


_FRENCH_MARKERS = {
    "le", "la", "les", "de", "des", "du", "est", "et", "quelle", "quel", "quelles", "quels",
    "quand", "qui", "que", "quoi", "ou", "un", "une", "pourquoi", "comment", "capitale",
    "algerie", "independance", "pays", "ville", "villes", "plus", "dans", "sur", "avec",
    "son", "ses", "au", "aux", "ce", "cette", "cuisine", "langue", "officielle", "drapeau",
    "president", "histoire", "geographie", "culture", "peuple", "population", "sahara",
}
_SPANISH_MARKERS = {
    "el", "la", "los", "las", "de", "del", "que", "cual", "cuando", "quien", "donde", "por",
    "para", "capital", "argelia", "independencia", "pais", "ciudad", "ciudades", "mas",
    "grande", "con", "es", "son", "historia", "geografia", "cultura", "pueblo", "poblacion",
    "desierto", "bandera", "presidente", "idioma", "oficial", "quien", "como", "cuantos",
}
_ENGLISH_MARKERS = {
    "what", "is", "the", "of", "who", "when", "where", "why", "how", "which", "did", "was",
    "are", "in", "on", "for", "and", "to", "capital", "algeria", "algerian", "independence",
    "largest", "biggest", "city", "cities", "cuisine", "food", "population", "language",
    "president", "history", "geography", "culture", "people", "desert", "flag", "official",
    "many", "much", "tell", "about", "who", "emir", "war", "revolution",
}
_IGNORED = {
    # English
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "am", "do", "does",
    "did", "of", "in", "on", "at", "to", "for", "from", "by", "with", "about", "and", "or",
    "but", "as", "into", "than", "that", "this", "these", "those", "it", "its", "itself",
    "i", "you", "he", "she", "we", "they", "me", "him", "her", "us", "them", "my", "your",
    "his", "their", "our", "can", "could", "would", "should", "will", "shall", "may", "might",
    "please", "tell", "give", "show", "explain", "describe", "some", "any", "there", "here",
    # French
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "est", "sont", "ete", "a", "au",
    "aux", "en", "dans", "sur", "sous", "pour", "par", "avec", "sans", "ce", "cet", "cette",
    "ces", "son", "sa", "ses", "leur", "leurs", "il", "elle", "on", "nous", "vous", "ils",
    "elles", "je", "tu", "que", "qui", "quoi", "dont", "ou", "se", "ne", "pas", "plus", "moins",
    "s", "l", "d", "qu", "c", "j", "m", "n", "t", "y", "svp", "stp", "explique", "expliquer",
    "donne", "donner", "dire", "parle", "parler", "moi", "sur", "quel", "quelle", "quels",
    "quelles", "est", "sont",
    # Spanish
    "el", "la", "los", "las", "de", "del", "un", "una", "unos", "unas", "y", "es", "son",
    "fue", "en", "por", "para", "con", "sin", "sobre", "que", "cual", "cuales", "quien",
    "quienes", "donde", "cuando", "como", "cuanto", "cuantos", "se", "su", "sus", "al", "lo",
    "le", "les", "me", "te", "nos", "hablame", "dime", "explica", "sobre", "mas",
}

# Multi-word phrases are matched before single words, longest first.
_PHRASES: list[tuple[str, str]] = [
    ("capital of algeria", "عاصمة الجزائر"),
    ("capital de l algerie", "عاصمة الجزائر"),
    ("capitale de l algerie", "عاصمة الجزائر"),
    ("capitala argeliei", "عاصمة الجزائر"),
    ("capital de argelia", "عاصمة الجزائر"),
    ("what is the capital", "ما هي عاصمة"),
    ("what s the capital", "ما هي عاصمة"),
    ("quelle est la capitale", "ما هي عاصمة"),
    ("who is", "من هو"),
    ("who was", "من هو"),
    ("qui est", "من هو"),
    ("qui etait", "من هو"),
    ("quien es", "من هو"),
    ("quien fue", "من هو"),
    ("what is", "ما هو"),
    ("what was", "ما هو"),
    ("what are", "ما هي"),
    ("qu est ce que", "ما هو"),
    ("que es", "ما هو"),
    ("how many", "كم عدد"),
    ("combien de", "كم عدد"),
    ("second largest city", "ثاني أكبر مدينة"),
    ("second biggest city", "ثاني أكبر مدينة"),
    ("deuxieme plus grande ville", "ثاني أكبر مدينة"),
    ("deuxieme ville", "ثاني أكبر مدينة"),
    ("segunda ciudad mas grande", "ثاني أكبر مدينة"),
    ("largest city", "أكبر مدينة"),
    ("biggest city", "أكبر مدينة"),
    ("plus grande ville", "أكبر مدينة"),
    ("ciudad mas grande", "أكبر مدينة"),
    ("war of independence", "ثورة التحرير الجزائرية"),
    ("algerian revolution", "ثورة التحرير الجزائرية"),
    ("algerian war", "ثورة التحرير الجزائرية"),
    ("revolution algerienne", "ثورة التحرير الجزائرية"),
    ("guerre d algerie", "ثورة التحرير الجزائرية"),
    ("guerre de liberation", "ثورة التحرير الجزائرية"),
    ("guerra de independencia", "ثورة التحرير الجزائرية"),
    ("revolucion argelina", "ثورة التحرير الجزائرية"),
    ("independence of algeria", "استقلال الجزائر"),
    ("algerian independence", "استقلال الجزائر"),
    ("independance de l algerie", "استقلال الجزائر"),
    ("independance algerienne", "استقلال الجزائر"),
    ("independencia de argelia", "استقلال الجزائر"),
    ("when did algeria gain independence", "متى استقلت الجزائر"),
    ("when did algeria become independent", "متى استقلت الجزائر"),
    ("when was algeria independent", "متى استقلت الجزائر"),
    ("quand l algerie est elle devenue independante", "متى استقلت الجزائر"),
    ("quand l algerie a t elle obtenu son independance", "متى استقلت الجزائر"),
    ("quand l algerie est devenue independante", "متى استقلت الجزائر"),
    ("cuando argelia se independizo", "متى استقلت الجزائر"),
    ("emir abdelkader", "الأمير عبد القادر الجزائري"),
    ("emir abd el kader", "الأمير عبد القادر الجزائري"),
    ("amir abdelkader", "الأمير عبد القادر الجزائري"),
    ("abdelkader", "عبد القادر الجزائري"),
    ("abd el kader", "عبد القادر الجزائري"),
    ("abdel kader", "عبد القادر الجزائري"),
    ("abdelkader el jazairi", "عبد القادر الجزائري"),
    ("abd el kader el djazairi", "عبد القادر الجزائري"),
    ("algerian cuisine", "المطبخ الجزائري"),
    ("cuisine algerienne", "المطبخ الجزائري"),
    ("comida argelina", "المطبخ الجزائري"),
    ("traditional food", "المطبخ الجزائري"),
    ("national dish", "المطبخ الجزائري"),
    ("plat traditionnel", "المطبخ الجزائري"),
    ("plats traditionnels", "المطبخ الجزائري"),
    ("official language", "اللغة الرسمية"),
    ("langue officielle", "اللغة الرسمية"),
    ("idioma oficial", "اللغة الرسمية"),
    ("population of algeria", "سكان الجزائر"),
    ("population de l algerie", "سكان الجزائر"),
    ("poblacion de argelia", "سكان الجزائر"),
    ("number of inhabitants", "عدد سكان الجزائر"),
    ("nombre d habitants", "عدد سكان الجزائر"),
    ("first president", "أول رئيس"),
    ("premier president", "أول رئيس"),
    ("primer presidente", "أول رئيس"),
    ("where is timgad", "أين تقع تيمقاد"),
    ("ou se trouve timgad", "أين تقع تيمقاد"),
    ("donde esta timgad", "أين تقع تيمقاد"),
    ("sonatrach", "سوناطراك"),
    ("timimoun", "تيميمون"),
    ("alger la blanche", "مدينة الجزائر"),
    ("alger", "مدينة الجزائر"),
    ("algiers", "مدينة الجزائر"),
    ("argel", "مدينة الجزائر"),
    ("constantine", "قسنطينة"),
    ("oran", "وهران"),
    ("annaba", "عنابة"),
    ("tlemcen", "تلمسان"),
    ("setif", "سطيف"),
    ("batna", "باتنة"),
    ("ghardaia", "غرداية"),
    ("tamanrasset", "تمنراست"),
    ("bejaia", "بجاية"),
    ("blida", "البليدة"),
    ("tipaza", "تيبازة"),
    ("djelfa", "الجلفة"),
    ("biskra", "بسكرة"),
    ("ouargla", "ورقلة"),
    ("adrar", "أدرار"),
    ("mostaganem", "مستغانم"),
    ("medea", "المدية"),
    ("timgad", "تيمقاد"),
    ("djemila", "جميلة"),
    ("jemila", "جميلة"),
    ("tipasa", "تيبازة"),
    ("hoggar", "جبال هقار"),
    ("ahaggar", "جبال هقار"),
    ("tassili", "طاسيلي ناجر"),
    ("amazigh", "الأمازيغ"),
    ("amazighs", "الأمازيغ"),
    ("berber", "الأمازيغ"),
    ("berbers", "الأمازيغ"),
    ("berbere", "الأمازيغ"),
    ("berberes", "الأمازيغ"),
    ("amazighe", "الأمازيغ"),
    ("kabyle", "القبائل"),
    ("kabyles", "القبائل"),
    ("casbah", "قصبة الجزائر"),
    ("kasbah", "قصبة الجزائر"),
    ("maqam echahid", "مقام الشهيد"),
    ("martyrs memorial", "مقام الشهيد"),
    ("sahara desert", "الصحراء الجزائرية"),
    ("sahara", "الصحراء الجزائرية"),
    ("desert", "الصحراء الجزائرية"),
    ("5 july 1962", "5 يوليو 1962"),
    ("july 5 1962", "5 يوليو 1962"),
    ("5 juillet 1962", "5 يوليو 1962"),
    ("1 november 1954", "1 نوفمبر 1954"),
    ("november 1 1954", "1 نوفمبر 1954"),
    ("1er novembre 1954", "1 نوفمبر 1954"),
    ("algeria", "الجزائر"),
    ("algerie", "الجزائر"),
    ("argelia", "الجزائر"),
    ("algerian", "جزائري"),
    ("algerienne", "جزائري"),
    ("algerien", "جزائري"),
    ("argelino", "جزائري"),
    ("argelina", "جزائري"),
]

_WORD_MAP: dict[str, str] = {
    "capital": "عاصمة", "capitale": "عاصمة", "capitala": "عاصمة",
    "city": "مدينة", "cities": "مدن", "ville": "مدينة", "villes": "مدن", "ciudad": "مدينة",
    "ciudades": "مدن", "town": "مدينة",
    "country": "بلد", "pays": "بلد", "pais": "بلد", "nation": "دولة",
    "independence": "استقلال", "independance": "استقلال", "independencia": "استقلال",
    "independent": "مستقل", "independant": "مستقل", "independante": "مستقل",
    "free": "حر", "freedom": "حرية", "liberte": "حرية", "libertad": "حرية",
    "when": "متى", "quand": "متى", "cuando": "متى",
    "where": "أين", "ou": "أين", "donde": "أين",
    "who": "من", "qui": "من", "quien": "من", "quienes": "من",
    "what": "ما", "que": "ما", "quoi": "ما", "quelle": "ما", "quel": "ما", "cual": "ما",
    "how": "كيف", "comment": "كيف", "como": "كيف",
    "why": "لماذا", "pourquoi": "لماذا", "por": "لماذا",
    "many": "كم", "much": "كم", "combien": "كم", "cuantos": "كم", "cuantas": "كم",
    "population": "سكان", "habitants": "سكان", "poblacion": "سكان", "inhabitants": "سكان",
    "people": "شعب", "peuple": "شعب", "pueblo": "شعب",
    "history": "تاريخ", "histoire": "تاريخ", "historia": "تاريخ",
    "geography": "جغرافيا", "geographie": "جغرافيا", "geografia": "جغرافيا",
    "culture": "ثقافة", "couleur": "ثقافة", "cultura": "ثقافة",
    "cuisine": "مطبخ", "food": "مطبخ", "gastronomie": "مطبخ", "comida": "مطبخ",
    "dish": "طبق", "dishes": "أطباق", "plat": "طبق", "plats": "أطباق", "plato": "طبق",
    "couscous": "كسكس", "tajine": "طاجين",
    "revolution": "ثورة", "révolution": "ثورة", "revolucion": "ثورة",
    "war": "حرب", "guerre": "حرب", "guerra": "حرب",
    "liberation": "تحرير", "libération": "تحرير", "liberacion": "تحرير",
    "emir": "أمير", "amir": "أمير", "emirate": "إمارة",
    "resistance": "مقاومة", "résistance": "مقاومة", "resistencia": "مقاومة",
    "mountain": "جبال", "mountains": "جبال", "montagne": "جبال", "montagnes": "جبال",
    "montana": "جبال", "montaña": "جبال", "montañas": "جبال",
    "oil": "نفط", "petroleum": "نفط", "petrole": "نفط", "pétrole": "نفط", "petroleo": "نفط",
    "gas": "غاز", "gaz": "غاز",
    "economy": "اقتصاد", "economie": "اقتصاد", "économie": "اقتصاد", "economia": "اقتصاد",
    "economic": "اقتصادي", "economique": "اقتصادي", "economico": "اقتصادي",
    "energy": "طاقة", "energie": "طاقة", "énergie": "طاقة", "energia": "طاقة",
    "agriculture": "زراعة", "agricultura": "زراعة",
    "language": "لغة", "langue": "لغة", "idioma": "لغة", "languages": "لغات", "langues": "لغات",
    "official": "رسمية", "officielle": "رسمية", "oficial": "رسمية",
    "arabic": "العربية", "arabe": "العربية", "árabe": "العربية",
    "tamazight": "أمازيغية", "amazight": "أمازيغية",
    "religion": "دين", "religieuse": "دين", "religion": "دين", "religiosa": "دين",
    "islam": "الإسلام", "muslim": "مسلم", "muslims": "مسلمون", "musulman": "مسلم",
    "president": "رئيس", "président": "رئيس", "presidente": "رئيس",
    "government": "حكومة", "gouvernement": "حكومة", "gobierno": "حكومة",
    "first": "أول", "premier": "أول", "primero": "أول", "premiere": "أول",
    "second": "ثاني", "deuxieme": "ثاني", "deuxième": "ثاني", "segundo": "ثاني",
    "largest": "أكبر", "biggest": "أكبر", "greatest": "أكبر", "grande": "أكبر",
    "grand": "أكبر", "mayor": "أكبر", "mas": "أكبر", "más": "أكبر",
    "flag": "علم", "drapeau": "علم", "bandera": "علم",
    "anthem": "نشيد", "hymne": "نشيد", "himno": "نشيد",
    "football": "كرة القدم", "soccer": "كرة القدم", "foot": "كرة القدم", "futbol": "كرة القدم",
    "team": "منتخب", "equipe": "منتخب", "équipe": "منتخب", "equipo": "منتخب",
    "stadium": "ملعب", "stade": "ملعب", "estadio": "ملعب",
    "roman": "رومانية", "romaine": "رومانية", "romana": "رومانية", "ruins": "أثرية",
    "ruines": "أثرية", "ruinas": "أثرية", "archaeological": "أثرية", "archeologique": "أثرية",
    "coast": "ساحل", "côte": "ساحل", "cote": "ساحل", "costa": "ساحل",
    "mediterranean": "المتوسط", "méditerranée": "المتوسط", "mediterraneo": "المتوسط",
    "sea": "بحر", "mer": "بحر", "mar": "بحر",
    "north": "شمال", "nord": "شمال", "norte": "شمال", "south": "جنوب", "sud": "جنوب", "sur": "جنوب",
    "east": "شرق", "est": "شرق", "este": "شرق", "west": "غرب", "ouest": "غرب", "oeste": "غرب",
    "border": "حدود", "frontiere": "حدود", "frontera": "حدود",
    "tunisia": "تونس", "morocco": "المغرب", "maroc": "المغرب", "libya": "ليبيا", "libye": "ليبيا",
    "mali": "مالي", "niger": "النيجر", "mauritania": "موريتانيا", "france": "فرنسا",
    "french": "فرنسي", "francais": "فرنسي", "français": "فرنسي", "francés": "فرنسي",
    "ottoman": "العثماني", "ottomane": "العثماني", "otomano": "العثماني",
    "ottomans": "العثمانيون",
    "musée": "متحف", "museum": "متحف", "museo": "متحف",
    "unesco": "اليونسكو", "heritage": "تراث", "patrimoine": "تراث", "patrimonio": "تراث",
    "desert": "الصحراء", "désert": "الصحراء", "desierto": "الصحراء",
    "municipality": "بلدية", "commune": "بلدية", "municipio": "بلدية",
    "province": "ولاية", "wilaya": "ولاية", "provincia": "ولاية",
    "region": "منطقة", "région": "منطقة", "region": "منطقة", "región": "منطقة",
    "king": "ملك", "roi": "ملك", "rey": "ملك", "queen": "ملكة", "reine": "ملكة", "reina": "ملكة",
    "saint": "قديس", "sainte": "قديس", "famous": "أشهر", "célèbre": "أشهر", "celebre": "أشهر",
    "famoso": "أشهر", "most": "أكثر", "important": "مهمة", "importante": "مهمة",
    "main": "رئيسي", "principal": "رئيسي", "principale": "رئيسي",
    "tell": "اخبرني", "about": "عن", "explain": "اشرح", "describe": "صف",
}

_PHRASE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?<![a-z])" + re.escape(phrase).replace(r"\ ", r"\s+") + r"(?![a-z])"), arabic)
    for phrase, arabic in sorted(_PHRASES, key=lambda item: -len(item[0]))
]
_LATIN_WORD_RE = re.compile(r"[a-z]+")


def _fold_latin(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("œ", "oe").replace("æ", "ae")
    text = re.sub(r"['’`´-]+", " ", text)
    return re.sub(r"[^a-z]+", " ", text).strip()


def detect_language(text: str) -> str:
    """Return a coarse language code: ar, en, fr, es or other."""
    letters = [ch for ch in (text or "") if ch.isalpha()]
    if not letters:
        return "ar"
    arabic = sum(1 for ch in letters if "\u0600" <= ch <= "\u06ff")
    if arabic / len(letters) >= 0.35:
        return "ar"
    folded = _fold_latin(text)
    words = set(folded.split())
    if not words:
        return "other"
    scores = {
        "en": len(words & _ENGLISH_MARKERS),
        "fr": len(words & _FRENCH_MARKERS),
        "es": len(words & _SPANISH_MARKERS),
    }
    original = text or ""
    if re.search(r"[àâçéèêëîïôûùüÿœ]", original.lower()):
        scores["fr"] += 2
    if re.search(r"[ñáíóúü¿¡]", original.lower()):
        scores["es"] += 2
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "other"


def translate_to_arabic(text: str) -> str:
    """Bridge short English/French/Spanish questions to Arabic retrieval terms.

    Returns Arabic text for non-Arabic input, or the original text when it is already Arabic
    or when no known term could be mapped. This keeps the offline mock pipeline usable across
    languages; in real mode BGE-M3 and Qwen handle broader multilingual use directly.
    """
    if not text or detect_language(text) == "ar":
        return text or ""
    folded = f" {_fold_latin(text)} "
    parts: list[str] = []
    for pattern, arabic in _PHRASE_PATTERNS:
        if pattern.search(folded):
            parts.append(arabic)
            folded = pattern.sub(" ", folded)
    for word in _LATIN_WORD_RE.findall(folded):
        if len(word) < 2 or word in _IGNORED:
            continue
        mapped = _WORD_MAP.get(word)
        if mapped:
            parts.append(mapped)
        elif len(word) >= 4:
            # Keep unknown proper nouns/acronyms so BM25 can still match Latin names in articles.
            parts.append(word)
    seen: set[str] = set()
    unique: list[str] = []
    for part in parts:
        if part not in seen:
            seen.add(part)
            unique.append(part)
    return " ".join(unique).strip()
