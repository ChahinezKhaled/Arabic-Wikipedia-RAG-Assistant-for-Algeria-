from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.embeddings import HashEmbedder
from app.main import create_app
from app.retrieval import build_index

SAMPLE_ARTICLES: list[dict[str, Any]] = [
    {
        "pageid": 1,
        "title": "الجزائر (مدينة)",
        "url": "https://ar.wikipedia.org/wiki/الجزائر_(مدينة)",
        "content": (
            "مدينة الجزائر هي عاصمة الجزائر وأكبر مدنها.\n"
            "تقع على ساحل البحر الأبيض المتوسط في الشمال.\n"
            "بلغ عدد سكان المدينة نحو 3 ملايين نسمة، وتُعدّ مركزاً سياسياً واقتصادياً مهماً."
        ),
    },
    {
        "pageid": 2,
        "title": "ثورة التحرير الجزائرية",
        "url": "https://ar.wikipedia.org/wiki/ثورة_التحرير_الجزائرية",
        "content": (
            "اندلعت ثورة التحرير الجزائرية في 1 نوفمبر 1954 ضد الاستعمار الفرنسي.\n"
            "استمرت الثورة حتى استقلال الجزائر في 5 يوليو 1962 بعد اتفاقيات إيفيان."
        ),
    },
    {
        "pageid": 3,
        "title": "عبد القادر الجزائري",
        "url": "https://ar.wikipedia.org/wiki/عبد_القادر_الجزائري",
        "content": (
            "الأمير عبد القادر الجزائري قائد ومجاهد جزائري ولد عام 1808.\n"
            "قاد المقاومة الشعبية ضد الاحتلال الفرنسي وأسس دولة حديثة في الغرب الجزائري."
        ),
    },
    {
        "pageid": 4,
        "title": "المطبخ الجزائري",
        "url": "https://ar.wikipedia.org/wiki/مطبخ_جزائري",
        "content": (
            "المطبخ الجزائري متنوع وغني بالأطباق التقليدية.\n"
            "من أشهر أطباقه الكسكس والشخشوخة والرشتة، ويعتمد كثيراً على الخضر واللحوم والتوابل."
        ),
    },
    {
        "pageid": 5,
        "title": "تيمقاد",
        "url": "https://ar.wikipedia.org/wiki/تيمقاد",
        "content": (
            "تقع مدينة تيمقاد الأثرية في ولاية باتنة شمال شرق الجزائر.\n"
            "أسسها الرومان عام 100 ميلادي، وهي مسجلة في قائمة التراث العالمي."
        ),
    },
    {
        "pageid": 6,
        "title": "سوناطراك",
        "url": "https://ar.wikipedia.org/wiki/سوناطراك",
        "content": (
            "سوناطراك هي الشركة الوطنية للنفط والغاز في الجزائر.\n"
            "تلعب دوراً كبيراً في اقتصاد الجزائر باعتبارها المصدر الرئيسي لعائدات البلاد."
        ),
    },
]


def parse_sse(text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in text.split("\n\n"):
        block = block.strip()
        if not block.startswith("data:"):
            continue
        payload = block[len("data:") :].strip()
        if payload:
            events.append(json.loads(payload))
    return events


@pytest.fixture(scope="session")
def sample_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    index_dir = tmp_path_factory.mktemp("index")
    build_index(SAMPLE_ARTICLES, index_dir, HashEmbedder(dim=512), chunk_size=400, overlap=60)
    return index_dir


@pytest.fixture()
def client(tmp_path: Path, sample_index: Path) -> Iterator[TestClient]:
    settings = Settings(
        mode="mock",
        data_dir=tmp_path,
        database_path=tmp_path / "chat.db",
        articles_path=tmp_path / "articles.json",
        index_dir=sample_index,
        stream_delay_ms=0,
        top_k=4,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def stream_chat(
    client: TestClient,
    question: str,
    *,
    conversation_id: str | None = None,
    retrieval_mode: str | None = None,
) -> list[dict[str, Any]]:
    payload: dict[str, Any] = {"question": question}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    if retrieval_mode:
        payload["retrieval_mode"] = retrieval_mode
    response = client.post("/api/chat/stream", json=payload)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)
