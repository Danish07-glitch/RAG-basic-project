"""PDF ingestion: LangChain document loader -> text splitter -> database rows -> vector index."""
from django.db import transaction
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf.errors import PyPdfError

from . import retrieval
from .models import Chunk, PDFDocument


class IngestError(Exception):
    """The PDF could not be turned into searchable chunks. The message is shown to the user."""


def load_pdf(path) -> list[Document]:
    """Load a PDF with LangChain's PyPDFLoader: one Document per page.

    Each page's metadata includes "page" (0-based) and "source" (the file path).
    """
    try:
        return PyPDFLoader(str(path)).load()
    except PyPdfError as exc:
        raise IngestError("This file could not be read as a PDF. Check that it opens in a PDF viewer.") from exc


def split_pages(pages: list[Document], chunk_size: int, chunk_overlap: int) -> list[Document]:
    """Split pages into overlapping chunks.

    RecursiveCharacterTextSplitter tries to cut on paragraph breaks first, then lines,
    then spaces, so chunks rarely end mid-sentence. Splitting page by page keeps the page
    number on every chunk. add_start_index records where each chunk starts within its page.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,
    )
    chunks = splitter.split_documents(pages)
    return [chunk for chunk in chunks if chunk.page_content.strip()]


def ingest_pdf(uploaded_file, chunk_size: int, chunk_overlap: int) -> PDFDocument:
    """Save an uploaded PDF, split it, store the chunks and index them for search."""
    document = PDFDocument.objects.create(
        title=uploaded_file.name,
        file=uploaded_file,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    try:
        pages = load_pdf(document.file.path)
        pieces = split_pages(pages, chunk_size, chunk_overlap)
        if not pieces:
            raise IngestError(
                "No text was found in this PDF. Scanned PDFs are images and need OCR before they can be searched."
            )

        with transaction.atomic():
            chunks = Chunk.objects.bulk_create(
                Chunk(
                    document=document,
                    index=i,
                    page=piece.metadata.get("page", 0) + 1,
                    start_index=piece.metadata.get("start_index"),
                    content=piece.page_content,
                )
                for i, piece in enumerate(pieces)
            )
            document.num_pages = len(pages)
            document.num_chunks = len(chunks)
            document.save(update_fields=["num_pages", "num_chunks"])
            # Embedding happens last: if it fails, the transaction rolls the rows back.
            retrieval.add_chunks(chunks)
    except Exception:
        document.file.delete(save=False)
        document.delete()
        raise

    return document


def delete_document(document: PDFDocument) -> None:
    """Remove a document's vectors, its file and its database rows."""
    chunk_ids = list(document.chunks.values_list("id", flat=True))
    retrieval.delete_chunks(chunk_ids)
    document.file.delete(save=False)
    document.delete()
