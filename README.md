# معرفة — Arabic Wikipedia RAG Chatbot about Algeria

**Maarifa** is an end-to-end Arabic retrieval-augmented generation (RAG) assistant that answers
questions about Algeria (history, geography, culture, cities, politics, people, economy) using
Arabic Wikipedia. Every answer is grounded in retrieved passages, cites its sources with links to
the original Wikipedia articles, and abstains honestly when the retrieved passages are not enough.

The interface is a right-to-left Arabic web app styled as a digital Algerian archive
(**أرشيف الجزائر الرقمي**): parchment tones, zellige-inspired patterns, local Arabic fonts, an
Atlas-inspired hero, streaming answers, clickable citations, a source drawer, saved chat history,
any-language typing, and built-in voice input (speech-to-text) so users can talk instead of typing.

---

## What is in this repository

```
.
├── backend/
│   ├── app/
│   │   ├── arabic.py          # Arabic normalization, tokenization, light stemming, sentence splitting
│   │   ├── config.py          # Settings loaded from environment (.env supported)
│   │   ├── embeddings.py      # BGE-M3 embedder + BGE reranker (real) / hash + linguistic fallbacks (mock)
│   │   ├── retrieval.py       # Chunking, BM25, vector search, RRF fusion (k=60), per-article dedupe
│   │   ├── generation.py      # Qwen2.5-7B streaming generator + follow-up rewriting + extractive mock generator
│   │   ├── multilingual.py    # Language detection + query bridge for English/French/Spanish in mock mode
│   │   ├── rag.py             # Orchestrates rewrite → retrieve → sources → streamed answer
│   │   ├── database.py        # SQLite conversations, messages and feedback
│   │   ├── schemas.py         # Request models
│   │   └── main.py            # FastAPI app, SSE endpoint, REST API, static frontend serving
│   ├── scripts/
│   │   ├── collect_corpus.py  # Downloads and filters Arabic Wikipedia articles via MediaWiki API
│   │   ├── build_index.py     # Builds chunks.json, BM25 token lists, embeddings.npy, manifest.json
│   │   └── evaluate.py        # Runs the 100-question retrieval benchmark and writes results.{md,json}
│   ├── data/
│   │   ├── articles.json      # Collected corpus: 200 Arabic Wikipedia articles about Algeria
│   │   ├── eval/questions.jsonl  # 100 hand-curated questions (74 MSA + 26 Darja) with target articles
│   │   └── eval/results.md / results.json  # Latest evaluation results
│   ├── tests/                 # pytest suite (normalization, RRF, API/SSE, abstention, feedback)
│   ├── requirements.txt       # CPU / mock-mode dependencies
│   └── requirements-gpu.txt   # PyTorch + Transformers + sentence-transformers for real mode
├── frontend/                  # React 19 + Vite + Tailwind CSS v4 RTL Arabic interface
│   ├── src/                   # App, API client, components (Welcome, MessageBubble, SourceDrawer…)
│   └── dist/                  # Production build served by FastAPI at "/"
├── deploy/
│   ├── build_index.slurm      # GPU job: build real index + run evaluation
│   ├── run_backend.slurm      # GPU job: run FastAPI with real models
│   ├── ssh_tunnel.sh          # Opens SSH port-forward from laptop to compute node
│   └── README.md              # Slurm / SSH tunnel walkthrough
├── Dockerfile                 # Single-container build: React UI + mock index + FastAPI
├── .dockerignore
├── .env.example               # All configuration variables
└── README.md
```

---

## How it works

```
Question (+ conversation history)
        │
        ▼
Follow-up rewriting (heuristic in mock, Qwen in real mode)
        │
        ▼
Hybrid retrieval
  ├── BM25 over Arabic-normalized, lightly stemmed tokens
  ├── Dense vector search over BGE-M3 embeddings (512-d hash fallback in mock)
  └── Reciprocal Rank Fusion (k = 60), candidate pool ≥ 60 chunks
        │
        ▼
Reranking (BAAI/bge-reranker-v2-m3 in real mode, linguistic heuristic in mock)
        │
        ▼
Top-k distinct articles (max 2 chunks per article in the candidate pool, lead chunk included)
        │
        ▼
Grounded generation (Qwen2.5-7B-Instruct via Transformers streaming in real mode,
extractive cited answer + abstention in mock mode)
        │
        ▼
SSE stream to the React UI: sources → status → tokens → done
```

