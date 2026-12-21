#!/usr/bin/env python3
"""Build the retrieval index (chunked passages, BM25 tokens and dense vectors)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.embeddings import BGEM3Embedder, HashEmbedder  # noqa: E402
from app.retrieval import build_index, load_articles  # noqa: E402


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    defaults = Settings.from_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--articles", type=Path, default=defaults.articles_path)
    parser.add_argument("--index-dir", type=Path, default=defaults.index_dir)
    parser.add_argument("--mode", choices=["mock", "real"], default="mock" if defaults.is_mock else "real")
    parser.add_argument("--chunk-size", type=int, default=defaults.chunk_size)
    parser.add_argument("--chunk-overlap", type=int, default=defaults.chunk_overlap)
    parser.add_argument("--embedding-model", default=defaults.embedding_model)
    parser.add_argument("--device", default=defaults.device)
    parser.add_argument("--limit-articles", type=int, default=0, help="Use only the first N articles (debugging)")
    args = parser.parse_args()

    articles = load_articles(args.articles)
    if args.limit_articles > 0:
        articles = articles[: args.limit_articles]
    if not articles:
        raise SystemExit(f"No articles found in {args.articles}")
    print(f"[index] {len(articles)} articles from {args.articles}", flush=True)

    if args.mode == "mock":
        embedder = HashEmbedder(dim=512)
        embedding_model = "hash-ngram-512"
    else:
        embedder = BGEM3Embedder(args.embedding_model, device=args.device)
        embedding_model = args.embedding_model

    manifest = build_index(
        articles,
        args.index_dir,
        embedder,
        chunk_size=args.chunk_size,
        overlap=args.chunk_overlap,
        embedding_model=embedding_model,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)
    print(f"[done] index written to {args.index_dir}", flush=True)


if __name__ == "__main__":
    main()
