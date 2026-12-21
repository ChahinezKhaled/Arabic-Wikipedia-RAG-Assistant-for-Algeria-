from __future__ import annotations

from fastapi.testclient import TestClient

from app.generation import ABSTENTION_AR, ABSTENTION_BY_LANGUAGE

from tests.conftest import stream_chat


def test_health_and_meta(client: TestClient) -> None:
    health = client.get("/api/health").json()
    assert health == {"status": "ok", "mode": "mock"}

    meta = client.get("/api/meta").json()
    assert meta["mode"] == "mock"
    assert len(meta["suggestions"]) >= 6
    assert meta["index"]["chunks"] >= 6
    assert meta["index"]["vector_available"] is True


def test_chat_stream_persists_answer_sources_and_feedback(client: TestClient) -> None:
    events = stream_chat(client, "ما هي عاصمة الجزائر؟")
    kinds = [event["type"] for event in events]
    assert kinds[0] == "conversation"
    assert "sources" in kinds and "token" in kinds and kinds[-1] == "done"

    sources_event = next(event for event in events if event["type"] == "sources")
    assert sources_event["sources"][0]["title"] == "الجزائر (مدينة)"
    assert all(source["url"].startswith("https://ar.wikipedia.org/") for source in sources_event["sources"])

    done = events[-1]
    assert "عاصمة" in done["answer"]
    assert "[1]" in done["answer"]
    assert done["conversation_id"]
    assert done["message_id"]
    assert done["latency_ms"] >= 0

    assert not done["answer"].startswith(ABSTENTION_AR)
    feedback = client.post(f"/api/messages/{done['message_id']}/feedback", json={"rating": 1})
    assert feedback.status_code == 200
    assert feedback.json()["rating"] == 1
    assert feedback.json()["likes"] == 1

    conversations = client.get("/api/conversations").json()["items"]
    assert len(conversations) == 1
    conversation_id = conversations[0]["id"]
    assert conversations[0]["message_count"] == 2

    detail = client.get(f"/api/conversations/{conversation_id}").json()
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["sources"][0]["title"] == "الجزائر (مدينة)"
    assert detail["messages"][1]["user_rating"] == 1

    deleted = client.delete(f"/api/conversations/{conversation_id}")
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
    assert client.get(f"/api/conversations/{conversation_id}").status_code == 404


def test_followup_question_is_rewritten_and_keeps_conversation(client: TestClient) -> None:
    first = stream_chat(client, "ما هي عاصمة الجزائر؟")
    conversation_id = first[0]["conversation"]["id"]

    second = stream_chat(client, "ومتى تأسست؟", conversation_id=conversation_id)
    rewrite = next((event for event in second if event["type"] == "rewrite"), None)
    assert rewrite is not None
    assert "عاصمة الجزائر" in rewrite["question"]
    done = second[-1]
    assert done["type"] == "done"
    assert done["conversation_id"] == conversation_id
    assert "عاصمة الجزائر" in done["rewritten_question"]
    assert len(client.get(f"/api/conversations/{conversation_id}").json()["messages"]) == 4


def test_abstains_when_context_does_not_support_question(client: TestClient) -> None:
    events = stream_chat(client, "ما هي عاصمة اليابان؟")
    done = events[-1]
    assert done["type"] == "done"
    assert done["answer"] == ABSTENTION_AR


def test_smalltalk_skips_retrieval(client: TestClient) -> None:
    events = stream_chat(client, "السلام عليكم")
    sources = next(event for event in events if event["type"] == "sources")
    assert sources["sources"] == []
    assert sources["retrieval_mode"] == "smalltalk"
    assert "معرفة" in events[-1]["answer"]


def test_english_and_french_questions_are_supported(client: TestClient) -> None:
    english = stream_chat(client, "What is the capital of Algeria?")
    assert english[-1]["type"] == "done"
    assert english[-1]["sources"][0]["title"] == "الجزائر (مدينة)"
    assert english[-1]["answer"].startswith("According to the retrieved Arabic Wikipedia passages:")
    assert english[-1]["answer"] != ABSTENTION_BY_LANGUAGE["en"]

    french = stream_chat(client, "Quand l'Algérie a-t-elle obtenu son indépendance ?")
    assert french[-1]["sources"][0]["title"] == "ثورة التحرير الجزائرية"
    assert french[-1]["answer"].startswith("D'après les passages récupérés de Wikipédia en arabe :")

    bio = stream_chat(client, "Who is Emir Abdelkader?")
    assert bio[-1]["sources"][0]["title"] == "عبد القادر الجزائري"

    unsupported = stream_chat(client, "What is the capital of Japan?")
    assert unsupported[-1]["answer"] == ABSTENTION_BY_LANGUAGE["en"]


def test_english_smalltalk_skips_retrieval(client: TestClient) -> None:
    events = stream_chat(client, "Hello")
    sources = next(event for event in events if event["type"] == "sources")
    assert sources["retrieval_mode"] == "smalltalk"
    assert sources["sources"] == []
    assert "Maarifa" in events[-1]["answer"]


def test_app_error_shapes(client: TestClient) -> None:
    assert client.get("/api/conversations/missing").status_code == 404
    assert client.delete("/api/conversations/missing").status_code == 404
    assert client.post("/api/messages/missing/feedback", json={"rating": 1}).status_code == 404
    assert client.post("/api/chat/stream", json={"question": "أ"}).status_code == 422
    assert client.post("/api/chat/stream", json={"question": "سؤال عن الجزائر", "conversation_id": "nope"}).status_code == 404
    assert client.post("/api/messages/x/feedback", json={"rating": 2}).status_code == 422
    assert client.post("/api/conversations", json={"title": "جلسة تجريبية"}).status_code == 201
