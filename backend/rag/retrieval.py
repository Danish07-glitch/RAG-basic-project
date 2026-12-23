"""Hybrid search with reranking, built from LangChain components.

    query
      |-- BM25Retriever (keyword)      --> top fetch_k chunks --+
      |-- FAISS retriever (semantic)   --> top fetch_k chunks --+-- EnsembleRetriever (weighted
                                                                     reciprocal rank fusion)
                                                                          |
                     CrossEncoderReranker scores each (query, chunk) pair, keeps top_k

BM25 matches exact words; embeddings match meaning. Fusing both catches what either
one alone misses. The cross-encoder then reads the query and each candidate together,
which is slower but more accurate than either first-stage retriever, so it only runs
on the short list.
"""
import re
import shutil
import threading
from functools import cache

from django.conf import settings
from django.db.models import Count, Max
from langchain_classic.retrievers import ContextualCompressionRetriever, EnsembleRetriever
from langchain_classic.retrievers.document_compressors import CrossEncoderReranker
from langchain_community.cross_encoders import HuggingFaceCrossEncoder
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from .models import Chunk

SEARCH_MODES = ("keyword", "semantic", "hybrid")

# Guards the FAISS index, which is shared by every request in this process.
_index_lock = threading.RLock()
_vector_store = None
_bm25_cache = {"signature": None, "docs": [], "vectorizer": None}


# ---------------------------------------------------------------- models

@cache
def get_embeddings() -> HuggingFaceEmbeddings:
    # Normalised vectors make FAISS's L2 distance rank results the same way cosine similarity would.
    return HuggingFaceEmbeddings(
        model_name=settings.RAG["EMBEDDING_MODEL"],
        encode_kwargs={"normalize_embeddings": True},
    )


@cache
def get_cross_encoder() -> HuggingFaceCrossEncoder:
    return HuggingFaceCrossEncoder(model_name=settings.RAG["RERANK_MODEL"])


# ---------------------------------------------------------------- chunks as LangChain documents

def chunk_to_document(chunk: Chunk) -> Document:
    return Document(
        id=str(chunk.pk),
        page_content=chunk.content,
        metadata={
            "chunk_id": chunk.pk,
            "chunk_index": chunk.index,
            "document_id": chunk.document_id,
            "document_title": chunk.document.title,
            "page": chunk.page,
        },
    )


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens for BM25, so "Python," and "python" count as the same word."""
    return re.findall(r"\w+", text.lower())


# ---------------------------------------------------------------- semantic index (FAISS)

def _index_dir():
    return settings.RAG["VECTOR_STORE_DIR"]


def get_vector_store():
    """The FAISS index, loaded from disk on first use. None until the first PDF is indexed."""
    global _vector_store
    with _index_lock:
        if _vector_store is None and (_index_dir() / "index.faiss").exists():
            # The index folder is written only by this app, so loading its pickle is safe.
            _vector_store = FAISS.load_local(
                str(_index_dir()), get_embeddings(), allow_dangerous_deserialization=True
            )
        return _vector_store


def add_chunks(chunks: list[Chunk]) -> None:
    """Embed chunks and add them to the FAISS index, using each chunk's id as its vector id."""
    global _vector_store
    if not chunks:
        return
    docs = [chunk_to_document(c) for c in chunks]
    ids = [str(c.pk) for c in chunks]
    with _index_lock:
        store = get_vector_store()
        if store is None:
            _vector_store = FAISS.from_documents(docs, get_embeddings(), ids=ids)
        else:
            store.add_documents(docs, ids=ids)
        _vector_store.save_local(str(_index_dir()))


def delete_chunks(chunk_ids) -> None:
    with _index_lock:
        store = get_vector_store()
        if store is None:
            return
        indexed = set(store.index_to_docstore_id.values())
        ids = [str(pk) for pk in chunk_ids if str(pk) in indexed]
        if ids:
            store.delete(ids)
            store.save_local(str(_index_dir()))


