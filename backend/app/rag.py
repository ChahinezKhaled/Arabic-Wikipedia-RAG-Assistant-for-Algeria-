from __future__ import annotations

import logging
import re
import time
from typing import Any, Iterator, Sequence

from .arabic import normalize_arabic
from .config import Settings
from .embeddings import BGEReranker, BGEM3Embedder, HashEmbedder, LinguisticReranker
from .generation import MockGenerator, QwenGenerator, abstention_for
from .multilingual import detect_language, translate_to_arabic
from .retrieval import RetrievalEngine


logger = logging.getLogger(__name__)

GREETING_REPLY = (
    "أهلاً بك! أنا «معرفة»، مساعدك للبحث في ويكيبيديا العربية عن الجزائر. "
    "اسألني بالعربية أو الدارجة أو الإنجليزية أو الفرنسية عن التاريخ أو الجغرافيا أو المدن أو الثقافة أو الشخصيات أو الاقتصاد، "
    "وسأجيبك مع ذكر المقالات التي استندت إليها."
)
THANKS_REPLY = "على الرحب والسعة! تفضّل بأي سؤال آخر عن الجزائر."
GREETINGS_BY_LANGUAGE = {
    "en": (
        "Welcome! I'm Maarifa, your guide to Arabic Wikipedia about Algeria. "
        "Ask in Arabic, Darja, English, French or any language you prefer about history, "
        "geography, cities, culture, people or economy, and I'll answer with sources."
    ),
    "fr": (
        "Bienvenue ! Je suis Maarifa, votre guide dans Wikipédia en arabe sur l'Algérie. "
        "Posez votre question en arabe, en darija, en français ou en anglais sur l'histoire, "
        "la géographie, les villes, la culture, les personnalités ou l'économie, avec sources à l'appui."
    ),
    "es": (
        "¡Bienvenido! Soy Maarifa, tu guía en Wikipedia en árabe sobre Argelia. "
        "Pregunta en árabe, dariya, español, inglés o francés sobre historia, geografía, "
        "ciudades, cultura, personajes o economía, y te responderé con fuentes."
    ),
}
THANKS_BY_LANGUAGE = {
    "en": "You're welcome! Feel free to ask another question about Algeria.",
    "fr": "Avec plaisir ! N'hésitez pas à poser une autre question sur l'Algérie.",
    "es": "¡De nada! Pregunta lo que quieras sobre Argelia.",
}


def small_talk_reply(question: str) -> str | None:
    normalized = normalize_arabic(question)
    lowered = (question or "").lower()
    lowered_words = set(re.findall(r"[a-zà-ÿ]+", lowered))
    words = normalized.split()
    if len(words) > 6:
        return None
    language = detect_language(question)
    if any(greeting in normalized for greeting in ("السلام عليكم", "سلام", "مرحبا", "اهلا", "صباح الخير", "مساء الخير", "صحا", "لاباس", "كيف حالك", "كيف راك")):
        return GREETINGS_BY_LANGUAGE.get(language, GREETING_REPLY)
    if any(word in normalized for word in ("شكرا", "يعطيك الصحه", "بارك الله")):
        return THANKS_BY_LANGUAGE.get(language, THANKS_REPLY)
    if lowered_words & {"hello", "hi", "hey", "good"} or "good morning" in lowered or "good evening" in lowered:
        return GREETINGS_BY_LANGUAGE["en"]
    if lowered_words & {"bonjour", "salut", "bonsoir"}:
        return GREETINGS_BY_LANGUAGE["fr"]
    if lowered_words & {"hola"} or "buenos dias" in lowered or "buenas tardes" in lowered:
        return GREETINGS_BY_LANGUAGE["es"]
    if "thank you" in lowered or lowered_words & {"thanks"}:
        return THANKS_BY_LANGUAGE["en"]
    if "merci" in lowered:
        return THANKS_BY_LANGUAGE["fr"]
    if "gracias" in lowered:
        return THANKS_BY_LANGUAGE["es"]
    return None


