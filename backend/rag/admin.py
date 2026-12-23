from django.contrib import admin

from .ingestion import delete_document
from .models import Chunk, PDFDocument


@admin.register(PDFDocument)
class PDFDocumentAdmin(admin.ModelAdmin):
    list_display = ["title", "num_pages", "num_chunks", "chunk_size", "chunk_overlap", "created_at"]
    readonly_fields = ["num_pages", "num_chunks", "created_at"]

    # Deleting through the admin must also remove the document's vectors from FAISS.
    def delete_model(self, request, obj):
        delete_document(obj)

    def delete_queryset(self, request, queryset):
        for document in queryset:
            delete_document(document)


@admin.register(Chunk)
class ChunkAdmin(admin.ModelAdmin):
    list_display = ["document", "index", "page", "start_index"]
    list_filter = ["document"]
    search_fields = ["content"]

    # Chunks come from the splitter; add or remove them by uploading or deleting the PDF.
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
