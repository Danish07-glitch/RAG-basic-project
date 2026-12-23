"""Function-based API views.

GET    /api/health/            app status, corpus size and model names
GET    /api/documents/         list uploaded PDFs
POST   /api/documents/         upload a PDF (multipart: file, chunk_size, chunk_overlap)
GET    /api/documents/<id>/    one PDF with all of its chunks
DELETE /api/documents/<id>/    delete a PDF, its chunks and its vectors
POST   /api/search/            hybrid search with optional reranking
"""
import time

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from . import retrieval
from .ingestion import IngestError, delete_document, ingest_pdf
from .models import Chunk, PDFDocument
from .serializers import ChunkSerializer, PDFDocumentSerializer, SearchSerializer, UploadSerializer


@api_view(["GET"])
def health(request):
    return Response({
        "status": "ok",
        "documents": PDFDocument.objects.count(),
        "chunks": Chunk.objects.count(),
        "embedding_model": settings.RAG["EMBEDDING_MODEL"],
        "rerank_model": settings.RAG["RERANK_MODEL"],
        "defaults": {
            "chunk_size": settings.RAG["DEFAULT_CHUNK_SIZE"],
            "chunk_overlap": settings.RAG["DEFAULT_CHUNK_OVERLAP"],
        },
    })


@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser])
def documents(request):
    if request.method == "GET":
        serializer = PDFDocumentSerializer(PDFDocument.objects.all(), many=True)
        return Response(serializer.data)

    upload = UploadSerializer(data=request.data)
    upload.is_valid(raise_exception=True)
    try:
        document = ingest_pdf(
            upload.validated_data["file"],
            chunk_size=upload.validated_data["chunk_size"],
            chunk_overlap=upload.validated_data["chunk_overlap"],
        )
    except IngestError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PDFDocumentSerializer(document).data, status=status.HTTP_201_CREATED)


@api_view(["GET", "DELETE"])
def document_detail(request, pk):
    document = get_object_or_404(PDFDocument, pk=pk)

    if request.method == "DELETE":
        delete_document(document)
        return Response(status=status.HTTP_204_NO_CONTENT)

    data = PDFDocumentSerializer(document).data
    data["chunks"] = ChunkSerializer(document.chunks.all(), many=True).data
    return Response(data)


@api_view(["POST"])
def search(request):
    params = SearchSerializer(data=request.data)
    params.is_valid(raise_exception=True)
    options = params.validated_data

    started = time.perf_counter()
    docs = retrieval.search(**options)
    took_ms = round((time.perf_counter() - started) * 1000)

    results = [
        {
            "rank": rank,
            "chunk_id": doc.metadata["chunk_id"],
            "chunk_index": doc.metadata["chunk_index"],
            "document_id": doc.metadata["document_id"],
            "document_title": doc.metadata["document_title"],
            "page": doc.metadata["page"],
            "content": doc.page_content,
            "rerank_score": doc.metadata.get("rerank_score"),
            "rank_before_rerank": doc.metadata.get("rank_before_rerank"),
        }
        for rank, doc in enumerate(docs, start=1)
    ]
    return Response({**options, "took_ms": took_ms, "results": results})
