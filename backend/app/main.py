from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Iterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import PROJECT_DIR, Settings, get_settings
from .database import Database
from .rag import RagService
from .schemas import ChatRequest, ConversationCreate, FeedbackRequest


logger = logging.getLogger(__name__)

SUGGESTIONS: list[dict[str, str]] = [
    {
        "id": "capital",
        "category": "جغرافيا",
        "question": "ما هي عاصمة الجزائر؟",
        "hint": "المدينة، الموقع والسكان",
    },
    {
        "id": "independence",
        "category": "تاريخ",
        "question": "متى استقلت الجزائر عن فرنسا؟",
        "hint": "من الثورة إلى 5 يوليو 1962",
    },
    {
        "id": "emir",
        "category": "شخصيات",
        "question": "من هو الأمير عبد القادر؟",
        "hint": "مؤسس الدولة الجزائرية الحديثة",
    },
    {
        "id": "food",
        "category": "ثقافة",
        "question": "ما هي أشهر الأطباق في المطبخ الجزائري؟",
        "hint": "من الكسكس إلى الشخشوخة",
    },
    {
        "id": "timgad",
        "category": "آثار",
        "question": "أين تقع مدينة تيمقاد الأثرية؟",
        "hint": "مدينة رومانية في الأوراس",
    },
    {
        "id": "sonatrach",
        "category": "اقتصاد",
        "question": "ما هو دور سوناطراك في اقتصاد الجزائر؟",
        "hint": "النفط والغاز والريع",
    },
    {
        "id": "revolution",
        "category": "تاريخ",
        "question": "ما هي أهم محطات الثورة التحريرية؟",
        "hint": "ثورة أول نوفمبر 1954",
    },
    {
        "id": "cities",
        "category": "مدن",
        "question": "ما هي ثاني أكبر مدينة في الجزائر؟",
        "hint": "بعد العاصمة: وهران، قسنطينة…",
    },
]


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"


def _next_event(iterator: Iterator[dict[str, Any]]) -> tuple[dict[str, Any] | None, bool]:
    try:
        return next(iterator), False
    except StopIteration:
        return None, True


