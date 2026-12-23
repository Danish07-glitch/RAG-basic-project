# PDF Search: Django + LangChain hybrid search with reranking

Upload PDFs, split them into chunks, and search them with keyword, semantic or hybrid
search, optionally reranked by a cross-encoder. Django REST Framework serves the API
through function-based `@api_view` views. The frontend is React (Vite).

Everything runs locally on CPU. No API keys are needed.

## How it works

**Ingestion** (`backend/rag/ingestion.py`)

1. `PyPDFLoader` loads the PDF as one LangChain `Document` per page.
2. `RecursiveCharacterTextSplitter` cuts each page into overlapping chunks. It tries paragraph
   breaks first, then line breaks, then spaces.
3. Chunks are saved as `Chunk` rows in SQLite.
4. Each chunk is embedded with `all-MiniLM-L6-v2` and added to a FAISS index under
   `backend/media/faiss_index/`, using the chunk's database id as its vector id.

**Search** (`backend/rag/retrieval.py`)

```
query ─┬─ BM25Retriever (keyword)  → top N ─┐
       └─ FAISS retriever (semantic) → top N ─┴─ EnsembleRetriever (reciprocal rank fusion)
                                                        │
                       CrossEncoderReranker (ms-marco-MiniLM-L-6-v2) → top K
```

- **Keyword (BM25)** finds chunks that contain your exact words.
- **Semantic (FAISS)** finds chunks with similar meaning, even when the words differ.
- **Hybrid** runs both and merges them with weighted reciprocal rank fusion: each chunk scores
  `weight / (60 + rank)` for every list it appears in. Fusion uses ranks, so BM25 scores and
  cosine similarities never have to be put on the same scale.
- **Reranking** wraps the retriever in a `ContextualCompressionRetriever`. A cross-encoder
  reads the query and each candidate *together* and reorders them. It is more accurate but
  slower than the first stage, so it runs only on the short list. The app subclasses
  `CrossEncoderReranker` to keep each score and the rank the chunk had before reranking, which
  is how the UI can show "Up 3, was #7".

## Setup

You need Python 3.12+ (Django 6 requires it) and Node 20.19+ (or 22.12+).
With an older Python, `pip install` fails with "No matching distribution found for Django==6.1.4".

### 1. Backend

```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt     # installs PyTorch (CPU), a few hundred MB
python manage.py migrate
python manage.py runserver          # http://127.0.0.1:8000
```

> On this machine the plain `python` command points to an old virtualenv whose Python 3.8 no
> longer exists. That is why the commands above use `py -3.13`. Once `.venv` is activated,
> `python` is the right one.

The first upload downloads the embedding model (about 90 MB). The first reranked search
downloads the cross-encoder (about 90 MB). Both are cached in `~/.cache/huggingface`, so later
runs start fast.

Optional: `python manage.py createsuperuser` lets you browse documents and chunks at `/admin`.

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

Vite forwards `/api` and `/media` to Django, so there is no CORS setup.

## API

| Method | URL | What it does |
|---|---|---|
| GET | `/api/health/` | Status, document and chunk counts, model names |
| GET | `/api/documents/` | List uploaded PDFs |
| POST | `/api/documents/` | Upload a PDF (multipart: `file`, `chunk_size`, `chunk_overlap`) |
| GET | `/api/documents/<id>/` | One PDF with all its chunks |
| DELETE | `/api/documents/<id>/` | Delete a PDF, its chunks and its vectors |
| POST | `/api/search/` | Search (JSON body, below) |

```bash
curl -F "file=@notes.pdf" -F chunk_size=1000 -F chunk_overlap=200 http://127.0.0.1:8000/api/documents/

curl -X POST http://127.0.0.1:8000/api/search/ -H "Content-Type: application/json" \
  -d '{"query": "how do I reset my password?", "mode": "hybrid", "rerank": true,
       "top_k": 5, "fetch_k": 20, "keyword_weight": 0.5}'
```

| Search field | Default | Meaning |
|---|---|---|
| `query` | required | Question or keywords, up to 500 characters |
| `mode` | `hybrid` | `keyword`, `semantic` or `hybrid` |
| `rerank` | `true` | Rerank candidates with the cross-encoder |
| `top_k` | `5` | Results to return (1 to 20) |
| `fetch_k` | `20` | Candidates each retriever finds before fusion and reranking |
| `keyword_weight` | `0.5` | Hybrid only: BM25's share of the fusion. Semantic gets the rest |

Each result includes `rank`, `document_title`, `page`, `content`, and, when reranked,
`rerank_score` and `rank_before_rerank`. Cross-encoder scores are raw logits: higher is more
relevant, they can be negative, and they compare only within one search.

You can also open the API URLs in a browser to use DRF's browsable API.

## Project layout

```
backend/
  config/            settings (RAG model names and defaults live in settings.RAG), urls
  rag/
    models.py        PDFDocument, Chunk
    ingestion.py     loader → splitter → rows → vectors
    retrieval.py     embeddings, FAISS, BM25, hybrid fusion, reranking
    serializers.py   request validation and response shapes
    views.py         function-based @api_view endpoints
    management/commands/rebuild_index.py
frontend/src/
  App.jsx            layout and document state
  api.js             fetch wrapper for the API
  components/        UploadForm, DocumentList, SearchPanel, ResultItem, Highlight, ChunkDialog
```

## Things to know

- **Try different splits.** Upload the same PDF twice with different chunk sizes, then open
  "View chunks". Shaded text is the overlap. Overlap only appears when a whole piece (a line or
  a word, for example) fits inside the overlap size, so a small overlap can produce none.
- **Changing the embedding model** in `settings.RAG` makes old vectors incompatible. Run
  `python manage.py rebuild_index` afterwards to re-embed every chunk.
- **`langchain-community` is archived** (June 2026) and prints a deprecation warning at
  startup. Version 0.4.2 still installs and works. No official standalone package yet replaces
  `PyPDFLoader`, `BM25Retriever`, `FAISS` or `HuggingFaceCrossEncoder`. Those four imports, all
  in `ingestion.py` and `retrieval.py`, are what to swap when replacements appear.
- **Scanned PDFs** have no text layer. Upload rejects them with a message saying they need OCR.
- **Built for local learning.** The API has no login, uploads are processed inside the request,
  and the FAISS index is shared by one server process behind a lock. For production you would
  add authentication, a task queue (Celery, for example) for ingestion, and a vector database
  such as pgvector, Qdrant or Chroma.