def rebuild_index() -> int:
    """Re-embed every chunk in the database into a fresh FAISS index. Returns the chunk count."""
    global _vector_store
    with _index_lock:
        _vector_store = None
        shutil.rmtree(_index_dir(), ignore_errors=True)
        chunks = list(Chunk.objects.select_related("document"))
        add_chunks(chunks)
        return len(chunks)


# ---------------------------------------------------------------- keyword index (BM25)

def get_bm25_retriever(k: int):
    """A BM25 retriever over every chunk. None when there are no chunks.

    Building BM25 statistics means tokenizing the whole corpus, so they are cached and
    rebuilt only when chunks are added or removed.
    """
    stats = Chunk.objects.aggregate(count=Count("id"), last=Max("id"))
    signature = (stats["count"], stats["last"])
    if signature != _bm25_cache["signature"]:
        docs = [chunk_to_document(c) for c in Chunk.objects.select_related("document")]
        vectorizer = BM25Retriever.from_documents(docs, preprocess_func=tokenize).vectorizer if docs else None
        _bm25_cache.update(signature=signature, docs=docs, vectorizer=vectorizer)

    if not _bm25_cache["docs"]:
        return None
    return BM25Retriever(
        vectorizer=_bm25_cache["vectorizer"],
        docs=_bm25_cache["docs"],
        k=k,
        preprocess_func=tokenize,
    )


# ---------------------------------------------------------------- reranking

class ScoredCrossEncoderReranker(CrossEncoderReranker):
    """LangChain's CrossEncoderReranker, plus two metadata fields for the UI.

    rerank_score:        the cross-encoder's relevance score (higher is more relevant).
    rank_before_rerank:  where the chunk was in the list it was given, so you can see
                         how much reranking moved it.
    """

    def compress_documents(self, documents, query, callbacks=None):
        if not documents:
            return []
        scores = list(self.model.score([(query, doc.page_content) for doc in documents]))
        ranked = sorted(
            ((position, doc, float(score)) for position, (doc, score) in enumerate(zip(documents, scores), start=1)),
            key=lambda item: item[2],
            reverse=True,
        )
        # New Document objects, so the cached BM25 / FAISS copies are never modified.
        return [
            Document(
                id=doc.id,
                page_content=doc.page_content,
                metadata={**doc.metadata, "rerank_score": score, "rank_before_rerank": position},
            )
            for position, doc, score in ranked[: self.top_n]
        ]


# ---------------------------------------------------------------- search

def build_retriever(mode: str, fetch_k: int, keyword_weight: float):
    keyword = get_bm25_retriever(k=fetch_k)
    store = get_vector_store()
    if keyword is None or store is None:
        return None
    semantic = store.as_retriever(search_kwargs={"k": fetch_k})

    if mode == "keyword":
        return keyword
    if mode == "semantic":
        return semantic
    # Reciprocal rank fusion: each chunk scores sum(weight / (60 + rank)) across the lists
    # it appears in. It uses ranks, not raw scores, so BM25 and cosine scores never need
    # to be put on the same scale. id_key stops a chunk found by both from appearing twice.
    return EnsembleRetriever(
        retrievers=[keyword, semantic],
        weights=[keyword_weight, 1 - keyword_weight],
        id_key="chunk_id",
    )


def search(query: str, mode: str = "hybrid", rerank: bool = True, top_k: int = 5,
           fetch_k: int = 20, keyword_weight: float = 0.5) -> list[Document]:
    retriever = build_retriever(mode, fetch_k, keyword_weight)
    if retriever is None:
        return []
    if rerank:
        retriever = ContextualCompressionRetriever(
            base_compressor=ScoredCrossEncoderReranker(model=get_cross_encoder(), top_n=top_k),
            base_retriever=retriever,
        )
    with _index_lock:
        results = retriever.invoke(query)
    return list(results)[:top_k]