def _conversation_summary(conversation: dict[str, Any]) -> dict[str, Any]:
    return {key: conversation[key] for key in ("id", "title", "created_at", "updated_at")}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        app.state.settings = settings
        app.state.db = Database(settings.database_path)
        if not settings.is_mock:
            # Loading 7B + BGE models is blocking and CPU/GPU heavy; keep it off the event loop.
            app.state.service = await asyncio.to_thread(RagService, settings)
        else:
            app.state.service = RagService(settings)
        logger.info(
            "RAG backend ready in %s mode (%s chunks, vector=%s)",
            "MOCK" if settings.is_mock else "REAL",
            app.state.service.engine.stats["chunks"],
            app.state.service.engine.vector_available,
        )
        yield

    app = FastAPI(
        title="معرفة — Arabic Wikipedia RAG about Algeria",
        description="Retrieval-augmented question answering over Arabic Wikipedia articles about Algeria.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    async def health(request: Request) -> dict[str, Any]:
        return {"status": "ok", "mode": "mock" if settings.is_mock else "real"}

    @app.get("/api/meta")
    async def meta(request: Request) -> dict[str, Any]:
        service: RagService = request.app.state.service
        return {
            **service.describe(),
            "suggestions": SUGGESTIONS,
            "scope": "تاريخ الجزائر وجغرافيتها وثقافتها ومدنها وسياساتها وشخصياتها واقتصادها",
        }

    @app.get("/api/conversations")
    async def list_conversations(request: Request) -> dict[str, Any]:
        return {"items": request.app.state.db.list_conversations()}

    @app.post("/api/conversations", status_code=201)
    async def create_conversation(request: Request, payload: ConversationCreate | None = None) -> dict[str, Any]:
        title = payload.title if payload else None
        return request.app.state.db.create_conversation(title)

    @app.get("/api/conversations/{conversation_id}")
    async def get_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
        conversation = request.app.state.db.get_conversation(conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="المحادثة غير موجودة")
        return conversation

    @app.delete("/api/conversations/{conversation_id}")
    async def delete_conversation(conversation_id: str, request: Request) -> dict[str, Any]:
        if not request.app.state.db.delete_conversation(conversation_id):
            raise HTTPException(status_code=404, detail="المحادثة غير موجودة")
        return {"deleted": True, "id": conversation_id}

    @app.post("/api/chat/stream")
    async def chat_stream(payload: ChatRequest, request: Request) -> StreamingResponse:
        database: Database = request.app.state.db
        service: RagService = request.app.state.service

        if payload.conversation_id:
            conversation = database.get_conversation(payload.conversation_id)
            if conversation is None:
                raise HTTPException(status_code=404, detail="المحادثة غير موجودة")
            history = database.get_history(
                payload.conversation_id, max_messages=settings.max_history_turns * 2
            )
            summary = _conversation_summary(conversation)
        else:
            conversation = database.create_conversation(payload.question)
            history = []
            summary = _conversation_summary(conversation)

        conversation_id = conversation["id"]
        database.add_message(conversation_id, "user", payload.question)

        async def event_stream() -> AsyncIterator[str]:
            iterator = service.stream_answer(
                payload.question, history, retrieval_mode=payload.retrieval_mode
            )
            parts: list[str] = []
            sources: list[dict[str, Any]] = []
            rewritten = payload.question
            active_mode = payload.retrieval_mode or settings.default_retrieval_mode
            saved = False
            yield _sse({"type": "conversation", "conversation": summary})
            try:
                while True:
                    event, exhausted = await asyncio.to_thread(_next_event, iterator)
                    if exhausted or event is None:
                        break
                    kind = event.get("type")
                    if kind == "token":
                        parts.append(event.get("content", ""))
                    elif kind == "sources":
                        sources = event.get("sources", [])
                        active_mode = event.get("retrieval_mode", active_mode)
                    elif kind == "rewrite":
                        rewritten = event.get("question", rewritten)
                    elif kind == "done":
                        answer = event.get("answer", "".join(parts))
                        message = database.add_message(
                            conversation_id,
                            "assistant",
                            answer,
                            sources=event.get("sources", sources),
                            rewritten_question=event.get("rewritten_question", rewritten),
                            retrieval_mode=event.get("retrieval_mode", active_mode),
                            latency_ms=event.get("latency_ms"),
                        )
                        saved = True
                        event["message_id"] = message["id"]
                        event["conversation_id"] = conversation_id
                        event["created_at"] = message["created_at"]
                        yield _sse(event)
                        continue
                    yield _sse(event)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Streaming answer failed for conversation %s", conversation_id)
                yield _sse(
                    {
                        "type": "error",
                        "message": "تعذّر إكمال الإجابة الآن. تأكد من تشغيل الخادم وحاول مرة أخرى.",
                        "conversation_id": conversation_id,
                    }
                )
            finally:
                try:
                    iterator.close()  # type: ignore[attr-defined]
                except Exception:
                    pass
                if not saved and parts:
                    try:
                        database.add_message(
                            conversation_id,
                            "assistant",
                            "".join(parts).strip(),
                            sources=sources,
                            rewritten_question=rewritten,
                            retrieval_mode=active_mode,
                        )
                    except Exception:
                        logger.exception("Could not persist partial answer")

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )

    @app.post("/api/messages/{message_id}/feedback")
    async def feedback(message_id: str, payload: FeedbackRequest, request: Request) -> dict[str, Any]:
        result = request.app.state.db.set_feedback(message_id, payload.rating)
        if result is None:
            raise HTTPException(status_code=404, detail="الرسالة غير موجودة")
        return result

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    frontend_dist = PROJECT_DIR / "frontend" / "dist"
    if frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
    else:

        @app.get("/")
        async def root() -> dict[str, Any]:
            return {
                "name": "معرفة — Arabic Wikipedia RAG about Algeria",
                "mode": "mock" if settings.is_mock else "real",
                "docs": "/docs",
                "frontend": "Run `npm run dev` inside frontend/ or build it with `npm run build`.",
            }

    return app


app = create_app()
