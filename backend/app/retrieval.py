from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

from .arabic import content_terms, display_clean, normalize_arabic, tokenize, truncate
from .embeddings import BGEReranker, BGEM3Embedder, HashEmbedder, LinguisticReranker, cosine_search


logger = logging.getLogger(__name__)


def load_articles(articles_path: Path) -> list[dict[str, Any]]:
    if not articles_path.is_file():
        raise FileNotFoundError(
            f"Corpus not found at {articles_path}. Run `python scripts/collect_corpus.py` first."
        )
    payload = json.loads(articles_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        return payload.get("articles", [])
    return payload


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split text on whitespace into pieces no longer than max_chars."""
    pieces: list[str] = []
    current = ""
    for word in text.split():
        if len(word) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(word[i : i + max_chars] for i in range(0, len(word), max_chars))
            continue
        candidate = f"{current} {word}".strip()
        if len(candidate) > max_chars and current:
            pieces.append(current)
            current = word
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _text_units(text: str, max_chars: int) -> list[str]:
    units: list[str] = []
    for paragraph in re.split(r"\n+", display_clean(text)):
        paragraph = re.sub(r"\s+", " ", paragraph).strip()
        if not paragraph:
            continue
        if len(paragraph) <= max_chars:
            units.append(paragraph)
            continue
        for sentence in re.split(r"(?<=[.!؟?؛;])\s+", paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) <= max_chars:
                units.append(sentence)
            else:
                units.extend(_split_long(sentence, max_chars))
    return units


def chunk_text(text: str, max_chars: int = 700, overlap: int = 120) -> list[str]:
    """Paragraph-aware chunking with sentence overlap, bounded by max_chars."""
    if max_chars < 100:
        raise ValueError("chunk_size must be at least 100 characters")
    overlap = max(0, min(overlap, max_chars // 2))
    units = _text_units(text, max_chars)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for unit in units:
        added_len = len(unit) + (1 if current else 0)
        if current and current_len + added_len > max_chars:
            chunks.append("\n".join(current))
            tail: list[str] = []
            tail_len = 0
            if overlap:
                for previous in reversed(current):
                    candidate_len = tail_len + len(previous) + (1 if tail else 0)
                    if candidate_len <= overlap and candidate_len + len(unit) + 1 <= max_chars:
                        tail.insert(0, previous)
                        tail_len = candidate_len
                    else:
                        break
            current = tail
            current_len = tail_len
        current.append(unit)
        current_len += len(unit) + (1 if current_len else 0)

    if current:
        joined = "\n".join(current)
        if not chunks or joined != chunks[-1]:
            chunks.append(joined)
    return [c for c in chunks if len(c.strip()) >= 40]


def _raw_tokens(text: str) -> list[str]:
    return re.findall(r"[\w\u0600-\u06ff]+", (text or "").lower(), flags=re.UNICODE)


def build_chunks(articles: Sequence[dict[str, Any]], chunk_size: int = 700, overlap: int = 120) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    chunk_id = 0
    seen: set[str] = set()
    for article in articles:
        content = display_clean(article.get("content", ""))
        if len(content) < 80:
            continue
        title = display_clean(article.get("title", ""))
        url = article.get("url") or ""
        for position, text in enumerate(chunk_text(content, chunk_size, overlap)):
            fingerprint = hashlib.sha1(f"{title}:{normalize_arabic(text)}".encode("utf-8")).hexdigest()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            chunks.append(
                {
                    "id": chunk_id,
                    "article_id": article.get("pageid") or article.get("id") or url,
                    "title": title,
                    "url": url,
                    "thumbnail": article.get("thumbnail"),
                    "text": text,
                    "chunk_index": position,
                }
            )
            chunk_id += 1
    return chunks


def build_index(
    articles: Sequence[dict[str, Any]],
    index_dir: Path,
    embedder: HashEmbedder | BGEM3Embedder,
    *,
    chunk_size: int = 700,
    overlap: int = 120,
    embedding_model: str = "",
    title_weight: int = 2,
) -> dict[str, Any]:
    """Build and persist chunks, BM25 token streams and dense vectors."""
    index_dir = Path(index_dir)
    index_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    chunks = build_chunks(articles, chunk_size, overlap)
    if not chunks:
        raise ValueError("No chunks could be built from the corpus")

    bm25_tokens: list[list[str]] = []
    raw_tokens: list[list[str]] = []
    for chunk in chunks:
        title_tokens = tokenize(chunk["title"])
        bm25_tokens.append(title_tokens * title_weight + tokenize(chunk["text"]))
        raw_title = _raw_tokens(chunk["title"])
        raw_tokens.append(raw_title * title_weight + _raw_tokens(chunk["text"]))

    embed_inputs = [f"{chunk['title']}\n{chunk['text']}" for chunk in chunks]
    logger.info("Embedding %d chunks with %s", len(chunks), embedder.name)
    vectors = np.asarray(embedder.embed_documents(embed_inputs), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vectors = vectors / norms

    (index_dir / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    (index_dir / "bm25_tokens.json").write_text(json.dumps(bm25_tokens, ensure_ascii=False), encoding="utf-8")
    (index_dir / "bm25_raw_tokens.json").write_text(json.dumps(raw_tokens, ensure_ascii=False), encoding="utf-8")
    np.save(index_dir / "embeddings.npy", vectors)
    manifest = {
        "version": 1,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "article_count": len({c["article_id"] for c in chunks}),
        "chunk_count": len(chunks),
        "embedding_backend": embedder.name,
        "embedding_model": embedding_model or getattr(embedder, "model_name", embedder.name),
        "embedding_dim": int(vectors.shape[1]),
        "chunk_size": chunk_size,
        "chunk_overlap": overlap,
        "title_weight": title_weight,
        "build_seconds": round(time.perf_counter() - started, 2),
    }
    (index_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def rrf_fuse(ranked_lists: Sequence[Sequence[tuple[int, float]]], k: int = 60) -> dict[int, float]:
    fused: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank, (index, _score) in enumerate(ranked, start=1):
            fused[index] = fused.get(index, 0.0) + 1.0 / (k + rank)
    return fused


def make_snippet(text: str, query: str, limit: int = 300) -> str:
    terms = set(tokenize(query))
    if not terms:
        return truncate(text, limit)
    sentences = re.split(r"(?<=[.!؟?؛;])\s+|\n+", text)
    best = ""
    best_overlap = -1
    for i, sentence in enumerate(sentences):
        overlap = len(terms & set(tokenize(sentence)))
        if overlap > best_overlap:
            best_overlap = overlap
            best = sentence
    if best_overlap <= 0:
        return truncate(text, limit)
    best = best.strip()
    if len(best) <= limit:
        return best
    # Center the excerpt on the first matching word for long sentences.
    words = best.split()
    best_word = 0
    for i, word in enumerate(words):
        if terms & set(tokenize(word)):
            best_word = i
            break
    start = max(0, best_word - 12)
    return truncate(" ".join(words[start:]), limit)


class RetrievalEngine:
    """Hybrid Arabic retriever: normalized BM25 + dense vectors + RRF + reranking."""

    def __init__(
        self,
        index_dir: Path,
        embedder: HashEmbedder | BGEM3Embedder,
        reranker: LinguisticReranker | BGEReranker | None = None,
        *,
        candidate_k: int = 20,
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> None:
        self.index_dir = Path(index_dir)
        self.embedder = embedder
        self.reranker = reranker
        self.candidate_k = candidate_k
        self.top_k = top_k
        self.rrf_k = rrf_k
        self.chunks: list[dict[str, Any]] = []
        self.vectors = np.zeros((0, 0), dtype=np.float32)
        self.manifest: dict[str, Any] = {}
        self.vector_available = False
        self.bm25_normalized: BM25Okapi | None = None
        self.bm25_raw: BM25Okapi | None = None
        self._lead_chunks: dict[Any, int] = {}
        self._load()

    def _load(self) -> None:
        manifest_path = self.index_dir / "manifest.json"
        if not manifest_path.is_file():
            raise FileNotFoundError(
                f"Index not found at {self.index_dir}. Run `python scripts/build_index.py` first."
            )
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.chunks = json.loads((self.index_dir / "chunks.json").read_text(encoding="utf-8"))
        self._lead_chunks = {}
        for index, chunk in enumerate(self.chunks):
            article_id = chunk["article_id"]
            if chunk.get("chunk_index", 0) == 0 and article_id not in self._lead_chunks:
                self._lead_chunks[article_id] = index
        normalized_tokens = json.loads((self.index_dir / "bm25_tokens.json").read_text(encoding="utf-8"))
        self.bm25_normalized = BM25Okapi(normalized_tokens, k1=1.5, b=0.75)

        # The raw BM25 baseline is built in memory from chunk text when requested
        # for evaluation; it deliberately skips all Arabic normalization.
        self.bm25_raw = None
        raw_path = self.index_dir / "bm25_raw_tokens.json"
        if raw_path.is_file():
            raw_tokens = json.loads(raw_path.read_text(encoding="utf-8"))
            self.bm25_raw = BM25Okapi(raw_tokens, k1=1.5, b=0.75)

        vectors = np.load(self.index_dir / "embeddings.npy")
        expected_dim = getattr(self.embedder, "dim", None)
        compatible = (
            self.manifest.get("embedding_backend") == self.embedder.name
            and vectors.ndim == 2
            and int(vectors.shape[0]) == len(self.chunks)
            and (expected_dim is None or vectors.shape[1] == expected_dim)
        )
        if compatible:
            self.vectors = vectors.astype(np.float32)
        else:
            self.vectors = np.zeros((0, 0), dtype=np.float32)
        self.vector_available = compatible
        if not compatible:
            logger.warning(
                "Vector index (backend '%s', dim %s) does not match active embedder '%s'; using BM25 only. "
                "Rebuild the index with scripts/build_index.py.",
                self.manifest.get("embedding_backend"),
                self.manifest.get("embedding_dim"),
                self.embedder.name,
            )

    @property
    def stats(self) -> dict[str, Any]:
        return {
            "articles": len({c["article_id"] for c in self.chunks}),
            "chunks": len(self.chunks),
            "embedding_backend": self.manifest.get("embedding_backend"),
            "embedding_dim": self.manifest.get("embedding_dim"),
            "vector_available": self.vector_available,
            "built_at": self.manifest.get("created_at"),
        }

    def _ensure_raw_bm25(self) -> BM25Okapi:
        if self.bm25_raw is None:
            raw_tokens = []
            for chunk in self.chunks:
                title_tokens = _raw_tokens(chunk["title"])
                raw_tokens.append(title_tokens * 2 + _raw_tokens(chunk["text"]))
            self.bm25_raw = BM25Okapi(raw_tokens, k1=1.5, b=0.75)
        return self.bm25_raw

    @staticmethod
    def _top_bm25(bm25: BM25Okapi, tokens: list[str], limit: int) -> list[tuple[int, float]]:
        if not tokens or bm25.corpus_size == 0:
            return []
        scores = bm25.get_scores(tokens)
        candidates = [(i, float(s)) for i, s in enumerate(scores) if s > 0]
        candidates.sort(key=lambda pair: (-pair[1], pair[0]))
        return candidates[:limit]

    def _bm25_search(self, query: str, limit: int, *, normalize: bool = True, raw: bool = False) -> list[tuple[int, float]]:
        if raw:
            return self._top_bm25(self._ensure_raw_bm25(), _raw_tokens(query), limit)
        tokens = tokenize(query) if normalize else [t for t in normalize_arabic(query).split() if t]
        assert self.bm25_normalized is not None
        return self._top_bm25(self.bm25_normalized, tokens, limit)

    def _vector_search(self, query: str, limit: int) -> list[tuple[int, float]]:
        if not self.vector_available:
            return []
        query_vector = self.embedder.embed_query(query)
        results = cosine_search(query_vector, self.vectors, limit)
        return [(i, s) for i, s in results if s > 0]

    @staticmethod
    def _cap_per_article(
        ranked: Sequence[tuple[int, float]],
        chunks: Sequence[dict[str, Any]],
        limit: int,
        per_article: int = 2,
        lead_chunks: dict[Any, int] | None = None,
    ) -> list[tuple[int, float]]:
        selected: list[tuple[int, float]] = []
        seen_indices: set[int] = set()
        counts: dict[Any, int] = {}
        for index, score in ranked:
            article_id = chunks[index]["article_id"]
            if counts.get(article_id, 0) >= per_article:
                continue
            counts[article_id] = counts.get(article_id, 0) + 1
            selected.append((index, score))
            seen_indices.add(index)
            if len(selected) >= limit:
                break
        if per_article >= 2 and lead_chunks:
            # Make sure the lead passage of every represented article is visible to the
            # reranker; it is usually the definitional passage for "who/what is" questions.
            represented: list[Any] = []
            for index, _ in selected:
                article_id = chunks[index]["article_id"]
                if article_id not in represented:
                    represented.append(article_id)
            for article_id in represented:
                lead = lead_chunks.get(article_id)
                if lead is None or lead in seen_indices:
                    continue
                same_article = [(i, s) for i, s in selected if chunks[i]["article_id"] == article_id]
                if len(same_article) >= per_article:
                    drop_index = next((i for i, _ in reversed(same_article) if i != lead), None)
                    if drop_index is None:
                        continue
                    selected = [(i, s) for i, s in selected if i != drop_index]
                    seen_indices.discard(drop_index)
                    counts[article_id] -= 1
                if len(selected) < limit:
                    selected.append((lead, 0.0))
                    seen_indices.add(lead)
                    counts[article_id] = counts.get(article_id, 0) + 1
        return selected

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        k: int | None = None,
        rerank: bool | None = None,
        **_: Any,
    ) -> list[dict[str, Any]]:
        """Search the index.

        mode: "hybrid" | "vector" | "bm25" | "bm25_raw"
        rerank: override whether the configured reranker is applied.
        Results are collapsed to one passage per article so the top-k sources are
        distinct Wikipedia articles (also the right unit for Recall@k / MRR).
        """
        query = (query or "").strip()
        if not query:
            return []
        k = k or self.top_k
        candidate_k = max(self.candidate_k, k)
        pool_k = max(candidate_k * 4, 60)
        mode = mode.lower()
        should_rerank = (self.reranker is not None) if rerank is None else bool(rerank and self.reranker is not None)

        bm25_results: list[tuple[int, float]] = []
        vector_results: list[tuple[int, float]] = []
        bm25_raw_results: list[tuple[int, float]] = []

        cap = lambda ranked: self._cap_per_article(  # noqa: E731
            ranked, self.chunks, candidate_k, lead_chunks=self._lead_chunks
        )
        if mode == "bm25_raw":
            bm25_raw_results = self._bm25_search(query, pool_k, raw=True)
            ranked = cap(bm25_raw_results)
            score_name = "bm25_raw"
        elif mode == "bm25":
            bm25_results = self._bm25_search(query, pool_k, normalize=True)
            ranked = cap(bm25_results)
            score_name = "bm25"
        elif mode == "vector":
            vector_results = self._vector_search(query, pool_k)
            ranked = cap(vector_results)
            score_name = "vector"
        elif mode == "hybrid":
            bm25_results = self._bm25_search(query, pool_k, normalize=True)
            vector_results = self._vector_search(query, pool_k) if self.vector_available else []
            rrf = rrf_fuse([bm25_results, vector_results], k=self.rrf_k)
            fused = sorted(rrf.items(), key=lambda pair: (-pair[1], pair[0]))
            ranked = cap(fused)
            score_name = "rrf"
        else:
            raise ValueError(f"Unknown retrieval mode: {mode}")

        bm25_scores = dict(bm25_results)
        vector_scores = dict(vector_results)
        raw_scores = dict(bm25_raw_results)
        rrf_scores = rrf_fuse([bm25_results, vector_results], k=self.rrf_k) if mode == "hybrid" else {}
        bm25_rank = {idx: rank for rank, (idx, _) in enumerate(bm25_results, start=1)}
        vector_rank = {idx: rank for rank, (idx, _) in enumerate(vector_results, start=1)}

        candidates: list[dict[str, Any]] = []
        for idx, primary_score in ranked:
            chunk = self.chunks[idx]
            candidates.append(
                {
                    "index": idx,
                    "chunk_id": chunk["id"],
                    "article_id": chunk["article_id"],
                    "title": chunk["title"],
                    "url": chunk["url"],
                    "thumbnail": chunk.get("thumbnail"),
                    "text": chunk["text"],
                    "snippet": make_snippet(chunk["text"], query),
                    "chunk_index": chunk.get("chunk_index", 0),
                    "score": float(primary_score),
                    "scores": {
                        "primary": float(primary_score),
                        "primary_name": score_name,
                        "bm25": round(bm25_scores.get(idx, 0.0), 6),
                        "bm25_raw": round(raw_scores.get(idx, 0.0), 6),
                        "vector": round(vector_scores.get(idx, 0.0), 6),
                        "rrf": round(rrf_scores.get(idx, 0.0), 6) if mode == "hybrid" else 0.0,
                        "bm25_rank": bm25_rank.get(idx),
                        "vector_rank": vector_rank.get(idx),
                        "rerank": None,
                    },
                }
            )

        if should_rerank and candidates:
            reranked = self.reranker.score(query, candidates)  # type: ignore[union-attr]
            for candidate, rerank_score in zip(candidates, reranked):
                candidate["scores"]["rerank"] = float(rerank_score)
            candidates.sort(key=lambda c: (-c["scores"]["rerank"], -c["scores"]["rrf"], c["index"]))
            for candidate in candidates:
                candidate["score"] = candidate["scores"]["rerank"]

        unique: list[dict[str, Any]] = []
        seen_articles: set[Any] = set()
        for candidate in candidates:
            if candidate["article_id"] in seen_articles:
                continue
            seen_articles.add(candidate["article_id"])
            unique.append(candidate)
            if len(unique) >= k:
                break
        return unique

    def to_public_source(self, result: dict[str, Any], number: int) -> dict[str, Any]:
        return {
            "number": number,
            "chunk_id": result["chunk_id"],
            "article_id": result["article_id"],
            "title": result["title"],
            "url": result["url"],
            "thumbnail": result.get("thumbnail"),
            "snippet": result["snippet"],
            "text": result["text"],
            "score": round(float(result["score"]), 6),
            "chunk_index": result.get("chunk_index", 0),
        }