class RagService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if settings.is_mock:
            self.embedder: HashEmbedder | BGEM3Embedder = HashEmbedder(dim=512)
            self.reranker: LinguisticReranker | BGEReranker | None = (
                LinguisticReranker() if settings.use_reranker else None
            )
            self.generator: MockGenerator | QwenGenerator = MockGenerator(settings.stream_delay_ms)
        else:
            self.embedder = BGEM3Embedder(settings.embedding_model, settings.device)
            self.reranker = (
                BGEReranker(settings.reranker_model, settings.device) if settings.use_reranker else None
            )
            self.generator = QwenGenerator(settings.llm_model, settings.device, settings.max_new_tokens)

        self.engine = RetrievalEngine(
            settings.index_dir,
            self.embedder,
            self.reranker,
            candidate_k=settings.candidate_k,
            top_k=settings.top_k,
        )
        if not settings.is_mock:
            self.warmup()

    def warmup(self) -> None:
        """Load every model once at startup (real mode only)."""
        load_started = time.perf_counter()
        if self.engine.vector_available:
            self.embedder._load()  # type: ignore[attr-defined]
        if self.reranker is not None and hasattr(self.reranker, "_load"):
            self.reranker._load()  # type: ignore[attr-defined]
        if hasattr(self.generator, "_load"):
            self.generator._load()  # type: ignore[attr-defined]
        logger.info("Real-mode models ready in %.1fs", time.perf_counter() - load_started)

    def describe(self) -> dict[str, Any]:
        settings = self.settings
        return {
            "mode": "mock" if settings.is_mock else "real",
            "mock": settings.is_mock,
            "models": {
                "embedding": settings.embedding_model if not settings.is_mock else "hash-ngram-512 (local fallback)",
                "reranker": (
                    "disabled"
                    if not settings.use_reranker
                    else (settings.reranker_model if not settings.is_mock else "linguistic (local fallback)")
                ),
                "generator": settings.llm_model if not settings.is_mock else "extractive (local fallback)",
            },
            "retrieval": {
                "default_mode": settings.default_retrieval_mode,
                "top_k": settings.top_k,
                "candidate_k": settings.candidate_k,
                "fusion": "reciprocal rank fusion (k=60)",
                "use_reranker": settings.use_reranker,
            },
            "index": self.engine.stats,
        }

    def stream_answer(
        self,
        question: str,
        history: Sequence[dict[str, Any]] | None = None,
        *,
        retrieval_mode: str | None = None,
    ) -> Iterator[dict[str, Any]]:
        started = time.perf_counter()
        history = list(history or [])
        mode = (retrieval_mode or self.settings.default_retrieval_mode).lower()
        if mode not in {"hybrid", "vector", "bm25"}:
            mode = "hybrid"

        reply = small_talk_reply(question)
        if reply is not None:
            yield {"type": "sources", "sources": [], "retrieval_mode": "smalltalk"}
            for piece in reply.split(" "):
                yield {"type": "token", "content": piece + " "}
            yield {
                "type": "done",
                "answer": reply,
                "sources": [],
                "rewritten_question": question,
                "retrieval_mode": "smalltalk",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            return

        standalone = self.generator.rewrite_question(question, history)
        if standalone.strip() != question.strip():
            yield {"type": "rewrite", "question": standalone}

        search_query = translate_to_arabic(standalone) or standalone
        results = self.engine.search(search_query, mode=mode, k=self.settings.top_k)
        sources = [self.engine.to_public_source(result, i) for i, result in enumerate(results, start=1)]
        yield {
            "type": "sources",
            "sources": sources,
            "retrieval_mode": mode,
            "vector_available": self.engine.vector_available,
        }
        yield {"type": "status", "stage": "generating"}

        parts: list[str] = []
        for token in self.generator.stream(question, standalone, sources, history):
            if not token:
                continue
            parts.append(token)
            yield {"type": "token", "content": token}

        answer = "".join(parts).strip()
        if not answer:
            answer = abstention_for(detect_language(question))
            yield {"type": "token", "content": answer}
        yield {
            "type": "done",
            "answer": answer,
            "sources": sources,
            "rewritten_question": standalone,
            "retrieval_mode": mode,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
