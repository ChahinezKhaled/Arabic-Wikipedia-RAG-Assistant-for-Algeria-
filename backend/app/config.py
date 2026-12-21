from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass
class Settings:
    mode: str = "mock"
    data_dir: Path = field(default_factory=lambda: BACKEND_DIR / "data")
    database_path: Path | None = None
    articles_path: Path | None = None
    index_dir: Path | None = None
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    llm_model: str = "Qwen/Qwen2.5-7B-Instruct"
    device: str = "auto"
    top_k: int = 5
    candidate_k: int = 20
    chunk_size: int = 700
    chunk_overlap: int = 120
    use_reranker: bool = True
    stream_delay_ms: int = 18
    max_history_turns: int = 6
    max_new_tokens: int = 480
    cors_origins: list[str] = field(default_factory=lambda: ["*"])
    default_retrieval_mode: str = "hybrid"

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir)
        self.database_path = Path(self.database_path or self.data_dir / "chat.db")
        self.articles_path = Path(self.articles_path or self.data_dir / "articles.json")
        self.index_dir = Path(self.index_dir or self.data_dir / "index")
        self.mode = self.mode.lower().strip()

    @property
    def is_mock(self) -> bool:
        return self.mode != "real"

    @property
    def embedding_backend(self) -> str:
        return "hash" if self.is_mock else "bge-m3"

    @property
    def reranker_backend(self) -> str:
        if not self.use_reranker:
            return "none"
        return "linguistic" if self.is_mock else "bge-reranker"

    @property
    def generator_backend(self) -> str:
        return "extractive" if self.is_mock else "qwen"

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(PROJECT_DIR / ".env")
        _load_dotenv(BACKEND_DIR / ".env")
        data_dir = Path(os.getenv("RAG_DATA_DIR", str(BACKEND_DIR / "data")))
        if not data_dir.is_absolute():
            data_dir = (PROJECT_DIR / data_dir).resolve()
        origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
        return cls(
            mode=os.getenv("RAG_MODE", "mock"),
            data_dir=data_dir,
            database_path=os.getenv("RAG_DB_PATH") or None,
            articles_path=os.getenv("RAG_ARTICLES_PATH") or None,
            index_dir=os.getenv("RAG_INDEX_DIR") or None,
            embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"),
            reranker_model=os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
            llm_model=os.getenv("LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct"),
            device=os.getenv("MODEL_DEVICE", "auto"),
            top_k=_env_int("TOP_K", 5),
            candidate_k=_env_int("CANDIDATE_K", 20),
            chunk_size=_env_int("CHUNK_SIZE", 700),
            chunk_overlap=_env_int("CHUNK_OVERLAP", 120),
            use_reranker=_env_bool("USE_RERANKER", True),
            stream_delay_ms=_env_int("STREAM_DELAY_MS", 18),
            max_history_turns=_env_int("MAX_HISTORY_TURNS", 6),
            max_new_tokens=_env_int("MAX_NEW_TOKENS", 480),
            cors_origins=origins or ["*"],
            default_retrieval_mode=os.getenv("RETRIEVAL_MODE", "hybrid"),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()
