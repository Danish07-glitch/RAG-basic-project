from django.conf import settings
from rest_framework import serializers

from .models import Chunk, PDFDocument
from .retrieval import SEARCH_MODES


class PDFDocumentSerializer(serializers.ModelSerializer):
    file_url = serializers.FileField(source="file", read_only=True, use_url=True)

    class Meta:
        model = PDFDocument
        fields = ["id", "title", "file_url", "num_pages", "num_chunks", "chunk_size", "chunk_overlap", "created_at"]


class ChunkSerializer(serializers.ModelSerializer):
    char_count = serializers.SerializerMethodField()

    class Meta:
        model = Chunk
        fields = ["id", "index", "page", "start_index", "char_count", "content"]

    def get_char_count(self, chunk):
        return len(chunk.content)


class UploadSerializer(serializers.Serializer):
    """Validates POST /api/documents/ (multipart form)."""

    file = serializers.FileField()
    chunk_size = serializers.IntegerField(min_value=100, max_value=4000, default=settings.RAG["DEFAULT_CHUNK_SIZE"])
    chunk_overlap = serializers.IntegerField(min_value=0, max_value=1000, default=settings.RAG["DEFAULT_CHUNK_OVERLAP"])

    def validate_file(self, file):
        if not file.name.lower().endswith(".pdf"):
            raise serializers.ValidationError("Choose a .pdf file.")
        max_mb = settings.RAG["MAX_UPLOAD_MB"]
        if file.size > max_mb * 1024 * 1024:
            raise serializers.ValidationError(f"PDFs can be up to {max_mb} MB.")
        return file

    def validate(self, data):
        if data["chunk_overlap"] >= data["chunk_size"]:
            raise serializers.ValidationError({"chunk_overlap": "Overlap must be smaller than the chunk size."})
        return data


class SearchSerializer(serializers.Serializer):
    """Validates POST /api/search/ (JSON)."""

    query = serializers.CharField(max_length=500)
    mode = serializers.ChoiceField(choices=SEARCH_MODES, default="hybrid")
    rerank = serializers.BooleanField(default=True)
    top_k = serializers.IntegerField(min_value=1, max_value=20, default=5)
    fetch_k = serializers.IntegerField(min_value=1, max_value=100, default=20)
    keyword_weight = serializers.FloatField(min_value=0.0, max_value=1.0, default=0.5)

    def validate(self, data):
        if data["fetch_k"] < data["top_k"]:
            raise serializers.ValidationError(
                {"fetch_k": "Candidates per retriever must be at least the number of results."}
            )
        return data