### Data collection
- `collect_corpus.py` uses the MediaWiki API (`ar.wikipedia.org`) with a descriptive User-Agent,
  one full article extract per request, a curated seed list (~194 Algeria-related titles) plus
  search queries, and relevance filtering (at least one Arabic-normalized `"جزاير"` mention for
  seeds, two for search results; stub and disambiguation pages skipped).
- The committed corpus contains **200 articles**, ~1.67M characters and 175 article thumbnails.
- Metadata stored in `articles.json` includes source URL, revision id, license info, fetch date and
  skipped-page statistics for reproducibility.

### Indexing
- `build_index.py` cleans each article extract, splits it into paragraph-aware overlapping chunks
  (`CHUNK_SIZE=700`, `CHUNK_OVERLAP=120`) with title weighting for lexical tokens.
- Writes `chunks.json`, `bm25_tokens.json`, `bm25_raw_tokens.json`, `embeddings.npy`, `manifest.json`.
- Mock index: **200 articles → 3,182 chunks**, `hash` embedder (512 dimensions).

### Arabic handling (`app/arabic.py`)
- Strips diacritics, tatweel and Quranic marks; NFKC normalization; Arabic-Indic digits → ASCII.
- Folds alef/yeh/ta-marbuta/hamza variants (`أ إ آ ٱ → ا`, `ة → ه`, `ى → ي`, `ؤ → و`, `ئ → ي`),
  removes punctuation using Unicode word characters (so `؟ ، ؛` never stick to tokens).
- Removes MSA + Darja stopwords, applies a conservative light stemmer (article prefix, common
  suffixes, verbal-noun `است…ال/احت…ال` rule, `مدن → مدين`).
- Darja questions work because normalizing spelling variants and removing dialect question words
  leaves the content words that overlap with MSA article text.

### Multilingual questions
- The question field accepts **any language** and switches text direction automatically (`dir="auto"`),
  so Arabic/Darja and English/French/Spanish questions can all be typed naturally.
- **Real mode**: `BAAI/bge-m3` and `bge-reranker-v2-m3` are multilingual, and Qwen2.5-7B-Instruct
  is instructed to answer in the same language as the question (Arabic MSA for Arabic/Darja,
  English/French/other for those questions) using the retrieved Arabic Wikipedia passages with citations.
- **Mock mode**: a lightweight `app/multilingual.py` bridge detects the question language and maps
  common English/French/Spanish question words and Algeria-related terms/names to Arabic retrieval
  terms (e.g. `What is the capital of Algeria?` → `ما هي عاصمة الجزائر`, `Quand l'Algérie…` →
  `متى استقلت الجزائر`). The extractive mock generator then quotes Arabic passages with a localized
  intro/abstention wrapper in the question's language. Unknown languages/terms fall back gracefully;
  this offline bridge is intentionally limited, while real mode handles broader multilingual queries.
- Greetings/thanks small talk also responds in English, French or Spanish.

### Voice input (speech-to-text)
- Click the **microphone button** next to the send button in the question box, speak your question,
  and the transcript is filled into the input field (live interim results appear while you speak).
  You can edit the text before sending, press Enter/send, or press the microphone again to stop.
- A compact language selector next to the retrieval-mode switch chooses the recognition language
  (Arabic Algeria `ar-DZ`, Arabic MSA `ar-SA`, English, French, Spanish, German, Italian, Turkish,
  Portuguese, Russian). The choice is stored in `localStorage` (`maarifa_speech_lang`).
- Voice input uses the browser **Web Speech API** (`SpeechRecognition` / `webkitSpeechRecognition`).
  It works best in **Chrome or Edge** on `http://localhost` / `http://127.0.0.1` or HTTPS, and requires
  microphone permission; the first time, allow microphone access in the browser prompt.
- In browsers without Web Speech API support (e.g. Firefox), the mic button stays visible and shows
  an inline message explaining that voice input is unsupported; typing still works normally.
- Spoken questions go through the same multilingual pipeline as typed ones, so you can dictate in
  Arabic, Darja, English, French, etc. and get an answer in the same language. No backend endpoint
  is needed: the transcript is just text.

### Retrieval
- **BM25** (`rank-bm25`) over normalized stemmed tokens; a raw un-normalized BM25 baseline is
  kept for evaluation only.
- **Vector search** uses cosine similarity over dense embeddings (`BAAI/bge-m3` in real mode,
  deterministic signed feature-hashing of stems/bigrams in mock mode).
