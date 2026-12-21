from __future__ import annotations

from app.arabic import light_stem, normalize_arabic, tokenize
from app.embeddings import HashEmbedder
from app.generation import ABSTENTION_AR, SYSTEM_PROMPT, heuristic_rewrite
from app.multilingual import detect_language, translate_to_arabic
from app.retrieval import chunk_text, rrf_fuse


def test_normalize_arabic_unifies_forms() -> None:
    assert normalize_arabic("الجزائرُ") == normalize_arabic("الجزاير")
    assert normalize_arabic("إسلاميّة") == normalize_arabic("اسلاميه")
    assert normalize_arabic("مُخْتَلِف") == normalize_arabic("مختلف")
    assert normalize_arabic("١٩٥٤") == "1954"


def test_tokenize_and_light_stem() -> None:
    tokens = tokenize("الجزائرُ عاصمةُ البلادِ")
    assert all(token == normalize_arabic(token) for token in tokens)
    assert "جزاير" in tokens
    assert light_stem("الكتاب") == "كتاب"


def test_chunk_text_is_bounded_and_overlapping() -> None:
    paragraph = "الجزائر بلد شمال أفريقي. " * 60
    chunks = chunk_text(paragraph, max_chars=300, overlap=80)
    assert len(chunks) > 1
    assert all(len(chunk) <= 301 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)


def test_rrf_fuse_prefers_agreement() -> None:
    fused = rrf_fuse([[(1, 5.0), (2, 4.0)], [(2, 0.9), (3, 0.8)]], k=60)
    assert max(fused, key=fused.get) == 2


def test_hash_embedder_is_deterministic_and_normalized() -> None:
    embedder = HashEmbedder(dim=128)
    first = embedder.embed_query("عاصمة الجزائر")
    second = embedder.embed_query("عاصمة الجزائر")
    assert abs(float((first * second).sum()) - 1.0) < 1e-4


def test_heuristic_rewrite_expands_followup() -> None:
    history = [{"role": "user", "content": "ما هي عاصمة الجزائر؟"}, {"role": "assistant", "content": "..."}]
    rewritten = heuristic_rewrite("ومتى تأسست؟", history)
    assert "عاصمة الجزائر" in rewritten
    assert "ومتى تأسست" in rewritten
    assert heuristic_rewrite("ما هي عاصمة الجزائر؟", history) == "ما هي عاصمة الجزائر؟"


def test_abstention_text_is_non_empty() -> None:
    assert "معلومات كافية" in ABSTENTION_AR


def test_multilingual_detection_and_query_bridge() -> None:
    assert detect_language("ما هي عاصمة الجزائر؟") == "ar"
    assert detect_language("What is the capital of Algeria?") == "en"
    assert detect_language("Quelle est la capitale de l'Algérie ?") == "fr"
    assert detect_language("¿Cuál es la capital de Argelia?") == "es"
    assert translate_to_arabic("ما هي عاصمة الجزائر؟") == "ما هي عاصمة الجزائر؟"
    assert "عاصمة" in translate_to_arabic("What is the capital of Algeria?")
    assert "الجزائر" in translate_to_arabic("What is the capital of Algeria?")
    assert "استقل" in translate_to_arabic("Quand l'Algérie a-t-elle obtenu son indépendance ?")
    assert "تيمقاد" in translate_to_arabic("Where is Timgad?")
    assert "باللغة نفسها" in SYSTEM_PROMPT
