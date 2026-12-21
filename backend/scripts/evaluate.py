#!/usr/bin/env python3
"""Evaluate retrieval methods on the hand-curated Algeria question set.

Methods compared (all at k=5):
  1. bm25_raw     - Okapi BM25 on raw, un-normalized tokens (baseline)
  2. bm25         - BM25 on Arabic-normalized + light-stemmed tokens
  3. vector       - dense embedding cosine similarity
  4. hybrid       - BM25 + vector fused with Reciprocal Rank Fusion (RRF, k=60)
  5. hybrid+rerank - RRF candidates reranked with the active reranker

Metrics: Recall@1, Recall@5 and MRR (Mean Reciprocal Rank). A retrieved
passage is considered correct when its article title matches the question's
target article (or one of its declared aliases) after Arabic normalization.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.arabic import normalize_arabic  # noqa: E402
from app.config import Settings  # noqa: E402
from app.embeddings import BGEReranker, BGEM3Embedder, HashEmbedder, LinguisticReranker  # noqa: E402
from app.retrieval import RetrievalEngine  # noqa: E402


METHODS: list[dict[str, Any]] = [
    {"key": "bm25_raw", "label": "BM25 خام (بدون تطبيع)", "mode": "bm25_raw", "rerank": False},
    {"key": "bm25", "label": "BM25 عربي مُطبَّع", "mode": "bm25", "rerank": False},
    {"key": "vector", "label": "بحث متجهي (تضمين)", "mode": "vector", "rerank": False},
    {"key": "hybrid", "label": "هجين RRF", "mode": "hybrid", "rerank": False},
    {"key": "hybrid_rerank", "label": "هجين RRF + إعادة ترتيب", "mode": "hybrid", "rerank": True},
]


def load_questions(path: Path) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid JSON on line {line_no} of {path}: {exc}") from exc
        if not item.get("question") or not item.get("article"):
            raise SystemExit(f"Question on line {line_no} is missing 'question' or 'article'")
        item.setdefault("aliases", [])
        item.setdefault("dialect", "msa")
        item.setdefault("category", "general")
        questions.append(item)
    return questions


def title_keys(title: str) -> set[str]:
    return {normalize_arabic(title).strip()}


def target_keys(question: dict[str, Any]) -> set[str]:
    keys = title_keys(question["article"])
    for alias in question.get("aliases", []):
        keys |= title_keys(alias)
    return keys


def find_rank(results: list[dict[str, Any]], keys: set[str]) -> int | None:
    for rank, result in enumerate(results, start=1):
        if normalize_arabic(result.get("title", "")).strip() in keys:
            return rank
    return None


def aggregate(rows: list[dict[str, Any]], method_key: str) -> dict[str, float]:
    ranks = [row["methods"][method_key]["rank"] for row in rows]
    total = len(rows)
    if not total:
        return {"recall@1": 0.0, "recall@5": 0.0, "mrr": 0.0}
    recall1 = sum(1 for r in ranks if r == 1) / total
    recall5 = sum(1 for r in ranks if r is not None and r <= 5) / total
    mrr = sum((1.0 / r) for r in ranks if r is not None and r <= 5) / total
    return {"recall@1": recall1, "recall@5": recall5, "mrr": mrr}


def pct(value: float) -> str:
    return f"{100.0 * value:.1f}%"


def render_markdown(
    results: dict[str, Any],
) -> str:
    meta = results["meta"]
    rows = results["questions"]
    lines: list[str] = []
    lines.append("# نتائج تقييم الاسترجاع — أسئلة عن الجزائر من ويكيبيديا العربية")
    lines.append("")
    lines.append(f"- تاريخ التقييم: {meta['evaluated_at']}")
    lines.append(f"- عدد الأسئلة: **{meta['question_count']}** (فصحى: {meta['msa_count']}، دارجة: {meta['darja_count']})")
    lines.append(f"- عدد المقالات في الفهرس: {meta['corpus_articles']} — عدد المقاطع: {meta['chunks']}")
    lines.append(f"- نموذج التضمين: `{meta['embedding_backend']}` (بُعد {meta['embedding_dim']})")
    lines.append(f"- أداة إعادة الترتيب: `{meta['reranker']}`")
    lines.append(f"- الفهرس: `{meta['index_dir']}` (بُني في {meta['index_created_at']})")
    if meta.get("missing_targets"):
        lines.append("")
        lines.append(f"> تحذير: {len(meta['missing_targets'])} هدف غير موجود في الفهرس: "
                     + "، ".join(meta["missing_targets"]))
    lines.append("")
    lines.append("## النتائج الإجمالية (k = 5)")
    lines.append("")
    lines.append("| الطريقة | Recall@1 | Recall@5 | MRR |")
    lines.append("| --- | ---: | ---: | ---: |")
    for method in METHODS:
        scores = results["overall"][method["key"]]
        lines.append(
            f"| {method['label']} | {pct(scores['recall@1'])} | {pct(scores['recall@5'])} | {scores['mrr']:.3f} |"
        )
    lines.append("")
    lines.append("## تفصيل حسب اللهجة (Recall@5 / MRR)")
    lines.append("")
    lines.append("| الطريقة | فصحى Recall@5 | فصحى MRR | دارجة Recall@5 | دارجة MRR |")
    lines.append("| --- | ---: | ---: | ---: | ---: |")
    for method in METHODS:
        key = method["key"]
        msa = results["by_dialect"]["msa"][key]
        darja = results["by_dialect"]["darja"][key]
        lines.append(
            f"| {method['label']} | {pct(msa['recall@5'])} | {msa['mrr']:.3f} | "
            f"{pct(darja['recall@5'])} | {darja['mrr']:.3f} |"
        )
    lines.append("")
    lines.append("## تفصيل حسب الفئة (Recall@5 للطريقة الهجينة مع إعادة الترتيب)")
    lines.append("")
    lines.append("| الفئة | عدد الأسئلة | Recall@5 | MRR |")
    lines.append("| --- | ---: | ---: | ---: |")
    for category, scores in results["by_category"].items():
        lines.append(
            f"| {category} | {results['category_counts'][category]} | "
            f"{pct(scores['hybrid_rerank']['recall@5'])} | {scores['hybrid_rerank']['mrr']:.3f} |"
        )
    lines.append("")
    lines.append("## ملاحظات منهجية")
    lines.append("")
    lines.append("- المطابقة تعتبر النتيجة صحيحة إذا كان عنوان المقالة المسترجعة هو عنوان المقالة الهدف "
                 "(أو أحد أسمائه البديلة المعلنة) بعد تطبيع عربي موحّد.")
    lines.append("- Recall@5 = نسبة الأسئلة التي ظهرت فيها المقالة الهدف ضمن أعلى 5 مقاطع؛ "
                 "MRR = متوسط مقلوب رتبة أول مقطع صحيح (0 إذا لم يظهر ضمن أعلى 5).")
    lines.append("- في وضع `mock` يعمل التضمين بخوارزمية Hash محلية (512 بُعد) وإعادة الترتيب بمُعيد ترتيب "
                 "لغوي، بينما يستخدم وضع `real` نموذجي `BAAI/bge-m3` و`BAAI/bge-reranker-v2-m3`. "
                 "أعد تشغيل هذا السكربت بعد بناء فهرس `real` للحصول على أرقام النماذج الحقيقية.")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    defaults = Settings.from_env()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--questions", type=Path, default=defaults.data_dir / "eval" / "questions.jsonl")
    parser.add_argument("--index-dir", type=Path, default=defaults.index_dir)
    parser.add_argument("--output-dir", type=Path, default=defaults.data_dir / "eval")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock" if defaults.is_mock else "real")
    parser.add_argument("--embedding-model", default=defaults.embedding_model)
    parser.add_argument("--reranker-model", default=defaults.reranker_model)
    parser.add_argument("--device", default=defaults.device)
    parser.add_argument("--top-k", type=int, default=defaults.top_k)
    parser.add_argument("--candidate-k", type=int, default=defaults.candidate_k)
    parser.add_argument("--limit", type=int, default=0, help="Evaluate only the first N questions")
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()

    questions = load_questions(args.questions)
    if args.limit > 0:
        questions = questions[: args.limit]
    if not questions:
        raise SystemExit(f"No questions found in {args.questions}")

    if args.mode == "mock":
        embedder = HashEmbedder(dim=512)
        reranker = LinguisticReranker()
    else:
        embedder = BGEM3Embedder(args.embedding_model, device=args.device)
        reranker = BGEReranker(args.reranker_model, device=args.device)

    engine = RetrievalEngine(
        args.index_dir,
        embedder,
        reranker,
        candidate_k=args.candidate_k,
        top_k=args.top_k,
    )
    if not engine.vector_available:
        raise SystemExit(
            f"The index at {args.index_dir} was built with '{engine.manifest.get('embedding_backend')}' "
            f"but the active embedder is '{embedder.name}'. Rebuild it with scripts/build_index.py --mode {args.mode}."
        )

    index_titles = {normalize_arabic(chunk["title"]).strip() for chunk in engine.chunks}
    missing_targets = sorted(
        {
            q["article"]
            for q in questions
            if title_keys(q["article"]).isdisjoint(index_titles)
        }
    )
    if missing_targets:
        print(f"[warn] {len(missing_targets)} target article(s) not in index: {missing_targets}", flush=True)

    started = time.perf_counter()
    detail_rows: list[dict[str, Any]] = []
    for number, question in enumerate(questions, start=1):
        keys = target_keys(question)
        method_results: dict[str, Any] = {}
        for method in METHODS:
            if method["key"] == "hybrid_rerank" and reranker is None:
                ranks_result = engine.search(question["question"], mode="hybrid", k=args.top_k, rerank=False)
            else:
                ranks_result = engine.search(
                    question["question"],
                    mode=method["mode"],
                    k=args.top_k,
                    rerank=method["rerank"],
                )
            rank = find_rank(ranks_result, keys)
            method_results[method["key"]] = {
                "rank": rank,
                "top5": [r["title"] for r in ranks_result],
            }
        detail_rows.append(
            {
                "id": question["id"],
                "question": question["question"],
                "target": question["article"],
                "aliases": question.get("aliases", []),
                "category": question.get("category", "general"),
                "dialect": question.get("dialect", "msa"),
                "methods": method_results,
            }
        )
        if number % 20 == 0 or number == len(questions):
            print(f"[eval] {number}/{len(questions)} questions", flush=True)

    overall = {m["key"]: aggregate(detail_rows, m["key"]) for m in METHODS}
    by_dialect: dict[str, dict[str, dict[str, float]]] = {}
    for dialect in ("msa", "darja"):
        subset = [row for row in detail_rows if row["dialect"] == dialect]
        by_dialect[dialect] = {m["key"]: aggregate(subset, m["key"]) for m in METHODS}

    categories = sorted({row["category"] for row in detail_rows})
    by_category: dict[str, dict[str, dict[str, float]]] = {}
    category_counts: dict[str, int] = {}
    for category in categories:
        subset = [row for row in detail_rows if row["category"] == category]
        category_counts[category] = len(subset)
        by_category[category] = {m["key"]: aggregate(subset, m["key"]) for m in METHODS}

    manifest = engine.manifest
    results = {
        "meta": {
            "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "question_count": len(detail_rows),
            "msa_count": sum(1 for row in detail_rows if row["dialect"] == "msa"),
            "darja_count": sum(1 for row in detail_rows if row["dialect"] == "darja"),
            "corpus_articles": len({chunk["article_id"] for chunk in engine.chunks}),
            "chunks": len(engine.chunks),
            "embedding_backend": manifest.get("embedding_backend"),
            "embedding_model": manifest.get("embedding_model"),
            "embedding_dim": manifest.get("embedding_dim"),
            "reranker": getattr(reranker, "name", None) if reranker is not None else None,
            "index_dir": str(args.index_dir),
            "index_created_at": manifest.get("created_at"),
            "top_k": args.top_k,
            "candidate_k": args.candidate_k,
            "missing_targets": missing_targets,
            "elapsed_seconds": round(time.perf_counter() - started, 2),
        },
        "overall": overall,
        "by_dialect": by_dialect,
        "by_category": by_category,
        "category_counts": category_counts,
        "questions": detail_rows,
    }

    print("\n=== Overall (k=5) ===")
    for method in METHODS:
        scores = overall[method["key"]]
        print(
            f"{method['label']:<32} R@1={pct(scores['recall@1']):>6}  "
            f"R@5={pct(scores['recall@5']):>6}  MRR={scores['mrr']:.3f}"
        )

    if not args.no_save:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        results_path = args.output_dir / "results.json"
        markdown_path = args.output_dir / "results.md"
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        markdown_path.write_text(render_markdown(results), encoding="utf-8")
        print(f"\n[done] wrote {results_path}")
        print(f"[done] wrote {markdown_path}")


if __name__ == "__main__":
    main()