- **Hybrid fusion** uses Reciprocal Rank Fusion with `k = 60`.
- Candidates are capped per article (at most 2 chunks, always including the article's lead chunk)
  and the final top-k contains at most one passage per article, so answers draw on distinct sources.

### Generation, citations, abstention, conversation
- The system prompt instructs the model to answer only from the supplied passages, cite passage
  numbers like `[1]`, keep names/dates as written, and abstain with a fixed Arabic sentence when
  passages are insufficient.
- Follow-up questions are detected heuristically and rewritten into standalone questions:
  in real mode by Qwen2.5-7B-Instruct, in mock mode by anchoring the question to recent user turns.
- The UI turns `[n]` markers into clickable buttons that open a source drawer with the full
  passage, metadata and a direct `ar.wikipedia.org` link.
- Small talk (greetings/thanks) bypasses retrieval.
- Chats, messages and thumbs-up/down feedback are persisted in SQLite (`backend/data/chat.db`).

### Mock mode vs real mode
| Component | `RAG_MODE=mock` (default, CPU, no downloads) | `RAG_MODE=real` (GPU recommended) |
| --- | --- | --- |
| Embeddings | Local 512-d signed hash embedder | `BAAI/bge-m3` |
| Reranker | `LinguisticReranker` (title/coverage/proximity/lead heuristics) | `BAAI/bge-reranker-v2-m3` |
| Generator | Extractive cited-answer generator with coverage-based abstention | `Qwen/Qwen2.5-7B-Instruct` streaming |
| Follow-up rewrite | Heuristic anchor concatenation | Qwen rewrite (heuristic fallback) |

Mock mode exercises the same retrieval, SSE streaming, citation, abstention, rewriting and
persistence paths as real mode. It is deterministic and runs on CPU; real-mode numbers require a
GPU index build and evaluation.

---

## Quickstart (mock mode — runs locally)

Prerequisites: Python 3.10+ (tested on 3.13), Node.js 20+ (only needed to rebuild the UI).

```bash
# 1. Backend environment
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env           # optional; defaults already use mock mode

# 1b. Frontend (frontend/dist is gitignored — build once so FastAPI can serve the UI)
cd ../frontend && npm ci && npm run build && cd ../backend

# 2. Collect corpus (optional — backend/data/articles.json is already included)
python scripts/collect_corpus.py

# 3. Build the retrieval index (required; backend/data/index is gitignored)
python scripts/build_index.py --mode mock

# 4. Run the test suite
python -m pytest -q                  # 16 tests

# 5. Re-run the retrieval evaluation (writes backend/data/eval/results.{md,json})
python scripts/evaluate.py --mode mock

# 6. Start the API + UI server
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. FastAPI serves the prebuilt React app from `frontend/dist` and the
API under `/api`.

If you see garbled Arabic in a Windows console, prefix commands with `PYTHONIOENCODING=utf-8`.

### Frontend development (hot reload)

```bash
cd frontend
npm ci
npm run dev        # http://127.0.0.1:5173, proxies /api to http://127.0.0.1:8000
npm run build      # rebuilds frontend/dist served by FastAPI
```

### Troubleshooting
- **`Error: index not built` / retrieval errors** — run `python scripts/build_index.py --mode mock`
  from `backend/`.
- **Wrong vector dimension warning** — the index was built with a different embedder; rebuild it
  with the same mode/embedding model as the server.
- **`collect_corpus.py` HTTP 403** — MediaWiki rejects browser-like user agents; keep the
  descriptive `WIKI_USER_AGENT` with contact info.
- **Voice input doesn't start / shows a permission error** — use Chrome or Edge over `localhost`
  (`http://127.0.0.1:8000` or `http://localhost:8000`) or HTTPS, allow microphone access for the
  site, and make sure a microphone is connected and not muted. If port 8000 is already occupied by
  an older server process, stop it or start a fresh server on another port
  (`uvicorn app.main:app --port 8001`) and open that port instead.

---

## Real mode (GPU) and cluster deployment

1. Install a CUDA-matched PyTorch build, then `pip install -r backend/requirements-gpu.txt`.
2. Set `RAG_MODE=real` in `.env` (and `MODEL_DEVICE=auto|cuda|cuda:0|cpu`). Models default to
   `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, `Qwen/Qwen2.5-7B-Instruct`.
3. Build the real index and evaluate:

   ```bash
   cd backend
   python scripts/build_index.py --mode real --device cuda
   python scripts/evaluate.py --mode real --device cuda
   ```

4. Run `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`. In real mode all models are
   loaded eagerly at startup (off the event loop), and one worker is intentional because the LLM
   owns the GPU.

For Slurm clusters, see [`deploy/README.md`](deploy/README.md): edit partition/module placeholders in
`deploy/build_index.slurm` and `deploy/run_backend.slurm`, submit with `sbatch`, find the compute
node with `scontrol show job`, and forward the port with `deploy/ssh_tunnel.sh` or:

```bash
ssh -N -L 8000:<compute-node>:8000 <user>@<cluster-login>
```

Then open <http://localhost:8000>.

---

## Free deployment (Docker + Render)

The repository includes a production `Dockerfile` that:

1. builds the React frontend with Node 22,
2. installs the CPU backend dependencies,
3. builds the mock retrieval index from the committed `backend/data/articles.json` at image build time,
4. serves both the API and the built UI from FastAPI on `0.0.0.0:$PORT`.

### Deploy on Render (free web service)

1. Push the repository to GitHub.
2. Go to [render.com](https://render.com) → **New +** → **Web Service** → connect the GitHub repo.
3. Choose **Runtime: Docker** (Render auto-detects the root `Dockerfile`), branch `main`,
   instance type **Free**.
4. Set **Health Check Path** to `/api/health`.
5. Add environment variables if desired:
   - `RAG_MODE=mock` (default in the image)
   - `STREAM_DELAY_MS=8` (faster streaming response on free CPU)
6. Click **Deploy Web Service** and wait for the build to finish. Render provides a public
   `https://<service-name>.onrender.com` URL.

Free Render notes: the service sleeps after inactivity and cold-starts on the next request, and the
container filesystem is ephemeral (chat history in SQLite resets on redeploy/restart). The mock index
and frontend are baked into the image, so no runtime build or model download is needed.

### Run the container locally (optional)

```bash
docker build -t maarifa-rag .
docker run --rm -p 7860:7860 maarifa-rag
# open http://127.0.0.1:7860
```

The same image works on other Docker-friendly hosts (Hugging Face Spaces uses port `7860` by
default; Koyeb/Fly/Railway inject `PORT`). For real GPU models, deploy on a GPU host or use the
Slurm workflow above instead.

---

## Evaluation

The evaluation set has **100 hand-curated questions** (74 Modern Standard Arabic, 26 Algerian Darja)
covering 7 categories and 87 unique target articles. Every question lists its target article (and
accepted aliases). A retrieved passage counts as correct when the article title matches the target
(or an alias) after unified Arabic normalization. Metrics are computed at `k = 5`:
Recall@1, Recall@5 and MRR (first relevant rank, 0 if absent from top 5).

Latest local run (`RAG_MODE=mock`, hash embedding 512-d, linguistic reranker, 200 articles / 3,182 chunks):

| Method | Recall@1 | Recall@5 | MRR |
| --- | ---: | ---: | ---: |
| BM25 raw (no normalization, baseline) | 46.0% | 68.0% | 0.557 |
| BM25 Arabic-normalized | 82.0% | 96.0% | 0.877 |
| Vector (embedding) | 52.0% | 82.0% | 0.636 |
| Hybrid RRF | 70.0% | 91.0% | 0.787 |
| Hybrid RRF + rerank | **84.0%** | **97.0%** | **0.898** |

By dialect (Recall@5 / MRR):

| Method | MSA Recall@5 | MSA MRR | Darja Recall@5 | Darja MRR |
| --- | ---: | ---: | ---: | ---: |
| BM25 raw | 71.6% | 0.596 | 57.7% | 0.446 |
| BM25 normalized | 94.6% | 0.877 | 100.0% | 0.876 |
| Vector | 83.8% | 0.662 | 76.9% | 0.561 |
| Hybrid RRF | 90.5% | 0.793 | 92.3% | 0.771 |
| Hybrid RRF + rerank | 95.9% | 0.905 | 100.0% | 0.878 |

By category (hybrid + rerank): cities 100% / 1.000, culture 100% / 0.906, geography 93.3% / 0.850,
history 100% / 0.873, people 100% / 1.000, politics_economy 85.7% / 0.750, sports 100% / 0.917.

**Important:** the numbers above characterize the offline **mock** pipeline (hash embeddings and a
lexical heuristic reranker), not BGE-M3 / BGE-reranker-v2-m3. They still show the value of Arabic
normalization, fusion and reranking, and validate the pipeline end-to-end on CPU. Run
`python scripts/evaluate.py --mode real --device cuda` after building a real index to obtain the
neural-model numbers; update this table with those results. Full per-question outputs and metadata
are written to `backend/data/eval/results.json` and `results.md`. Generation faithfulness was not
automatically scored in mock mode; the extractive generator emits only quoted sentences with
citations, and the real Qwen generator should be reviewed manually or with an LLM judge on GPU.

---

## API overview

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Liveness + mode + index stats |
| `GET /api/meta` | Mode, model names, retrieval config, index stats, suggestion cards |
| `GET /api/conversations` | List saved conversations |
| `POST /api/conversations` | Create a conversation |
| `GET /api/conversations/{id}` | Get conversation with messages, sources and feedback |
| `DELETE /api/conversations/{id}` | Delete a conversation |
| `POST /api/chat/stream` | Ask a question; returns `text/event-stream` SSE |
| `POST /api/messages/{id}/feedback` | Thumbs up/down (`rating`: 1 or -1) |

SSE events are `data: {json}\n\n` frames:
`conversation` (id/title), `rewrite` (standalone question when rewritten), `sources` (retrieved
passages with title, url, text, score/chunk metadata), `status`, `token` (streamed answer piece),
`done` (final answer, sources, latency, mode), and `error`.

---

## Configuration

Copy `.env.example` to `.env` (project root or `backend/`). All variables and defaults are
documented there: `RAG_MODE`, `RAG_DATA_DIR`, `RAG_DB_PATH`, `RAG_ARTICLES_PATH`, `RAG_INDEX_DIR`,
`EMBEDDING_MODEL`, `RERANKER_MODEL`, `LLM_MODEL`, `MODEL_DEVICE`, `TOP_K`, `CANDIDATE_K`,
`RETRIEVAL_MODE`, `USE_RERANKER`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `MAX_NEW_TOKENS`,
`MAX_HISTORY_TURNS`, `STREAM_DELAY_MS`, `CORS_ORIGINS`, `WIKI_USER_AGENT`, `WIKI_API_URL`.

---

## Limitations and notes

- **Mock mode is not the real model stack.** Hash embeddings and the linguistic reranker are
  lexical/structural approximations; the extractive mock generator quotes retrieved sentences and
  cannot synthesize multi-sentence reasoning the way Qwen can. Some broad or underspecified
  questions get partial extractive answers in mock mode; the real stack is intended for final
  answer quality.
- **Evaluation numbers need a real-mode rerun.** The table above is from the mock index; GPU
  numbers for BGE-M3 / bge-reranker-v2-m3 / Qwen2.5-7B are not measured in this repo yet.
- **Corpus scope.** The corpus is 200 curated Arabic Wikipedia articles about Algeria, frozen at
  collection time; some niche topics have only a short article or none, which is why the assistant
  abstains when coverage is insufficient. Wikipedia content changes over time.
- **Arabic coverage.** The light stemmer is deliberately conservative and not a full morphological
  analyzer; Darja evaluation works largely through spelling normalization and the curated set, and
  unseen dialectal forms may still miss.
- **Multilingual bridge in mock mode.** Without the neural models, English/French/Spanish queries are
  mapped to Arabic through a curated vocabulary in `app/multilingual.py`; uncommon phrasing or less
  common languages may retrieve poorly or abstain in mock mode. Real mode relies on the multilingual
  BGE-M3 / reranker and Qwen instead of this bridge. Mock-mode answers in non-Arabic languages wrap
  Arabic quotations with a localized sentence because no translation model runs offline.
- **Generation faithfulness.** Citation correctness is enforced by prompting and by clickable
  numbered sources, but the real LLM must still be reviewed (especially for citation accuracy and
  abstention); mock answers are extractive quotes with lexical-coverage abstention.
- **Follow-up rewriting** in mock mode is heuristic concatenation, which may over-anchor a new topic
  asked inside a long conversation; real mode uses Qwen for rewriting.
- **Single-user / single-worker design.** SQLite and one uvicorn worker are used; there is no
  authentication, rate limiting or multi-tenant isolation. Feedback and chat history are stored
  locally in SQLite.
- **MediaWiki rate limits / policies.** Respect Wikipedia's API etiquette; use a descriptive
  User-Agent with contact info and avoid excessive re-collection.

---

## Data attribution and license

Article texts and thumbnails are sourced from **Arabic Wikipedia** (<https://ar.wikipedia.org/>),
available under the **Creative Commons Attribution-ShareAlike 4.0 International License
(CC BY-SA 4.0)** — <https://creativecommons.org/licenses/by-sa/4.0/>. Each collected article keeps
its source URL, revision id and license metadata in `backend/data/articles.json`; the UI links every
retrieved passage back to its Wikipedia article and displays CC BY-SA attribution. If you
redistribute the corpus or derived text, keep this attribution and share-alike notice.

Third-party models used in real mode (`BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`,
`Qwen/Qwen2.5-7B-Instruct`) are subject to their own licenses on Hugging Face; frontend fonts are
licensed under the SIL Open Font License via `@fontsource`.
