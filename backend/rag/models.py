from django.db import models


class PDFDocument(models.Model):
    """An uploaded PDF and the settings it was split with."""

    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="pdfs/")
    num_pages = models.PositiveIntegerField(default=0)
    num_chunks = models.PositiveIntegerField(default=0)
    chunk_size = models.PositiveIntegerField()
    chunk_overlap = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Chunk(models.Model):
    """One piece of a PDF produced by the text splitter.

    The database is the source of truth: the BM25 index is built from these rows,
    and the FAISS index stores one vector per row, keyed by the row's id.
    """

    document = models.ForeignKey(PDFDocument, on_delete=models.CASCADE, related_name="chunks")
    index = models.PositiveIntegerField(help_text="Position of the chunk within its document.")
    page = models.PositiveIntegerField(help_text="1-based page number.")
    start_index = models.IntegerField(null=True, help_text="Character offset within the page.")
    content = models.TextField()

    class Meta:
        ordering = ["document", "index"]

    def __str__(self):
        return f"{self.document.title} #{self.index} (page {self.page})"
